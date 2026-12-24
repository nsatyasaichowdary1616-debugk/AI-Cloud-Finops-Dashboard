"""Run the local portfolio checks. Return a nonzero exit code on failure."""

import json
import os
import re
import sqlite3
import subprocess
import sys
from contextlib import closing
from tempfile import TemporaryDirectory

import pandas as pd

from . import config
from .run_sql_and_export import KEYS, audit_text, check, reconcile, snapshot

ROOT = config.ROOT
DOCS = ROOT / "docs"
EXPORT = config.DATA / "powerbi"
BAD = config.DATA / "quarantine/bad_rows.csv"
SQL = [ROOT / "sql" / name for name in (
    "01_customer_margin.sql", "02_untagged_spend.sql", "03_daily_spike_detection.sql",
    "04_cache_and_retry_waste.sql", "05_model_routing_opportunity.sql",
)]
CHARTS = [DOCS / "assets" / name for name in (
    "01_customer_margin_whales.png", "02_daily_spend_spikes.png", "03_savings_waterfall.png",
)]


def files():
    required = [ROOT / name for name in (
        "README.md", "AGENTS.md", ".gitignore", "requirements.txt", "tests/test_pipeline.py",
        "powerbi/BUILD_GUIDE.md", "powerbi/measures.dax", "docs/executive_brief.md",
        "docs/kpi_snapshot.json", "docs/data_quality_audit.md", "src/__init__.py",
        "src/config.py", "src/generate_data.py", "src/load_and_clean.py",
        "src/run_sql_and_export.py", "src/generate_preview_charts.py", "src/verify_all.py",
    )]
    required += SQL + CHARTS + [config.DB, BAD, config.PRICING]
    required += [config.RAW / name for name in ("ai_usage.csv", "dim_customers.csv", "dim_features.csv")]
    required += [EXPORT / f"{table}.csv" for table in KEYS]
    for path in required:
        check(path.is_file() and path.stat().st_size, f"Missing or empty file {path}")
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    check(readme.count("```mermaid\n") == 3, "Expected three Mermaid diagrams")
    for path in CHARTS:
        check(path.read_bytes().startswith(b"\x89PNG\r\n\x1a\n"), f"Invalid PNG {path}")
        check(path.relative_to(ROOT).as_posix() in readme, f"Missing preview {path}")
    print(f"PASS  {len(required)} files present | 3 PNG previews | 3 Mermaid blocks")


def tests():
    # Keep pytest temporary files inside this checkout and isolate project tests.
    with TemporaryDirectory(dir=ROOT) as work:
        result = subprocess.run(
            [sys.executable, "-m", "pytest", "-q", "tests"], cwd=ROOT,
            env=dict(os.environ, TMPDIR=work, TEMP=work, TMP=work, PYTEST_DISABLE_PLUGIN_AUTOLOAD="1"),
            capture_output=True, text=True,
        )
    check(result.returncode == 0, result.stdout + result.stderr)
    print("PASS  pytest |", result.stdout.strip().splitlines()[-1])


def database_and_exports():
    saved = json.loads((DOCS / "kpi_snapshot.json").read_text())
    size = sum(p.stat().st_size for p in EXPORT.rglob("*") if p.is_file())
    check(size < 15_000_000, "Power BI folder exceeds size limit")
    with closing(sqlite3.connect(config.DB.resolve().as_uri() + "?mode=ro", uri=True)) as conn:
        check(conn.execute("PRAGMA integrity_check").fetchone() == ("ok",), "SQLite integrity failed")
        fact = pd.read_sql_query("SELECT * FROM fact_ai_usage ORDER BY event_id", conn)
        check(fact.event_id.is_unique and fact.billed_cost.ge(0).all(), "Duplicate event or invalid cost")
        for table, key in KEYS.items():
            csv = pd.read_csv(EXPORT / f"{table}.csv")
            if table == "fact_ai_usage":
                expected = fact.drop(columns=["model_id", "model_family"])
            else:
                expected = pd.read_sql_query(f"SELECT * FROM {table} ORDER BY {key}", conn)
                check(fact[key].dropna().isin(expected[key]).all(), f"Unmatched {key}")
            check(csv[key].is_unique, f"Duplicate {key}")
            pd.testing.assert_frame_equal(csv, expected, check_dtype=False, atol=1e-9, rtol=0)
        reports = [pd.read_sql_query(path.read_text(), conn) for path in SQL]

    raw = pd.read_csv(config.RAW / "ai_usage.csv")
    audit = reconcile(raw, fact, pd.read_csv(BAD))
    print(f"PASS  SQLite | {len(raw):,} raw = {len(fact):,} clean + {audit['quarantined_rows']:,} rejected")
    print(f"PASS  USD {audit['raw_usd']:,.6f} = {audit['clean_usd']:,.6f} + "
          f"{audit['quarantined_usd']:,.6f} | delta {audit['difference_usd']:.6f}")
    print(f"PASS  {len(KEYS)} CSVs match SQLite | {size:,} bytes < 15,000,000")
    current = snapshot(fact, reports)
    current.update(audit=audit, export_bytes=size, raw_missing_owners=int(raw.principal_id.isna().sum()))
    check(current == saved, "Snapshot differs from current SQL results")
    check(audit_text(current) == (DOCS / "data_quality_audit.md").read_text(), "Audit document is stale")
    print("PASS  5 SQL reports | KPI snapshot and audit match")


def secret_scan():
    # Basic pattern check for common credentials. Never echo matching values.
    pattern = re.compile(
        rb"-----BEGIN (?:[A-Z ]+ )?PRIVATE KEY-----|AKIA[A-Z0-9]{16}|"
        rb"gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[\w]{40,}|sk-[\w-]{20,}|"
        rb"(?i:(?:api[_-]?key|password|access_token|secret)\s*[:=]\s*['\"][^'\"\r\n]{8,}['\"])"
    )
    if (ROOT / ".git").exists():
        names = subprocess.check_output(
            ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"], cwd=ROOT
        )
        paths = [ROOT / os.fsdecode(name) for name in names.split(b"\0") if name]
    else:
        paths = [p for p in ROOT.rglob("*") if not {".venv", "__pycache__"} & set(p.parts)]
    for path in paths:
        if path.is_file() and path.suffix not in {".png", ".db", ".gif"}:
            check(path.name != ".env" and not pattern.search(path.read_bytes()),
                  f"Possible credential in {path.relative_to(ROOT)}")
    print("PASS  Basic secret scan | no matching patterns")


def main():
    failures = []
    for test in (files, tests, database_and_exports, secret_scan):
        try:
            test()
        except Exception as error:
            failures.append(test.__name__)
            print(f"FAIL  {test.__name__} | {error}")
    if failures:
        raise SystemExit("Failed checks: " + ", ".join(failures))
    print("PASS  All local checks complete")


if __name__ == "__main__":
    main()
