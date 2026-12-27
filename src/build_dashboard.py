"""Compile the Power BI exports into an offline, aggregate-only dashboard."""
import json
import sqlite3
from contextlib import closing

import pandas as pd

from .config import ROOT, DATA


def records(frame):
    return json.loads(frame.to_json(orient="records", double_precision=12))


def aggregate():
    with closing(sqlite3.connect(":memory:")) as db:
        for name in ("fact_ai_usage", "dim_feature", "dim_customer", "dim_date", "dim_model_pricing"):
            pd.read_csv(DATA / "powerbi" / f"{name}.csv").to_sql(name, db, index=False)

        def query(sql):
            return records(pd.read_sql_query(sql, db))

        def report(name):
            return query((ROOT / "sql" / name).read_text(encoding="utf-8"))

        # Keep all savings pools additive. The browser applies one target over
        # the selected period so it never averages monthly cache percentages.
        db.executescript("""
        CREATE VIEW costs AS
        SELECT f.*, substr(usage_date,1,7) AS month, p.model_family, complexity_tier,
               CASE WHEN is_retry THEN billed_cost ELSE 0 END retry,
               CASE WHEN token_direction='Input' THEN consumed_tokens ELSE 0 END inputs,
               CASE WHEN token_direction='Input' AND token_cache_action='Read'
                    THEN consumed_tokens ELSE 0 END hits,
               CASE WHEN token_direction='Input' AND token_cache_action='Uncached'
                    THEN consumed_tokens ELSE 0 END eligible,
               p.input_usd_per_million - p.read_usd_per_million AS discount,
               CASE WHEN token_direction='Output' THEN s.output_usd_per_million
                    WHEN token_cache_action='Read' THEN s.read_usd_per_million
                    WHEN token_cache_action='Write' THEN s.write_usd_per_million
                    ELSE s.input_usd_per_million END AS small_rate
        FROM fact_ai_usage f JOIN dim_feature USING(feature_id)
        JOIN dim_model_pricing p USING(pricing_id)
        JOIN dim_model_pricing s ON s.model_family='small'
          AND usage_date BETWEEN s.effective_start_date AND s.effective_end_date;
        """)
        months = query("""
            SELECT month, sum(billed_cost) spend, count(*) lines, count(distinct task_id) tasks,
                   sum(retry) retry, sum(inputs) inputs, sum(hits) hits,
                   sum(CASE WHEN principal_id IS NULL THEN billed_cost ELSE 0 END) shadow,
                   sum(principal_id IS NULL) missing,
                   sum(CASE WHEN feature_id='research' THEN inputs ELSE 0 END) research,
                   sum(CASE WHEN feature_id='research' THEN hits ELSE 0 END) reads,
                   sum(CASE WHEN feature_id='research' THEN eligible ELSE 0 END) eligible,
                   sum(CASE WHEN feature_id='research' THEN eligible*discount/1e6 ELSE 0 END) pool,
                   sum(CASE WHEN complexity_tier='simple' AND model_family IN ('mid','frontier')
                       THEN billed_cost-consumed_tokens*small_rate/1e6 ELSE 0 END) routing
            FROM costs GROUP BY month ORDER BY month""")
        snapshot = json.loads((ROOT / "docs/kpi_snapshot.json").read_text())
        audit = snapshot["audit"]
        if (sum(m["lines"] for m in months) != audit["clean_rows"]
                or abs(sum(m["spend"] for m in months) - audit["clean_usd"]) > .005
                or sum(m["tasks"] for m in months) != snapshot["tasks"]):
            raise ValueError("Reconcile the pricing joins, tasks and KPI snapshot before publishing.")
        return dict(months=months, audit=audit, daily=report("03_daily_spike_detection.sql"),
                    customers=query("SELECT * FROM dim_customer ORDER BY principal_id"),
                    accounts=query("""SELECT month, principal_id id, sum(billed_cost) spend,
                        sum(retry) retry FROM costs WHERE principal_id IS NOT NULL GROUP BY month,id"""),
                    mix=query("""SELECT month, feature_id feature, model_family model,
                        sum(billed_cost) spend, sum(retry) retry, sum(inputs) inputs, sum(hits) hits
                        FROM costs GROUP BY month,feature,model"""),
                    aliases=query("""SELECT month, credential_id id, sum(billed_cost) spend,
                        count(*) lines FROM costs WHERE principal_id IS NULL GROUP BY month,id"""))


def build():
    source = ROOT / "dashboard"
    html = (source / "template.html").read_text(encoding="utf-8")
    data = json.dumps(aggregate(), separators=(",", ":")).replace("<", r"\u003c")
    html = html.replace("/*styles*/", (source / "styles.css").read_text(encoding="utf-8"))
    html = html.replace("/*script*/", (source / "app.js").read_text(encoding="utf-8"))
    (ROOT / "index.html").write_text(html.replace("/*data*/", data), encoding="utf-8")


if __name__ == "__main__":
    build()
