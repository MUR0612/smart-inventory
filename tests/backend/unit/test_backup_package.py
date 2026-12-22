"""What restore accepts as a backup package. Pure file checks: no Docker, no database."""

import hashlib
import sys
import zipfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts"))
import dcms_backup

DUMP = (
    b"-- MySQL dump\nDROP TABLE IF EXISTS `tags`;\nINSERT INTO `tags` VALUES (1,'a');\n"
    b"INSERT INTO `tags` VALUES (2,'b');\n-- Dump completed\n"
)


def manifest(dump: bytes = DUMP, **changes) -> dict:
    return {
        "format": "dcms-backup",
        "format_version": 1,
        "database": "dcms",
        "schema_version": 2,
        "files": {"dump.sql": {"size": len(dump), "sha256": hashlib.sha256(dump).hexdigest()}},
        "rows": {"tags": 2},
        **changes,
    }


def package(tmp_path: Path, dump: bytes = DUMP, **changes) -> Path:
    source = tmp_path / "source.sql"
    source.write_bytes(dump)
    target = tmp_path / f"package-{len(list(tmp_path.iterdir()))}.zip"
    dcms_backup.write_package(target, source, manifest(dump, **changes))
    return target


def rebuilt(source: Path, changes: dict[str, bytes | None]) -> Path:
    target = source.with_name("changed-" + source.name)
    with zipfile.ZipFile(source) as old, zipfile.ZipFile(target, "w") as new:
        for name in old.namelist():
            if name not in changes:
                new.writestr(name, old.read(name))
        for name, content in changes.items():
            if content is not None:
                new.writestr(name, content)
    return target


def refusal(tmp_path: Path, target: Path) -> str:
    into = tmp_path / f"out-{len(list(tmp_path.iterdir()))}"
    into.mkdir()
    with pytest.raises(dcms_backup.Failure) as caught:
        dcms_backup.open_package(target, into, schema=2)
    return str(caught.value)


@pytest.mark.tc("TC-BAK-002", "TC-BAK-003", "TC-BAK-004")
def test_a_written_package_opens(tmp_path):
    found, dump = dcms_backup.open_package(package(tmp_path), tmp_path, schema=2)
    assert dump.read_bytes() == DUMP and found["rows"] == {"tags": 2}


@pytest.mark.tc("TC-BAK-006", "TC-BAK-007", "TC-BAK-008", "TC-BAK-009", "TC-SEC-019")
def test_damaged_unsupported_and_unsafe_packages_are_refused(tmp_path):
    good = package(tmp_path)
    assert "checksum" in refusal(tmp_path, rebuilt(good, {"dump.sql": DUMP.replace(b"'b'", b"'c'")}))
    assert "checksum" in refusal(tmp_path, rebuilt(good, {"manifest.json": b"{}"}))
    assert "exactly" in refusal(tmp_path, rebuilt(good, {"dump.sql": None}))
    assert "exactly" in refusal(tmp_path, rebuilt(good, {"manifest.json": None}))
    assert "exactly" in refusal(tmp_path, rebuilt(good, {"../evil.sql": b"x"}))
    assert "exactly" in refusal(tmp_path, rebuilt(good, {"extra": b"x"}))
    assert "too large" in refusal(tmp_path, rebuilt(good, {"SHA256SUMS": b"x" * (dcms_backup.MAX_META_BYTES + 1)}))
    assert "format" in refusal(tmp_path, package(tmp_path, format_version=2))
    assert "schema version" in refusal(tmp_path, package(tmp_path, schema_version=3))
    assert "manifest" in refusal(tmp_path, package(tmp_path, database="x; DROP"))
    assert "rows" in refusal(tmp_path, package(tmp_path, rows={"tags": 3}))
    assert "not complete" in refusal(tmp_path, package(tmp_path, dump=DUMP[:-19]))
    broken = tmp_path / "broken.zip"
    broken.write_bytes(good.read_bytes()[:40])
    assert "cannot be read" in refusal(tmp_path, broken)


@pytest.mark.tc("TC-BAK-005")
def test_backups_stay_outside_the_project(tmp_path):
    for folder in (dcms_backup.ROOT, dcms_backup.ROOT / "backups"):
        with pytest.raises(dcms_backup.Failure):
            dcms_backup.outside_project(folder)
    assert dcms_backup.outside_project(tmp_path / "new") == (tmp_path / "new").resolve()
