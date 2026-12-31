"""Run the whole data preparation pipeline: python src/main.py"""

import argparse
import sys

from data_processor import (
    Issue,
    generate_csv_master,
    generate_data_quality_report,
    generate_excel_master,
    load_product_data,
    merge_image_metadata,
    validate_product_data,
)
from image_collector import collect_images
from image_converter import convert_images

RULE = "=" * 37


def _export(label: str, export, issues: list[Issue]) -> str:
    try:
        export()
    except (OSError, ValueError) as exc:
        hint = " (close the file if it is open)" if isinstance(exc, PermissionError) else ""
        issues.append(Issue("-", "error", f"{label} export failed: {exc}{hint}"))
        return "FAILED"
    return "SUCCESS"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Prepare the product image datasets for Power BI.")
    parser.add_argument("--csv-base64", action="store_true", help="include Image_Base64 in the CSV")
    args = parser.parse_args(argv)

    try:
        products = load_product_data()
        records, issues = validate_product_data(products)
        collected = collect_images(records)
        converted = convert_images(records)
        frame, image_issues = merge_image_metadata(records)
    except (OSError, ValueError) as exc:
        print(f"ERROR: {exc}")
        return 1

    issues += image_issues
    with_image = set(frame.loc[frame["Image_Name"].notna(), "Product_ID"])
    issues += [Issue(r["Product_ID"], "error", r["Error"]) for r in collected if r["Status"] == "failed"]
    issues += [
        Issue(r["Product_ID"], "error", r["Error"])
        for r in converted
        if r["Status"] == "failed" and r["Product_ID"] in with_image
    ]

    excel = _export("Excel", lambda: generate_excel_master(frame), issues)
    csv = _export("CSV", lambda: generate_csv_master(frame, include_base64=args.csv_base64), issues)
    try:
        report = generate_data_quality_report(frame, issues, len(products))
    except OSError as exc:
        report = None
        issues.append(Issue("-", "error", f"report not written: {exc}"))

    done = [r for r in converted if r["Status"] == "converted"]
    missing = len(frame) - len(with_image)
    errors = [i for i in issues if i.severity == "error"]
    print(
        f"{RULE}\nPRODUCT IMAGE DATA PREPARATION\n{RULE}\n\n"
        f"Total Products: {len(products)}\n"
        f"Valid Product Records: {len(records)}\n"
        f"Original Images: {len(with_image)}\n"
        f"Base64 Converted: {len(done)}\n"
        f"SVG Processed: {len(done)}\n"
        f"Missing Images: {missing}\n\n"
        f"Excel Export: {excel}\n"
        f"CSV Export: {csv}\n"
    )
    for issue in issues:
        print(f"{issue.severity.upper()}: {issue.product_id}: {issue.message}")
    if report:
        print(f"Data quality report: {report}")
    failed = bool(errors) or missing > 0
    print(f"\n{RULE}\n{'PROCESS COMPLETED WITH PROBLEMS' if failed else 'PROCESS COMPLETED'}\n{RULE}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
