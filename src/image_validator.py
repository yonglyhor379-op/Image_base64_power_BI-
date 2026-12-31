"""Validate raster and SVG product images."""

from dataclasses import dataclass
from pathlib import Path
from xml.etree import ElementTree

from PIL import Image

# Pillow format name -> (MIME type, file extension)
SUPPORTED_FORMATS = {
    "JPEG": ("image/jpeg", ".jpg"),
    "PNG": ("image/png", ".png"),
    "WEBP": ("image/webp", ".webp"),
}
MAX_FILE_SIZE = 10 * 1024 * 1024
SVG_MIME_TYPE = "image/svg+xml"
SVG_NAMESPACE = "{http://www.w3.org/2000/svg}"


@dataclass
class ImageInfo:
    path: Path
    is_valid: bool
    error: str | None = None
    format: str | None = None
    mime_type: str | None = None
    width: int | None = None
    height: int | None = None
    size_bytes: int | None = None


def _check_file(path: Path) -> ImageInfo:
    if not path.is_file():
        return ImageInfo(path, False, "file not found")

    size = path.stat().st_size
    if size == 0:
        return ImageInfo(path, False, "file is empty", size_bytes=size)
    if size > MAX_FILE_SIZE:
        return ImageInfo(path, False, f"file is larger than {MAX_FILE_SIZE} bytes", size_bytes=size)
    return ImageInfo(path, True, size_bytes=size)


def validate_svg(image_path: str | Path) -> ImageInfo:
    """Check that a file is a well-formed SVG document without scripts."""
    path = Path(image_path)
    info = _check_file(path)
    if not info.is_valid:
        return info

    try:
        root = ElementTree.fromstring(path.read_bytes())
    except (ElementTree.ParseError, ValueError, LookupError) as exc:
        return ImageInfo(path, False, f"not well-formed XML: {exc}", size_bytes=info.size_bytes)

    if root.tag != f"{SVG_NAMESPACE}svg":
        return ImageInfo(path, False, "not an SVG document", size_bytes=info.size_bytes)
    for element in root.iter():
        if element.tag.endswith("}script") or any(a.lower().startswith("on") for a in element.attrib):
            return ImageInfo(path, False, "SVG contains script", size_bytes=info.size_bytes)

    return ImageInfo(path, True, format="SVG", mime_type=SVG_MIME_TYPE, size_bytes=info.size_bytes)


def validate_image(image_path: str | Path) -> ImageInfo:
    """Check readability, format, dimensions, file size and MIME type.

    The format comes from the file content, not from the extension.
    Problems are reported in the result instead of being raised.
    """
    path = Path(image_path)
    checked = _check_file(path)
    if not checked.is_valid:
        return checked
    size = checked.size_bytes

    try:
        with Image.open(path) as image:
            image_format = image.format
            width, height = image.size
            image.verify()
        # verify() misses some truncated files, so decode the pixels as well
        with Image.open(path) as image:
            image.load()
    except (OSError, SyntaxError, ValueError, Image.DecompressionBombError) as exc:
        return ImageInfo(path, False, f"unreadable or corrupted image: {exc}", size_bytes=size)

    if image_format not in SUPPORTED_FORMATS:
        return ImageInfo(path, False, f"unsupported format: {image_format}", format=image_format, size_bytes=size)

    return ImageInfo(
        path,
        True,
        format=image_format,
        mime_type=SUPPORTED_FORMATS[image_format][0],
        width=width,
        height=height,
        size_bytes=size,
    )
