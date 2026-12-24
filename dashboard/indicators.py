"""
Every indicator the dashboard shows, in one registry: how to build its series,
how to print it, which direction is good, and what it means in plain words.

Pure pandas, no Streamlit imports.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

import pandas as pd

from briefing import year_over_year


@dataclass(frozen=True)
class Frames:
    national: pd.DataFrame
    context: pd.DataFrame | None


@dataclass(frozen=True)
class Indicator:
    key: str
    label: str
    build: Callable[[Frames], pd.Series]
    fmt: str  # the reading
    change_fmt: str  # its change since the previous reading
    good: str  # "up", "down" or "none": which direction is good news
    period: str  # "month", "quarter" or "week"
    what: str
    healthy: str
    reference: tuple[float, str] | None = None  # a target line on the chart


# --------------------------------------------------------------------------- #
# Series builders. Each returns values indexed by date, without gaps filled.
# --------------------------------------------------------------------------- #
def _national(frames: Frames, col: str) -> pd.Series:
    return frames.national.set_index("date")[col].dropna()


def _context(frames: Frames, label: str, col: str = "value") -> pd.Series:
    if frames.context is None:
        return pd.Series(dtype=float)
    rows = frames.context[frames.context["label"] == label]
    return rows.set_index("date")[col].dropna()


def _cpi_yoy(frames: Frames) -> pd.Series:
    s = _national(frames, "cpi")
    yoy = year_over_year(pd.Series(s.index), s.reset_index(drop=True))
    return pd.Series(yoy.to_numpy(), index=s.index).dropna()


def _real_wages(frames: Frames) -> pd.Series:
    both = pd.DataFrame({"pay": _context(frames, "hourly_earnings", "yoy_pct"), "cpi": _cpi_yoy(frames)}).dropna()
    return ((1 + both["pay"] / 100) / (1 + both["cpi"] / 100) - 1) * 100


def _real_gdp_growth(frames: Frames) -> pd.Series:
    # the headline figure: quarterly growth compounded to an annual rate
    s = _context(frames, "real_gdp")
    return (((s / s.shift(1)) ** 4 - 1) * 100).dropna()


def national(col: str) -> Callable[[Frames], pd.Series]:
    return lambda frames: _national(frames, col)


def context(label: str, col: str = "value", scale: float = 1) -> Callable[[Frames], pd.Series]:
    return lambda frames: _context(frames, label, col) * scale


FED_TARGET = (2.0, "2% goal")

_ALL = [
    Indicator("inflation", "Inflation (CPI)", _cpi_yoy, "{:.1f}%", "{:+.1f} pts", "down", "month",
              "How much more a typical basket of goods and services costs than a year ago.",
              "The Federal Reserve aims for about 2%. Above 3% trips a stress flag here.", FED_TARGET),
    Indicator("core_cpi", "Core inflation (CPI)", context("core_cpi", "yoy_pct"), "{:.1f}%", "{:+.1f} pts", "down", "month",
              "Inflation without food and energy, whose prices jump around. It shows the underlying trend better.",
              "About 2 to 2.5% is consistent with the Fed's goal.", FED_TARGET),
    Indicator("core_pce", "Core PCE inflation", context("core_pce", "yoy_pct"), "{:.1f}%", "{:+.1f} pts", "down", "month",
              "The measure of underlying inflation Federal Reserve officials watch most closely. It tracks what "
              "people actually buy, so it shifts when shoppers switch products.",
              "The Fed's 2% goal is set on the PCE price index.", FED_TARGET),
    Indicator("groceries", "Grocery prices, yearly change", context("groceries_cpi", "yoy_pct"), "{:+.1f}%", "{:+.1f} pts", "down", "month",
              "How much more food bought to eat at home costs than a year ago.",
              "Slowing inflation means prices rise more slowly, not that they fall. A fall needs a reading below zero."),
    Indicator("rent", "Rent, yearly change", context("rent_cpi", "yoy_pct"), "{:+.1f}%", "{:+.1f} pts", "down", "month",
              "How much more tenants pay than a year ago, across all leases and not only new ones.",
              "It trails advertised rents by about a year, because most leases reset once a year."),
    Indicator("gas", "Gas price", context("gas_price"), "${:.2f}", "{:+.2f}", "down", "week",
              "The average U.S. price of a gallon of regular gas, surveyed every Monday.",
              "It follows crude oil and the seasons, so short moves say little about the wider economy."),
    Indicator("real_wages", "Pay after inflation", _real_wages, "{:+.1f}%", "{:+.1f} pts", "up", "month",
              "Growth in average hourly pay over the past year, minus the rise in prices.",
              "Above zero, the average paycheck buys more than it did a year ago. Below zero, it buys less.",
              (0.0, "Pay keeps up with prices")),
    Indicator("payrolls", "Jobs added", lambda f: _context(f, "payrolls").diff().dropna(), "{:+,.0f}K", "{:+,.0f}K", "up", "month",
              "The change in the number of jobs, in thousands: the headline of the monthly jobs report.",
              "How many are needed to keep unemployment steady depends on how fast the workforce grows. "
              "First reports are often revised a lot; see the Data revisions page."),
    Indicator("unemployment_rate", "Unemployment", national("unemployment_rate"), "{:.1f}%", "{:+.1f} pts", "down", "month",
              "The share of people in the workforce who have no job and are looking for one (U-3).",
              "Roughly 3.5 to 4.5% is usually considered healthy. The direction matters more than the level: "
              "a clear rise from a recent low has often come with a recession."),
    Indicator("u6_rate", "Broader unemployment (U-6)", national("u6_rate"), "{:.1f}%", "{:+.1f} pts", "down", "month",
              "Unemployment plus people who have given up looking and part-timers who want full-time work.",
              "Always higher than the headline rate. Watch the gap: if it widens, hidden slack is growing."),
    Indicator("jobless_claims", "New jobless claims", context("jobless_claims", scale=0.001), "{:,.0f}K", "{:+,.0f}K", "down", "week",
              "How many people filed for unemployment benefits for the first time that week, in thousands.",
              "One of the earliest signs of layoffs. A single week is noisy, so look for a climb over a month or more."),
    Indicator("mortgage_rate", "30-year mortgage rate", context("mortgage_rate"), "{:.2f}%", "{:+.2f} pts", "down", "week",
              "The average rate on a new 30-year fixed home loan, from Freddie Mac's weekly survey.",
              "It moves with the 10-year Treasury yield more than with the Fed's own rate."),
    Indicator("fed_funds_rate", "Fed interest rate", national("fed_funds_rate"), "{:.2f}%", "{:+.2f} pts", "none", "month",
              "The overnight rate between banks, which the Federal Reserve steers. It feeds into card, car and business loans.",
              "Higher rates cool inflation but slow the economy, so neither direction is simply good."),
    Indicator("treasury_10y", "10-year Treasury yield", national("treasury_10y"), "{:.2f}%", "{:+.2f} pts", "none", "month",
              "What the U.S. government pays to borrow for ten years. It anchors mortgages and other long loans.",
              "It rises when investors expect stronger growth, more inflation or more government borrowing."),
    Indicator("yield_spread", "Yield curve (10Y minus 3M)", national("yield_spread"), "{:+.2f} pts", "{:+.2f} pts", "up", "month",
              "The gap between long and short Treasury rates.",
              "Normally positive. A negative (inverted) curve has come before most U.S. recessions, "
              "sometimes by more than a year.", (0.0, "Inverted below zero")),
    Indicator("housing_starts", "Homes started", national("housing_starts"), "{:,.0f}K", "{:+,.0f}K", "up", "month",
              "New homes on which construction began, in thousands, at a yearly pace.",
              "Building reacts early to interest rates, so a long slide can lead the wider economy down."),
    Indicator("real_gdp", "Economic growth (real GDP)", _real_gdp_growth, "{:+.1f}%", "{:+.1f} pts", "up", "quarter",
              "How fast the economy grew after inflation, as an annual rate.",
              "About 2% is typical. Below zero, the economy shrank that quarter.", (0.0, "Shrinking below zero")),
    Indicator("consumer_sentiment", "Consumer sentiment", national("consumer_sentiment"), "{:.1f}", "{:+.1f}", "up", "month",
              "How households feel about their finances and the economy, from the University of Michigan survey.",
              "The scale is set so that 1966 equals 100. It tracks mood, which can part ways with spending."),
]
INDICATORS: dict[str, Indicator] = {i.key: i for i in _ALL}

TODAY = ["inflation", "real_wages", "unemployment_rate", "payrolls",
         "mortgage_rate", "gas", "real_gdp", "consumer_sentiment"]
GROUPS = {
    "Prices": ["inflation", "core_cpi", "core_pce", "groceries", "rent", "gas"],
    "Jobs and pay": ["real_wages", "payrolls", "unemployment_rate", "u6_rate", "jobless_claims"],
    "Borrowing and housing": ["mortgage_rate", "fed_funds_rate", "treasury_10y", "yield_spread", "housing_starts"],
    "Growth and mood": ["real_gdp", "consumer_sentiment"],
}

ICONS = {
    "inflation": ":material/trending_up:",
    "core_cpi": ":material/filter_alt:",
    "core_pce": ":material/receipt_long:",
    "groceries": ":material/grocery:",
    "rent": ":material/apartment:",
    "gas": ":material/local_gas_station:",
    "real_wages": ":material/payments:",
    "payrolls": ":material/work:",
    "unemployment_rate": ":material/person_search:",
    "u6_rate": ":material/groups:",
    "jobless_claims": ":material/description:",
    "mortgage_rate": ":material/home:",
    "fed_funds_rate": ":material/account_balance:",
    "treasury_10y": ":material/request_quote:",
    "yield_spread": ":material/stacked_line_chart:",
    "housing_starts": ":material/construction:",
    "real_gdp": ":material/monitoring:",
    "consumer_sentiment": ":material/mood:",
}
GROUP_OF = {key: group for group, keys in GROUPS.items() for key in keys}


def date_label(ts: pd.Timestamp, period: str) -> str:
    if period == "quarter":
        return f"Q{(ts.month - 1) // 3 + 1} {ts.year}"
    return f"{ts:%b} {ts.day}, {ts.year}" if period == "week" else f"{ts:%b %Y}"


@dataclass(frozen=True)
class Reading:
    value: str
    change: str | None
    direction: int  # sign of the change as displayed: -1, 0 or 1
    as_of: str
    previous: str  # the date the change is measured from
    recent: pd.Series  # for the small chart on the card


def reading(ind: Indicator, series: pd.Series, points: int = 24) -> Reading | None:
    if series.empty:
        return None
    value = ind.fmt.format(series.iloc[-1])
    recent = series.tail(points)
    as_of = date_label(series.index[-1], ind.period)
    if len(series) < 2:
        return Reading(value, None, 0, as_of, "", recent)
    diff = float(series.iloc[-1] - series.iloc[-2])
    change = ind.change_fmt.format(diff)
    # a change that prints as zero counts as no change, so "+0.0" is never coloured
    if not any(c in "123456789" for c in change):
        change, diff = change.replace("+", "").replace("-", ""), 0.0
    return Reading(value, change, (diff > 0) - (diff < 0), as_of,
                   date_label(series.index[-2], ind.period), recent)


def monthly_payment(principal: float, annual_rate_pct: float, years: int = 30) -> float:
    """Principal and interest on a fixed-rate loan."""
    r, n = annual_rate_pct / 1200, years * 12
    return principal / n if r == 0 else principal * r / (1 - (1 + r) ** -n)
