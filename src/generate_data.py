"""Generate six months of synthetic billing lines. Check live provider pages
before citing any real prices. All rates here are illustrative placeholders.
"""

import numpy as np
import pandas as pd

from . import config

STORMS = ["2025-02-12", "2025-04-09", "2025-06-17"]


def dimensions():
    customers = pd.DataFrame({
        "principal_id": np.char.mod("org_%02d", np.arange(1, 21)),
        "segment": ["Startup"] * 4 + ["Growth"] * 10 + ["Enterprise"] * 6,
        "monthly_subscription_usd": [29, 35, 39, 45] + [199] * 10 + [499] * 6,
    })
    features = pd.DataFrame({
        "feature_id": ["research", "draft", "classify", "summarize", "search"],
        "complexity_tier": ["complex", "complex", "simple", "simple", "simple"],
    })
    return customers, features


def bill(lines, prices):
    """Match exactly one price version per event before simulating log defects."""
    joined = lines.merge(prices, on="model_id")
    active = joined.usage_date.between(joined.effective_start_date, joined.effective_end_date)
    rated = joined.loc[active].sort_values("event_id")
    if len(rated) != len(lines) or rated.event_id.duplicated().any():
        raise ValueError("Missing or overlapping effective prices")

    rate = np.select(
        [rated.token_direction == "Output", rated.token_cache_action == "Read",
         rated.token_cache_action == "Write"],
        [rated.output_usd_per_million, rated.read_usd_per_million, rated.write_usd_per_million],
        default=rated.input_usd_per_million,
    )
    result = rated[[*lines.columns, "model_family"]].reset_index(drop=True)
    result["billed_cost"] = (result.consumed_tokens * rate / 1_000_000).round(6)
    return result


def generate(rows=config.ROWS, seed=config.SEED):
    if rows < 1:
        raise ValueError("FINOPS_ROWS must be positive")
    rng = np.random.default_rng(seed)
    customers, features = dimensions()
    # Text calls have one input and one output line. Search embeds input only.
    text_calls = int(rows * 0.45)
    calls = rows - text_calls
    search = np.arange(calls) >= text_calls
    feature = rng.choice(features.feature_id.iloc[:4], calls)
    feature[search] = "search"
    research = feature == "research"
    model = rng.choice(["atlas-v1", "orbit-v1", "spark-v1"], calls, p=[.4, .35, .25])
    model[research] = "atlas-v1"
    model[search] = "index-v1"

    days = pd.date_range("2025-01-01", "2025-06-30").strftime("%Y-%m-%d")
    dates = rng.choice(days, calls)
    retry = (rng.random(calls) < .06) & ~search
    dates[retry] = rng.choice(STORMS, retry.sum())
    owner = rng.choice(customers.principal_id, calls)
    alias = np.char.replace(owner.astype(str), "org_", "cred_")
    credential = np.char.add(alias, np.where(dates < "2025-04-01", "_01", "_02"))
    heavy = np.isin(owner, customers.principal_id.iloc[:4])
    owner[rng.random(calls) < .09] = None

    # A single draw assigns the entire input to one mutually exclusive bucket.
    # Calibrated for a token-weighted research hit rate near 12% at seed 42.
    hit = np.where(research, .11, .55)
    draw = rng.random(calls)
    action = np.select([search, draw < hit, draw < hit + .1],
                       ["Uncached", "Read", "Write"], default="Uncached")
    scale = np.where(heavy, 4, 1)
    inputs = rng.integers(1500, 6001, calls) * scale * np.where(research, 6, 1)
    outputs = rng.integers(200, 1501, calls) * scale
    tasks = pd.DataFrame({
        "task_id": np.arange(1, calls + 1), "usage_date": dates,
        "principal_id": owner, "credential_id": credential, "feature_id": feature,
        "model_id": model, "is_retry": retry.astype(int),
    })
    inbound = tasks.assign(token_direction="Input", token_cache_action=action,
                           consumed_tokens=inputs)
    outbound = tasks.iloc[:text_calls].assign(
        token_direction="Output", token_cache_action="Other", consumed_tokens=outputs[:text_calls]
    )
    lines = pd.concat([inbound, outbound], ignore_index=True)
    lines.insert(0, "event_id", np.arange(1, rows + 1))
    lines = bill(lines, pd.read_csv(config.PRICING))

    # Corrupt disjoint fields after billing. Duplicate IDs always follow a valid ID.
    count = round(rows * .001)
    negative, duplicate, unknown, missing, invalid = rng.choice(
        np.arange(count, rows), size=(5, count), replace=False
    )
    lines.loc[negative, "consumed_tokens"] *= -1
    lines.loc[duplicate, "event_id"] = np.arange(1, count + 1)
    lines.loc[unknown, "model_id"] = "unknown"
    lines.loc[missing, "usage_date"] = None
    lines.loc[invalid, "token_cache_action"] = "Invalid"
    return lines, customers, features


def main():
    lines, customers, features = generate()
    config.RAW.mkdir(parents=True, exist_ok=True)
    lines.to_csv(config.RAW / "ai_usage.csv", index=False, float_format="%.6f")
    customers.to_csv(config.RAW / "dim_customers.csv", index=False)
    features.to_csv(config.RAW / "dim_features.csv", index=False)
    print(f"Seed {config.SEED} | {len(lines):,} lines | {len(customers)} customers | {len(features)} features")
    print(f"Missing owners: {lines.principal_id.isna().sum():,}")
    print("Negative tokens:", (lines.consumed_tokens < 0).sum())
    print("Duplicate event IDs:", lines.event_id.duplicated().sum())
    print("Unknown models:", (lines.model_id == "unknown").sum())
    print("Missing dates:", lines.usage_date.isna().sum())
    print("Invalid cache actions:", (lines.token_cache_action == "Invalid").sum())


if __name__ == "__main__":
    main()
