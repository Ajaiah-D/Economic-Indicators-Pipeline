"""States: pick one on the map, see how it ranks, and compare it with another."""

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import charts
import data
import theme
import ui

# too small to point at on a national map, so each also gets a dot: (latitude, longitude)
DOTS = {"DC": (38.9, -77.0), "DE": (39.0, -75.5), "RI": (41.6, -71.5)}
# a wheel over the map scrolls the page instead of zooming the map
MAP_CONFIG = {**theme.PLOTLY_CONFIG, "scrollZoom": False}

METRICS = {
    "Unemployment": {
        "col": "unemployment_rate", "change": "unemployment_rate_yoy",
        "fmt": "{:.1f}%", "change_fmt": "{:+.1f} pts", "good": "down", "ends": ("lowest", "highest"), "period": "month",
        "key": "Unemployment rate", "ticks": {"ticksuffix": "%"},
        "ramp": theme.SEQ_TEAL, "diverging": False,
        "about": "Share of the workforce without a job and looking for one.",
    },
    "House prices": {
        "col": "house_price_index_yoy_pct", "change": None,
        "fmt": "{:+.1f}%", "change_fmt": "", "good": "none", "ends": ("slowest", "fastest"), "period": "quarter",
        "key": "House prices, change from a year earlier", "ticks": {"ticksuffix": "%"},
        "ramp": theme.DIVERGING, "diverging": True,
        "about": "Change in house prices from a year earlier.",
    },
    "Income": {
        "col": "per_capita_income", "change": "per_capita_income_yoy_pct",
        "fmt": "${:,.0f}", "change_fmt": "{:+.1f}%", "good": "up", "ends": ("lowest", "highest"), "period": "year",
        "key": "Income per person", "ticks": {"tickprefix": "$", "tickformat": ","},
        "ramp": theme.SEQ_PURPLE, "diverging": False,
        "about": "Personal income per resident, before tax and not adjusted for local prices.",
    },
}
DELTA_COLOR = {"up": "normal", "down": "inverse", "none": "off"}
STATE_KEY, COMPARE_KEY, MAP_KEY = "state", "compare", "state_map"


def ordinal(n: int) -> str:
    if 11 <= n % 100 <= 13:
        return f"{n}th"
    return f"{n}{ {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th') }"


def rank_phrase(value: float, values: pd.Series, ends: tuple[str, str]) -> str:
    """Counted from the nearer end: "3rd highest of 51", never "49th lowest"."""
    from_low, from_high = int((values < value).sum()) + 1, int((values > value).sum()) + 1
    rank, word = (from_low, ends[0]) if from_low < from_high else (from_high, ends[1])
    return f"{word.capitalize()} of {len(values)}" if rank == 1 else f"{ordinal(rank)} {word} of {len(values)}"


def period_label(ts: pd.Timestamp, period: str) -> str:
    if period == "year":
        return f"{ts.year}"
    return f"Q{(ts.month - 1) // 3 + 1} {ts.year}" if period == "quarter" else f"{ts:%b %Y}"


def latest_by_state(df: pd.DataFrame, col: str) -> pd.DataFrame:
    # sorted by (state, date), so the last row per state is its latest
    return df.dropna(subset=[col]).groupby("state").tail(1).reset_index(drop=True)


def us_map(latest: pd.DataFrame, spec: dict, selected: list[str]) -> go.Figure:
    t, ramp = theme.tokens(), theme.colorscale(spec["ramp"][theme.mode()])
    values = latest[spec["col"]]
    low, high = float(values.min()), float(values.max())
    if spec["diverging"]:
        high = max(abs(low), abs(high))
        low = -high
    steady = dict(marker=dict(opacity=1))  # a click must not fade the other states
    fig = go.Figure()

    def look(rows: pd.DataFrame, thin: float) -> dict:
        on = rows["state"].isin(selected)
        return dict(
            customdata=[[name, spec["fmt"].format(v), rank_phrase(v, values, spec["ends"])]
                        for name, v in zip(rows["state_name"], rows[spec["col"]])],
            hovertemplate="<b>%{customdata[0]}</b><br>%{customdata[1]}<br>%{customdata[2]}<extra></extra>",
            selected=steady, unselected=steady,
        ), dict(color=[t["INK"] if x else t["CARD"] for x in on], width=[3 if x else thin for x in on])

    # neighbours share borders, so the chosen states are drawn last to keep their outline whole
    states = latest.sort_values("state", key=lambda s: s.isin(selected), kind="stable")
    shared, outline = look(states, 0.8)
    fig.add_trace(go.Choropleth(
        locationmode="USA-states", locations=states["state"], z=states[spec["col"]], zmin=low, zmax=high,
        colorscale=ramp, marker=dict(line=outline),
        colorbar=dict(orientation="h", x=0.5, y=0, yanchor="top", len=0.9, thickness=12, outlinewidth=0, nticks=6,
                      title=dict(text=spec["key"], side="top", font=dict(color=t["INK_2"], size=13)),
                      tickfont=dict(color=t["INK_2"], size=12), **spec["ticks"]),
        **shared,
    ))
    dots = latest[latest["state"].isin(DOTS)]
    shared, outline = look(dots, 1.5)
    fig.add_trace(go.Scattergeo(
        lat=[DOTS[s][0] for s in dots["state"]], lon=[DOTS[s][1] for s in dots["state"]], mode="markers",
        marker=dict(size=12, color=dots[spec["col"]], cmin=low, cmax=high, colorscale=ramp, line=outline),
        showlegend=False, **shared,
    ))
    theme.plotly_layout(fig, height=430, hovermode="closest")
    fig.update_layout(margin=dict(l=0, r=0, t=0, b=70))
    fig.update_geos(scope="usa", bgcolor="rgba(0,0,0,0)", showland=False, showlakes=False, showframe=False,
                    showcoastlines=False,
                    lonaxis_range=[-120, -73])  # a tighter frame, so the map fills the card; wider zooms cut states off
    return fig


def _pick_from_map() -> None:
    points = st.session_state[MAP_KEY].selection.points
    if points:
        st.session_state[STATE_KEY] = points[0]["customdata"][0]


def _legend(latest: pd.DataFrame, spec: dict) -> str:
    ordered = latest.sort_values(spec["col"])
    low, high = ordered.iloc[0], ordered.iloc[-1]
    return (f"{spec['about']} Lowest: {low['state_name']} ({spec['fmt'].format(low[spec['col']])}). "
            f"Highest: {high['state_name']} ({spec['fmt'].format(high[spec['col']])}).")


def _metrics(df: pd.DataFrame, state: str) -> None:
    for name, spec in METRICS.items():
        latest = latest_by_state(df, spec["col"])
        rows = latest[latest["state_name"] == state]
        if rows.empty:
            with ui.card(f"{state}_{name}"):
                st.metric(name, "No data")
            continue
        row = rows.iloc[0]
        delta = None
        if spec["change"] and pd.notna(row[spec["change"]]):
            delta = spec["change_fmt"].format(round(row[spec["change"]], 1) or 0.0)
            if not any(c in "123456789" for c in delta):
                delta = delta.lstrip("+")  # "0.0 pts" is no change, so no sign
        label = "House prices, yearly change" if spec["diverging"] else name
        with ui.card(f"{state}_{name}", gap="small"):
            st.metric(label, ui.text(spec["fmt"].format(row[spec["col"]])), delta,
                      delta_color=DELTA_COLOR[spec["good"]], delta_description="from a year ago" if delta else None)
            rank = rank_phrase(row[spec["col"]], latest[spec["col"]], spec["ends"])
            st.caption(f"{rank}, {period_label(row['date'], spec['period'])}")


def _trends(df: pd.DataFrame, national: pd.DataFrame, names: list[str]) -> None:
    st.subheader("Over time", anchor=False)
    months = charts.range_picker("state_range", default="20Y")

    def series(name: str, col: str) -> pd.Series:
        return charts.clip(df[df["state_name"] == name].set_index("date")[col].dropna(), months)

    left, right = st.columns(2, gap="medium")
    with left:
        with st.card("Unemployment", key="card_trend_jobs"):
            us = charts.clip(national.set_index("date")["unemployment_rate"].dropna(), months)
            charts.show(charts.lines({**{n: series(n, "unemployment_rate") for n in names}, "U.S.": us},
                                     "%{y:.1f}%", muted="U.S."), "Unemployment rate over time against the U.S.")
    with right:
        with st.card("House prices, yearly change", key="card_trend_prices"):
            charts.show(charts.lines({n: series(n, "house_price_index_yoy_pct") for n in names},
                                     "%{y:+.1f}%", reference=(0.0, "No change")),
                        "Yearly change in house prices over time")


def _table(df: pd.DataFrame) -> None:
    with st.expander("All states in one table"):
        merged = latest_by_state(df, "unemployment_rate")[["state_name", "unemployment_rate"]]
        for col in ("house_price_index_yoy_pct", "per_capita_income"):
            merged = merged.merge(latest_by_state(df, col)[["state_name", col]], on="state_name", how="outer")
        st.dataframe(merged.sort_values("unemployment_rate"), hide_index=True, column_config={
            "state_name": st.column_config.TextColumn("State"),
            "unemployment_rate": st.column_config.NumberColumn("Unemployment", format="%.1f%%"),
            "house_price_index_yoy_pct": st.column_config.NumberColumn("House prices, yearly change", format="%+.1f%%"),
            "per_capita_income": st.column_config.NumberColumn("Income per person", format="$%,.0f"),
        })


def render() -> None:
    ui.header("States", "Hover over a state for its number. Click it to see more, and add a second one to compare.")
    df = data.load("state")
    if df is None:
        st.info("State data appears after the next daily refresh.")
        return
    names = sorted(df["state_name"].unique())

    with st.container(horizontal=True, vertical_alignment="bottom"):
        state = st.selectbox("State", names, index=names.index("California"), key=STATE_KEY,
                             bind="query-params", width=240)
        other = st.selectbox("Compare with", names, index=None, key=COMPARE_KEY, bind="query-params",
                             width=240, placeholder="Pick a second state")
        metric = st.segmented_control("Color the map by", list(METRICS), default="Unemployment",
                                      key="map_metric", required=True, bind="query-params")
    chosen = [state] + ([other] if other and other != state else [])
    spec = METRICS[metric]

    left, right = st.columns([5, 4], gap="large")
    with left, ui.card("map"):
        latest = latest_by_state(df, spec["col"])
        codes = latest.loc[latest["state_name"].isin(chosen), "state"].tolist()
        st.plotly_chart(us_map(latest, spec, codes), key=MAP_KEY,
                        on_select=_pick_from_map, selection_mode="points", config=MAP_CONFIG,
                        alt=f"Map of the U.S. with each state coloured by {metric.lower()}")
        st.caption(ui.text(_legend(latest, spec)))
    with right:
        for column, name in zip(st.columns(len(chosen)), chosen):
            with column:
                st.subheader(name, anchor=False)
                _metrics(df, name)

    _trends(df, data.load("economic"), chosen)
    _table(df)
