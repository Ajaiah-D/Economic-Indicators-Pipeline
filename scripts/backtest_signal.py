"""
Prints the recession-watch backtest for the committed national snapshot. The
logic and its definitions live in dashboard/backtest.py, which the
"Recession risk" page also uses, so the site and this script cannot disagree.

Run: python scripts/backtest_signal.py
"""

import json
import sys
from pathlib import Path

import pandas as pd

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "dashboard"))

from backtest import NBER_RECESSIONS, backtest  # noqa: E402, F401

SNAPSHOT = REPO_ROOT / "data" / "economic_dashboard.parquet"

if __name__ == "__main__":
    print(json.dumps(backtest(pd.read_parquet(SNAPSHOT)), indent=2))
