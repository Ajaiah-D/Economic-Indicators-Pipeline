"""
Cost-of-living and jobs ingestion: the series behind the dashboard's
"Cost of living & jobs" page.

Kept apart from fetch_fred.py on purpose. Those nine series join into one
monthly table that the recession signal reads by row position; these run
weekly, monthly and quarterly, so they stay in a long table of their own and
cannot shift the signal's lags.
"""

import io
import json
import logging
import os
import sys
from datetime import date, datetime, timezone

import boto3
import pandas as pd
from botocore.exceptions import ClientError
from dotenv import load_dotenv
from fredapi import Fred

try:
    from fred_retry import call_with_retry
except ImportError:  # imported as ingestion.fetch_* (the Airflow DAG)
    from ingestion.fred_retry import call_with_retry

load_dotenv()

logging.basicConfig(level=logging.INFO, format="%(asctime)s  %(levelname)s  %(message)s")
logger = logging.getLogger(__name__)

CONTEXT_INDICATORS = {
    "CPILFESL": "core_cpi",
    "PCEPILFE": "core_pce",
    "CUSR0000SAF11": "groceries_cpi",
    "CUSR0000SEHA": "rent_cpi",
    "GASREGW": "gas_price",
    "MORTGAGE30US": "mortgage_rate",
    "CES0500000003": "hourly_earnings",
    "PAYEMS": "payrolls",
    "ICSA": "jobless_claims",
    "GDPC1": "real_gdp",
}


def _fred_client() -> Fred:
    return Fred(api_key=os.environ["FRED_API_KEY"])


def _s3_client():
    return boto3.client(
        "s3",
        aws_access_key_id=os.environ["AWS_ACCESS_KEY_ID"],
        aws_secret_access_key=os.environ["AWS_SECRET_ACCESS_KEY"],
        region_name=os.environ.get("AWS_REGION", "us-east-1"),
    )


def fetch_context(fred: Fred, series_id: str, label: str) -> pd.DataFrame:
    data = call_with_retry(fred.get_series, series_id)
    df = data.rename_axis("date").reset_index(name="value")
    df["date"] = pd.to_datetime(df["date"]).dt.date.astype(str)
    df["value"] = pd.to_numeric(df["value"], errors="coerce")
    logger.info("Fetched %d rows for %s (%s)", len(df), series_id, label)
    return df.assign(series_id=series_id, label=label)


def upload_to_s3(df: pd.DataFrame, label: str, run_date: date) -> str:
    key = f"raw/context/{label}/{run_date.isoformat()}/{label}.csv"
    bucket = os.environ["AWS_BUCKET_NAME"]
    buf = io.StringIO()
    df.to_csv(buf, index=False)
    try:
        _s3_client().put_object(Bucket=bucket, Key=key, Body=buf.getvalue())
        logger.info("Uploaded s3://%s/%s", bucket, key)
    except ClientError as exc:
        logger.error("S3 upload failed for %s: %s", label, exc)
        raise
    return key


def run_all(run_date: date | None = None) -> tuple[list[dict], list[dict]]:
    if run_date is None:
        run_date = datetime.now(timezone.utc).date()
    fred = _fred_client()
    results, errors = [], []
    for series_id, label in CONTEXT_INDICATORS.items():
        try:
            df = fetch_context(fred, series_id, label)
            key = upload_to_s3(df, label, run_date)
            results.append({"series_id": series_id, "label": label, "rows": len(df),
                            "s3_key": key, "run_date": run_date.isoformat()})
        except Exception as exc:
            logger.error("Failed to process %s: %s", series_id, exc)
            errors.append({"series_id": series_id, "error": str(exc)})

    logger.info("Run complete -- %d succeeded, %d failed", len(results), len(errors))
    print(json.dumps({"successes": results, "failures": errors}, indent=2))
    return results, errors


def main() -> int:
    _, failures = run_all()
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
