import json

import build_information


def test_information_page_is_added_once_and_other_pages_are_left_alone(tmp_path):
    definition = tmp_path / "definition"
    viewer = definition / "pages" / "viewer" / "page.json"
    viewer.parent.mkdir(parents=True)
    viewer.write_text('{"displayName": "Product Viewer"}', encoding="utf-8")
    (definition / "pages" / "pages.json").write_text('{"pageOrder": ["viewer"]}', encoding="utf-8")
    blank = definition / "pages" / "blank123" / "page.json"  # a page already added in Power BI
    blank.parent.mkdir()
    blank.write_text('{"displayName": "Information"}', encoding="utf-8")
    (definition / "report.json").write_text(
        '{"resourcePackages": [{"name": "RegisteredResources", "items": []}]}', encoding="utf-8"
    )

    build_information.build(tmp_path)
    page = build_information.build(tmp_path)

    assert page == blank.parent
    assert viewer.read_text(encoding="utf-8") == '{"displayName": "Product Viewer"}'
    pages = json.loads((definition / "pages" / "pages.json").read_text(encoding="utf-8"))
    assert pages["pageOrder"] == ["viewer", "blank123"]
    report = json.loads((definition / "report.json").read_text(encoding="utf-8"))
    assert len(report["resourcePackages"][0]["items"]) == 2
    assert "image" not in json.loads((page / "page.json").read_text(encoding="utf-8"))["objects"]["background"][0]["properties"]
