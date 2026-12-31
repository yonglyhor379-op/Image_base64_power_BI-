"""Validate product records and export the Excel and CSV master datasets."""

import json
import math
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path

import pandas as pd
from openpyxl import Workbook
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.table import Table, TableStyleInfo

from image_collector import ID_PATTERN, IMAGES_DIR, MAX_PRODUCTS, PRODUCTS_FILE, PROJECT_ROOT, find_images
from image_converter import CELL_TEXT_LIMIT, image_to_base64, image_to_display_base64
from image_validator import validate_image, validate_svg

PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
EXCEL_FILE = PROCESSED_DIR / "Product_Image_Master.xlsx"
CSV_FILE = PROCESSED_DIR / "Product_Image_Master.csv"
REPORT_FILE = PROCESSED_DIR / "data_quality_report.md"

# Also the worksheet and Excel table name, so the DAX references match after import
TABLE_NAME = "Product_Master"
COLUMNS = [
    "Product_ID", "Product_Name", "Brand", "Category", "Price", "Currency",
    "CPU", "RAM", "Storage", "Display",
    "Image_Name", "Image_URL", "Image_Base64", "Image_Type", "Image_SVG_URL",
    "Source_URL", "Description", "Source_Product_Code", "Collected_On",
]
REQUIRED_FIELDS = ("Product_ID", "Product_Name", "Brand", "Category", "Source_URL")
URL_FIELDS = ("Image_URL", "Image_SVG_URL", "Source_URL")


@dataclass
class Issue:
    product_id: str
    severity: str  # "error": excluded or failed; "warning": exported but incomplete
    message: str


def load_product_data(path: Path = PRODUCTS_FILE) -> list[dict]:
    products = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(products, list):
        raise ValueError(f"{path.name} must contain a list of products")
    return products


def _clean(value):
    """Trim text and treat blank text as missing."""
    return (value.strip() or None) if isinstance(value, str) else value


def _record_errors(record: dict, seen_ids: set, seen_names: set) -> list[str]:
    errors = [f"{field} is required" for field in REQUIRED_FIELDS if record.get(field) is None]

    product_id = record.get("Product_ID")
    if product_id is not None and not ID_PATTERN.fullmatch(str(product_id)):
        errors.append("Product_ID must be three capital letters and three digits")
    elif product_id in seen_ids:
        errors.append("duplicate Product_ID")
    if str(record.get("Product_Name")).casefold() in seen_names:
        errors.append("duplicate Product_Name")

    price = record.get("Price")
    if price is not None:
        if isinstance(price, bool) or not isinstance(price, (int, float)) or not math.isfinite(price) or price < 0:
            errors.append(f"Price must be a number of 0 or more, or null: {price!r}")

    collected = record.get("Collected_On")
    if collected is not None:
        try:
            date.fromisoformat(collected)
        except (TypeError, ValueError):
            errors.append(f"Collected_On must be a YYYY-MM-DD date: {collected!r}")
    return errors


def _record_warnings(record: dict) -> list[str]:
    warnings = [
        f"{field} is not an HTTPS URL"
        for field in URL_FIELDS
        if record.get(field) is not None and not str(record[field]).startswith("https://")
    ]
    if record.get("Image_URL") is None:
        warnings.append("no Image_URL: Power BI cannot show this product's image from a URL")
    elif str(record["Image_URL"]).lower().endswith(".webp"):
        warnings.append("Image_URL is WEBP, which Power BI does not list as a supported format")
    if record.get("Price") is not None and record.get("Currency") is None:
        warnings.append("Price has no Currency")
    return warnings


def validate_product_data(products: list[dict]) -> tuple[list[dict], list[Issue]]:
    """Return the usable records and every problem found. Invalid records are left out."""
    if len(products) > MAX_PRODUCTS:
        raise ValueError(f"{len(products)} products given; the maximum is {MAX_PRODUCTS}")

    records, issues, seen_ids, seen_names = [], [], set(), set()
    for number, product in enumerate(products, start=1):
        if not isinstance(product, dict):
            issues.append(Issue(f"record {number}", "error", "record is not an object"))
            continue
        record = {key: _clean(value) for key, value in product.items()}
        label = str(record.get("Product_ID") or f"record {number}")

        errors = _record_errors(record, seen_ids, seen_names)
        if errors:
            issues.extend(Issue(label, "error", message) for message in errors)
            continue
        seen_ids.add(record["Product_ID"])
        seen_names.add(str(record["Product_Name"]).casefold())
        issues.extend(Issue(label, "warning", message) for message in _record_warnings(record))
        records.append(record)
    return records, issues


def merge_image_metadata(records: list[dict], images_dir: Path = IMAGES_DIR) -> tuple[pd.DataFrame, list[Issue]]:
    """Build the master table, adding Image_Name, Image_Type and Image_Base64 from local files.

    Image_Base64 holds a trimmed display copy that fits in one Excel / Power Query cell.
    """
    rows, issues = [], []
    for record in records:
        product_id = record["Product_ID"]
        row = {column: record.get(column) for column in COLUMNS}
        row.update(Image_Name=None, Image_Type=None, Image_Base64=None)
        rows.append(row)

        files = find_images(product_id, images_dir)
        vector = images_dir / f"{product_id}.svg"
        if not files and vector.is_file():
            files = [vector]
        if len(files) != 1:
            message = "missing image file" if not files else "more than one image file"
            issues.append(Issue(product_id, "warning", message))
            continue

        path = files[0]
        info = validate_svg(path) if path == vector else validate_image(path)
        if not info.is_valid:
            issues.append(Issue(product_id, "warning", f"invalid image {path.name}: {info.error}"))
            continue
        row.update(Image_Name=path.name, Image_Type=info.format)

        try:
            if info.format == "SVG":
                uri = image_to_base64(path)
                if len(uri) > CELL_TEXT_LIMIT:
                    raise ValueError("SVG is too large for one cell")
            else:
                uri = image_to_display_base64(path)
            row["Image_Base64"] = uri
        except (ValueError, OSError) as exc:
            issues.append(Issue(product_id, "warning", f"Image_Base64 left empty: {exc}"))

    frame = pd.DataFrame(rows, columns=COLUMNS)
    frame["Price"] = frame["Price"].astype("float64")
    frame["Collected_On"] = pd.Series(
        [date.fromisoformat(r["Collected_On"]) if r.get("Collected_On") else None for r in records],
        dtype="object",
    )
    return frame, issues


def generate_excel_master(frame: pd.DataFrame, path: Path = EXCEL_FILE) -> Path:
    """Write the Product_Master worksheet as an Excel table with a frozen header."""
    if frame.empty:
        raise ValueError("there are no valid product records to export")

    workbook = Workbook()
    sheet = workbook.active
    sheet.title = TABLE_NAME
    sheet.append(list(frame.columns))
    for values in frame.itertuples(index=False):
        sheet.append([None if pd.isna(value) else value for value in values])

    for index, column in enumerate(frame.columns, start=1):
        cells = [sheet.cell(row, index) for row in range(2, sheet.max_row + 1)]
        for cell in cells:
            if isinstance(cell.value, str):
                cell.data_type = "s"  # text starting with "=" must not become a formula
            elif column == "Price":
                cell.number_format = "#,##0.00"
            elif column == "Collected_On":
                cell.number_format = "yyyy-mm-dd"
        longest = max([len(column), *(len(str(c.value)) for c in cells if c.value is not None)])
        width = 30 if column == "Image_Base64" else min(longest + 3, 60)
        sheet.column_dimensions[get_column_letter(index)].width = width

    table = Table(displayName=TABLE_NAME, ref=f"A1:{get_column_letter(sheet.max_column)}{sheet.max_row}")
    table.tableStyleInfo = TableStyleInfo(name="TableStyleMedium2", showRowStripes=True)
    sheet.add_table(table)
    sheet.freeze_panes = "A2"

    path.parent.mkdir(parents=True, exist_ok=True)
    workbook.save(path)
    return path


def generate_csv_master(frame: pd.DataFrame, path: Path = CSV_FILE, include_base64: bool = False) -> Path:
    """Write the CSV dataset. Base64 is left out unless requested because it dwarfs the other data."""
    if frame.empty:
        raise ValueError("there are no valid product records to export")
    if not include_base64:
        frame = frame.drop(columns="Image_Base64")
    path.parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(path, index=False, encoding="utf-8-sig", float_format="%.2f")
    return path


def generate_data_quality_report(
    frame: pd.DataFrame, issues: list[Issue], total: int, path: Path = REPORT_FILE
) -> Path:
    """Write a Markdown summary of record counts, problems and empty values."""
    missing_images = frame.loc[frame["Image_Name"].isna(), "Product_ID"].tolist()
    lines = [
        "# Data Quality Report",
        "",
        f"Generated: {datetime.now().isoformat(sep=' ', timespec='seconds')}",
        "",
        "| Measure | Count |",
        "|---|---:|",
        f"| Records in source | {total} |",
        f"| Records exported | {len(frame)} |",
        f"| Records excluded | {total - len(frame)} |",
        f"| Missing or invalid images | {len(missing_images)} |",
        f"| Errors | {sum(i.severity == 'error' for i in issues)} |",
        f"| Warnings | {sum(i.severity == 'warning' for i in issues)} |",
        "",
        "## Issues",
        "",
    ]
    if issues:
        lines += ["| Product | Severity | Message |", "|---|---|---|"]
        for issue in issues:
            message = " ".join(issue.message.split()).replace("|", "\\|")
            lines.append(f"| {issue.product_id} | {issue.severity} | {message} |")
    else:
        lines.append("None.")

    lines += ["", "## Empty values", "", "Empty means the value was not available. It is not filled in.", ""]
    lines += ["| Column | Empty | Products |", "|---|---:|---|"]
    for column in frame.columns:
        empty = frame.loc[frame[column].isna(), "Product_ID"].tolist()
        if empty:
            lines.append(f"| {column} | {len(empty)} | {', '.join(empty)} |")

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path
