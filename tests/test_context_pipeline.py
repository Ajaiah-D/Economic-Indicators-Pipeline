"""The cost-of-living and jobs series, offline."""
import re
import sys
from pathlib import Path

import duckdb
import pandas as pd
import pytest

import fetch_fred_context

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "spark"))
import transform_context_local as transform  # noqa: E402


def test_transform_reads_every_ingested_series():
    assert transform.LABELS == list(fetch_fred_context.CONTEXT_INDICATORS.values())


def test_exits_1_when_one_series_fails(monkeypatch):
    def fake_fetch(fred, series_id, label):
        if series_id == "ICSA":
            raise RuntimeError("timeout")
        return pd.DataFrame({"date": ["2026-01-01"], "value": [1.0]})

    monkeypatch.setattr(fetch_fred_context, "_fred_client", lambda: object())
    monkeypatch.setattr(fetch_fred_context, "fetch_context", fake_fetch)
    monkeypatch.setattr(fetch_fred_context, "upload_to_s3", lambda df, label, run_date: "k")
    assert fetch_fred_context.main() == 1


def test_newest_snapshot_wins():
    keys = ["raw/context/a/2026-12-01/a.csv", "raw/context/a/2027-01-02/a.csv"]
    assert transform.newest_key(keys) == keys[1]


def test_clean_drops_blanks():
    raw = pd.DataFrame({"label": "a", "series_id": "A", "date": ["2026-02-01", "2026-01-01"], "value": [None, "2"]})
    assert transform.clean(raw)["value"].tolist() == [2.0]


def test_mart_compares_with_the_same_date_a_year_earlier():
    sql = (ROOT / "dbt/models/marts/context_dashboard.sql").read_text(encoding="utf-8")
    sql = re.sub(r"\{\{\s*config\(.*?\)\s*\}\}", "", sql, flags=re.DOTALL)
    sql = re.sub(r"\{\{\s*ref\('stg_context_indicators'\)\s*\}\}", "staged", sql)
    staged = pd.DataFrame([
        ("m", "2025-09-01", 100.0), ("m", "2025-11-01", 110.0),  # October never published
        ("m", "2026-10-01", 120.0), ("m", "2026-11-01", 121.0),
        ("w", "2025-12-18", 200.0), ("w", "2026-12-24", 210.0),  # weekly, off by days
    ], columns=["label", "date", "value"]).assign(series_id="X")
    staged["date"] = pd.to_datetime(staged["date"]).dt.date
    con = duckdb.connect()
    con.register("staged", staged)
    out = con.execute(sql).df().set_index(["label", "date"])["yoy_pct"]
    assert pd.isna(out[("m", pd.Timestamp("2026-10-01"))])
    assert out[("m", pd.Timestamp("2026-11-01"))] == pytest.approx(10.0)
    assert out[("w", pd.Timestamp("2026-12-24"))] == pytest.approx(5.0)
