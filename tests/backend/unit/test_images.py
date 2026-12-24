"""What becomes of an uploaded picture, without a database."""

import hashlib
import io
import os
import random
import subprocess
import sys
import tracemalloc

import pytest
from PIL import Image, ImageCms, PngImagePlugin, WebPImagePlugin

from app.core.errors import AppError
from app.services import images
from support.pictures import BLUE, GREEN, RED, WHITE, corners, encoded, noise, plain, png_header

TYPES = {"JPEG": "image/jpeg", "PNG": "image/png", "WEBP": "image/webp"}


def stored(data: bytes, kind: str = "JPEG") -> tuple[images.Cover, Image.Image]:
    cover = images.to_cover(data, TYPES[kind])
    picture = Image.open(io.BytesIO(cover.content))
    picture.load()
    assert (picture.format, picture.mode, picture.size) == ("JPEG", "RGB", (cover.width, cover.height))
    assert len(cover.content) <= 512 * 1024 and max(picture.size) <= 1280
    assert cover.digest == hashlib.sha256(cover.content).digest()
    # Nothing but the picture: no EXIF, comment, profile or other application data.
    assert not {"exif", "icc_profile", "comment", "xmp", "photoshop"} & set(picture.info) and not picture.getexif()
    assert [name for name, _ in picture.applist] == ["APP0"]
    return cover, picture


def near(picture: Image.Image, x: float, y: float, colour, tolerance: int = 12) -> bool:
    found = picture.getpixel((int(picture.width * x), int(picture.height * y)))
    return all(abs(a - b) <= tolerance for a, b in zip(found, colour, strict=True))


def refusal(data: bytes, content_type: str = "image/jpeg") -> tuple:
    with pytest.raises(AppError) as caught:
        images.to_cover(data, content_type)
    error = caught.value
    return error.status, error.code.value, error.details.get("reason")


@pytest.mark.tc("AC-01-2", "AC-01-26")
@pytest.mark.parametrize("kind", TYPES)
def test_each_format_becomes_a_jpeg_of_the_same_size(kind):
    _, picture = stored(encoded(corners(), kind), kind)
    assert picture.size == (400, 300)  # never scaled up
    for x, y, colour in ((0.25, 0.25, RED), (0.75, 0.25, GREEN), (0.25, 0.75, BLUE), (0.75, 0.75, WHITE)):
        assert near(picture, x, y, colour)


@pytest.mark.tc("AC-01-2")
@pytest.mark.parametrize(
    ("size", "expected"),
    [((1280, 960), (1280, 960)), ((4000, 3000), (1280, 960)), ((3000, 4000), (960, 1280)), ((1281, 7), (1280, 7)),
     ((9000, 2), (1280, 1)), ((1, 1), (1, 1))],
)  # fmt: skip
def test_the_long_edge_is_limited_and_the_proportions_stay(size, expected):
    assert stored(plain(RED, *size))[1].size == expected


@pytest.mark.tc("AC-01-2")
@pytest.mark.parametrize("orientation", range(1, 9))
def test_every_orientation_ends_upright(orientation):
    """The file holds the picture turned by the inverse of what its EXIF tag asks for."""
    turns = images._TURNS.get(orientation, ())
    inverse = {
        Image.Transpose.ROTATE_90: Image.Transpose.ROTATE_270,
        Image.Transpose.ROTATE_270: Image.Transpose.ROTATE_90,
    }
    picture = corners(2000, 1500)
    for turn in turns:
        picture = picture.transpose(inverse.get(turn, turn))
    exif = Image.Exif()
    exif[0x0112] = orientation
    exif[0x010F] = "Maker with a name"
    exif.get_ifd(0x8825)[2] = (25.0, 2.0, 3.0)  # GPS latitude
    data = encoded(picture, exif=exif, comment=b"a private comment")
    assert b"Maker with a name" in data
    cover, result = stored(data)
    assert result.size == (1280, 960)
    assert near(result, 0.25, 0.25, RED) and near(result, 0.75, 0.25, GREEN) and near(result, 0.25, 0.75, BLUE)
    assert b"Maker" not in cover.content and b"private" not in cover.content


@pytest.mark.tc("AC-01-2")
def test_metadata_of_png_and_damaged_exif_do_not_matter():
    text = PngImagePlugin.PngInfo()
    text.add_text("Author", "somebody")
    cover, _ = stored(encoded(corners(), "PNG", pnginfo=text), "PNG")
    assert b"somebody" not in cover.content
    assert stored(encoded(corners(), exif=b"Exif\0\0II*\0\xff\xff\xff\xff"))[1].size == (400, 300)


@pytest.mark.tc("AC-01-2")
def test_transparency_greyscale_palette_cmyk_and_16_bit():
    clear = Image.new("RGBA", (40, 40), (200, 30, 30, 0))
    clear.paste((30, 60, 200, 255), (0, 0, 20, 40))
    for kind in ("PNG", "WEBP"):
        picture = stored(encoded(clear, kind, **({"lossless": True} if kind == "WEBP" else {})), kind)[1]
        assert near(picture, 0.2, 0.5, BLUE, 25) and near(picture, 0.9, 0.5, WHITE, 25)
    assert near(stored(encoded(Image.new("L", (40, 40), 90), "PNG"), "PNG")[1], 0.5, 0.5, (90,) * 3, 3)
    assert near(stored(encoded(Image.new("I;16", (40, 40), 90 * 257), "PNG"), "PNG")[1], 0.5, 0.5, (90,) * 3, 3)
    assert near(stored(encoded(Image.new("1", (40, 40), 1), "PNG"), "PNG")[1], 0.5, 0.5, WHITE, 3)
    palette = corners().quantize(8)
    assert near(stored(encoded(palette, "PNG"), "PNG")[1], 0.25, 0.25, RED, 25)
    assert near(stored(encoded(Image.new("RGB", (40, 40), RED).convert("CMYK")))[1], 0.5, 0.5, RED, 12)


@pytest.mark.tc("AC-01-2")
def test_colours_are_converted_to_srgb():
    """The same numbers under a linear profile mean a lighter colour."""
    lab = ImageCms.ImageCmsProfile(ImageCms.createProfile("LAB")).tobytes()
    srgb = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
    grey = Image.new("RGB", (40, 40), (90, 90, 90))
    assert near(stored(encoded(grey, icc_profile=srgb))[1], 0.5, 0.5, (90,) * 3, 3)
    # A profile of another kind of colour, or a damaged one, is not used.
    for unusable in (lab, b"not a profile"):
        assert near(stored(encoded(grey, icc_profile=unusable))[1], 0.5, 0.5, (90,) * 3, 3)
    linear = bytearray(srgb)
    # sRGB shares one curve between its channels: make every parametric or table curve linear.
    start = 0
    while (start := linear.find(b"para\0\0\0\0", start)) != -1:
        linear[start + 8 : start + 16] = b"\0\0\0\0\0\x01\0\0"  # function 0 with an exponent of 1
        start += 8
    assert bytes(linear) != srgb
    converted = stored(encoded(grey, icc_profile=bytes(linear)))[1].getpixel((20, 20))
    assert all(150 <= value <= 170 for value in converted), converted


@pytest.mark.tc("AC-01-2")
def test_a_picture_that_does_not_compress_still_fits():
    cover, picture = stored(encoded(noise(1280, 1280), quality=95))
    assert len(cover.content) > 200 * 1024 and picture.size[0] == picture.size[1]


@pytest.mark.tc("AC-01-2")
def test_the_second_picture_of_a_phone_photo_is_no_animation():
    data = encoded(corners(), "MPO", save_all=True, append_images=[Image.new("RGB", (400, 300), BLUE)])
    assert near(stored(data)[1], 0.25, 0.25, RED)


@pytest.mark.tc("AC-01-3", "AC-01-26")
def test_other_formats_and_wrong_types():
    unsupported = (415, "UNSUPPORTED_FILE_TYPE", None)
    svg = b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>'
    heic = b"\0\0\0\x18ftypheic\0\0\0\0mif1heic" + b"\0" * 64
    others = [encoded(corners(), kind) for kind in ("GIF", "BMP", "TIFF", "ICO", "PPM", "AVIF")]
    for data in (svg, heic, b"", b"RIFF", b"%PDF-1.7", *others):
        for content_type in TYPES.values():
            assert refusal(data, content_type) == unsupported
    for kind, content_type in TYPES.items():
        for other in set(TYPES.values()) - {content_type}:
            assert refusal(encoded(corners(), kind), other) == unsupported
    assert refusal(plain(), "image/gif") == unsupported


@pytest.mark.tc("AC-01-3")
@pytest.mark.parametrize("kind", ["PNG", "WEBP"])
def test_animations_are_refused(kind):
    frames = [Image.new("RGB", (40, 40), colour) for colour in (RED, GREEN, BLUE)]
    data = encoded(frames[0], kind, save_all=True, append_images=frames[1:], duration=100)
    assert refusal(data, TYPES[kind]) == (422, "INVALID_IMAGE", "animated")


@pytest.mark.tc("AC-01-3")
@pytest.mark.parametrize("kind", TYPES)
def test_damaged_files_are_refused_or_read_but_never_crash(kind):
    data = encoded(noise(300, 200), kind)
    unreadable = (422, "INVALID_IMAGE", "unreadable")
    for length in (12, 20, 40, len(data) // 2):
        assert refusal(data[:length], TYPES[kind]) == unreadable
    chance = random.Random(7)
    for _ in range(150):
        damaged = bytearray(data)
        for _ in range(chance.choice((1, 5, 50))):
            damaged[chance.randrange(12, len(damaged) if chance.random() < 0.5 else 200)] = chance.randrange(256)
        try:
            images.to_cover(bytes(damaged), TYPES[kind])
        except AppError as error:
            assert error.status in (415, 422)


@pytest.mark.tc("AC-01-4")
def test_too_many_pixels_are_refused_before_decoding():
    limit = (422, "INVALID_IMAGE", "too_many_pixels")
    bomb = png_header(30_000, 30_000)
    assert len(bomb) < 200
    tracemalloc.start()
    try:
        assert refusal(bomb, "image/png") == limit
        assert tracemalloc.get_traced_memory()[1] < 5 * 1024 * 1024
    finally:
        tracemalloc.stop()
    assert refusal(png_header(50_000_001, 1), "image/png") == limit
    # Exactly at the limit the size is accepted; this file then turns out to be too short.
    assert refusal(png_header(10_000, 5_000), "image/png") == (422, "INVALID_IMAGE", "unreadable")


@pytest.mark.tc("AC-01-4", "AC-01-26")
def test_a_webp_with_too_many_pixels_is_refused_before_its_decoder_starts(monkeypatch):
    def header(width, height):
        sides = (width - 1).to_bytes(3, "little") + (height - 1).to_bytes(3, "little")
        return b"RIFF" + (22).to_bytes(4, "little") + b"WEBPVP8X" + (10).to_bytes(4, "little") + bytes(4) + sides

    def started(*_):
        raise AssertionError("the decoder was started")

    monkeypatch.setattr(WebPImagePlugin._webp, "WebPAnimDecoder", started)
    assert refusal(header(16_000, 16_000), "image/webp") == (422, "INVALID_IMAGE", "too_many_pixels")
    assert refusal(header(50_001, 1000), "image/webp") == (422, "INVALID_IMAGE", "too_many_pixels")
    assert refusal(header(10_000, 5_000), "image/webp") == (422, "INVALID_IMAGE", "unreadable")  # it was started


@pytest.mark.tc("AC-01-3")
def test_a_png_that_was_cut_off_after_its_pixels_is_refused():
    data = encoded(corners(), "PNG")
    for cut in (1, 12, 13):
        assert refusal(data[:-cut], "image/png") == (422, "INVALID_IMAGE", "unreadable")
    assert stored(data + b"more", "PNG")


LARGEST = """
import io, sys
from PIL import Image
from app.services import images
mode, kind, name = sys.argv[1:]
side = (10_000, 5_000)
picture = Image.linear_gradient("L").resize(side).convert(mode)
out = io.BytesIO()
picture.save(out, kind, **({"quality": 50} if kind == "JPEG" else {"compress_level": 1}))
picture.close()
del picture
data = out.getvalue()
assert len(data) <= images.MAX_UPLOAD_BYTES, len(data)
# The peak of this process so far belongs to making the file, so start again from here.
open("/proc/self/clear_refs", "w").write("5")
status = lambda name: int([line for line in open("/proc/self/status") if line.startswith(name)][0].split()[1]) // 1024
before = status("VmRSS")
cover = images.to_cover(data, name)
print(cover.width, cover.height, status("VmHWM") - before)
"""


@pytest.mark.tc("AC-01-4")
@pytest.mark.parametrize(("mode", "kind"), [("RGB", "JPEG"), ("RGB", "PNG"), ("RGBA", "PNG"), ("I;16", "PNG")])
def test_the_largest_picture_needs_a_bounded_amount_of_memory(mode, kind):
    """50 megapixels are 200 MB in Pillow; scaling and transparency need a few copies of them."""
    command = [sys.executable, "-c", LARGEST, mode, kind, TYPES[kind]]
    place = {**os.environ, "PYTHONPATH": os.pathsep.join(sys.path)}
    done = subprocess.run(command, capture_output=True, text=True, timeout=120, env=place)  # noqa: S603 - our own code
    assert done.returncode == 0, done.stderr
    width, height, mib = map(int, done.stdout.split())
    print(f"{mode} {kind}: {mib} MiB")
    assert (width, height) == (1280, 640) and mib <= 900


@pytest.mark.tc("AC-01-20")
def test_the_same_file_gives_the_same_bytes():
    data = encoded(noise(800, 600))
    assert images.to_cover(data, "image/jpeg") == images.to_cover(data, "image/jpeg")
