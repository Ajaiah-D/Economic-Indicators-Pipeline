"""
Data-revisions page: what did we know, and when did we know it?

Economic data is not fixed history -- first prints get revised for years,
and the revisions are sometimes bigger than the story. Two views built on
ALFRED vintage data (every value each series ever published):

1. GDP growth as first reported vs as we know it now, computed within
   vintages (each growth rate uses only values published at that moment,
   so benchmark rebasings of the GDP *level* can't contaminate it).
2. A time machine: pick a moment, see a series exactly as it looked then
   against what we now know was actually happening.
"""

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import charts
import data
import theme
import ui
from theme import plotly_layout, rgba

# palette slots (theme.SERIES): first prints and "known then" are slot 0,
# today's estimate slot 1; "known now" is secondary ink, dotted
FIRST_SLOT = 0
LATEST_SLOT = 1

# ALFRED's vintage archive only reaches back to late 1991. For older
# observations the earliest archived value is just some early-90s vintage,
# not the number originally published, so a row only counts as having a
# genuine "first print" when its first archived release lands within a
# normal publication lag of the observation period itself.
MAX_FIRST_PRINT_LAG_DAYS = 200

TIME_MACHINE_SERIES = {
    "Unemployment rate": {"label": "unemployment_rate", "fmt": "{:.1f}%", "mode": "level",
                          "unit": ""},
    "Housing starts": {"label": "housing_starts", "fmt": "{:,.0f}K", "mode": "level",
                       "unit": "thousands of units, annualized"},
    "Jobs added each month": {"label": "nonfarm_payrolls", "fmt": "{:+,.0f}K",
                                         "mode": "diff", "unit": "thousands of jobs"},
}

MOMENTS = {
    "Dot-com bust (Mar 2001)": pd.Timestamp("2001-03-15"),
    "Financial crisis (Sep 2008)": pd.Timestamp("2008-09-15"),
    "Covid (Apr 2020)": pd.Timestamp("2020-04-15"),
    "Custom date": None,
}

@st.cache_data(ttl=3600)
def first_vs_latest(label: str, mode: str) -> pd.DataFrame:
    """Per observation: the change vs the previous period as first printed
    vs as currently estimated. mode "pct" gives % change (GDP growth),
    "diff" gives the absolute change (payroll gains).

    Each first-print change compares the first-released value against the
    previous period's value *as it stood on that same release date*, so
    both sides come from one vintage and level rebasings cancel out.
    """
    v = data.load("vintage")
    g = v[v["label"] == label].sort_values(["date", "release_date"])
    dates = sorted(g["date"].unique())
    by_date = {d: sub for d, sub in g.groupby("date")}

    rows = []
    for i, d in enumerate(dates):
        if i == 0:
            continue
        sub = by_date[d]
        first_release = sub["release_date"].iloc[0]
        first_value = sub["value"].iloc[0]
        latest_value = sub["value"].iloc[-1]

        prev = by_date[dates[i - 1]]
        prev_asof = prev[prev["release_date"] <= first_release]
        if prev_asof.empty or (first_release - d).days > MAX_FIRST_PRINT_LAG_DAYS:
            continue
        prev_first = prev_asof["value"].iloc[-1]
        prev_latest = prev["value"].iloc[-1]

        if mode == "pct":
            first = (first_value / prev_first - 1) * 100
            latest = (latest_value / prev_latest - 1) * 100
        else:
            first = first_value - prev_first
            latest = latest_value - prev_latest
        rows.append({
            "date": d,
            "first_release": first_release,
            "first_growth": first,
            "latest_growth": latest,
        })
    df = pd.DataFrame(rows)
    if df.empty:
        return df
    df["revision_pp"] = df["latest_growth"] - df["first_growth"]
    df["sign_flip"] = (df["first_growth"] * df["latest_growth"]) < 0
    return df


def gdp_growth_revisions() -> pd.DataFrame:
    return first_vs_latest("gdp", "pct")


def _quarter(ts: pd.Timestamp) -> str:
    return f"Q{(ts.month - 1) // 3 + 1} {ts.year}"


def as_of_series(v: pd.DataFrame, label: str, cutoff: pd.Timestamp) -> pd.Series:
    """The series exactly as it was published on `cutoff`."""
    s = v[(v["label"] == label) & (v["release_date"] <= cutoff) & (v["date"] <= cutoff)]
    s = s.sort_values(["date", "release_date"])
    return s.groupby("date")["value"].last()


def latest_series(v: pd.DataFrame, label: str, cutoff: pd.Timestamp) -> pd.Series:
    """The same period as we understand it today."""
    s = v[(v["label"] == label) & (v["date"] <= cutoff)].sort_values(["date", "release_date"])
    return s.groupby("date")["value"].last()


# --------------------------------------------------------------------------- #
# Sections
# --------------------------------------------------------------------------- #
def revision_facts(rev: pd.DataFrame) -> list[tuple[str, str, str]]:
    """(label, value, note) for the three headline numbers."""
    worst = rev.loc[rev["revision_pp"].abs().idxmax()]
    return [
        ("Quarters that changed sign", f"{int(rev['sign_flip'].sum())} of {len(rev)}",
         "Reported as growth but really a decline, or the reverse"),
        ("Largest correction", f"{worst['revision_pp']:+.1f} pts", f"To growth in {_quarter(worst['date'])}"),
        ("Typical correction", f"{rev['revision_pp'].abs().mean():.2f} pts",
         "Average change in quarterly growth since the first report"),
    ]


def _revision_chart(rev: pd.DataFrame, labeler, value_hover: str, key: str,
                    y_range: tuple[float, float] | None = None) -> None:
    t = theme.tokens()
    fig = go.Figure()
    fig.add_trace(go.Bar(
        x=rev["date"], y=rev["latest_growth"], name="Today's figure",
        marker_color=rgba(theme.series_color(LATEST_SLOT), 0.55), marker_line_width=0,
        customdata=[labeler(d) for d in rev["date"]],
        hovertemplate="%{customdata}<br>Today: " + value_hover + "<extra></extra>",
    ))
    flip = rev[rev["sign_flip"]]
    normal = rev[~rev["sign_flip"]]
    fig.add_trace(go.Scatter(
        x=normal["date"], y=normal["first_growth"], name="First report", mode="markers",
        marker=dict(color=theme.series_color(FIRST_SLOT), size=5),
        customdata=[labeler(d) for d in normal["date"]],
        hovertemplate="%{customdata}<br>First report: " + value_hover + "<extra></extra>",
    ))
    if not flip.empty:
        fig.add_trace(go.Scatter(
            x=flip["date"], y=flip["first_growth"], name="First report (sign later changed)",
            mode="markers",
            marker=dict(color=theme.series_color(FIRST_SLOT), size=7,
                        line=dict(color=t["BAD"], width=2)),
            customdata=[labeler(d) for d in flip["date"]],
            hovertemplate="%{customdata}<br>First report: " + value_hover + " (sign later changed)<extra></extra>",
        ))
    charts.recession_bands(fig, rev["date"].min(), rev["date"].max())
    fig.add_hline(y=0, line_color=t["INK_2"], line_width=1)
    fig = plotly_layout(fig, height=380)
    fig.update_layout(bargap=0.35)
    fig.update_yaxes(**charts.axis_unit(value_hover))
    if y_range is not None:
        fig.update_yaxes(range=list(y_range))
    with ui.card(key):
        charts.show(fig, "First reports against today's figures", key=key)


def first_print_section(rev_gdp: pd.DataFrame) -> None:
    st.subheader("First reports against today's figures", anchor=False)
    grid = st.grid(min_column_width=300)
    for label, value, note in revision_facts(rev_gdp):
        with grid, ui.card(f"fact_{label}", height="stretch", gap="small"):
            st.metric(label, value)
            st.caption(note)
    tab_gdp, tab_pay = st.tabs(["GDP growth", "Jobs added"])

    with tab_gdp:
        st.caption(
            "Quarterly growth in GDP, before inflation. Bars are today's figure; dots are what was first reported. "
            "A red ring marks a quarter whose growth later changed sign."
        )
        _revision_chart(rev_gdp, _quarter, "%{y:+.1f}%", key="rev_gdp")

    with tab_pay:
        rev_pay = first_vs_latest("nonfarm_payrolls", "diff")
        if rev_pay.empty:
            st.info("No payroll vintage data available yet.")
            return
        avg_miss = rev_pay["revision_pp"].abs().mean()
        flips = int(rev_pay["sign_flip"].sum())
        st.caption(
            f"Jobs added each month, in thousands, over the last 12 years. Across {len(rev_pay)} months, later "
            f"corrections moved the first report by {avg_miss:,.0f}K jobs on average, and {flips} months changed "
            f"from gains to losses or the reverse. The Covid swing in spring 2020, about 20 million jobs each way, "
            f"runs off the chart so that ordinary months stay readable."
        )
        window = rev_pay[rev_pay["date"] >= rev_pay["date"].max() - pd.DateOffset(years=12)]
        # y-range from the typical spread, not the Covid outlier
        bound = float(window[["first_growth", "latest_growth"]].abs().quantile(0.98).max()) * 1.35
        _revision_chart(window, lambda d: f"{pd.Timestamp(d):%b %Y}", "%{y:+,.0f}K", key="rev_pay",
                        y_range=(-bound, bound))


def time_machine(v: pd.DataFrame) -> None:
    st.subheader("Time machine", anchor=False)
    st.markdown(
        "Go back to a date and see the economy as people saw it that day. The solid line is what had been "
        "published by then. The dotted line is what we know now.", width=760,
    )

    with st.container(horizontal=True, vertical_alignment="bottom"):
        moment = st.segmented_control(
            "Go back to", options=list(MOMENTS), default="Financial crisis (Sep 2008)",
            key="moment", required=True, bind="query-params",
        )
        series_name = st.selectbox("Look at", list(TIME_MACHINE_SERIES), key="series",
                                   bind="query-params", width=280)

    if moment == "Custom date":
        max_d = v["release_date"].max().to_pydatetime()
        cutoff = pd.Timestamp(st.slider(
            "As-of date",
            min_value=pd.Timestamp("1995-01-01").to_pydatetime(),
            max_value=max_d,
            value=pd.Timestamp("2008-09-15").to_pydatetime(),
            format="MMM YYYY",
            key="as_of",
        ))
    else:
        cutoff = MOMENTS[moment]

    spec = TIME_MACHINE_SERIES[series_name]
    then = as_of_series(v, spec["label"], cutoff)
    now = latest_series(v, spec["label"], cutoff)
    if spec["mode"] == "diff":
        then, now = then.diff(), now.diff()

    window_start = cutoff - pd.DateOffset(years=4)
    then = then[then.index >= window_start]
    now = now[now.index >= window_start]

    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=then.index, y=then.values, name=f"As known on {cutoff:%b %d, %Y}",
        line=dict(color=theme.series_color(FIRST_SLOT), width=2.2),
        hovertemplate="Known then: %{y:,.1f}<extra></extra>",
    ))
    fig.add_trace(go.Scatter(
        x=now.index, y=now.values, name="As we know it now",
        line=dict(color=theme.tokens()["INK_2"], width=2, dash="dot"),
        hovertemplate="Known now: %{y:,.1f}<extra></extra>",
    ))
    charts.recession_bands(fig, window_start, cutoff)
    fig = plotly_layout(fig, height=360)
    fig.update_yaxes(**charts.axis_unit(spec["fmt"].replace("{:", "%{y:")))
    with ui.card("machine"):
        charts.show(fig, f"{series_name} as known then and as known now")

    # the biggest then-vs-now gaps inside the window, as a small table
    joined = pd.DataFrame({"then": then, "now": now}).dropna()
    if not joined.empty:
        joined["gap"] = joined["now"] - joined["then"]
        top = joined.reindex(joined["gap"].abs().sort_values(ascending=False).index).head(5)
        unit_bit = f" ({spec['unit']})" if spec["unit"] else ""
        st.caption(f"The biggest gaps between what was known then and now, in this window{unit_bit}:")
        display = pd.DataFrame({
            "Month": [f"{d:%b %Y}" for d in top.index],
            "Reported at the time": [spec["fmt"].format(v) for v in top["then"]],
            "Known now": [spec["fmt"].format(v) for v in top["now"]],
            "Gap": [f"{v:+,.1f}" for v in top["gap"]],
        })
        st.dataframe(display, width="stretch", hide_index=True)


def explainer() -> None:
    with st.expander("Why do the numbers change?"):
        st.markdown(
            """
            Agencies publish early so the numbers are useful, then correct them as fuller records
            arrive: late survey replies, tax records, and yearly checks against near-complete counts.
            The first GDP report fills many gaps with projections, and the first jobs report uses only
            the survey replies that came in on time.

            So **the economy you read about in real time is a draft.** Early 2008 reports showed an
            economy that was still growing.

            Past versions of the data come from [ALFRED](https://alfred.stlouisfed.org/), the
            St. Louis Fed's archive.
            """
        )


def render() -> None:
    ui.header(
        "Data revisions",
        "The first report on the economy is a draft, corrected for years afterwards. "
        "This page compares what was reported at the time with what we know now.",
    )
    v = data.load("vintage")
    if v is None:
        st.info("Past versions of the data appear after the next daily refresh.")
        return
    time_machine(v)
    rev = gdp_growth_revisions()
    if not rev.empty:
        first_print_section(rev)
    explainer()
