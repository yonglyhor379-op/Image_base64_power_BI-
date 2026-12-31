"""Generate the Power BI dashboard design: python src/build_dashboard.py

Writes the page background (header, logo, cards, icons), the theme and the
visuals into the Power BI project. Close Power BI Desktop first. Running it
again overwrites manual changes made to these visuals and the theme.
"""

import base64
import json
import shutil
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
LOGO_FILE = PROJECT_ROOT / "assets" / "chipmong_group_logo.png"
REPORT_DIR = PROJECT_ROOT / "powerbi" / "dashboard_product.Report"
PAGE_DIR = REPORT_DIR / "definition" / "pages" / "319da43a05cd23595d27"
RESOURCES_DIR = REPORT_DIR / "StaticResources" / "RegisteredResources"
BACKGROUND_NAME = "dashboard_background.svg"
THEME_NAME = "ProductDashboard.json"
SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/visualContainer/2.14.0/schema.json"
BOOKMARK_SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/bookmark/1.4.0/schema.json"
BOOKMARKS_SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/bookmarksMetadata/1.0.0/schema.json"
RESET_BOOKMARK = "bookmark_reset"
TABLE = "Product_Master"

GREEN = "#00843D"
DARK_GREEN = "#006B32"
LIGHT_GREEN = "#E8F5EC"
BACKGROUND = "#F4F7F5"
CHARCOAL = "#20252B"
MUTED = "#5F6B75"
BORDER = "#DDE5E0"

PAGE_WIDTH, PAGE_HEIGHT, HEADER_HEIGHT = 1920, 1080, 112

# (x, y, width, height) of every card drawn on the background
CARDS = {
    "filter_id": (32, 128, 450, 96),
    "filter_name": (498, 128, 1076, 96),
    "image": (32, 240, 736, 512),
    "name": (788, 240, 1100, 100),
    "brand": (788, 352, 356, 100),
    "category": (1160, 352, 356, 100),
    "price": (1532, 352, 356, 100),
    "cpu": (788, 512, 542, 112),
    "ram": (1346, 512, 542, 112),
    "storage": (788, 640, 542, 112),
    "display": (1346, 640, 542, 112),
    "table": (32, 768, 1856, 296),
}
BUTTON = (1590, 128, 298, 96)

# Simple line icons on a 24 x 24 grid
ICONS = {
    "cube": '<path d="M12 2 21 7v10l-9 5-9-5V7z M3 7l9 5 9-5 M12 12v10"/>',
    "tag": '<path d="M3 3h8l10 10-8 8L3 11z"/><circle cx="8" cy="8" r="1.5"/>',
    "laptop": '<path d="M4 5h16v11H4z M2 19h20"/>',
    "shield": '<path d="M12 2 20 5v6c0 5-3.500 9-8 11-4.500-2-8-6-8-11V5z M8.500 12l2.500 2.500 4.500-5"/>',
    "grid": '<path d="M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z"/>',
    "gear": '<circle cx="12" cy="12" r="3.500"/><path d="M12 2v4 M12 18v4 M2 12h4 M18 12h4 M5 5l3 3 M16 16l3 3 M19 5l-3 3 M8 16l-3 3"/>',
    "cpu": '<path d="M6 6h12v12H6z M10 10h4v4h-4z M9 2v4 M15 2v4 M9 18v4 M15 18v4 M2 9h4 M2 15h4 M18 9h4 M18 15h4"/>',
    "ram": '<path d="M2 7h20v9H2z M6 10v3 M10 10v3 M14 10v3 M18 10v3 M5 16v3 M9 16v3 M15 16v3 M19 16v3"/>',
    "storage": '<ellipse cx="12" cy="5" rx="8" ry="3"/><path d="M4 5v14c0 1.700 3.600 3 8 3s8-1.300 8-3V5 M4 12c0 1.700 3.600 3 8 3s8-1.300 8-3"/>',
    "monitor": '<path d="M2 4h20v13H2z M8 21h8 M12 17v4"/>',
}


def icon(name: str, x: float, y: float, size: int = 34, color: str = GREEN) -> str:
    return (
        f'<g transform="translate({x} {y}) scale({size / 24:.3f})" fill="none" stroke="{color}" '
        f'stroke-width="2" stroke-linecap="round" stroke-linejoin="round">{ICONS[name]}</g>'
    )


def text(x: float, y: float, value: str, size: int, color: str, weight: int = 400) -> str:
    return (
        f'<text x="{x}" y="{y}" font-family="Segoe UI, Arial, sans-serif" font-size="{size}" '
        f'font-weight="{weight}" fill="{color}">{value}</text>'
    )


def background_svg(logo: bytes) -> str:
    logo_uri = "data:image/png;base64," + base64.b64encode(logo).decode("ascii")
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{PAGE_WIDTH}" height="{PAGE_HEIGHT}" '
        f'viewBox="0 0 {PAGE_WIDTH} {PAGE_HEIGHT}">',
        "<defs>"
        f'<linearGradient id="header" x1="0" x2="1" y1="0" y2="0"><stop offset="0" stop-color="{DARK_GREEN}"/>'
        f'<stop offset="1" stop-color="{GREEN}"/></linearGradient>'
        '<filter id="shadow" x="-5%" y="-10%" width="110%" height="125%">'
        '<feDropShadow dx="0" dy="2" stdDeviation="4" flood-color="#20252B" flood-opacity="0.09"/></filter>'
        "</defs>",
        f'<rect width="{PAGE_WIDTH}" height="{PAGE_HEIGHT}" fill="{BACKGROUND}"/>',
        f'<rect width="{PAGE_WIDTH}" height="{HEADER_HEIGHT}" fill="url(#header)"/>',
        # Diagonal bands on the right of the header
        '<g fill="#FFFFFF"><path opacity="0.07" d="M1360 0h170l-112 112h-170z"/>'
        '<path opacity="0.10" d="M1570 0h90l-112 112h-90z"/>'
        '<path opacity="0.05" d="M1690 0h230v112h-342z"/></g>',
        # Official logo, drawn at its own proportions (170 x 42)
        f'<image x="40" y="26" width="243" height="60" href="{logo_uri}"/>',
        '<rect x="316" y="28" width="2" height="56" fill="#FFFFFF" opacity="0.45"/>',
        text(348, 56, "Dynamic Product Image Visualization", 32, "#FFFFFF", 700),
        text(348, 87, "Interactive Product Catalog &amp; Image Management", 18, "#D6EFE0"),
    ]
    for key, (x, y, width, height) in CARDS.items():
        fill, stroke = (LIGHT_GREEN, "#C5E4D0") if key == "name" else ("#FFFFFF", BORDER)
        parts.append(
            f'<rect x="{x}" y="{y}" width="{width}" height="{height}" rx="12" fill="{fill}" '
            f'stroke="{stroke}" filter="url(#shadow)"/>'
        )

    for key, name, label in (("filter_id", "cube", "Product ID"), ("filter_name", "tag", "Product Name")):
        x, y = CARDS[key][:2]
        parts += [icon(name, x + 18, y + 12, 26), text(x + 54, y + 32, label, 17, DARK_GREEN, 600)]

    card_icons = {
        "name": "laptop", "brand": "shield", "category": "grid", "price": "tag",
        "cpu": "cpu", "ram": "ram", "storage": "storage", "display": "monitor",
    }
    for key, name in card_icons.items():
        x, y, _, height = CARDS[key]
        parts.append(icon(name, x + 22, y + height / 2 - 18, 36))

    parts += [
        icon("gear", 790, 473, 28),
        text(828, 495, "Product Specifications", 21, CHARCOAL, 600),
        "</svg>",
    ]
    return "\n".join(parts)


THEME = {
    "name": "ProductDashboard",
    "dataColors": [GREEN, DARK_GREEN, "#4CAF75", "#A8D5B5", CHARCOAL, "#8A939C"],
    "foreground": CHARCOAL,
    "background": "#FFFFFF",
    "tableAccent": GREEN,
    "visualStyles": {
        "*": {"*": {
            # Cards, borders and shadows come from the page background
            "background": [{"show": False}],
            "border": [{"show": False}],
            "dropShadow": [{"show": False}],
            "visualHeader": [{"show": False}],
        }},
        "page": {"*": {
            "background": [{"color": {"solid": {"color": BACKGROUND}}, "transparency": 0}],
            "outspace": [{"color": {"solid": {"color": "#E3E9E5"}}}],
        }},
        "cardVisual": {"*": {
            "padding": [{"left": 0, "top": 0, "right": 0, "bottom": 0}],
            "outline": [{"$id": "default", "show": False}],
            "fillCustom": [{"$id": "default", "show": False}],
            "label": [{"$id": "default", "position": "aboveValue", "fontSize": 11, "fontColor": {"solid": {"color": MUTED}}}],
            "value": [{"$id": "default", "fontSize": 21, "fontColor": {"solid": {"color": CHARCOAL}}}],
        }},
        "slicer": {"*": {
            # White, so the open drop-down list is not see-through
            "background": [{"show": True, "color": {"solid": {"color": "#FFFFFF"}}, "transparency": 0}],
            "padding": [{"left": 0, "top": 0, "right": 0, "bottom": 0}],
            "items": [{"textSize": 12, "fontColor": {"solid": {"color": CHARCOAL}}, "background": {"solid": {"color": "#FFFFFF"}}}],
        }},
        "tableEx": {"*": {
            "title": [{"show": True, "fontSize": 13, "fontColor": {"solid": {"color": CHARCOAL}}}],
            "columnHeaders": [{"fontColor": {"solid": {"color": "#FFFFFF"}}, "backColor": {"solid": {"color": DARK_GREEN}}, "fontSize": 11, "bold": True}],
            "values": [{"fontSize": 11, "fontColorPrimary": {"solid": {"color": CHARCOAL}}, "fontColorSecondary": {"solid": {"color": CHARCOAL}},
                        "backColorPrimary": {"solid": {"color": "#FFFFFF"}}, "backColorSecondary": {"solid": {"color": BACKGROUND}}}],
            "grid": [{"gridVertical": False, "gridHorizontal": True, "gridHorizontalColor": {"solid": {"color": BORDER}}, "rowPadding": 4}],
            "padding": [{"left": 8, "top": 6, "right": 8, "bottom": 6}],
        }},
    },
}


# Helpers for the report definition format
def literal(value: str) -> dict:
    return {"expr": {"Literal": {"Value": value}}}


def string(value: str) -> dict:
    return literal(f"'{value}'")


def number(value: float) -> dict:
    return literal(f"{value}D")


def flag(value: bool) -> dict:
    return literal("true" if value else "false")


def color(value: str) -> dict:
    return {"solid": {"color": string(value)}}


def field(kind: str, name: str) -> dict:
    return {kind: {"Expression": {"SourceRef": {"Entity": TABLE}}, "Property": name}}


def measure_color(name: str) -> dict:
    return {"solid": {"color": {"expr": field("Measure", name)}}}


def projection(kind: str, name: str, label: str | None = None, **extra) -> dict:
    item = {"field": field(kind, name), "queryRef": f"{TABLE}.{name}", "nativeQueryRef": name, **extra}
    if label:
        item["displayName"] = label
    return item


def entry(selector: dict | None = None, **properties) -> dict:
    result = {"properties": properties}
    if selector:
        result["selector"] = selector
    return result


DEFAULT_STATE = {"id": "default"}


def card(measure: str, label: str, size: int | None = None, value_color: str | None = None,
         color_measure: str | None = None) -> dict:
    values = []
    style = {}
    if size:
        style["fontSize"] = number(size)
    if value_color:
        style["fontColor"] = color(value_color)
    if style:
        values.append(entry(DEFAULT_STATE, **style))
    if color_measure:
        selector = {"data": [{"dataViewWildcard": {"matchingOption": 0}}], "metadata": f"{TABLE}.{measure}"}
        values.append(entry(selector, fontColor=measure_color(color_measure)))
    visual = {
        "visualType": "cardVisual",
        "query": {"queryState": {"Data": {"projections": [projection("Measure", measure, label)]}}},
        "drillFilterOtherVisuals": True,
    }
    if values:
        visual["objects"] = {"value": values}
    return visual


def slicer(column: str) -> dict:
    return {
        "visualType": "slicer",
        "query": {"queryState": {"Values": {"projections": [projection("Column", column, active=True)]}}},
        "objects": {
            "data": [entry(mode=string("Dropdown"))],
            "header": [entry(show=flag(False))],
            "selection": [entry(singleSelect=flag(True))],
            "general": [entry(selfFilterEnabled=flag(True))],  # search box
        },
        "visualContainerObjects": {"title": [entry(show=flag(False))]},
        "drillFilterOtherVisuals": True,
    }


def clear_button() -> dict:
    return {
        "visualType": "actionButton",
        "objects": {
            "text": [
                entry(show=flag(True)),
                entry(DEFAULT_STATE, text=string("Clear Selection"), fontSize=number(14),
                      fontColor=color("#FFFFFF"), bold=flag(True), horizontalAlignment=string("center")),
            ],
            "icon": [
                entry(show=flag(True)),
                entry(DEFAULT_STATE, shapeType=string("clearAllSlicers"), lineColor=color("#FFFFFF"),
                      placement=string("left")),
            ],
            "fill": [
                entry(show=flag(True)),
                entry(DEFAULT_STATE, fillColor=color(GREEN), transparency=number(0)),
                entry({"id": "hover"}, fillColor=color(DARK_GREEN), transparency=number(0)),
            ],
            "outline": [entry(show=flag(False))],
            "shape": [entry(tileShape=string("rectangleRounded"), roundEdge=literal("12L"))],
        },
        "visualContainerObjects": {
            # A bookmark, because "Clear all slicers" leaves a clicked table row selected
            "visualLink": [entry(show=flag(True), type=string("Bookmark"), bookmark=string(RESET_BOOKMARK),
                                 tooltip=string("Clear the slicers and the table selection"))],
        },
        "drillFilterOtherVisuals": True,
    }


def reset_bookmark() -> dict:
    """The page with nothing selected: no slicer value and no highlighted table row."""
    states = {}
    for name, (_, visual) in VISUALS.items():
        if visual["visualType"] not in ("slicer", "tableEx"):
            continue
        state = {"visualType": visual["visualType"]}
        if visual["visualType"] == "slicer":
            state["objects"] = {"remove": [{"object": "general", "property": "filter", "selector": {}}]}
        states[name] = {"singleVisual": state}
    return {
        "$schema": BOOKMARK_SCHEMA,
        "displayName": "Clear Selection",
        "name": RESET_BOOKMARK,
        "options": {"suppressDisplay": True},
        "explorationState": {
            "version": "1.3",
            "activeSection": PAGE_DIR.name,
            "sections": {PAGE_DIR.name: {"visualContainers": states}},
        },
    }


def product_image() -> dict:
    return {
        "visualType": "image",
        "objects": {
            "image": [entry(sourceType=string("imageData"),
                            sourceField={"expr": field("Measure", "Selected Product Image")},
                            fit=string("Fit"))],  # keeps the aspect ratio
            "imageScaling": [entry(imageScalingType=string("Normal"))],
        },
        "visualContainerObjects": {
            "title": [entry(show=flag(False))],
            "background": [entry(show=flag(True), color=color("#FFFFFF"), transparency=number(0))],
            "padding": [entry(left=number(4), top=number(4), right=number(4), bottom=number(4))],
            "general": [entry(altText=string("Image of the selected product"))],
        },
        "drillFilterOtherVisuals": True,
    }


def product_table() -> dict:
    columns = [
        ("Product_ID", "Product ID", 220),
        ("Product_Name", "Product Name", 880),
        ("Brand", None, 250),
        ("Category", None, 250),
        ("Price", "Price (USD)", 200),
    ]
    return {
        "visualType": "tableEx",
        "query": {"queryState": {"Values": {"projections": [
            projection("Column", name, label) for name, label, _ in columns
        ]}}},
        "objects": {
            "columnHeaders": [entry(autoSizeColumnWidth=flag(False))],
            "total": [entry(totals=flag(False))],
            "columnWidth": [entry({"metadata": f"{TABLE}.{name}"}, value=number(width)) for name, _, width in columns],
            # Green row when the slicers have narrowed the list to one product
            "values": [
                entry({"data": [{"dataViewWildcard": {"matchingOption": 1}}], "metadata": f"{TABLE}.{name}"},
                      backColor=measure_color("Row Highlight"))
                for name, _, _ in columns
            ],
        },
        "visualContainerObjects": {
            "title": [entry(show=flag(True), text={"expr": field("Measure", "Product List Title")})],
        },
        "drillFilterOtherVisuals": True,
    }


def inset(key: str, left: int, top: int, right: int, bottom: int) -> tuple[int, int, int, int]:
    x, y, width, height = CARDS[key]
    return x + left, y + top, width - left - right, height - top - bottom


def beside_icon(key: str) -> tuple[int, int, int, int]:
    return inset(key, 70, 6, 10, 6)


VISUALS = {
    "slicer_product_id": (inset("filter_id", 12, 44, 12, 8), slicer("Product_ID")),
    "slicer_product_name": (inset("filter_name", 12, 44, 12, 8), slicer("Product_Name")),
    "button_clear": (BUTTON, clear_button()),
    "image_product": (inset("image", 8, 8, 8, 8), product_image()),
    "card_name": (beside_icon("name"), card("Selected Product Name", "Product Name", size=25)),
    "card_brand": (beside_icon("brand"), card("Selected Brand", "Brand")),
    "card_category": (beside_icon("category"), card("Selected Category", "Category")),
    "card_price": (beside_icon("price"), card("Price Display", "Price (USD)", size=24, value_color=GREEN)),
    "card_cpu": (beside_icon("cpu"), card("Spec CPU", "Processor (CPU)", size=17, color_measure="Spec CPU Color")),
    "card_ram": (beside_icon("ram"), card("Spec RAM", "Memory (RAM)", size=17, color_measure="Spec RAM Color")),
    "card_storage": (beside_icon("storage"), card("Spec Storage", "Storage", size=17, color_measure="Spec Storage Color")),
    "card_display": (beside_icon("display"), card("Spec Display", "Display", size=17, color_measure="Spec Display Color")),
    "table_products": (inset("table", 8, 6, 8, 6), product_table()),
}
# Visuals that are now part of the background
REPLACED_VISUALS = ("header", "title_specs")


def write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def build() -> None:
    RESOURCES_DIR.mkdir(parents=True, exist_ok=True)
    (RESOURCES_DIR / BACKGROUND_NAME).write_text(background_svg(LOGO_FILE.read_bytes()), encoding="utf-8")
    write_json(RESOURCES_DIR / THEME_NAME, THEME)

    for order, (name, ((x, y, width, height), visual)) in enumerate(VISUALS.items()):
        document = {
            "$schema": SCHEMA,
            "name": name,
            "position": {"x": x, "y": y, "z": (order + 1) * 1000, "width": width, "height": height, "tabOrder": order * 1000},
            "visual": visual,
        }
        if name == "button_clear":
            document["howCreated"] = "InsertVisualButton"
        write_json(PAGE_DIR / "visuals" / name / "visual.json", document)
    for name in REPLACED_VISUALS:
        shutil.rmtree(PAGE_DIR / "visuals" / name, ignore_errors=True)

    bookmarks = REPORT_DIR / "definition" / "bookmarks"
    write_json(bookmarks / f"{RESET_BOOKMARK}.bookmark.json", reset_bookmark())
    index_file = bookmarks / "bookmarks.json"
    index = (json.loads(index_file.read_text(encoding="utf-8-sig")) if index_file.is_file()
             else {"$schema": BOOKMARKS_SCHEMA, "items": []})
    if not any(item["name"] == RESET_BOOKMARK for item in index["items"]):
        index["items"].append({"name": RESET_BOOKMARK})
        write_json(index_file, index)

    page_file = PAGE_DIR / "page.json"
    page = json.loads(page_file.read_text(encoding="utf-8-sig"))
    resource = {"ResourcePackageItem": {"PackageName": "RegisteredResources", "PackageType": 1, "ItemName": BACKGROUND_NAME}}
    page.setdefault("objects", {})["background"] = [entry(
        image={"image": {"name": string(BACKGROUND_NAME), "url": {"expr": resource}, "scaling": string("Fit")}},
        transparency=number(0),
    )]
    write_json(page_file, page)

    report_file = REPORT_DIR / "definition" / "report.json"
    report = json.loads(report_file.read_text(encoding="utf-8-sig"))
    package = next(p for p in report["resourcePackages"] if p["name"] == "RegisteredResources")
    if not any(item["name"] == BACKGROUND_NAME for item in package["items"]):
        package["items"].append({"name": BACKGROUND_NAME, "path": BACKGROUND_NAME, "type": "Image"})
        write_json(report_file, report)


if __name__ == "__main__":
    build()
    print(f"Dashboard written to {REPORT_DIR} ({len(VISUALS)} visuals)")
