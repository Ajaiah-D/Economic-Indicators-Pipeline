"""October 2025 CPI and unemployment were never published. A missing month must
not switch stress flags off, or make a 13-month change look like a 12-month one."""
import re
from pathlib import Path

import duckdb
import pandas as pd
import pytest

from briefing import _inflation, year_over_year

MODEL = Path(__file__).resolve().parent.parent / "dbt/models/intermediate/int_indicator_trends.sql"
GAP = pd.Timestamp("2025-10-01")


def _staged(end="2026-11-01") -> pd.DataFrame:
    dates = pd.date_range("2022-01-01", end, freq="MS")
    n = range(len(dates))
    df = pd.DataFrame({
        "date": dates,
        "cpi": [300 * 1.04 ** (i / 12) for i in n],  # steady 4% inflation
        "unemployment_rate": [4.0 + 0.05 * i for i in n],  # always rising
        "u6_rate": 8.0, "gdp": 100.0, "fed_funds_rate": 4.0, "housing_starts": 1300.0,
        "consumer_sentiment": 70.0, "treasury_10y": 4.0, "treasury_3m": 3.0, "yield_spread": 1.0,
    })
    df.loc[df["date"] == GAP, ["cpi", "unemployment_rate"]] = None
    for col in ("cpi", "unemployment_rate", "u6_rate", "gdp", "fed_funds_rate", "housing_starts",
                "consumer_sentiment"):
        s = df[col].dropna()
        df[f"{col}_mom_pct"] = s.pct_change() * 100
        df[f"{col}_3m_avg"] = s.rolling(3).mean()
    return df


def _run_model(staged: pd.DataFrame) -> pd.DataFrame:
    sql = MODEL.read_text(encoding="utf-8")
    sql = re.sub(r"\{\{\s*config\(.*?\)\s*\}\}", "", sql, flags=re.DOTALL)
    sql = re.sub(r"\{\{\s*ref\('stg_fred_indicators'\)\s*\}\}", "staged", sql)
    con = duckdb.connect()
    con.register("staged", staged)
    return con.execute(sql).df().set_index("date")


def test_flags_survive_the_missing_month_and_its_anniversary():
    out = _run_model(_staged())
    assert out.loc["2023-06-01":, "flag_inflation_elevated"].all()
    assert out.loc["2023-06-01":, "flag_unemployment_rising"].all()


def test_the_published_columns_stay_empty():
    out = _run_model(_staged())
    assert pd.isna(out.loc[GAP, "cpi"]) and pd.isna(out.loc[GAP, "unemployment_rate"])


def test_a_missing_newest_month_is_not_invented():
    out = _run_model(_staged(end="2025-10-01"))
    assert not out.loc[GAP, "flag_inflation_elevated"]


def test_year_over_year_matches_dates_not_rows():
    s = _staged()[["date", "cpi"]].dropna().reset_index(drop=True)
    yoy = pd.Series(year_over_year(s["date"], s["cpi"]).to_numpy(), index=s["date"])
    assert pd.isna(yoy["2026-10-01"])
    assert yoy["2026-11-01"] == pytest.approx(4.0)


def test_briefing_does_not_report_a_false_cooling():
    item, _ = _inflation(_staged())
    assert "held at 4.0%" in item.text
    assert "Sep 2026" in item.text and "never published" in item.text
    assert item.tone == "neutral"
