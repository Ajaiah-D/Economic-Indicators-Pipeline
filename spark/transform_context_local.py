"""
Stacks the raw cost-of-living and jobs CSVs into one long table: one row per
(series, observation date), at each series' own frequency.

Each raw CSV holds the full history, so only the newest snapshot per series is
read: it already contains every revision.

Output: s3://<bucket>/processed/context_indicators/part-0.parquet
"""

import io
import os

import boto3
import pandas as pd
from dotenv import load_dotenv

load_dotenv()

BUCKET = os.environ["AWS_BUCKET_NAME"]
REGION = os.environ.get("AWS_REGION", "us-east-1")
RAW_PREFIX = "raw/context"
PROCESSED_KEY = "processed/context_indicators/part-0.parquet"

LABELS = [
    "core_cpi", "core_pce", "groceries_cpi", "rent_cpi", "gas_price",
    "mortgage_rate", "hourly_earnings", "payrolls", "jobless_claims", "real_gdp",
]


def s3_client():
    return boto3.client(
        "s3",
        aws_access_key_id=os.environ.get("AWS_ACCESS_KEY_ID"),
        aws_secret_access_key=os.environ.get("AWS_SECRET_ACCESS_KEY"),
        region_name=REGION,
    )


def newest_key(keys: list[str]) -> str:
    # raw/context/<label>/<ISO date>/<label>.csv, so text order is date order
    return max(keys)


def clean(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["date"] = pd.to_datetime(df["date"])
    df["value"] = pd.to_numeric(df["value"], errors="coerce")
    return (
        df.dropna(subset=["date", "value"])
        .drop_duplicates(subset=["label", "date"], keep="last")
        .sort_values(["label", "date"])
        .reset_index(drop=True)[["label", "series_id", "date", "value"]]
    )


def read_raw_label(s3, label: str) -> pd.DataFrame:
    prefix = f"{RAW_PREFIX}/{label}/"
    keys = [
        obj["Key"]
        for page in s3.get_paginator("list_objects_v2").paginate(Bucket=BUCKET, Prefix=prefix)
        for obj in page.get("Contents", [])
        if obj["Key"].endswith(".csv")
    ]
    if not keys:
        raise FileNotFoundError(f"No raw CSVs found under s3://{BUCKET}/{prefix}")
    obj = s3.get_object(Bucket=BUCKET, Key=newest_key(keys))
    return pd.read_csv(io.BytesIO(obj["Body"].read()))


def run() -> pd.DataFrame:
    s3 = s3_client()
    long = clean(pd.concat([read_raw_label(s3, label) for label in LABELS], ignore_index=True))
    buf = io.BytesIO()
    long.to_parquet(buf, engine="pyarrow", compression="snappy", index=False)
    s3.put_object(Bucket=BUCKET, Key=PROCESSED_KEY, Body=buf.getvalue())
    print(f"Wrote {len(long)} rows to s3://{BUCKET}/{PROCESSED_KEY}")
    return long


if __name__ == "__main__":
    print(run().groupby("label").size().to_string())
