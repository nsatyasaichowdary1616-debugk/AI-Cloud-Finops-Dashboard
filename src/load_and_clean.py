"""Audit synthetic billing lines and publish a reconciled SQLite star schema."""

import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import pandas as pd

from . import config

USAGE = """event_id task_id usage_date principal_id credential_id feature_id model_id
           is_retry token_direction token_cache_action consumed_tokens model_family billed_cost"""
RATES = ["input_usd_per_million", "read_usd_per_million", "write_usd_per_million",
         "output_usd_per_million"]


def read_table(path, columns, key=None):
    frame = pd.read_csv(path)
    missing = set(columns.split()) - set(frame.columns)
    if missing or frame.empty:
        raise ValueError(f"{path.name} empty or missing columns {sorted(missing)}")
    if key and (frame.isna().any().any() or not frame[key].is_unique):
        raise ValueError(f"{path.name} has missing values or duplicate {key}")
    return frame


def match_prices(raw, prices):
    # Use the source row number because event IDs may repeat.
    candidates = raw[["model_id", "usage_date"]].reset_index().merge(prices, on="model_id")
    active = candidates.usage_date.between(
        candidates.effective_start_date, candidates.effective_end_date
    )
    matched = candidates.loc[active].set_index("index")
    if not matched.index.is_unique:
        raise ValueError("Overlapping effective prices would duplicate billing rows")
    return matched.reindex(raw.index)


def clean_usage(raw, customers, features, prices):
    rated = match_prices(raw, prices)
    dates = pd.to_datetime(raw.usage_date, format="%Y-%m-%d", errors="coerce")
    tokens = pd.to_numeric(raw.consumed_tokens, errors="coerce")
    action = raw.token_cache_action
    rate = np.select(
        [raw.token_direction == "Output", action == "Read", action == "Write"],
        [rated.output_usd_per_million, rated.read_usd_per_million, rated.write_usd_per_million],
        default=rated.input_usd_per_million,
    )
    expected = (tokens * rate / 1_000_000).round(6)
    # Keep the first reason per rejected line. Missing ownership remains reportable.
    checks = {
        "missing_event_id": raw.event_id.isna(),
        "duplicate_event_id": raw.event_id.duplicated(),
        "missing_task_or_credential": raw.task_id.isna() | raw.credential_id.isna(),
        "invalid_retry_flag": ~raw.is_retry.isin([0, 1]),
        "missing_usage_date": raw.usage_date.isna(),
        "invalid_usage_date": dates.isna() | dates.dt.strftime("%Y-%m-%d").ne(raw.usage_date),
        "unknown_model_id": ~raw.model_id.isin(prices.model_id),
        "missing_price": rated.pricing_id.isna(),
        "wrong_model_family": raw.model_family.ne(rated.model_family),
        "unknown_feature": ~raw.feature_id.isin(features.feature_id),
        "unknown_owner": raw.principal_id.notna() & ~raw.principal_id.isin(customers.principal_id),
        "negative_tokens": tokens < 0,
        "invalid_tokens": tokens.mod(1).ne(0),
        "invalid_token_direction": ~raw.token_direction.isin(["Input", "Output"]),
        "invalid_token_cache_action": ~action.isin(["Read", "Write", "Uncached", "Other"]),
        "cached_output": raw.token_direction.eq("Output") & action.isin(["Read", "Write"]),
        "duplicate_task_direction": raw.duplicated(["task_id", "token_direction"]),
        "negative_cost": raw.billed_cost < 0,
        "price_mismatch": raw.billed_cost.ne(expected),
    }
    reason = np.select(list(checks.values()), list(checks), default="")
    bad = raw.loc[reason != ""].copy()
    bad["failure_reason"] = reason[reason != ""]
    clean = raw.loc[reason == ""].copy()
    clean["pricing_id"] = rated.loc[clean.index, "pricing_id"].astype(int)
    clean["consumed_tokens"] = tokens.loc[clean.index].astype(int)
    return clean, bad


def load(raw_dir=config.RAW, db=config.DB, quarantine=config.DATA / "quarantine/bad_rows.csv",
         pricing=config.PRICING):
    raw = read_table(raw_dir / "ai_usage.csv", USAGE)
    customers = read_table(raw_dir / "dim_customers.csv",
                           "principal_id segment monthly_subscription_usd", "principal_id")
    features = read_table(raw_dir / "dim_features.csv", "feature_id complexity_tier", "feature_id")
    prices = read_table(pricing, "pricing_id model_id model_family effective_start_date "
                        "effective_end_date " + " ".join(RATES), "pricing_id")
    raw["billed_cost"] = pd.to_numeric(raw.billed_cost, errors="coerce")
    if not np.isfinite(raw.billed_cost).all():
        raise ValueError("Cannot reconcile unreadable source charges")
    clean, bad = clean_usage(raw, customers, features, prices)
    days = (pd.DatetimeIndex([]) if clean.empty else
            pd.date_range(clean.usage_date.min(), clean.usage_date.max()))
    calendar = pd.DataFrame({"usage_date": days.strftime("%Y-%m-%d"),
                             "month": days.strftime("%Y-%m")})
    tables = {"dim_customer": customers, "dim_feature": features, "dim_model_pricing": prices,
              "dim_date": calendar, "fact_ai_usage": clean}

    # Check the staged files themselves before replacing the previous run.
    db.parent.mkdir(parents=True, exist_ok=True)
    quarantine.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=db.parent) as work, TemporaryDirectory(dir=quarantine.parent) as audit:
        staged = Path(work) / db.name
        rejected = Path(audit) / quarantine.name
        bad.to_csv(rejected, index=False)
        with closing(sqlite3.connect(staged)) as conn:
            for name, frame in tables.items():
                frame.to_sql(name, conn, index=False)
            conn.execute("CREATE UNIQUE INDEX event_key ON fact_ai_usage(event_id)")
            count, spend = conn.execute(
                "SELECT COUNT(*), COALESCE(SUM(billed_cost), 0) FROM fact_ai_usage"
            ).fetchone()
        charges = pd.read_csv(rejected).billed_cost
        total = raw.billed_cost.sum()
        difference = round(total - spend - charges.sum(), 6)
        if count + len(charges) != len(raw) or abs(difference) > .01:
            raise ValueError(f"Row or spend reconciliation failed, difference {difference:.6f}")
        rejected.replace(quarantine)
        staged.replace(db)
    print(f"Raw {len(raw):,} = clean {count:,} + quarantined {len(bad):,}")
    print(bad.failure_reason.value_counts().to_string())
    print(f"PASS USD {total:.6f} = {spend:.6f} + {charges.sum():.6f} | delta {difference:.6f}")


if __name__ == "__main__":
    load()
