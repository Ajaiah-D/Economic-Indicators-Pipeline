"""
The seven stress flags, explained: what each one measures now and where it trips.

The flags themselves are computed in dbt (int_indicator_trends.sql) and stored
in the snapshot. This module recomputes the number behind each one so the page
can show how close it is; tests check that both agree for every month.

Pure pandas, no Streamlit imports.
"""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

WATCH_AT = 4
MONTHLY_CORE = ["cpi", "unemployment_rate", "u6_rate", "housing_starts", "consumer_sentiment"]


@dataclass(frozen=True)
class Flag:
    column: str
    name: str
    trips: str
    now: str  # sentence with {value}
    fmt: str
    threshold: float
    above: bool  # trips above the threshold (True) or below it (False)


FLAGS = [
    Flag("flag_inflation_elevated", "Inflation is high", "Trips above 3%",
         "Prices are {value} higher than a year ago (3-month average)", "{:.1f}%", 3.0, True),
    Flag("flag_unemployment_rising", "Unemployment is trending up", "Trips on any rise",
         "The 3-month average moved {value} over three months", "{:+.2f} pts", 0.0, True),
    Flag("flag_housing_declining", "Home building is trending down", "Trips on any fall",
         "The 3-month average moved {value} over three months", "{:+.1f}%", 0.0, False),
    Flag("flag_sentiment_falling", "Consumer sentiment is trending down", "Trips on any fall",
         "The 3-month average moved {value} over three months", "{:+.1f} points", 0.0, False),
    Flag("flag_fed_rate_elevated", "The Fed's rate is unusually high", "Trips more than 1 point above average",
         "The rate is {value} from its 3-year average", "{:+.2f} pts", 1.0, True),
    Flag("flag_yield_curve_inverted", "The yield curve is inverted", "Trips below -0.25 pts",
         "10-year minus 3-month Treasury rates: {value}", "{:+.2f} pts", -0.25, False),
    Flag("flag_gdp_contracting", "The economy (GDP) is shrinking", "Trips below zero",
         "Latest quarterly growth, before inflation: {value}", "{:+.1f}%", 0.0, False),
]


def _bridge(s: pd.Series) -> pd.Series:
    """Fill single missing months with the midpoint of their neighbours (as dbt does)."""
    return s.fillna((s.shift(1) + s.shift(-1)) / 2)


def flag_values(df: pd.DataFrame) -> pd.DataFrame:
    """The number each flag compares with its threshold, one column per flag."""
    cpi = _bridge(df["cpi"]).rolling(3).mean()
    unemployment = _bridge(df["unemployment_rate"]).rolling(3).mean()
    housing, sentiment = df["housing_starts_3m_avg"], df["consumer_sentiment_3m_avg"]
    fed = df["fed_funds_rate"]
    return pd.DataFrame({
        "date": df["date"],
        "flag_inflation_elevated": (cpi / cpi.shift(12) - 1) * 100,
        "flag_unemployment_rising": (unemployment - unemployment.shift(3)).round(6),
        "flag_housing_declining": (housing / housing.shift(3) - 1) * 100,
        "flag_sentiment_falling": sentiment - sentiment.shift(3),
        "flag_fed_rate_elevated": fed - fed.rolling(36, min_periods=1).mean(),
        "flag_yield_curve_inverted": df["yield_spread"],
        "flag_gdp_contracting": df["gdp_mom_pct"].shift(3).ffill(),
    })


def latest_complete(df: pd.DataFrame) -> pd.Series:
    """The newest month whose monthly series have all published. Reading the raw
    last row would show a falsely calm score, because it is still half empty."""
    complete = df.dropna(subset=MONTHLY_CORE)
    return complete.iloc[-1] if not complete.empty else df.iloc[-1]


def headline(score: int, watch: bool) -> tuple[str, str]:
    """(verdict, status), status being "bad", "caution" or "good"."""
    if watch:
        return "Recession watch is on", "bad"
    if score == 3:
        return "Several warning signs, but no recession signal", "caution"
    return ("A few warning signs, but no recession signal" if score else "No warning signs right now"), "good"
