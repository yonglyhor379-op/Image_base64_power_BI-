import pandas as pd
import pytest
from openpyxl import load_workbook
from PIL import Image

from data_processor import (
    generate_csv_master,
    generate_excel_master,
    merge_image_metadata,
    validate_product_data,
)


def product(product_id="LAP001", **changes):
    return {
        "Product_ID": product_id,
        "Product_Name": f"Product {product_id}",
        "Brand": "Brand",
        "Category": "Laptop",
        "Price": 539,
        "Currency": "USD",
        "Image_URL": "https://example.com/a.png",
        "Source_URL": "https://example.com/",
        "Collected_On": "2026-12-30",
        **changes,
    }


@pytest.mark.parametrize(
    "bad, message",
    [
        (product(), "duplicate Product_ID"),
        (product("LAP002", Product_Name="product lap001"), "duplicate Product_Name"),
        (product("LAP002", Brand="  "), "Brand is required"),
        (product("LAP002", Price="$539"), "Price must be a number"),
        (product("lap2"), "three capital letters"),
        (product("LAP002", Collected_On="30/12/2026"), "Collected_On"),
    ],
)
def test_invalid_record_is_excluded_and_reported(bad, message):
    records, issues = validate_product_data([product(), bad])

    assert [r["Product_ID"] for r in records] == ["LAP001"]
    assert any(i.severity == "error" and message in i.message for i in issues)


def test_more_than_the_maximum_is_refused():
    with pytest.raises(ValueError, match="maximum is 200"):
        validate_product_data([product(f"LAP{n:03}") for n in range(201)])


def test_missing_and_corrupted_images_are_reported(tmp_path):
    Image.new("RGB", (600, 600), "red").save(tmp_path / "LAP001.png")
    (tmp_path / "LAP003.jpg").write_bytes(b"corrupted")
    records, _ = validate_product_data([product(f"LAP00{n}") for n in (1, 2, 3)])

    frame, issues = merge_image_metadata(records, tmp_path)

    assert frame.loc[0, "Image_Name"] == "LAP001.png"
    assert frame.loc[0, "Image_Type"] == "PNG"
    assert 0 < len(frame.loc[0, "Image_Base64"]) <= 32766
    assert frame.loc[[1, 2], "Image_Name"].isna().all()
    assert [i.product_id for i in issues] == ["LAP002", "LAP003"]


@pytest.fixture
def frame(tmp_path):
    records, _ = validate_product_data(
        [
            product(Product_Name='Drive 2.5" | 1TB', Description="=1+1", CPU=""),
            product("LAP002", Price=None),
        ]
    )
    return merge_image_metadata(records, tmp_path)[0].assign(Image_Base64="data:image/png;base64,AAAA")


def test_excel_is_a_typed_table_with_empty_missing_values(tmp_path, frame):
    path = generate_excel_master(frame, tmp_path / "master.xlsx")

    sheet = load_workbook(path)["Product_Master"]
    header = [cell.value for cell in sheet[1]]
    first = dict(zip(header, sheet[2]))
    second = dict(zip(header, sheet[3]))
    assert header == list(frame.columns)
    assert sheet.tables["Product_Master"].ref == "A1:S3"
    assert sheet.freeze_panes == "A2"
    assert first["Price"].value == 539 and first["Price"].data_type == "n"
    assert first["Collected_On"].is_date
    assert first["Description"].value == "=1+1" and first["Description"].data_type == "s"
    assert first["CPU"].value is None and second["Price"].value is None


@pytest.mark.parametrize("include_base64", [False, True])
def test_csv_includes_base64_only_on_request(tmp_path, frame, include_base64):
    path = generate_csv_master(frame, tmp_path / "master.csv", include_base64)

    loaded = pd.read_csv(path, encoding="utf-8-sig")
    assert ("Image_Base64" in loaded.columns) == include_base64
    assert loaded.loc[0, "Product_Name"] == 'Drive 2.5" | 1TB'
    assert loaded.loc[0, "Price"] == 539
    assert pd.isna(loaded.loc[1, "Price"])
