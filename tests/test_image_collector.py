import io

import pytest
import requests
from PIL import Image

from image_collector import collect_images

URL = "https://cccomputerkh.com/images/a.png"


def png_bytes(color="blue"):
    buffer = io.BytesIO()
    Image.new("RGB", (20, 20), color).save(buffer, "PNG")
    return buffer.getvalue()


class FakeResponse:
    def __init__(self, url, content, status=200):
        self.url, self.content, self.status = url, content, status

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def raise_for_status(self):
        if self.status >= 400:
            raise requests.HTTPError(f"{self.status} error")

    def iter_content(self, chunk_size):
        yield self.content


class FakeSession:
    def __init__(self, content=None, status=200, final_url=None):
        self.content = png_bytes() if content is None else content
        self.status, self.final_url, self.calls = status, final_url, 0

    def get(self, url, **kwargs):
        self.calls += 1
        return FakeResponse(self.final_url or url, self.content, self.status)


@pytest.fixture
def collect(tmp_path):
    def run(session, *products):
        products = products or ({"Product_ID": "LAP001", "Image_URL": URL},)
        return collect_images(
            list(products), tmp_path / "images", tmp_path / "metadata.json", session, delay=0
        )

    run.images = tmp_path / "images"
    return run


def test_saves_original_bytes_named_by_id_and_never_overwrites(collect):
    content = png_bytes()

    first = collect(FakeSession(content))[0]
    second_session = FakeSession(png_bytes("red"))
    second = collect(second_session)[0]

    assert (first["Status"], second["Status"]) == ("downloaded", "existing")
    assert second_session.calls == 0
    assert (collect.images / "LAP001.png").read_bytes() == content
    assert second["Collected_At"] == first["Collected_At"]


@pytest.mark.parametrize(
    "session",
    [
        FakeSession(status=404),
        FakeSession(content=b"<html>not an image</html>"),
        FakeSession(final_url="https://example.com/a.png"),
    ],
    ids=["http-error", "corrupted", "redirect-off-allowlist"],
)
def test_failed_download_leaves_no_file(collect, session):
    assert collect(session)[0]["Status"] == "failed"
    assert list(collect.images.glob("*")) == []


@pytest.mark.parametrize(
    "url", ["http://cccomputerkh.com/a.png", "https://cccomputerkh.com.example.com/a.png"]
)
def test_disallowed_url_is_not_requested(collect, url):
    session = FakeSession()

    result = collect(session, {"Product_ID": "LAP001", "Image_URL": url})[0]

    assert result["Status"] == "failed"
    assert session.calls == 0


def test_bad_and_duplicate_ids_fail_without_stopping_others(collect):
    results = collect(
        FakeSession(),
        {"Product_ID": "../x", "Image_URL": URL},
        {"Product_ID": "LAP001", "Image_URL": URL},
        {"Product_ID": "LAP001", "Image_URL": URL},
    )

    assert [r["Status"] for r in results] == ["failed", "downloaded", "failed"]


def test_changed_url_is_reported_instead_of_keeping_stale_image(collect):
    collect(FakeSession())

    result = collect(FakeSession(), {"Product_ID": "LAP001", "Image_URL": URL + "?v=2"})[0]

    assert "Image_URL changed" in result["Error"]
