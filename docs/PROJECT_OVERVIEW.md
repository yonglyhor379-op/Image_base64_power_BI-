# Project Overview and Architecture

## 1. Requirements analysis

Goal: pick a Product ID or Product Name in Power BI and see that product's image and details.

| Area | Requirement | Note |
|---|---|---|
| Data | At most 200 computer products, real values only | Unavailable values stay empty |
| Images | Originals kept unchanged, named by Product ID | JPEG, PNG, WEBP accepted |
| Formats | Image URL (primary), Base64 and SVG (experimental) | Compatibility is tested, not assumed |
| Outputs | Excel table, CSV, data quality report | Base64 optional in CSV |
| Visualization | Slicers, image, cards, product table | Built in Power BI Desktop |

## 2. Architecture

A batch pipeline that reads and writes local files. There is no database, API or server.

```mermaid
flowchart LR
    J[data/raw/products.json] --> C[image_collector]
    W[(Source website)] --> C
    C --> I[data/images]
    I --> V[image_validator]
    V --> X[image_converter]
    X --> B[data/converted/base64]
    X --> S[data/converted/svg]
    J --> P[data_processor]
    V --> P
    X --> P
    P --> E[Product_Image_Master.xlsx and .csv]
    E --> PBI[Power BI Desktop]
    W -. Image_URL over HTTPS .-> PBI
```

| Module | Responsibility |
|---|---|
| `image_collector.py` | Download from allow-listed domains, name files by Product ID, never overwrite originals |
| `image_validator.py` | Check format, dimensions, size, readability and MIME type |
| `image_converter.py` | Base64 encode and decode, SVG handling |
| `data_processor.py` | Load, validate, merge, export Excel/CSV, quality report |
| `main.py` | Run the steps in order and print a summary |

## 3. Implementation strategy

1. **Single source of truth.** `products.json` holds every product, entered by hand or added by `add_products.py`. Everything else is generated from it and can be rebuilt.
2. **Image URL first.** It is the documented Power BI approach and stays in the data. For the dashboard's large image, we later chose the trimmed copy in `Image_Base64` for larger pictures and a reliable placeholder.
3. **Lossless Base64.** The `.txt` files encode the original bytes, so decoding returns an identical file.
4. **Honest SVG.** Raster images are wrapped inside an SVG file. This is *not* vectorization: the picture stays pixel-based, does not scale without blurring and is larger than the original. A true vector SVG describes shapes and needs a vector source.
5. **Failures are reported, not hidden.** One bad record or image does not stop the run.

## 4. Product data

The first five records come from [CC Computer Cambodia](https://cccomputerkh.com/), collected on 2026-12-30. Further computers were imported from the same site with `add_products.py catalog` on 2026-12-31.

- `Price` is the current price shown, not the higher list price printed beside some laptops. `Currency` is USD, taken from the `$` sign.
- `Description` is empty because the listings have none.
- One configuration is recorded per model so that Product Names stay unique for the Product Name slicer.
- `Source_Product_Code` and `Collected_On` are extra fields for traceability.
- Prices are a snapshot and will go out of date.
- The site has no `robots.txt` (HTTP 404) and no terms-of-use page was found on the pages reviewed. That is not a licence: the images belong to their owners, so use them for this proof of concept only and get permission before publishing or sharing the report.
- Some image links on the site are broken (the SSD images returned HTTP 404), which is why the fifth sample is an HDD.

## 5. Power BI limitations

| Limitation | Effect on this project |
|---|---|
| Supported image formats are BMP, JPG, JPEG, GIF, PNG and SVG. WEBP is not listed. | Use PNG or JPEG for `Image_URL` |
| Image URLs must be anonymously accessible (exceptions: OneDrive for home embed codes, OneLake file links) | Local file paths are not a substitute for URLs |
| Power Query loads at most 32,766 characters of text per cell and silently truncates the rest | Long Base64 strings break |
| An Excel cell holds at most 32,767 characters | Full-size Base64 cannot be stored in the workbook |
| Base64 Data URIs are not listed as a supported image source | Must be tested per visual |
| Images are fetched from the source server when the report is viewed | A moved or deleted file shows a broken image |

The five sample images are 318 KB to 644 KB, which is about 424,000 to 859,000 Base64 characters each, far beyond both cell limits.

**Agreed handling:** keep full-size Base64 in the `.txt` files. For the Excel `Image_Base64` column, encode a display copy (margins trimmed, white background, WebP) that fits under 32,766 characters. The dashboard's large image uses this copy. Originals are not modified.

Sources:
[Images in tables, matrices and slicers](https://learn.microsoft.com/en-us/power-bi/create-reports/power-bi-images-tables),
[Image visual](https://learn.microsoft.com/en-us/power-bi/visuals/power-bi-visualization-image-visual).

## 6. Phases

| Phase | Scope | Status |
|---|---|---|
| 1 | Setup, architecture, initial data | Done |
| 2 | Collect and validate five sample images | Done |
| 3 | Base64 and SVG conversion | Done |
| 4 | Excel, CSV, data quality | Done |
| 5 | Power BI integration | Built, awaiting on-screen test |
| 6 | Image format comparison | Pending |
| 7 | Testing and documentation | Pending |
| 8 | Final delivery | Pending |
