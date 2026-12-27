"""Check the compiled dashboard against the existing SQL reporting contract."""
import json

import pytest

from src.build_dashboard import aggregate
from src.config import ROOT


@pytest.fixture(scope="module")
def dashboard():
    return aggregate()


def test_compiled_dashboard_data(dashboard):
    page = (ROOT / "index.html").read_text(encoding="utf-8")
    payload = page.split("const DATA=", 1)[1].split(";\n", 1)[0]
    assert json.loads(payload) == dashboard
    assert '"event_id":' not in payload and '"task_id":' not in payload


def test_financial_totals(dashboard):
    snapshot = json.loads((ROOT / "docs/kpi_snapshot.json").read_text())
    months = dashboard["months"]

    def total(field):
        return sum(m[field] for m in months)

    attributed = sum(a["spend"] for a in dashboard["accounts"])
    assert attributed + total("shadow") == pytest.approx(total("spend"))
    assert round(total("shadow"), 2) == snapshot["untagged_usd"]
    assert round(total("retry"), 2) == snapshot["retry_waste_usd"]
    assert round(total("spend"), 2) == snapshot["ai_cost_usd"]
    scenario = snapshot["scenario"]
    needed = scenario["target_hit_pct"] * total("research") / 100 - total("reads")
    caching = total("pool") * min(1, max(0, needed / total("eligible")))
    routing = total("routing") * scenario["routed_pct"] / 100
    assert round(caching, 2) == scenario["cache_savings_usd"]
    assert round(routing, 2) == scenario["routing_savings_usd"]
    assert round(total("spend") - caching - routing, 2) == scenario["projected_usd"]
