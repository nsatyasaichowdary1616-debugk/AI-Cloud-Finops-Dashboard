"""Run the numbered reports and publish a checked Power BI import and KPI snapshot."""

import json
import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

import pandas as pd

from . import config

KEYS = {"dim_customer": "principal_id", "dim_feature": "feature_id",
        "dim_model_pricing": "pricing_id", "dim_date": "usage_date",
        "fact_ai_usage": "event_id"}


def check(condition, message):
    if not condition:
        raise ValueError(message)


def export_star(conn, stage):
    for table, key in KEYS.items():
        frame = pd.read_sql_query(f"SELECT * FROM {table} ORDER BY {key}", conn)
        if table == "fact_ai_usage":
            # Model attributes belong in the effective-dated price dimension.
            frame = frame.drop(columns=["model_id", "model_family"])
        frame.to_csv(stage / f"{table}.csv", index=False, float_format="%.6f")

    fact = pd.read_csv(stage / "fact_ai_usage.csv")
    for table, key in KEYS.items():
        keys = pd.read_csv(stage / f"{table}.csv", usecols=[key])[key]
        check(keys.is_unique and keys.notna().all(), f"Invalid key in {table}")
        values = fact[key].dropna() if key == "principal_id" else fact[key]
        check(values.isin(keys).all(), f"Unmatched {key}")
    rows, spend = conn.execute("SELECT COUNT(*), SUM(billed_cost) FROM fact_ai_usage").fetchone()
    check(len(fact) == rows and abs(fact.billed_cost.sum() - spend) < .000001,
          "CSV facts differ from SQLite")
    return fact


def reconcile(raw, fact, bad):
    delta = raw.billed_cost.sum() - fact.billed_cost.sum() - bad.billed_cost.sum()
    check(len(raw) == len(fact) + len(bad) and abs(delta) <= .01, "Source tie-out failed")
    check(bad.failure_reason.notna().all(), "Unexplained quarantine row")
    return {
        "raw_rows": len(raw), "clean_rows": len(fact), "quarantined_rows": len(bad),
        "raw_usd": round(raw.billed_cost.sum(), 6), "clean_usd": round(fact.billed_cost.sum(), 6),
        "quarantined_usd": round(bad.billed_cost.sum(), 6), "difference_usd": round(delta, 6),
        "reasons": bad.failure_reason.value_counts().sort_index().to_dict(),
    }


def snapshot(fact, reports):
    margins, shadow, daily, features, opportunity = reports
    spend = fact.billed_cost.sum()
    unowned = fact.loc[fact.principal_id.isna(), "billed_cost"]
    revenue = margins.revenue_usd.sum()
    loss = margins[margins.negative_margin == 1]
    inputs = features.input_tokens.sum()
    outputs = features.output_tokens.sum()
    spikes = daily[daily.anomaly == 1]
    scenario = opportunity.iloc[0].to_dict()
    check(scenario.pop("priced_lines") == len(fact) and scenario["current_usd"] == round(spend, 2),
          "Small-model pricing coverage failed")
    check(shadow.billing_lines.sum() == len(unowned), "Shadow count differs from fact")
    check(inputs + outputs == fact.consumed_tokens.sum(), "Token totals differ")
    check(fact.usage_date.isin(daily.usage_date).all() and daily.usage_date.is_unique,
          "Missing calendar dates")
    return {
        "start_date": daily.usage_date.min(), "end_date": daily.usage_date.max(),
        "months": margins.month.nunique(), "customers": margins.principal_id.nunique(),
        "features": len(features), "tasks": fact.task_id.nunique(),
        "subscription_revenue_usd": int(revenue), "ai_cost_usd": round(spend, 2),
        "gross_margin_pct": round(100 * (revenue - spend) / revenue, 2),
        "cost_per_task_usd": round(spend / fact.task_id.nunique(), 2),
        "negative_customer_count": loss.principal_id.nunique(),
        "modeled_savings_pct": round(100 * scenario["total_savings_usd"] / spend, 2),
        "negative_margin_customers": sorted(loss.principal_id.unique()),
        "negative_customer_months": len(loss),
        "worst_customer_month": loss.nsmallest(1, "gross_margin_pct").to_dict("records"),
        "untagged_rows": len(unowned), "untagged_usd": round(unowned.sum(), 2),
        "untagged_pct": round(100 * unowned.sum() / spend, 2),
        "top_shadow_month": shadow.nlargest(1, "untagged_usd").to_dict("records"),
        "input_cache_hit_pct": round(100 * features.read_tokens.sum() / inputs, 2),
        "input_output_ratio": round(inputs / outputs, 2) if outputs else None,
        "retry_waste_usd": round(fact.loc[fact.is_retry == 1, "billed_cost"].sum(), 2),
        "feature_metrics": json.loads(features.to_json(orient="records")),
        "spike_count": len(spikes), "spikes": spikes.to_dict("records"),
        "scenario": scenario,
    }


def audit_text(k):
    a = k["audit"]
    counts = "\n".join(f"| `{reason}` | {count:,} |" for reason, count in a["reasons"].items())
    return f"""# Data quality audit

Raw usage logs are deterministic synthetic data aligned with FOCUS 1.5 AI billing
conventions. They contain no private company records. Rates are illustrative.
Check live provider pricing pages before citing vendor prices.

## Reconciliation

| Stage | Billing lines | USD |
| --- | ---: | ---: |
| Raw | {a['raw_rows']:,} | {a['raw_usd']:,.6f} |
| Published | {a['clean_rows']:,} | {a['clean_usd']:,.6f} |
| Quarantined | {a['quarantined_rows']:,} | {a['quarantined_usd']:,.6f} |

Raw less published and quarantined charges equals ${a['difference_usd']:.6f}.
The tolerance is one cent. Reconciliation uses original six-decimal line charges.

## Injected defects and handling

The generator corrupts separate rows after pricing. The loader keeps the first
event ID occurrence and isolates repeats, negative token counts, unknown models,
missing dates and invalid cache actions. Each rejected line retains its charge
and first failure reason in [bad_rows.csv](../data/quarantine/bad_rows.csv).

| Failure reason | Lines |
| --- | ---: |
{counts}

Of {k['raw_missing_owners']:,} raw lines without owners, {k['untagged_rows']:,} passed
validation and account for ${k['untagged_usd']:,.2f}. Credential aliases help investigate
this spend. Customer margins exclude it while company margin includes it.

## Reporting checks and assumptions

- Each clean event has one effective price. Input reads, writes and uncached
  tokens are mutually exclusive. The hit rate divides reads by all input tokens.
- Every subscriber pays once per calendar month. AI gross margin excludes other costs.
- A spike exceeds twice the previous seven complete days' average. All synthetic
  retry charges count as excess. Retry removal is excluded from modeled savings.
- The scenario moves uncached research input to reads proportionally across dates
  to reach {k['scenario']['target_hit_pct']:g}% hits. It preserves writes and routes
  {k['scenario']['routed_pct']:g}% of simple frontier and mid usage to date-matched small
  pricing. Research is complex. Volume stays fixed and quality needs validation.
- The five CSVs contain {k['export_bytes']:,} bytes. Export checks cover unique keys,
  dimension matches, row counts and charges against SQLite.
"""


def main():
    files = sorted((config.ROOT / "sql").glob("[0-9][0-9]_*.sql"))
    check(len(files) == 5, "Expected five SQL reports")
    output = config.DATA / "powerbi"
    docs = config.ROOT / "docs"
    output.mkdir(parents=True, exist_ok=True)
    docs.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=config.DATA) as folder:
        stage = Path(folder)
        with closing(sqlite3.connect(config.DB.resolve().as_uri() + "?mode=ro", uri=True)) as conn:
            reports = [pd.read_sql_query(path.read_text(), conn) for path in files]
            fact = export_star(conn, stage)
        for path, report in zip(files, reports):
            print(path.name, len(report), "rows")
        raw = pd.read_csv(config.RAW / "ai_usage.csv")
        bad = pd.read_csv(config.DATA / "quarantine/bad_rows.csv")
        k = snapshot(fact, reports)
        k["audit"] = reconcile(raw, fact, bad)
        k["raw_missing_owners"] = int(raw.principal_id.isna().sum())
        csvs = list(stage.glob("*.csv"))
        size = sum(p.stat().st_size for p in csvs)
        check(size < 15_000_000, "Power BI export exceeds size limit")
        k["export_bytes"] = size
        payload = json.dumps(k, indent=2, allow_nan=False) + "\n"
        audit = audit_text(k)
        for path in csvs:
            path.replace(output / path.name)
        (docs / "kpi_snapshot.json").write_text(payload)
        (docs / "data_quality_audit.md").write_text(audit)
    print(f"{len(fact):,} lines | {size:,} bytes | {k['spike_count']} spikes")
    print("Loss-making accounts", k["negative_margin_customers"])
    print(f"Shadow ${k['untagged_usd']:.2f} | Retry ${k['retry_waste_usd']:.2f}")
    print(k["scenario"])


if __name__ == "__main__":
    main()
