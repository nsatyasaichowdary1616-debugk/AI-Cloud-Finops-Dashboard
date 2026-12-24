"""Exercise the real CSV and SQLite boundaries without changing portfolio data."""

import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

import pandas as pd
import pytest

from src import config
from src.generate_data import generate
from src.load_and_clean import load, read_table, USAGE


@pytest.fixture(scope="module")
def sample():
    with TemporaryDirectory(dir=config.ROOT) as folder:
        root = Path(folder)
        raw, customers, features = generate(60_000, 42)
        raw.to_csv(root / "ai_usage.csv", index=False, float_format="%.6f")
        customers.to_csv(root / "dim_customers.csv", index=False)
        features.to_csv(root / "dim_features.csv", index=False)
        db, rejected = root / "test.db", root / "bad_rows.csv"
        load(root, db, rejected)
        with closing(sqlite3.connect(db)) as conn:
            fact = pd.read_sql_query("SELECT * FROM fact_ai_usage ORDER BY event_id", conn)
        yield raw, fact, pd.read_csv(rejected), db, rejected


def test_determinism():
    first, second = generate(2000, 42), generate(2000, 42)
    for left, right in zip(first, second):
        pd.testing.assert_frame_equal(left, right)


def test_clean_usage(sample):
    _, fact, *_ = sample
    assert fact.event_id.is_unique
    assert fact.billed_cost.ge(0).all()
    assert fact.consumed_tokens.ge(0).all()
    assert fact.principal_id.isna().any()


def test_cache_buckets_do_not_overlap(sample):
    _, fact, *_ = sample
    inputs = fact.loc[fact.token_direction == "Input"]
    assert inputs.task_id.is_unique
    buckets = inputs.groupby("token_cache_action").consumed_tokens.sum()
    assert set(buckets.index) == {"Read", "Write", "Uncached"}
    assert buckets.sum() == inputs.consumed_tokens.sum()
    assert fact.loc[fact.token_direction == "Output", "token_cache_action"].eq("Other").all()


def test_price_change(sample):
    _, fact, _, db, _ = sample
    prices = pd.read_csv(config.PRICING).set_index("pricing_id")
    matched = prices.loc[fact.pricing_id].reset_index()
    assert fact.model_id.eq(matched.model_id).all()
    assert fact.usage_date.between(matched.effective_start_date, matched.effective_end_date).all()
    with closing(sqlite3.connect(db)) as conn:
        boundary = pd.read_sql_query("""
            SELECT usage_date, consumed_tokens, billed_cost, input_usd_per_million
            FROM fact_ai_usage JOIN dim_model_pricing USING (pricing_id)
            WHERE fact_ai_usage.model_family = 'frontier' AND token_cache_action = 'Uncached'
              AND usage_date IN ('2025-03-31', '2025-04-01')
        """, conn)
    rates = boundary.groupby("usage_date").input_usd_per_million.first()
    assert len(rates) == 2 and rates.iloc[0] > rates.iloc[1]
    expected = (boundary.consumed_tokens * boundary.input_usd_per_million / 1_000_000).round(6)
    assert boundary.billed_cost.eq(expected).all()


def test_quarantine_and_spend(sample):
    raw, fact, bad, *_ = sample
    assert bad.failure_reason.value_counts().to_dict() == {
        "negative_tokens": 60, "duplicate_event_id": 60, "unknown_model_id": 60,
        "missing_usage_date": 60, "invalid_token_cache_action": 60,
    }
    assert len(raw) == len(fact) + len(bad)
    assert raw.billed_cost.sum() == pytest.approx(
        fact.billed_cost.sum() + bad.billed_cost.sum(), abs=.000001
    )


def test_reload(sample):
    _, fact, bad, db, rejected = sample
    load(db.parent, db, rejected)
    with closing(sqlite3.connect(db)) as conn:
        again = pd.read_sql_query("SELECT * FROM fact_ai_usage ORDER BY event_id", conn)
    pd.testing.assert_frame_equal(fact, again)
    pd.testing.assert_frame_equal(bad, pd.read_csv(rejected))


def test_missing_columns(sample):
    *_, rejected = sample
    with pytest.raises(ValueError, match="missing columns"):
        read_table(rejected.parent / "dim_features.csv", USAGE)
