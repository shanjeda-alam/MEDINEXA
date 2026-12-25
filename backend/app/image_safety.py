"""Validate health photos and remove all embedded metadata before any AI call."""

import io
import warnings

from anyio import CapacityLimiter, to_thread
from PIL import Image, ImageOps, UnidentifiedImageError

MAX_PIXELS = 40_000_000
MAX_SIDE = 2048
MIN_SIDE = 32
# Base64 adds one third; this keeps the encoded request image under 4 MB.
MAX_OUTPUT_BYTES = 2_900_000


# A tiny file can hold 40 million pixels. Decoding many at once would use up the server's memory,
# so everyone shares two places. Waiting uploads do not hold up any other request.
_decoding = CapacityLimiter(2)


class UnsafeImageError(Exception):
    pass


def sanitize_image(image_bytes: bytes) -> bytes:
    """Return a fresh JPEG holding only pixels: no EXIF, GPS, XMP, comments or profile."""
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(image_bytes), formats=("JPEG", "PNG", "WEBP")) as source:
                width, height = source.size
                if width * height > MAX_PIXELS:
                    raise UnsafeImageError("This image has too many pixels. Please choose a smaller photo.")
                if min(width, height) < MIN_SIDE:
                    raise UnsafeImageError("This image is too small to review. Please choose a larger photo.")
                # Shrink first: every later copy is then small. Palette images need real colors to shrink well.
                small = source if source.mode in ("RGB", "RGBA", "L") else source.convert("RGBA")
                small.thumbnail((MAX_SIDE, MAX_SIDE), Image.Resampling.LANCZOS)
                # Apply the camera rotation before the tag that records it is dropped.
                rgba = ImageOps.exif_transpose(small).convert("RGBA")
    except UnsafeImageError:
        raise
    except (
        UnidentifiedImageError,
        Image.DecompressionBombError,
        Image.DecompressionBombWarning,
        OSError,
        SyntaxError,
        ValueError,
        EOFError,
    ) as exc:
        raise UnsafeImageError(
            "This image could not be read. Please choose a valid JPEG, PNG, or WebP file."
        ) from exc

    clean = Image.new("RGB", rgba.size, "white")
    clean.paste(rgba, mask=rgba.getchannel("A"))

    for quality in (92, 85, 75, 60):
        out = io.BytesIO()
        clean.save(out, format="JPEG", quality=quality)
        if out.tell() <= MAX_OUTPUT_BYTES:
            return out.getvalue()
    clean.thumbnail((1280, 1280), Image.Resampling.LANCZOS)
    out = io.BytesIO()
    clean.save(out, format="JPEG", quality=75)
    return out.getvalue()


async def sanitize_upload(image_bytes: bytes) -> bytes:
    return await to_thread.run_sync(sanitize_image, image_bytes, limiter=_decoding)
