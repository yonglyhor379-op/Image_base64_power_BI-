"""Generate the Information page: python src/build_information.py

Everything on the page is a Power BI visual (shapes, text boxes and two logo
images) on a plain white page, so it can be edited in Power BI Desktop. Only
the Information page is written. Close Power BI Desktop first. Running it again
overwrites manual changes made to this page.
"""

import io
import json
import shutil
from pathlib import Path

from PIL import Image

from build_dashboard import (
    CHARCOAL,
    DARK_GREEN,
    GREEN,
    LOGO_FILE,
    PAGE_HEIGHT,
    PAGE_WIDTH,
    PROJECT_ROOT,
    REPORT_DIR,
    color,
    entry,
    flag,
    literal,
    number,
    string,
    write_json,
)

# Official round emblem, from chipmong.com
EMBLEM_FILE = PROJECT_ROOT / "assets" / "chipmong_group_icon.png"
PAGE_NAME = "Information"
DEFAULT_PAGE_ID = "40f1bdb51e447ae8b124"
HEADER_LOGO = "information_logo_header.png"
MAIN_LOGO = "information_logo_main.png"
OLD_BACKGROUND = "information_background.svg"
PAGES_SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/pagesMetadata/1.0.0/schema.json"
PAGE_SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/page/2.0.0/schema.json"
VISUAL_SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/visualContainer/2.5.0/schema.json"

DEVELOPER = ("Yong Lyhor", "lyhor.yong@chipmong.com")
MANAGER = ("Senior Bunnarath SAROEUN", "bunnarath.saroeun@chipmong.com")

WHITE = "#FFFFFF"
INK = "#1B2333"
CARD_BORDER = "#9FD3B4"
CARD_WIDTH, CARD_HEIGHT = 900, 164
CARD_X = (PAGE_WIDTH - CARD_WIDTH) // 2
CARD_TOPS = (404, 588, 772)
FOOTER_TOP = 984


def resource(name: str) -> dict:
    return {"expr": {"ResourcePackageItem": {"PackageName": "RegisteredResources", "PackageType": 1, "ItemName": name}}}


def visual(kind: str, objects: dict) -> dict:
    return {
        "visualType": kind,
        "objects": objects,
        "visualContainerObjects": {
            "title": [entry(show=flag(False))],
            "background": [entry(show=flag(False))],
            "border": [entry(show=flag(False))],
            "padding": [entry(left=number(0), top=number(0), right=number(0), bottom=number(0))],
        },
        "drillFilterOtherVisuals": True,
    }


def shape(fill: str, outline: str | None = None, radius: int = 0) -> dict:
    default = {"id": "default"}
    form = {"tileShape": string("rectangleRounded" if radius else "rectangle")}
    if radius:
        form["roundEdge"] = literal(f"{radius}L")
    objects = {
        "shape": [entry(**form)],
        "fill": [entry(show=flag(True)), entry(default, fillColor=color(fill), transparency=number(0))],
        "outline": [entry(show=flag(outline is not None))],
    }
    if outline:
        objects["outline"].append(entry(default, lineColor=color(outline), weight=number(2), transparency=number(0)))
    return visual("shape", objects)


def run(value: str, size: int, fill: str, bold: bool = False, italic: bool = False, url: str | None = None) -> dict:
    style = {"fontFamily": "Segoe UI", "fontSize": f"{size}pt", "color": fill}
    if bold:
        style["fontWeight"] = "bold"
    if italic:
        style["fontStyle"] = "italic"
    result = {"value": value, "textStyle": style}
    if url:
        result["url"] = url
    return result


def textbox(*lines: list[dict], align: str = "left") -> dict:
    paragraphs = [{"textRuns": runs, "horizontalTextAlignment": align} for runs in lines]
    return visual("textbox", {"general": [{"properties": {"paragraphs": paragraphs}}]})


def picture(name: str) -> dict:
    return visual("image", {"general": [{"properties": {"imageUrl": resource(name)}}]})


def email(address: str) -> list[dict]:
    return [run("Email: ", 15, CHARCOAL), run(address, 15, CHARCOAL, url=f"mailto:{address}")]


def page_visuals(main_logo_width: int) -> dict:
    """name -> ((x, y, width, height), visual), listed from back to front."""
    visuals = {
        "info_header": ((0, 0, PAGE_WIDTH, 112), shape(GREEN)),
        "info_header_logo": ((40, 26, 243, 60), picture(HEADER_LOGO)),
        "info_header_divider": ((316, 28, 2, 56), shape(WHITE)),
        "info_header_title": ((340, 12, 700, 96), textbox(
            [run("Product Viewer", 26, WHITE, bold=True)], [run("Information", 18, WHITE)])),
        "info_header_slogan": ((1320, 36, 560, 44), textbox(
            [run("Together for a Better Cambodia", 16, WHITE, bold=True, italic=True)], align="right")),
        "info_logo": (((PAGE_WIDTH - main_logo_width) // 2, 148, main_logo_width, 140), picture(MAIN_LOGO)),
        "info_values": ((460, 304, 1000, 52), textbox([
            run("Innovation", 20, INK, italic=True), run("   •   ", 20, GREEN),
            run("Collaboration", 20, INK, italic=True), run("   •   ", 20, GREEN),
            run("Sustainable Growth", 20, INK, italic=True),
        ], align="center")),
        "info_divider": ((720, 374, 480, 3), shape(GREEN)),
    }

    cards = {
        "team": ("Team Name", "Group Information Technology",
                 [run("Team IT Digital & Innovation", 18, GREEN, bold=True)]),
        "developer": ("Develop by", DEVELOPER[0], email(DEVELOPER[1])),
        "manager": ("Manage by", MANAGER[0], email(MANAGER[1])),
    }
    for top, (key, (title, name, detail)) in zip(CARD_TOPS, cards.items()):
        visuals[f"info_{key}_card"] = ((CARD_X, top, CARD_WIDTH, CARD_HEIGHT), shape(WHITE, CARD_BORDER, radius=16))
        visuals[f"info_{key}_text"] = ((CARD_X + 20, top + 12, CARD_WIDTH - 40, CARD_HEIGHT - 20), textbox(
            [run(title, 16, GREEN, bold=True)], [run(name, 27, INK, bold=True)], detail, align="center"))

    visuals["info_footer"] = ((0, FOOTER_TOP, PAGE_WIDTH, PAGE_HEIGHT - FOOTER_TOP), shape(DARK_GREEN))
    visuals["info_footer_text"] = ((40, FOOTER_TOP + 26, 1100, 48), textbox([
        run("Developer: ", 16, WHITE), run(DEVELOPER[0], 16, WHITE, bold=True),
        run("     |     Email: ", 16, WHITE), run(DEVELOPER[1], 16, WHITE, url=f"mailto:{DEVELOPER[1]}"),
    ]))
    return visuals


def main_logo() -> Image.Image:
    """Emblem beside the logo's white lettering, enlarged and coloured for a white page."""
    alpha = Image.open(LOGO_FILE).convert("RGBA").getchannel("A")
    alpha = alpha.crop((46, 0, alpha.width, alpha.height))
    alpha = alpha.crop(alpha.getbbox())
    empty_rows = [y for y in range(alpha.height) if alpha.crop((0, y, alpha.width, y + 1)).getextrema()[1] < 40]
    split = min(empty_rows, key=lambda y: abs(y - alpha.height / 2))
    large = alpha.resize((alpha.width * 8, alpha.height * 8), Image.BICUBIC)
    large = large.point(lambda a: max(0, min(255, round((a - 128) * 2.5 + 128))))
    letters = Image.new("RGBA", large.size, "#3A3A3C")
    letters.paste(GREEN, (0, split * 8, large.width, large.height))
    letters.putalpha(large)

    size = 512
    letters = letters.resize((round(letters.width * 448 / letters.height), 448), Image.LANCZOS)
    emblem = Image.open(EMBLEM_FILE).convert("RGBA").resize((size, size), Image.LANCZOS)
    logo = Image.new("RGBA", (size + 96 + letters.width, size), (255, 255, 255, 255))
    logo.alpha_composite(emblem)
    logo.alpha_composite(letters, (size + 96, (size - letters.height) // 2))
    return logo


def find_page(pages_dir: Path) -> Path:
    for page_file in pages_dir.glob("*/page.json"):
        if json.loads(page_file.read_text(encoding="utf-8-sig")).get("displayName") == PAGE_NAME:
            return page_file.parent
    return pages_dir / DEFAULT_PAGE_ID


def build(report_dir: Path = REPORT_DIR) -> Path:
    resources = report_dir / "StaticResources" / "RegisteredResources"
    resources.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(LOGO_FILE, resources / HEADER_LOGO)
    logo = main_logo()
    buffer = io.BytesIO()
    logo.save(buffer, "PNG")
    (resources / MAIN_LOGO).write_bytes(buffer.getvalue())

    pages_dir = report_dir / "definition" / "pages"
    page_dir = find_page(pages_dir)
    write_json(page_dir / "page.json", {
        "$schema": PAGE_SCHEMA,
        "name": page_dir.name,
        "displayName": PAGE_NAME,
        "displayOption": "FitToPage",
        "height": PAGE_HEIGHT,
        "width": PAGE_WIDTH,
        "objects": {"background": [entry(color=color(WHITE), transparency=number(0))]},
    })

    shutil.rmtree(page_dir / "visuals", ignore_errors=True)
    visuals = page_visuals(round(logo.width * 140 / logo.height))
    for order, (name, ((x, y, width, height), content)) in enumerate(visuals.items()):
        write_json(page_dir / "visuals" / name / "visual.json", {
            "$schema": VISUAL_SCHEMA,
            "name": name,
            "position": {"x": x, "y": y, "z": (order + 1) * 1000, "width": width, "height": height,
                         "tabOrder": order * 1000},
            "visual": content,
        })

    pages_file = pages_dir / "pages.json"
    pages = (json.loads(pages_file.read_text(encoding="utf-8-sig")) if pages_file.is_file()
             else {"$schema": PAGES_SCHEMA, "pageOrder": []})
    if page_dir.name not in pages["pageOrder"]:
        pages["pageOrder"].append(page_dir.name)
        write_json(pages_file, pages)

    report_file = report_dir / "definition" / "report.json"
    report = json.loads(report_file.read_text(encoding="utf-8-sig"))
    package = next(p for p in report["resourcePackages"] if p["name"] == "RegisteredResources")
    items = [item for item in package["items"] if item["name"] not in (OLD_BACKGROUND, HEADER_LOGO, MAIN_LOGO)]
    items += [{"name": name, "path": name, "type": "Image"} for name in (HEADER_LOGO, MAIN_LOGO)]
    if items != package["items"]:
        package["items"] = items
        write_json(report_file, report)
    (resources / OLD_BACKGROUND).unlink(missing_ok=True)
    return page_dir


if __name__ == "__main__":
    print(f"Information page written to {build()}")
