"""Read an uploaded XLSX or CSV file without trusting it. Nothing in it is ever executed or followed.

The limits are checked before the expensive work: upload bytes first, then the directory of the archive, then
rows and columns while reading.
"""

import csv
import io
import posixpath
import re
import warnings
import zipfile
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date, time, timedelta
from xml.parsers import expat

import openpyxl

from app.core.errors import AppError, ErrorCode

MAX_FILE_BYTES = 20 * 1024 * 1024
MAX_DATA_ROWS = 10_000
MAX_COLUMNS = 100
MAX_HEADER_ROW = 100
MAX_SCANNED_ROWS = 100_000  # rows that only carry formatting count here, not as data
MAX_ENTRIES = 200
MAX_UNPACKED_BYTES = 64 * 1024 * 1024
MAX_SHEETS = 20
SAMPLE_ROWS = 5
MAX_ROW_CELLS = 1000  # cells of one XLSX row, empty formatted ones included, before the parser builds it
# One CSV field: a quoted part, which may hold commas and line breaks, then plain text. Only a quote at the start
# opens a quoted part. Possessive throughout, so the check below runs once over the text without backtracking.
_FIELD = r'(?:"(?:[^"]++|"")*+"?+)?+[^,\r\n]*+'
# Matches the whole text only if no record has more than MAX_COLUMNS fields. It builds nothing.
_NARROW = re.compile(rf"(?:{_FIELD}(?:,{_FIELD}){{0,{MAX_COLUMNS - 1}}}+(?:[\r\n]++|\Z))*+")

_OLE_MAGIC = b"\xd0\xcf\x11\xe0"  # legacy XLS and encrypted XLSX
_ZIP_MAGIC = b"PK"
# Warnings about unknown workbook extensions say nothing the user can act on.
warnings.filterwarnings("ignore", module="openpyxl")


@dataclass(frozen=True, slots=True)
class Cell:
    """``kind`` is text, number, bool, formula, date or error."""

    value: str
    kind: str = "text"


@dataclass(frozen=True)
class Table:
    headers: list[str]
    rows: list[tuple[int, list[Cell | None]]]  # physical row number, one entry per header


def invalid_format(message: str = "The file cannot be read as a table.") -> AppError:
    return AppError(400, ErrorCode.INVALID_FORMAT, message)


def unsupported_type() -> AppError:
    return AppError(415, ErrorCode.UNSUPPORTED_FILE_TYPE, "Only XLSX and CSV files can be imported.")


def row_limit() -> AppError:
    return AppError(
        413, ErrorCode.ROW_LIMIT_EXCEEDED, "The file has too many rows or columns.",
        {"max_rows": MAX_DATA_ROWS, "max_columns": MAX_COLUMNS},
    )  # fmt: skip


def file_too_large() -> AppError:
    return AppError(413, ErrorCode.FILE_TOO_LARGE, "The file is too large.", {"max_bytes": MAX_FILE_BYTES})


def reimportable(kind: str, data: bytes, rows: int) -> bool:
    """Whether a file of this size passes the limits of the import."""
    if kind == "json" or rows > MAX_DATA_ROWS or len(data) > MAX_FILE_BYTES:
        return False
    if kind == "xlsx":
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            return sum(entry.file_size for entry in archive.infolist()) <= MAX_UNPACKED_BYTES
    return True


def file_type(filename: str, data: bytes) -> str:
    """ "xlsx" or "csv": the name and the content must agree."""
    if len(data) > MAX_FILE_BYTES:
        raise file_too_large()
    suffix = posixpath.splitext(filename.replace("\\", "/"))[1].lower()
    if data.startswith(_OLE_MAGIC):
        raise unsupported_type()
    if suffix == ".xlsx" and data.startswith(_ZIP_MAGIC):
        _check_archive(data)
        return "xlsx"
    if suffix == ".csv" and not data.startswith(_ZIP_MAGIC):
        return "csv"
    raise unsupported_type()


def _check_archive(data: bytes) -> None:
    """The directory and the XML parts, before any spreadsheet library sees the file."""
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            entries = archive.infolist()
            names = [entry.filename for entry in entries]
            if len(entries) > MAX_ENTRIES or sum(entry.file_size for entry in entries) > MAX_UNPACKED_BYTES:
                raise invalid_format("The workbook unpacks to more than is allowed.")
            if len(set(names)) != len(names) or any(_unsafe(name) for name in names):
                raise invalid_format("The workbook contains unsafe entries.")
            if any(entry.flag_bits & 1 for entry in entries):
                raise unsupported_type()
            if any(entry.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED) for entry in entries):
                raise unsupported_type()
            if "xl/workbook.xml" not in names or "[Content_Types].xml" not in names:
                raise unsupported_type()
            lowered = [name.lower() for name in names]
            if any("vbaproject" in name or name.startswith("xl/externallinks/") for name in lowered):
                raise unsupported_type()
            for entry in entries:
                if entry.filename.lower().endswith((".xml", ".rels", ".vml")):
                    _check_xml(archive.read(entry), entry.filename)
    except (zipfile.BadZipFile, NotImplementedError, OSError, EOFError, ValueError) as error:
        raise invalid_format() from error
    except Exception as error:  # zlib.error and whatever a damaged archive raises
        if isinstance(error, AppError):
            raise
        raise invalid_format() from error


def _unsafe(name: str) -> bool:
    return name.startswith("/") or "\\" in name or ":" in name or ".." in name.split("/")


def _check_xml(content: bytes, name: str) -> None:
    # A zero byte means UTF-16 or UTF-32, which would hide the words searched for below.
    if b"\x00" in content or b"<!DOCTYPE" in content or b"<!ENTITY" in content:
        raise invalid_format("The workbook contains XML that is not allowed.")
    _check_width(content)
    if name == "[Content_Types].xml" and b"macroenabled" in content.lower():
        raise unsupported_type()


class _NotASheet(Exception):
    pass


def _check_width(content: bytes) -> None:
    """A worksheet may not have a row wider than the library is allowed to build.

    Every XML part is looked at by its root element, because a sheet may have any file name.
    """
    root, cells = [], [0]

    def start(name: str, attributes: dict[str, str]) -> None:
        local = name.rsplit("}", 1)[-1].rsplit(":", 1)[-1]
        if not root:
            root.append(local)
            if local != "worksheet":
                raise _NotASheet
        if local == "row":
            cells[0] = 0
        elif local == "c":
            cells[0] += 1
            column = 0
            for letter in attributes.get("r", "").rstrip("0123456789")[:4].upper():
                column = column * 26 + ord(letter) - ord("A") + 1
            if cells[0] > MAX_ROW_CELLS or column > MAX_ROW_CELLS:
                raise row_limit()

    parser = expat.ParserCreate(namespace_separator="}")
    parser.StartElementHandler = start
    try:
        parser.Parse(content, True)
    except _NotASheet:
        return
    except expat.ExpatError:
        raise invalid_format("The workbook contains XML that cannot be read.") from None


def sheet_names(kind: str, data: bytes) -> list[str]:
    """A CSV file has one unnamed sheet, called "" here."""
    if kind == "csv":
        return [""]
    with _workbook(data) as book:
        names = [sheet.title for sheet in book.worksheets]
    if not names or len(names) > MAX_SHEETS:
        raise invalid_format("The workbook has no usable sheets, or too many.")
    return names


def sample(kind: str, data: bytes, sheet: str) -> list[list[str]]:
    """The first rows, to choose the header row from."""
    found = []
    for number, cells in _rows(kind, data, sheet):
        if number > SAMPLE_ROWS:
            break
        found.append(["" if cell is None else cell.value[:200] for cell in cells[:MAX_COLUMNS]])
    return found


def read_table(kind: str, data: bytes, sheet: str, header_row: int) -> Table:
    headers: list[str] | None = None
    rows: list[tuple[int, list[Cell | None]]] = []
    for number, cells in _rows(kind, data, sheet):
        if number < header_row:
            continue
        if any(cell is not None for cell in cells[MAX_COLUMNS:]):
            raise row_limit()
        cells = cells[:MAX_COLUMNS]
        if number == header_row:
            headers = ["" if cell is None else cell.value.strip() for cell in cells]
            while headers and not headers[-1]:
                headers.pop()
            continue
        if not any(cell is not None for cell in cells):
            continue
        if len(rows) == MAX_DATA_ROWS:
            raise row_limit()
        if headers is not None:
            if any(cell is not None for cell in cells[len(headers) :]):
                raise invalid_format("A row has values in a column without a header.")
            rows.append((number, (cells + [None] * len(headers))[: len(headers)]))
    if not headers:
        raise invalid_format("The header row is empty or does not exist.")
    return Table(headers, rows)


def _rows(kind: str, data: bytes, sheet: str) -> Iterator[tuple[int, list[Cell | None]]]:
    source = _csv_rows(data) if kind == "csv" else _xlsx_rows(data, sheet)
    for number, cells in enumerate(source, start=1):
        if number > MAX_SCANNED_ROWS:
            raise row_limit()
        yield number, cells


def _csv_rows(data: bytes) -> Iterator[list[Cell | None]]:
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise invalid_format("A CSV file must be encoded as UTF-8.") from None
    if "\x00" in text:
        raise invalid_format()
    if _NARROW.match(text).end() != len(text):
        raise row_limit()
    try:
        for record in csv.reader(io.StringIO(text, newline=""), strict=True):
            yield [Cell(value) if value.strip() else None for value in record]
    except csv.Error:  # an unclosed quote or a field beyond the limit of the parser
        raise invalid_format("The CSV file is not well formed.") from None


class _workbook:
    """Open read-only; formulas stay formulas and are never evaluated."""

    def __init__(self, data: bytes):
        self._data = data

    def __enter__(self):
        try:
            self._book = openpyxl.load_workbook(
                io.BytesIO(self._data), read_only=True, data_only=False, keep_links=False
            )
        except Exception as error:  # the library raises many kinds for a damaged file
            raise invalid_format() from error
        return self._book

    def __exit__(self, *_) -> None:
        self._book.close()


def _xlsx_rows(data: bytes, sheet: str) -> Iterator[list[Cell | None]]:
    with _workbook(data) as book:
        if sheet not in book.sheetnames or not hasattr(book[sheet], "reset_dimensions"):
            raise AppError(400, ErrorCode.INVALID_MAPPING, "The sheet does not exist.", {"field": "sheet"})
        worksheet = book[sheet]
        worksheet.reset_dimensions()  # the size a file claims is not to be trusted
        rows = worksheet.iter_rows()
        while True:
            try:
                row = next(rows, None)
                if row is None:
                    return
                cells = [_cell(item) for item in row]
            except Exception as error:
                raise invalid_format() from error
            yield cells


def _cell(item) -> Cell | None:
    value = item.value
    if value is None:
        return None
    if item.data_type == "f" or not isinstance(value, str | int | float | date | time | timedelta):
        return Cell("", "formula")  # also array formulas, which are objects
    if item.data_type == "e":
        return Cell("", "error")
    if isinstance(value, bool):
        return Cell("true" if value else "false", "bool")
    if isinstance(value, int | float):
        whole = isinstance(value, float) and value.is_integer() and abs(value) < 2**63
        return Cell(str(int(value) if whole else value), "number")
    if isinstance(value, str):
        return Cell(value) if value.strip() else None
    return Cell("", "date")
