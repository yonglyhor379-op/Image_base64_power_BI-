"""Convert product images to Base64 and SVG.

SVG output for a raster image is a wrapper that embeds the original pixels.
It is not vectorization: the picture does not become scalable.
"""

import base64
import binascii
import io
import json
import sys
import tempfile
from pathlib import Path
from xml.etree import ElementTree

from PIL import Image, ImageOps

from image_collector import ID_PATTERN, IMAGES_DIR, MAX_PRODUCTS, PRODUCTS_FILE, PROJECT_ROOT, find_images
from image_validator import SVG_NAMESPACE, ImageInfo, validate_image, validate_svg

BASE64_DIR = PROJECT_ROOT / "data" / "converted" / "base64"
SVG_DIR = PROJECT_ROOT / "data" / "converted" / "svg"

# Power Query loads at most this many characters into a text cell (Excel allows one more)
CELL_TEXT_LIMIT = 32766


class ConversionError(ValueError):
    """An image could not be converted; the message says why."""


def _inspect(path: Path) -> ImageInfo:
    info = validate_svg(path) if path.suffix.lower() == ".svg" else validate_image(path)
    if not info.is_valid:
        raise ConversionError(f"{path.name}: {info.error}")
    return info


def _data_uri(mime_type: str, data: bytes) -> str:
    return f"data:{mime_type};base64,{base64.b64encode(data).decode('ascii')}"


def image_to_base64(image_path: str | Path) -> str:
    """Return a Data URI of the original file bytes (no re-encoding)."""
    path = Path(image_path)
    info = _inspect(path)
    return _data_uri(info.mime_type, path.read_bytes())


def base64_to_image(base64_string: str, output_path: str | Path) -> Path:
    """Decode a Data URI or bare Base64 string into an image file.

    The output is only written if the decoded bytes are a readable image.
    """
    text = base64_string.strip()
    if text.startswith("data:"):
        header, separator, text = text.partition(",")
        if not separator or not header.endswith(";base64"):
            raise ConversionError("not a Base64 Data URI")
    try:
        data = base64.b64decode("".join(text.split()), validate=True)
    except (binascii.Error, ValueError) as exc:
        raise ConversionError(f"invalid Base64 data: {exc}") from exc

    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    partial = output.with_name(output.name + ".part")
    try:
        partial.write_bytes(data)
        info = validate_image(partial)
        if not info.is_valid and not validate_svg(partial).is_valid:
            raise ConversionError(f"decoded data is not a usable image: {info.error}")
        partial.replace(output)
    finally:
        partial.unlink(missing_ok=True)
    return output


def image_to_svg(image_path: str | Path) -> str:
    """Return SVG text for an image.

    An SVG source is returned unchanged. A raster source is embedded, as is,
    in an <image> element with the same pixel dimensions.
    """
    path = Path(image_path)
    info = _inspect(path)
    if info.format == "SVG":
        try:
            return path.read_bytes().decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise ConversionError(f"{path.name}: SVG is not UTF-8 encoded") from exc

    size = f'width="{info.width}" height="{info.height}"'
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<svg xmlns="http://www.w3.org/2000/svg" {size} viewBox="0 0 {info.width} {info.height}">\n'
        "  <!-- Raster image embedded in an SVG wrapper. This is not a vector graphic. -->\n"
        f'  <image {size} href="{image_to_base64(path)}"/>\n'
        "</svg>\n"
    )


def contains_raster(svg_text: str) -> bool:
    """True if the SVG embeds or links a picture instead of being purely vector."""
    root = ElementTree.fromstring(svg_text.encode("utf-8"))
    return next(root.iter(f"{SVG_NAMESPACE}image"), None) is not None


def image_to_display_base64(image_path: str | Path, max_chars: int = CELL_TEXT_LIMIT) -> str:
    """Data URI of a display copy that fits in one Excel / Power Query cell.

    Empty transparent margins are trimmed so the product appears larger, the
    background becomes white and the copy is WebP, scaled down only as far as
    needed. The source file is not changed.
    """
    path = Path(image_path)
    info = validate_image(path)
    if not info.is_valid:
        raise ConversionError(f"{path.name}: {info.error}")

    with Image.open(path) as source:
        image = ImageOps.exif_transpose(source).convert("RGBA")
    # Ignores nearly invisible pixels so that they do not stop the trim
    visible = image.getchannel("A").point(lambda alpha: 255 if alpha > 8 else 0).getbbox()
    if visible:
        image = image.crop(visible)
    canvas = Image.new("RGBA", image.size, "white")
    canvas.alpha_composite(image)
    image = canvas.convert("RGB")
    image.thumbnail((1600, 1600), Image.Resampling.LANCZOS)

    scale = 1.0
    while True:
        size = (max(1, round(image.width * scale)), max(1, round(image.height * scale)))
        buffer = io.BytesIO()
        image.resize(size, Image.Resampling.LANCZOS).save(buffer, "WEBP", quality=82, method=6)
        uri = _data_uri("image/webp", buffer.getvalue())
        if len(uri) <= max_chars:
            return uri
        if max(size) <= 16:
            raise ConversionError(f"{path.name}: cannot make a copy within {max_chars} characters")
        scale *= 0.92


def _verify_round_trip(uri: str, source: Path) -> None:
    with tempfile.TemporaryDirectory() as folder:
        decoded = base64_to_image(uri, Path(folder) / source.name)
        if decoded.read_bytes() != source.read_bytes():
            raise ConversionError("decoded bytes differ from the original")


def convert_images(
    products: list[dict],
    images_dir: Path = IMAGES_DIR,
    base64_dir: Path = BASE64_DIR,
    svg_dir: Path = SVG_DIR,
) -> list[dict]:
    """Write Base64 and SVG files for every product. One failure does not stop the others.

    A vector original saved as <Product_ID>.svg in images_dir is used for the SVG
    output; otherwise the raster image is wrapped.
    """
    if len(products) > MAX_PRODUCTS:
        raise ValueError(f"{len(products)} products given; the maximum is {MAX_PRODUCTS}")
    base64_dir.mkdir(parents=True, exist_ok=True)
    svg_dir.mkdir(parents=True, exist_ok=True)

    results = []
    for product in products:
        product_id = str(product.get("Product_ID") or "")
        try:
            if not ID_PATTERN.fullmatch(product_id):
                raise ConversionError("Product_ID must be three capital letters and three digits")
            base64_file = base64_dir / f"{product_id}_base64.txt"
            svg_file = svg_dir / f"{product_id}.svg"
            # Remove earlier output so a failed product cannot keep stale files
            base64_file.unlink(missing_ok=True)
            svg_file.unlink(missing_ok=True)

            rasters = find_images(product_id, images_dir)
            vector = images_dir / f"{product_id}.svg"
            if len(rasters) > 1:
                raise ConversionError(f"more than one image file: {', '.join(p.name for p in rasters)}")
            if not rasters and not vector.is_file():
                raise ConversionError("no image file found")

            source = rasters[0] if rasters else vector
            uri = image_to_base64(source)
            _verify_round_trip(uri, source)
            svg_source = vector if vector.is_file() else source
            svg_text = image_to_svg(svg_source)
            svg_bytes = vector.read_bytes() if svg_source == vector else svg_text.encode("utf-8")

            base64_file.write_text(uri, encoding="ascii")
            svg_file.write_bytes(svg_bytes)
            results.append(
                {
                    "Product_ID": product_id,
                    "Status": "converted",
                    "Original_Bytes": source.stat().st_size,
                    "Base64_Chars": len(uri),
                    "SVG_Bytes": len(svg_bytes),
                    "SVG_Kind": "raster wrapper" if contains_raster(svg_text) else "vector",
                }
            )
        except (ConversionError, OSError) as exc:
            results.append({"Product_ID": product_id, "Status": "failed", "Error": str(exc)})
    return results


def main() -> int:
    try:
        products = json.loads(PRODUCTS_FILE.read_text(encoding="utf-8"))
        results = convert_images(products)
    except (OSError, ValueError) as exc:
        print(f"ERROR: {exc}")
        return 1

    for r in results:
        if r["Status"] == "failed":
            print(f"{r['Product_ID']}  FAILED  {r['Error']}")
        else:
            print(
                f"{r['Product_ID']}  original {r['Original_Bytes']:>9,} bytes  "
                f"base64 {r['Base64_Chars']:>9,} chars  svg {r['SVG_Bytes']:>9,} bytes  ({r['SVG_Kind']})"
            )
    failed = sum(r["Status"] == "failed" for r in results)
    print(f"\nConverted: {len(results) - failed}  Failed: {failed}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
