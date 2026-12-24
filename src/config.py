"""Override locations and sample size with FINOPS_ environment variables."""

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = Path(os.getenv("FINOPS_DATA_DIR", ROOT / "data"))
RAW = Path(os.getenv("FINOPS_RAW_DIR", DATA / "raw"))
PRICING = Path(os.getenv("FINOPS_PRICING", ROOT / "data/dim_model_pricing.csv"))
DB = Path(os.getenv("FINOPS_DB", DATA / "finops.db"))
SEED = int(os.getenv("FINOPS_SEED", "42"))
ROWS = int(os.getenv("FINOPS_ROWS", "60000"))
