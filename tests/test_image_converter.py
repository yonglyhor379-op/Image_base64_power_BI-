import base64
import io
from xml.etree import ElementTree

import pytest
from PIL import Image

from image_converter import (
    ConversionError,
    base64_to_image,
    contains_raster,
    convert_images,
    image_to_base64,
    image_to_display_base64,
    image_to_svg,
)

VECTOR_SVG = (
    b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10">\r\n'
    b'<rect width="10" height="10"/></svg>\r\n'
)


def make_image(path, image_format="PNG", size=(40, 30), mode="RGB"):
    Image.new(mode, size, "red").save(path, image_format)
    return path


@pytest.mark.parametrize(
    "image_format, mime", [("JPEG", "image/jpeg"), ("PNG", "image/png"), ("WEBP", "image/webp")]
)
def test_round_trip_is_byte_identical(tmp_path, image_format, mime):
    source = make_image(tmp_path / "source.img", image_format)

    uri = image_to_base64(source)
    decoded = base64_to_image(uri, tmp_path / "decoded.img")

    assert uri.startswith(f"data:{mime};base64,")
    assert decoded.read_bytes() == source.read_bytes()


@pytest.mark.parametrize(
    "text",
    ["data:image/png;base64,@@@@", base64.b64encode(b"not an image").decode(), "data:image/png,abc"],
    ids=["bad-base64", "not-an-image", "not-base64-uri"],
)
def test_invalid_data_does_not_touch_the_output(tmp_path, text):
    output = make_image(tmp_path / "existing.png")
    before = output.read_bytes()

    with pytest.raises(ConversionError):
        base64_to_image(text, output)

    assert output.read_bytes() == before
    assert list(tmp_path.iterdir()) == [output]


def test_svg_wrapper_embeds_the_original_bytes(tmp_path):
    source = make_image(tmp_path / "photo.jpg", "JPEG")

    svg = image_to_svg(source)
    root = ElementTree.fromstring(svg.encode())
    href = root.find("{http://www.w3.org/2000/svg}image").get("href")

    assert (root.get("width"), root.get("height")) == ("40", "30")
    assert base64.b64decode(href.split(",")[1]) == source.read_bytes()
    assert contains_raster(svg)


def test_svg_with_script_is_rejected(tmp_path):
    source = tmp_path / "bad.svg"
    source.write_bytes(b'<svg xmlns="http://www.w3.org/2000/svg" onload="alert(1)"/>')

    with pytest.raises(ConversionError, match="script"):
        image_to_svg(source)


def test_display_copy_is_trimmed_on_white_and_fits_in_a_cell(tmp_path):
    source = tmp_path / "product.png"
    image = Image.new("RGBA", (600, 600), (0, 0, 0, 0))
    image.paste(Image.effect_noise((400, 200), 80).convert("RGBA"), (100, 200))
    image.paste((255, 0, 0, 255), (100, 200, 140, 240))
    image.save(source)
    before = source.read_bytes()

    uri = image_to_display_base64(source)

    assert len(uri) <= 32766
    assert uri.startswith("data:image/webp;base64,")
    copy = Image.open(io.BytesIO(base64.b64decode(uri.split(",")[1]))).convert("RGB")
    assert copy.width / copy.height == pytest.approx(2, rel=0.02)
    assert copy.getpixel((3, 3))[0] > 200  # the product corner is kept
    assert source.read_bytes() == before


def test_display_copy_turns_transparency_white(tmp_path):
    source = tmp_path / "ring.png"
    image = Image.new("RGBA", (100, 100), "black")
    image.paste((0, 0, 0, 0), (25, 25, 75, 75))
    image.save(source)

    uri = image_to_display_base64(source)

    copy = Image.open(io.BytesIO(base64.b64decode(uri.split(",")[1]))).convert("RGB")
    assert min(copy.getpixel((50, 50))) > 240


def test_batch_prefers_vector_source_and_removes_stale_output(tmp_path):
    images, b64, svg = tmp_path / "images", tmp_path / "base64", tmp_path / "svg"
    images.mkdir()
    make_image(images / "LAP001.png")
    (images / "LAP001.svg").write_bytes(VECTOR_SVG)
    broken = make_image(images / "MOU001.png")
    products = [{"Product_ID": "LAP001"}, {"Product_ID": "MOU001"}]
    convert_images(products, images, b64, svg)
    broken.write_bytes(b"corrupted")

    results = convert_images(products, images, b64, svg)

    assert [r["Status"] for r in results] == ["converted", "failed"]
    assert results[0]["SVG_Kind"] == "vector"
    assert (svg / "LAP001.svg").read_bytes() == VECTOR_SVG
    assert [p.name for p in b64.iterdir()] == ["LAP001_base64.txt"]
    assert [p.name for p in svg.iterdir()] == ["LAP001.svg"]
