import io

import pytest
from PIL import Image

from app.integrations.images import PillowImageNormalizer
from app.services.media import UnsupportedImageError

_GPS_IFD = 0x8825
_ORIENTATION = 0x0112


def _jpeg_with_gps(width: int = 400, height: int = 300) -> bytes:
    image = Image.new("RGB", (width, height), "orange")
    exif = Image.Exif()
    exif[_ORIENTATION] = 1
    exif[0x010F] = "PhoneMaker"
    exif.get_ifd(_GPS_IFD).update({1: "S", 2: (23.0, 33.0, 1.0), 3: "W", 4: (46.0, 38.0, 1.0)})
    out = io.BytesIO()
    image.save(out, format="JPEG", exif=exif)
    return out.getvalue()


def _png(width: int, height: int, mode: str = "RGBA") -> bytes:
    out = io.BytesIO()
    Image.new(mode, (width, height), (255, 0, 0, 128) if mode == "RGBA" else "red").save(
        out, format="PNG"
    )
    return out.getvalue()


@pytest.fixture
def normalizer() -> PillowImageNormalizer:
    return PillowImageNormalizer()


def test_a_phone_photo_comes_out_as_webp_without_any_metadata(
    normalizer: PillowImageNormalizer,
) -> None:
    source = _jpeg_with_gps()
    assert Image.open(io.BytesIO(source)).getexif().get_ifd(_GPS_IFD)  # the fixture does carry GPS

    result = normalizer.normalize(source, max_width=1600)

    out = Image.open(io.BytesIO(result.data))
    assert out.format == "WEBP"
    assert not out.getexif()
    assert "exif" not in out.info and "xmp" not in out.info
    assert (result.width, result.height) == (400, 300)


def test_a_wide_image_is_scaled_down_keeping_its_proportions(
    normalizer: PillowImageNormalizer,
) -> None:
    result = normalizer.normalize(_png(3200, 1600), max_width=1600)

    assert (result.width, result.height) == (1600, 800)


def test_transparency_survives(normalizer: PillowImageNormalizer) -> None:
    result = normalizer.normalize(_png(10, 10), max_width=1600)

    assert Image.open(io.BytesIO(result.data)).mode == "RGBA"


@pytest.mark.parametrize(
    "data",
    [
        b"not an image at all",
        b"<svg xmlns='http://www.w3.org/2000/svg'></svg>",
        _png(1, 1)[:40],  # truncated
    ],
    ids=["text", "svg", "truncated-png"],
)
def test_anything_but_a_valid_jpeg_png_or_webp_is_refused(
    normalizer: PillowImageNormalizer, data: bytes
) -> None:
    with pytest.raises(UnsupportedImageError):
        normalizer.normalize(data, max_width=1600)


def test_a_gif_is_refused_even_though_pillow_can_read_it(
    normalizer: PillowImageNormalizer,
) -> None:
    out = io.BytesIO()
    Image.new("P", (4, 4)).save(out, format="GIF")

    with pytest.raises(UnsupportedImageError):
        normalizer.normalize(out.getvalue(), max_width=1600)
