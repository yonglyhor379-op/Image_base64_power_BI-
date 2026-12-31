# Image Format Comparison: Image URL, Base64, SVG

Only the conversion results below have been tested. **Power BI rendering has not been tested yet** (Phase 6).

## Comparison so far

| Test | Image URL | Base64 | SVG |
|---|---|---|---|
| Image conversion | Not needed | Tested, byte-identical round trip | Raster wrapper only |
| Power BI rendering | Not tested | Not tested | Not tested |
| Dynamic filtering | Not tested | Not tested | Not tested |
| Excel storage | URL text | Thumbnail only (cell limit) | SVG URL; wrapper text is too long for a cell |
| Dataset size per image | Length of the URL | See below | See below |
| Visual quality | Original | Original in `.txt`; trimmed WebP copy in Excel | Same pixels as the original |

## Measured sizes (five samples, 2026-12-30)

| Product | Original PNG (bytes) | Base64 Data URI (characters) | SVG wrapper (bytes) | Excel display copy (pixels / characters) |
|---|---:|---:|---:|---|
| LAP001 | 644,228 | 858,994 | 859,260 | 850 x 780 / 30,231 |
| LAP002 | 402,511 | 536,706 | 536,966 | 621 x 513 / 31,219 |
| MOU001 | 318,155 | 424,230 | 424,490 | 476 x 800 / 21,927 |
| KEY001 | 329,828 | 439,794 | 440,054 | 799 x 330 / 28,919 |
| HDD001 | 391,656 | 522,230 | 522,490 | 494 x 800 / 15,315 |

- Base64 adds about one third to the file size.
- Power Query loads at most 32,766 characters per text cell, so no full-size original fits.
- The display copies fit because empty transparent margins are trimmed, the background is flattened to white and they are saved as WebP (quality 82).

## True vector SVG and embedded raster SVG

| | True vector SVG | SVG with embedded raster |
|---|---|---|
| Contents | Paths, shapes and text | A Base64 picture inside `<image>` |
| Scaling | Stays sharp at any size | Blurs like the original picture |
| File size | Often small for logos and icons | Larger than the original |
| Source | A vector design file | Any JPEG, PNG or WEBP |

Renaming a `.png` file to `.svg` produces neither; the result is not a valid SVG.

This project does **not** vectorize raster images. The converter:

1. Uses `data/images/<Product_ID>.svg` unchanged if you supply a vector original.
2. Otherwise wraps the raster image in an SVG file.

None of the five samples has a vector original, so all five SVG files are wrappers. One wrapper (HDD001) was opened in headless Microsoft Edge and rendered correctly; that does not show how Power BI will treat it.

SVG files containing scripts or event handlers are rejected.
