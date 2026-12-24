"""Loads the snapshots the daily refresh commits to data/."""

from __future__ import annotations

import io
import json
import os
from datetime import datetime
from pathlib import Path

import pandas as pd
import streamlit as st

REPO_ROOT = Path(__file__).parent.parent
DATA_DIR = REPO_ROOT / "data"

# where each table lives in S3, for running without the committed snapshots
S3_KEYS = {
    "state": "processed/state_indicators/part-0.parquet",
    "vintage": "processed/fred_vintages/part-0.parquet",
}


def _from_s3(key: str) -> pd.DataFrame | None:
    bucket = os.environ.get("AWS_BUCKET_NAME")
    if not bucket:
        return None
    import boto3

    obj = boto3.client("s3", region_name=os.environ.get("AWS_REGION", "us-east-1")).get_object(Bucket=bucket, Key=key)
    return pd.read_parquet(io.BytesIO(obj["Body"].read()))


@st.cache_data(ttl=3600, show_spinner="Loading data...")
def load(name: str) -> pd.DataFrame | None:
    """`name` is economic, state, vintage or context. None if there is no data."""
    path = DATA_DIR / f"{name}_dashboard.parquet"
    if path.exists():
        df = pd.read_parquet(path)
    elif name in S3_KEYS:
        df = _from_s3(S3_KEYS[name])
    else:
        df = None
    if df is None or df.empty:
        return None
    for col in ("date", "release_date"):
        if col in df.columns:
            df[col] = pd.to_datetime(df[col])
    keys = [c for c in ("label", "state", "date", "release_date") if c in df.columns]
    return df.sort_values(keys).reset_index(drop=True)


@st.cache_data(ttl=3600)
def last_changed() -> str:
    """The day the data last changed, e.g. "Dec 23, 2026"; "" if unknown."""
    try:
        stamp = json.loads((DATA_DIR / "last_updated.json").read_text())["last_updated_utc"]
        return datetime.fromisoformat(stamp.replace("Z", "+00:00")).strftime("%b %d, %Y")
    except (OSError, ValueError, KeyError):
        return ""
