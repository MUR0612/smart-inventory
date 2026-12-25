"""Turn an uploaded picture into the one form that is stored: a small sRGB JPEG without metadata (DECISIONS D23).

Everything here handles untrusted bytes. The kind of file is taken from its first bytes, only the decoder for that
kind may run, and the number of pixels is known from the header before any pixel is decoded.
"""

import hashlib
import io
import logging
import threading
import warnings
from dataclasses import dataclass

from PIL import Image, ImageCms

from app.core.errors import AppError, ErrorCode

MAX_UPLOAD_BYTES = 20 * 1024 * 1024
MAX_PIXELS = 50_000_000
MAX_EDGE = 1280
MAX_STORED_BYTES = 512 * 1024
CONTENT_TYPES = {"image/jpeg": "JPEG", "image/png": "PNG", "image/webp": "WEBP"}
_QUALITIES = (85, 78, 70, 60, 50, 40)
_ORIENTATION = 0x0112
_TURNS = {
    2: (Image.Transpose.FLIP_LEFT_RIGHT,),
    3: (Image.Transpose.ROTATE_180,),
    4: (Image.Transpose.FLIP_TOP_BOTTOM,),
    5: (Image.Transpose.TRANSPOSE,),
    6: (Image.Transpose.ROTATE_270,),
    7: (Image.Transpose.TRANSVERSE,),
    8: (Image.Transpose.ROTATE_90,),
}
_SRGB = ImageCms.createProfile("sRGB")
_PROFILE_SPACES = {"RGB": "RGB ", "L": "GRAY", "CMYK": "CMYK"}
_DECODER = threading.Lock()

# Pillow refuses above twice this number. Needed besides our own check: its WebP decoder reserves memory for the whole
# picture while the file is opened, before we can see the size.
Image.MAX_IMAGE_PIXELS = MAX_PIXELS // 2
# At level DEBUG, Pillow logs the metadata of a picture, position included.
logging.getLogger("PIL").setLevel(logging.INFO)


@dataclass(frozen=True)
class Cover:
    content: bytes
    digest: bytes
    width: int
    height: int


def unsupported_image() -> AppError:
    message = "The picture must be a JPEG, PNG or WebP file and be sent as that type."
    return AppError(415, ErrorCode.UNSUPPORTED_FILE_TYPE, message)


def _invalid(reason: str) -> AppError:
    return AppError(422, ErrorCode.INVALID_IMAGE, "The picture cannot be used.", {"reason": reason})


def _kind(data: bytes) -> str | None:
    if data.startswith(b"\xff\xd8\xff"):
        return "JPEG"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "PNG"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "WEBP"
    return None


def to_cover(data: bytes, content_type: str) -> Cover:
    """Serialize decoding to bound memory and protect the process-wide warnings filter."""
    kind = _kind(data)
    if kind is None or kind != CONTENT_TYPES.get(content_type):
        raise unsupported_image()
    with _DECODER:
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")  # such as damaged metadata; they would reach the log as plain text
                picture = _decode(data, kind)
        except (AppError, MemoryError):
            raise
        except Image.DecompressionBombError as error:
            raise _invalid("too_many_pixels") from error
        except Exception as error:  # a decoder reports damage in many ways
            raise _invalid("unreadable") from error
        content = _encode(picture)
        # Encoding may have had to make it smaller once more.
        with Image.open(io.BytesIO(content), formats=("JPEG",)) as stored:
            width, height = stored.size
    return Cover(content, hashlib.sha256(content).digest(), width, height)


def _decode(data: bytes, kind: str) -> Image.Image:
    with Image.open(io.BytesIO(data), formats=(kind,)) as source:
        width, height = source.size
        if width * height > MAX_PIXELS:
            raise _invalid("too_many_pixels")
        # Phones add a second picture to a JPEG file, such as a depth map. That is no animation: the first one counts.
        if kind != "JPEG" and getattr(source, "is_animated", False):
            raise _invalid("animated")
        if kind == "PNG" and not _complete_png(data):  # Pillow accepts one that was cut off after its pixels
            raise _invalid("unreadable")
        if kind == "JPEG":
            source.draft(None, (2 * MAX_EDGE, 2 * MAX_EDGE))  # decodes large pictures at a fraction of their size
        source.load()
        profile = source.info.get("icc_profile")
        orientation = _orientation(source)
        picture = _plain_mode(source)
        if max(width, height) > MAX_EDGE:
            scale = MAX_EDGE / max(width, height)
            size = max(1, round(width * scale)), max(1, round(height * scale))
            picture = picture.resize(size, Image.Resampling.LANCZOS)
        picture = _on_white_srgb(picture, profile)
    for turn in _TURNS.get(orientation, ()):
        picture = picture.transpose(turn)
    return picture


def _complete_png(data: bytes) -> bool:
    """Whether its chunks lead to the last one, IEND."""
    at = 8
    while at + 12 <= len(data):
        if data[at + 4 : at + 8] == b"IEND":
            return True
        at += 12 + int.from_bytes(data[at : at + 4])
    return False


def _orientation(source: Image.Image) -> int:
    try:
        return source.getexif().get(_ORIENTATION, 1)
    except Exception:  # damaged metadata does not make the picture unusable; it is thrown away anyway
        return 1


def _plain_mode(source: Image.Image) -> Image.Image:
    """One of L, RGB, CMYK, LA or RGBA with 8 bits per channel: what can be scaled and converted."""
    if source.mode.startswith("I"):  # 16-bit greyscale
        return source.convert("I").point(lambda value: value * (1 / 257)).convert("L")
    if source.has_transparency_data:
        return source.convert("RGBA")
    if source.mode in _PROFILE_SPACES:
        return source
    return source.convert("L" if source.mode == "1" else "RGB")


def _on_white_srgb(picture: Image.Image, profile: bytes | None) -> Image.Image:
    alpha = None
    if picture.mode == "RGBA":
        alpha, picture = picture.getchannel("A"), picture.convert("RGB")
    picture = _to_srgb(picture, profile)
    # A new image: the old one still carries comments and other metadata, which the encoder would write.
    clean = Image.new("RGB", picture.size, "white")
    clean.paste(picture, mask=alpha)
    return clean


def _to_srgb(picture: Image.Image, profile: bytes | None) -> Image.Image:
    if profile:
        try:
            source = ImageCms.ImageCmsProfile(io.BytesIO(profile))
            if source.profile.xcolor_space == _PROFILE_SPACES[picture.mode]:
                return ImageCms.profileToProfile(picture, source, _SRGB, outputMode="RGB")
        except (ImageCms.PyCMSError, OSError, ValueError, TypeError):
            pass  # an unusable profile: the values are read as they are
    return picture.convert("RGB")


def _encode(picture: Image.Image) -> bytes:
    """The best of a few fixed qualities that fits; a picture that never fits is made smaller."""
    while True:
        for quality in _QUALITIES:
            out = io.BytesIO()
            picture.save(out, "JPEG", quality=quality, optimize=True, progressive=True)
            if out.tell() <= MAX_STORED_BYTES:
                return out.getvalue()
        picture = picture.resize([max(1, side * 4 // 5) for side in picture.size], Image.Resampling.LANCZOS)
