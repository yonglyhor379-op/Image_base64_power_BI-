

import argparse
import html
import json
import re
import sys
import time
from datetime import date
from pathlib import Path
from urllib.parse import quote, urljoin

import requests

from image_collector import (
    IMAGES_DIR,
    MAX_PRODUCTS,
    PRODUCTS_FILE,
    PROJECT_ROOT,
    REQUEST_DELAY_SECONDS,
    USER_AGENT,
    CollectionError,
    download_image,
)
from image_validator import SUPPORTED_FORMATS, validate_image

INBOX_DIR = PROJECT_ROOT / "data" / "new_images"
SITE = "https://cccomputerkh.com/"
CATALOG_PAGES = (("newpc.html", "Desktop"), ("index.html", "Laptop"))

PREFIXES = {"Laptop": "LAP", "Desktop": "DES"}
BRANDS = {
    "ASUS": r"asus|vivobook|zenbook|\brog\b|proart|\btuf\b",
    "Lenovo": r"lenov|thinkpad|thinkcentre|ideapad|ideacentre|yoga|legion|\bloq\b",
    "Dell": r"\bdell\b|alienware|latitude|inspiron",
    "HP": r"\bhp\b|omen|probook",
    "MSI": r"\bmsi\b|cyborg|crosshair|raider|katana|\btitan\b|stealth|vector",
    "Apple": r"apple|macbook|imac|mac mini",
    "Acer": r"\bacer\b|predator|aspire",
    "Razer": r"razer",
}
NOT_COMPUTERS = r"air ?pods|mouse|keyboard|monitor"
DESKTOP_WORDS = r"desktop|\btower\b|\baio\b|all.in.one|imac|mac mini|optiplex|thinkcentre|ideacentre"


def detect_brand(name: str) -> str:
    return next((brand for brand, pattern in BRANDS.items() if re.search(pattern, name, re.I)), "Unknown")


def detect_category(name: str, default: str = "Laptop") -> str:
    return "Desktop" if re.search(DESKTOP_WORDS, name, re.I) else default


def name_key(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", name.casefold())


def next_id(category: str, products: list[dict], images_dir: Path) -> str:
    """The next number not used by a record or by an image file."""
    prefix = PREFIXES[category]
    used = [p["Product_ID"] for p in products] + [f.stem for f in images_dir.glob(f"{prefix}*")]
    numbers = [int(i[3:]) for i in used if re.fullmatch(prefix + r"\d{3}", i)]
    return f"{prefix}{max(numbers, default=0) + 1:03}"


def new_record(**values) -> dict:
    record = dict.fromkeys(
        ("Product_ID", "Product_Name", "Brand", "Category", "Price", "Currency", "CPU", "RAM", "Storage",
         "Display", "Image_URL", "Image_SVG_URL", "Source_URL", "Description", "Source_Product_Code")
    )
    record["Collected_On"] = date.today().isoformat()
    record.update(values)
    return record


def save_products(products: list[dict], path: Path) -> None:
    partial = path.with_suffix(".tmp")
    partial.write_text(json.dumps(products, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    partial.replace(path)


def load_products(path: Path) -> list[dict]:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def add_from_inbox(
    inbox: Path = INBOX_DIR, images_dir: Path = IMAGES_DIR, products_file: Path = PRODUCTS_FILE
) -> tuple[list[dict], list[str]]:
    """Move each photo to data/images and record it; the file name becomes the product name."""
    inbox.mkdir(parents=True, exist_ok=True)
    images_dir.mkdir(parents=True, exist_ok=True)
    products = load_products(products_file)
    names = {name_key(str(p.get("Product_Name"))) for p in products}
    added, skipped = [], []
    for path in sorted(p for p in inbox.iterdir() if p.is_file()):
        name = " ".join(path.stem.split())
        info = validate_image(path)
        if not info.is_valid:
            skipped.append(f"{path.name}: {info.error}")
        elif name_key(name) in names:
            skipped.append(f"{path.name}: a product with this name already exists")
        elif len(products) >= MAX_PRODUCTS:
            skipped.append(f"{path.name}: the limit of {MAX_PRODUCTS} products is reached")
        else:
            category = detect_category(name)
            record = new_record(
                Product_ID=next_id(category, products, images_dir),
                Product_Name=name,
                Brand=detect_brand(name),
                Category=category,
                Source_URL="Local image",
            )
            target = images_dir / f"{record['Product_ID']}{SUPPORTED_FORMATS[info.format][1]}"
            path.rename(target)
            products.append(record)
            names.add(name_key(name))
            added.append(record)
            # Saved per photo, so a moved file always has a record
            save_products(products, products_file)
    return added, skipped


def _text(fragment: str) -> str:
    plain = html.unescape(re.sub(r"<[^>]+>", " ", fragment)).replace("\u200b", "")
    return " ".join(plain.split())


def parse_specs(description: str) -> dict:
    specs = dict.fromkeys(("CPU", "RAM", "Storage", "Display", "Source_Product_Code"))
    for line in re.split(r"<br\s*/?>|</br>|\|", description):
        line = _text(line).lstrip("- ").strip()
        key, _, value = line.partition(":")
        key, value = key.strip().casefold(), value.split(" = ")[0].strip()
        if key == "cpu":
            field = "CPU"
        elif key.endswith("ram"):
            field = "RAM"
        elif key in ("ssd", "hdd", "storage"):
            field = "Storage"
        elif key in ("display", "lcd"):
            field = "Display"
        elif key == "code":
            field = "Source_Product_Code"
        else:
            # Listings such as Apple's give values without a label
            value = line
            if re.match(r"Apple [AM]\d", line):
                field = "CPU"
            elif re.search(r"\d+GB Unified", line):
                field = "RAM"
            elif re.match(r"(\d+(GB|TB) .*(SSD|PCIe|NVMe|UFS)|SSD \d+(GB|TB))", line):
                field = "Storage"
            elif re.match(r'\d{2}(\.\d)?("|”|-inch)', line):
                field = "Display"
            else:
                continue
        specs[field] = specs[field] or value or None
    return specs


def parse_listings(page: str, page_url: str, category: str) -> list[dict]:
    listings = []
    page = re.sub(r"<!--.*?-->", "", page, flags=re.S)
    for block in page.split('class="pro4"')[1:]:
        image = re.search(r'src="([^"]+)"', block)
        title = re.search(r'class="title2"[^>]*>(.*?)(?=</p>|<p[\s>])', block, re.S)
        if not image or not title:
            continue
        name = re.sub(r"\s*\$[\d,]+", "", _text(title[1]))
        if not name or re.search(NOT_COMPUTERS, name, re.I):
            continue
        price_block = re.search(r'class="sp"[^>]*>(.*?)</p>', block, re.S)
        current = re.sub(r'<span class="price2">.*?</span>', "", price_block[1], flags=re.S) if price_block else ""
        price = re.findall(r"\$\s?(\d[\d,]*)", current)
        description = re.search(r'class="txt"[^>]*>(.*?)</p>', block, re.S)
        listings.append(
            {
                "Product_Name": name,
                "Brand": detect_brand(name),
                "Category": detect_category(name, category),
                "Price": int(price[-1].replace(",", "")) if price else None,
                "Currency": "USD" if price else None,
                **parse_specs(description[1] if description else ""),
                "Image_URL": quote(urljoin(page_url, image[1].strip()), safe=":/%"),
                "Source_URL": page_url,
            }
        )
    return listings


def choose_models(listings: list[dict], products: list[dict]) -> list[dict]:
    """New models with their own picture, desktops first and then alternating between brands."""
    names = {name_key(str(p.get("Product_Name"))) for p in products}
    pictures = {str(p.get("Image_URL")).casefold() for p in products}
    brands: dict[str, list[dict]] = {}
    desktops = []
    for item in listings:
        name, picture = name_key(item["Product_Name"]), item["Image_URL"].casefold()
        if name in names or picture in pictures:
            continue
        names.add(name)
        pictures.add(picture)
        group = desktops if item["Category"] == "Desktop" else brands.setdefault(item["Brand"], [])
        group.append(item)

    chosen = list(desktops)
    while any(brands.values()):
        chosen += [group.pop(0) for group in brands.values() if group]
    return chosen


def add_from_catalog(count: int, images_dir: Path = IMAGES_DIR, products_file: Path = PRODUCTS_FILE) -> list[dict]:
    session = requests.Session()
    session.headers["User-Agent"] = USER_AGENT
    listings = []
    for page, category in CATALOG_PAGES:
        response = session.get(SITE + page, timeout=30)
        response.raise_for_status()
        response.encoding = "utf-8"
        listings += parse_listings(response.text, SITE + page, category)

    products = load_products(products_file)
    added = []
    for item in choose_models(listings, products):
        if len(added) >= count or len(products) >= MAX_PRODUCTS:
            break
        record = new_record(**item)
        record["Product_ID"] = next_id(record["Category"], products, images_dir)
        try:
            download_image(record["Image_URL"], record["Product_ID"], images_dir, session)
        except (CollectionError, OSError) as exc:
            print(f"skipped {record['Product_Name']}: {exc}")
            continue
        products.append(record)
        added.append(record)
        save_products(products, products_file)
        time.sleep(REQUEST_DELAY_SECONDS)
    return added


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Add computers to products.json.")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("inbox", help="add photos from data/new_images")
    catalog = commands.add_parser("catalog", help="add models listed by CC Computer")
    catalog.add_argument("--count", type=int, default=40)
    args = parser.parse_args(argv)

    try:
        if args.command == "inbox":
            added, skipped = add_from_inbox()
        else:
            added, skipped = add_from_catalog(args.count), []
    except (OSError, ValueError, requests.RequestException) as exc:
        print(f"ERROR: {exc}")
        return 1

    for record in added:
        print(f"added {record['Product_ID']}  {record['Product_Name']}")
    for message in skipped:
        print(f"skipped {message}")
    print(f"Products added: {len(added)}")
    return 1 if skipped else 0


if __name__ == "__main__":
    sys.exit(main())
