import re

import build_dashboard

MODEL = build_dashboard.PROJECT_ROOT / "powerbi" / "dashboard_product.SemanticModel" / "definition" / "tables" / "Product_Master.tmdl"


def referenced_fields(node):
    if isinstance(node, dict):
        for kind in ("Column", "Measure"):
            if kind in node and "Property" in node[kind]:
                yield kind, node[kind]["Property"]
        node = list(node.values())
    if isinstance(node, list):
        for item in node:
            yield from referenced_fields(item)


def test_every_visual_field_exists_in_the_model():
    tmdl = MODEL.read_text(encoding="utf-8")
    model = {("Measure", name) for name in re.findall(r"^\tmeasure '([^']+)'", tmdl, re.M)}
    model |= {("Column", name) for name in re.findall(r"^\tcolumn (\S+)", tmdl, re.M)}

    used = set(referenced_fields([visual for _, visual in build_dashboard.VISUALS.values()]))

    assert used - model == set()
