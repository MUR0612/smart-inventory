"""Pictures made by a program. No photo is used in any test."""

import io
import random
import struct
import zlib

from PIL import Image, ImageDraw

RED, GREEN, BLUE, WHITE = (200, 30, 30), (30, 160, 60), (30, 60, 200), (255, 255, 255)


def corners(width: int = 400, height: int = 300) -> Image.Image:
    """A different colour in each corner, so that a turned picture can be told from a straight one."""
    picture = Image.new("RGB", (width, height), WHITE)
    draw = ImageDraw.Draw(picture)
    x, y = width // 2, height // 2
    for box, colour in (((0, 0, x, y), RED), ((x, 0, width, y), GREEN), ((0, y, x, height), BLUE)):
        draw.rectangle((box[0], box[1], box[2] - 1, box[3] - 1), fill=colour)
    return picture


def noise(width: int, height: int, seed: int = 1) -> Image.Image:
    """The worst case for compression."""
    return Image.frombytes("RGB", (width, height), random.Random(seed).randbytes(width * height * 3))


def encoded(picture: Image.Image, kind: str = "JPEG", **options) -> bytes:
    out = io.BytesIO()
    picture.save(out, kind, **options)
    return out.getvalue()


def plain(colour=RED, width: int = 64, height: int = 48, kind: str = "JPEG") -> bytes:
    return encoded(Image.new("RGB", (width, height), colour), kind)


def png_header(width: int, height: int) -> bytes:
    """A small, valid PNG that claims to be of this size, with pixel data that is far too short."""

    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    head = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", head) + chunk(b"IDAT", zlib.compress(b"\0" * 64)) + chunk(b"IEND", b"")
