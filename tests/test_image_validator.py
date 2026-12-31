import pytest
from PIL import Image

from image_validator import validate_image


def test_format_comes_from_content_not_extension(tmp_path):
    path = tmp_path / "wrong_extension.png"
    Image.new("RGB", (40, 30), "red").save(path, "JPEG")

    info = validate_image(path)

    assert info.is_valid
    assert (info.mime_type, info.width, info.height) == ("image/jpeg", 40, 30)


@pytest.mark.parametrize("image_format", ["PNG", "JPEG"])
def test_truncated_image_is_rejected(tmp_path, image_format):
    path = tmp_path / "truncated.img"
    Image.effect_noise((200, 200), 64).save(path, image_format)
    path.write_bytes(path.read_bytes()[: path.stat().st_size // 2])

    assert not validate_image(path).is_valid


@pytest.mark.parametrize("content", [b"", b"<html>404 Not Found</html>"])
def test_non_image_content_is_rejected(tmp_path, content):
    path = tmp_path / "bad.jpg"
    path.write_bytes(content)

    assert not validate_image(path).is_valid


def test_unsupported_format_is_rejected(tmp_path):
    path = tmp_path / "animation.gif"
    Image.new("RGB", (10, 10)).save(path)

    assert "unsupported format" in validate_image(path).error


def test_missing_file_is_reported(tmp_path):
    assert validate_image(tmp_path / "none.jpg").error == "file not found"
