"""Download product images, name them by Product ID and record their metadata."""

import hashlib
import json
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

import requests

from image_validator import MAX_FILE_SIZE, SUPPORTED_FORMATS, validate_image

PROJECT_ROOT = Path(__file__).resolve().parents[1]
PRODUCTS_FILE = PROJECT_ROOT / "data" / "raw" / "products.json"
IMAGES_DIR = PROJECT_ROOT / "data" / "images"
METADATA_FILE = PROJECT_ROOT / "data" / "processed" / "image_metadata.json"

MAX_PRODUCTS = 200
# Subdomains are included. Add a domain only if you are allowed to download from it.
ALLOWED_DOMAINS = {
    "cccomputerkh.com",
    "asus.com",
    "lenovo.com",
    "hp.com",
    "dell.com",
    "acer.com",
    "logitech.com",
}
USER_AGENT = "ProductImagePOC/0.1 (educational proof of concept)"
REQUEST_DELAY_SECONDS = 1.0
ID_PATTERN = re.compile(r"[A-Z]{3}\d{3}")


class CollectionError(Exception):
    """An image could not be collected; the message says why."""


def is_allowed_url(url: str) -> bool:
    parsed = urlparse(url)
    host = parsed.hostname or ""
    return parsed.scheme == "https" and any(
        host == domain or host.endswith("." + domain) for domain in ALLOWED_DOMAINS
    )


def find_images(product_id: str, images_dir: Path) -> list[Path]:
    if not images_dir.is_dir():
        return []
    extensions = {".jpg", ".jpeg", ".png", ".webp"}
    return sorted(
        p for p in images_dir.iterdir() if p.stem == product_id and p.suffix.lower() in extensions
    )


def download_image(url: str, product_id: str, images_dir: Path, session: requests.Session) -> Path:
    """Save the original bytes as <Product_ID>.<ext>; nothing is kept if validation fails."""
    if not is_allowed_url(url):
        raise CollectionError(f"URL is not HTTPS on an allowed domain: {url}")

    images_dir.mkdir(parents=True, exist_ok=True)
    partial = images_dir / f"{product_id}.part"
    try:
        with session.get(url, timeout=30, stream=True) as response:
            response.raise_for_status()
            if not is_allowed_url(response.url):
                raise CollectionError(f"redirected to a domain that is not allowed: {response.url}")
            size = 0
            with partial.open("wb") as handle:
                for chunk in response.iter_content(65536):
                    size += len(chunk)
                    if size > MAX_FILE_SIZE:
                        raise CollectionError(f"download is larger than {MAX_FILE_SIZE} bytes")
                    handle.write(chunk)

        info = validate_image(partial)
        if not info.is_valid:
            raise CollectionError(info.error)
        target = images_dir / f"{product_id}{SUPPORTED_FORMATS[info.format][1]}"
        partial.rename(target)
        return target
    except requests.RequestException as exc:
        raise CollectionError(f"download failed: {exc}") from exc
    finally:
        partial.unlink(missing_ok=True)


def collect_one(product: dict, previous: dict, images_dir: Path, session: requests.Session) -> dict:
    product_id = product["Product_ID"]
    url = product.get("Image_URL")
    existing = find_images(product_id, images_dir)

    if len(existing) > 1:
        raise CollectionError(f"more than one image file: {', '.join(p.name for p in existing)}")
    if existing:
        path, status = existing[0], "existing"
        if previous.get("Image_URL") and previous["Image_URL"] != url:
            raise CollectionError(f"Image_URL changed; delete {path.name} to download it again")
    elif url:
        path, status = download_image(url, product_id, images_dir, session), "downloaded"
    else:
        raise CollectionError(f"no Image_URL; save the image manually as {product_id}.jpg/.png/.webp")

    info = validate_image(path)
    if not info.is_valid:
        raise CollectionError(f"{path.name}: {info.error}")

    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    collected_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    if previous.get("SHA256") == digest:
        collected_at = previous["Collected_At"]
    return {
        "Product_ID": product_id,
        "Status": status,
        "Image_Name": path.name,
        "Image_Type": info.format,
        "MIME_Type": info.mime_type,
        "Width": info.width,
        "Height": info.height,
        "File_Size_Bytes": info.size_bytes,
        "SHA256": digest,
        "Image_URL": url,
        "Source_URL": product.get("Source_URL"),
        "Collected_At": collected_at,
    }


def collect_images(
    products: list[dict],
    images_dir: Path = IMAGES_DIR,
    metadata_file: Path = METADATA_FILE,
    session: requests.Session | None = None,
    delay: float = REQUEST_DELAY_SECONDS,
) -> list[dict]:
    """Collect every product's image. One failure does not stop the others."""
    if len(products) > MAX_PRODUCTS:
        raise ValueError(f"{len(products)} products given; the maximum is {MAX_PRODUCTS}")

    if session is None:
        session = requests.Session()
        session.headers["User-Agent"] = USER_AGENT

    previous = {}
    if metadata_file.is_file():
        previous = {m["Product_ID"]: m for m in json.loads(metadata_file.read_text(encoding="utf-8"))}

    results, seen = [], set()
    for product in products:
        product_id = str(product.get("Product_ID") or "")
        old = previous.get(product_id, {})
        try:
            if not ID_PATTERN.fullmatch(product_id):
                raise CollectionError("Product_ID must be three capital letters and three digits")
            if product_id in seen:
                raise CollectionError("duplicate Product_ID")
            seen.add(product_id)
            result = collect_one(product, old, images_dir, session)
            if result["Status"] == "downloaded":
                time.sleep(delay)
        except (CollectionError, OSError) as exc:
            result = {**old, "Product_ID": product_id, "Status": "failed", "Error": str(exc)}
        results.append(result)

    metadata_file.parent.mkdir(parents=True, exist_ok=True)
    metadata_file.write_text(json.dumps(results, indent=2), encoding="utf-8")
    return results


def main() -> int:
    try:
        products = json.loads(PRODUCTS_FILE.read_text(encoding="utf-8"))
        results = collect_images(products)
    except (OSError, ValueError) as exc:
        print(f"ERROR: {exc}")
        return 1

    for r in results:
        if r["Status"] == "failed":
            print(f"{r['Product_ID']}  FAILED      {r['Error']}")
        else:
            print(
                f"{r['Product_ID']}  {r['Status']:<10}  {r['Image_Name']}  "
                f"{r['Width']}x{r['Height']}  {r['File_Size_Bytes']:,} bytes"
            )
    failed = sum(r["Status"] == "failed" for r in results)
    print(f"\nImages OK: {len(results) - failed}  Failed: {failed}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
