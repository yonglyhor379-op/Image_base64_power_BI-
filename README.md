# Dynamic Product Image Visualization in Power BI

Select a Product ID or Product Name in Power BI and see the matching product image and details.

**Status:** Phase 5 of 8 in progress. The data pipeline works; the Power BI dashboard is built but not yet tested on screen. See [docs/POWERBI_IMPLEMENTATION.md](docs/POWERBI_IMPLEMENTATION.md).

## Setup

Requires Python 3.10+ and Power BI Desktop. In PowerShell, from the project folder:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## Run

```powershell
.\.venv\Scripts\python.exe src\main.py
.\.venv\Scripts\python.exe -m pytest
```

`main.py` validates the products, downloads any missing images, converts them and writes these files to `data/processed/`:

| File | Contents |
|---|---|
| `Product_Image_Master.xlsx` | `Product_Master` worksheet, formatted as a table of the same name |
| `Product_Image_Master.csv` | Same data without `Image_Base64`; add `--csv-base64` to include it |
| `data_quality_report.md` | Excluded records, problems and empty values |

- Close the Excel file before running, or the export fails.
- `Image_Base64` is the **display copy** used by the dashboard: empty margins trimmed, white background, WebP, small enough for one cell. Full-size Base64 of the original is in `data/converted/base64/`.
- After running `main.py`, select **Refresh** in Power BI to load changed pictures.
- The exit code is 1 if a record is excluded, a step fails or an image is missing.
- `src\image_collector.py` and `src\image_converter.py` can also be run on their own.
- `src\build_dashboard.py` regenerates the dashboard design. It is not part of `main.py`; close Power BI Desktop before running it.

The collector saves each image as `data/images/<Product_ID>.<ext>` and writes `data/processed/image_metadata.json`.

- Existing images are never overwritten. If you change an `Image_URL`, delete the old image first.
- Downloads are limited to HTTPS on the domains listed in `ALLOWED_DOMAINS` in `src/image_collector.py`.
- To add an image manually, set `Image_URL` to `null`, save the file under its Product ID and run the collector.

The converter writes `data/converted/base64/<Product_ID>_base64.txt` and `data/converted/svg/<Product_ID>.svg`, replacing earlier output. The SVG wraps the original picture unless you supply a vector file as `data/images/<Product_ID>.svg`. See [docs/IMAGE_FORMAT_COMPARISON.md](docs/IMAGE_FORMAT_COMPARISON.md).

## Layout

```
data/
  raw/products.json     Product records (edit by hand)
  images/               Original images
  converted/base64/     Base64 text files
  converted/svg/        SVG files
  processed/            Generated Excel, CSV and reports
src/                    Python modules
tests/                  Unit tests
docs/                   Documentation
powerbi/                Power BI project (dashboard_product.pbip)
assets/                 Company logo used by the dashboard
```

## Updating the dashboard

Open `powerbi\dashboard_product.pbip` in Power BI Desktop, then double-click one of:

| File | What it does |
|---|---|
| `update_dashboard.bat` | Adds new photos, rebuilds the Excel file and refreshes the open report once |
| `auto_update.bat` | Does the same each time `products.json` or the image folders change, until you close its window |

A rebuild takes about 30 seconds for 45 products. Press **Ctrl+S** in Power BI to keep the refreshed data. The refresh works only with Power BI Desktop open on the same computer.

## Adding products from photos

Save each photo in `data\new_images`, named after the model, for example `Lenovo ThinkPad T14.jpg`, then run one of the files above. The photo is moved to `data\images` and a record is added. Brand and category are guessed from the name; price and specifications stay empty until you fill them in `data\raw\products.json`.

## Importing computers from CC Computer

```powershell
.\.venv\Scripts\python.exe src\add_products.py catalog --count 10
```

This adds models that are not in `products.json` yet, with the name, price, specifications and image shown on the site. Check the results: the site's layout can change.

## Adding a product by hand

Add an object to `data/raw/products.json`, up to 200 in total.

- `Product_ID`: unique, a category prefix plus three digits (`LAP`, `DES`, `MOU`, `KEY`, `MON`, `RAM`, `SSD`, `HDD`, ...).
- `Product_Name`: unique.
- Use only values shown on the source page, and record it in `Source_URL`. Use `null` when a value is unavailable.
- `Product_ID`, `Product_Name`, `Brand`, `Category` and `Source_URL` are required. `Price` is a number without a currency sign.

## Information page

The report has a second page, **Information**, with the team, developer and manager details. Switch pages with the tabs at the bottom. In Power BI Desktop, **Ctrl + click** an email address to write to it.

To change its text or design, edit `src\build_information.py`, close Power BI Desktop and run:

```powershell
.\.venv\Scripts\python.exe src\build_information.py
```

It writes only the Information page, so the Product Viewer page is left as it is.

## Data and image rights

Product data and image links come from [CC Computer Cambodia](https://cccomputerkh.com/). The images belong to their respective owners. Use them for this proof of concept only.

See [docs/PROJECT_OVERVIEW.md](docs/PROJECT_OVERVIEW.md) for the architecture and Power BI limitations.
