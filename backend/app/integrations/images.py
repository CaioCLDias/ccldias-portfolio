import io

from PIL import Image, ImageOps, UnidentifiedImageError

from app.services.media import NormalizedImage, UnsupportedImageError

_ACCEPTED_FORMATS = frozenset({"JPEG", "PNG", "WEBP"})
# Above any phone photo, low enough to refuse decompression bombs before decoding them.
_MAX_PIXELS = 40_000_000
_WEBP_QUALITY = 85


class PillowImageNormalizer:
    """Decodes the upload itself (the extension and the declared type are never trusted), applies
    the EXIF rotation, then writes a fresh WebP that carries no metadata at all."""

    def normalize(self, data: bytes, max_width: int) -> NormalizedImage:
        image = self._open(data, max_width)
        upright = ImageOps.exif_transpose(image)
        clean = upright.convert("RGBA" if self._has_alpha(upright) else "RGB")
        clean.info.clear()
        if clean.width > max_width:
            clean.thumbnail((max_width, clean.height), Image.Resampling.LANCZOS)
        out = io.BytesIO()
        clean.save(out, format="WEBP", quality=_WEBP_QUALITY, method=6)
        return NormalizedImage(out.getvalue(), clean.width, clean.height)

    @staticmethod
    def _open(data: bytes, max_width: int) -> Image.Image:
        try:
            image = Image.open(io.BytesIO(data))
            if image.format not in _ACCEPTED_FORMATS:
                raise UnsupportedImageError(details={"format": image.format})
            if image.width * image.height > _MAX_PIXELS:
                raise UnsupportedImageError("The image has too many pixels.")
            if image.format == "JPEG":
                # Let the decoder downscale (by 1/2, 1/4, 1/8): a 48 MP photo never sits in memory.
                image.draft("RGB", (max_width, max_width))
            image.load()
        except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as error:
            raise UnsupportedImageError() from error
        return image

    @staticmethod
    def _has_alpha(image: Image.Image) -> bool:
        return image.mode in {"RGBA", "LA", "PA"} or "transparency" in image.info
