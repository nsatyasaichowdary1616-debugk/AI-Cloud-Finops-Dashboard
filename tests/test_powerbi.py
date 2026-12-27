"""Structural tests for the shipped native project, independent of Desktop."""
import base64
import json
import re
import zlib

from src.build_powerbi import DEF, MODEL, OUT, REPORT, ROOT, measures


def read(path):
    return json.loads(path.read_bytes())


def test_project_and_import_snapshots():
    project = read(OUT / "FinOps.pbip")
    assert OUT / project["artifacts"][0]["report"]["path"] == REPORT
    reference = read(REPORT / "definition.pbir")["datasetReference"]["byPath"]["path"]
    assert (REPORT / reference).resolve() == MODEL
    model = read(MODEL / "model.bim")["model"]
    tables = {t["name"]: t for t in model["tables"]}
    assert len(tables) == 7
    for path in (ROOT / "data/powerbi").glob("*.csv"):
        table = tables[path.stem]
        assert [c["name"] for c in table["columns"]] == path.open().readline().strip().split(",")
        query = "\n".join(table["partitions"][0]["source"]["expression"])
        assert "File.Contents" not in query and "Web.Contents" not in query
        chunks = re.findall(r'^    "([A-Za-z0-9+/=]+)"', query, re.M)
        assert zlib.decompress(base64.b64decode("".join(chunks)), -15) == path.read_bytes()
    assert tables["fact_ai_usage"]["measures"] == list(measures())
    assert all(m["name"] == m["name"].strip() for m in measures())
    assert len(model["relationships"]) == 4
    for relation in model["relationships"]:
        assert relation["crossFilteringBehavior"] == "oneDirection"
        for end in ("from", "to"):
            table = tables[relation[end+"Table"]]
            assert relation[end+"Column"] in {column["name"] for column in table["columns"]}


def test_visual_references_and_geometry():
    tables = read(MODEL / "model.bim")["model"]["tables"]
    fields = {(t["name"], k, f["name"]) for t in tables for k in ("Column", "Measure")
              for f in t.get(k.lower()+"s", [])}
    pages = read(DEF / "pages/pages.json")["pageOrder"]
    assert len(pages) == len(set(pages)) == 7
    for folder in pages:
        root = DEF / "pages" / folder
        page = read(root / "page.json")
        assert page["name"] == folder
        boxes = []
        for path in root.glob("visuals/*/visual.json"):
            item = read(path)
            assert item["name"] == path.parent.name
            v = item["visual"]
            pos = item["position"]
            x, y = pos["x"], pos["y"]
            right, bottom = x + pos["width"], y + pos["height"]
            assert 0 <= x < right <= page["width"] and 0 <= y < bottom <= page["height"]
            for a, b, c, d in boxes:
                assert x >= c or right <= a or y >= d or bottom <= b
            boxes.append((x, y, right, bottom))
            for role in v.get("query", {}).get("queryState", {}).values():
                for projection in role["projections"]:
                    (kind, f), = projection["field"].items()
                    assert (f["Expression"]["SourceRef"]["Entity"], kind, f["Property"]) in fields
            for tooltip in v["visualContainerObjects"].get("visualTooltip", []):
                ref = tooltip["properties"]["section"]["expr"]["Literal"]["Value"].strip("'")
                assert read(DEF / "pages" / ref / "page.json")["type"] == "Tooltip"
        assert boxes
    for bookmark in read(DEF / "bookmarks/bookmarks.json")["items"]:
        state = read(DEF / "bookmarks" / (bookmark["name"]+".bookmark.json"))["explorationState"]
        assert state["activeSection"] in pages
