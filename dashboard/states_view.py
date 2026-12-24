"""
States: pick one on the map, see how it ranks, and compare it with another.

The map gives every state one equal tile. A geographic map makes DC, Rhode
Island and Delaware almost impossible to click, and lets Alaska dominate.
"""

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import charts
import data
import theme
import ui

# (column, row) of each state's tile, roughly where the state sits
TILES = {
    "AK": (0, 0), "ME": (10, 0),
    "VT": (9, 1), "NH": (10, 1),
    "WA": (0, 2), "ID": (1, 2), "MT": (2, 2), "ND": (3, 2), "MN": (4, 2), "IL": (5, 2), "WI": (6, 2),
    "MI": (7, 2), "NY": (8, 2), "RI": (9, 2), "MA": (10, 2),
    "OR": (0, 3), "NV": (1, 3), "WY": (2, 3), "SD": (3, 3), "IA": (4, 3), "IN": (5, 3), "OH": (6, 3),
    "PA": (7, 3), "NJ": (8, 3), "CT": (9, 3),
    "CA": (0, 4), "UT": (1, 4), "CO": (2, 4), "NE": (3, 4), "MO": (4, 4), "KY": (5, 4), "WV": (6, 4),
    "VA": (7, 4), "MD": (8, 4), "DE": (9, 4),
    "AZ": (1, 5), "NM": (2, 5), "KS": (3, 5), "AR": (4, 5), "TN": (5, 5), "NC": (6, 5), "SC": (7, 5), "DC": (8, 5),
    "OK": (3, 6), "LA": (4, 6), "MS": (5, 6), "AL": (6, 6), "GA": (7, 6),
    "HI": (0, 7), "TX": (3, 7), "FL": (8, 7),
}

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


def text_on(hex_color: str) -> str:
    """Near-black or white, whichever contrasts more with the fill."""
    def channel(i: int) -> float:
        c = int(hex_color[i:i + 2], 16) / 255
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    luminance = 0.2126 * channel(1) + 0.7152 * channel(3) + 0.0722 * channel(5)
    return "#0b0c0c" if (luminance + 0.05) / 0.053 >= 1.05 / (luminance + 0.05) else "#ffffff"


def blend(ramp: list[str], position: float) -> str:
    """The colour at `position` (0 to 1) along a ramp."""
    x = min(max(position, 0.0), 1.0) * (len(ramp) - 1)
    i = min(int(x), len(ramp) - 2)
    a, b = ramp[i], ramp[i + 1]
    return "#" + "".join(
        f"{round(int(a[k:k + 2], 16) + (int(b[k:k + 2], 16) - int(a[k:k + 2], 16)) * (x - i)):02x}" for k in (1, 3, 5)
    )


def tile_map(latest: pd.DataFrame, spec: dict, selected: list[str]) -> go.Figure:
    t, ramp = theme.tokens(), spec["ramp"][theme.mode()]
    values = latest[spec["col"]]
    low, high = float(values.min()), float(values.max())
    if spec["diverging"]:
        high = max(abs(low), abs(high))
        low = -high
    fills = [blend(ramp, (v - low) / ((high - low) or 1)) for v in values]
    x = [TILES[s][0] for s in latest["state"]]
    y = [TILES[s][1] for s in latest["state"]]
    steady = dict(opacity=1)  # a click must not fade the other tiles
    fig = go.Figure(go.Scatter(
        x=x, y=y, mode="markers+text",
        # invisible: the tiles are shapes, which scale with the chart, while
        # markers have a fixed pixel size and would overlap on a phone
        marker=dict(symbol="square", size=40, color="rgba(0,0,0,0)"),
        text=latest["state"], textfont=dict(size=13, color=[text_on(f) for f in fills]),
        customdata=[[name, spec["fmt"].format(v), rank_phrase(v, values, spec["ends"])]
                    for name, v in zip(latest["state_name"], values)],
        hovertemplate="<b>%{customdata[0]}</b><br>%{customdata[1]}<br>%{customdata[2]}<extra></extra>",
        selected=dict(marker=steady), unselected=dict(marker=steady), showlegend=False,
    ))
    # the colour key: an empty trace, because the tiles are shapes
    fig.add_trace(go.Scatter(x=[None], y=[None], mode="markers", showlegend=False, hoverinfo="skip", marker=dict(
        color=[low], cmin=low, cmax=high, colorscale=theme.colorscale(ramp), showscale=True,
        colorbar=dict(orientation="h", x=0.5, y=0, yanchor="top", len=0.9, thickness=12, outlinewidth=0, nticks=6,
                      title=dict(text=spec["key"], side="top", font=dict(color=t["INK_2"], size=13)),
                      tickfont=dict(color=t["INK_2"], size=12), **spec["ticks"]),
    )))
    theme.plotly_layout(fig, height=470, hovermode="closest")
    for tx, ty, fill, state in zip(x, y, fills, latest["state"]):
        on = state in selected
        fig.add_shape(type="rect", x0=tx - 0.46, x1=tx + 0.46, y0=ty - 0.46, y1=ty + 0.46, layer="below",
                      fillcolor=fill, line=dict(color=t["INK"], width=3 if on else 0))
    fig.update_layout(margin=dict(l=0, r=0, t=0, b=70))
    fig.update_xaxes(visible=False, range=[-0.55, 10.55], fixedrange=True)
    fig.update_yaxes(visible=False, showgrid=False, range=[7.6, -0.6], fixedrange=True)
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
    ui.header("States", "Click a state to see how it is doing, and add a second one to compare.")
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
        st.plotly_chart(tile_map(latest, spec, codes), key=MAP_KEY,
                        on_select=_pick_from_map, selection_mode="points", config=theme.PLOTLY_CONFIG,
                        alt=f"Tile map of the states coloured by {metric.lower()}")
        st.caption(ui.text(_legend(latest, spec)))
    with right:
        for column, name in zip(st.columns(len(chosen)), chosen):
            with column:
                st.subheader(name, anchor=False)
                _metrics(df, name)

    _trends(df, data.load("economic"), chosen)
    _table(df)
