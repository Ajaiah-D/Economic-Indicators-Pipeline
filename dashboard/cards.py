"""Indicator cards, and the side panel each one opens."""

from __future__ import annotations

import pandas as pd
import streamlit as st

import charts
import data
import ui
from indicators import GROUP_OF, ICONS, INDICATORS, Frames, Indicator, date_label, reading

ARROW = {1: "up", 0: "off", -1: "down"}


def coloured_change(change: str, direction: int, good: str) -> str:
    """Colour the change by whether it is good news, and leave its arrow grey."""
    if direction == 0 or good == "none":
        return change
    return f":{'green' if (direction > 0) == (good == 'up') else 'red'}[{change}]"


@st.cache_data(ttl=3600)
def all_series() -> dict[str, pd.Series]:
    frames = Frames(data.load("economic"), data.load("context"))
    return {key: ind.build(frames) for key, ind in INDICATORS.items()}


def _hover(ind: Indicator) -> str:
    """The indicator's Python format as a Plotly one: "{:+.1f}%" -> "%{y:+.1f}%"."""
    return ind.fmt.replace("{:", "%{y:")


def _details(key: str) -> None:
    ind, series = INDICATORS[key], all_series()[key]
    now = reading(ind, series)
    st.markdown(f"**{ui.text(now.value)}** in {now.as_of}" if ind.period != "week"
                else f"**{ui.text(now.value)}** on {now.as_of}")
    choice = st.segmented_control("Period", list(charts.RANGES), default="10Y", required=True,
                                  key=f"details_range_{key}", label_visibility="collapsed")
    window = charts.clip(series, charts.RANGES[choice])
    fig = charts.lines({ind.label: window}, _hover(ind), reference=ind.reference,
                       date_format="%b %d, %Y" if ind.period == "week" else "%b %Y")
    charts.show(fig, f"{ind.label} over time")
    st.markdown(f"**What it is.** {ui.text(ind.what)}")
    st.markdown(f"**How to read it.** {ui.text(ind.healthy)}")
    with st.expander("See the numbers"):
        table = window[::-1]
        st.dataframe(pd.DataFrame({
            "Date": [date_label(d, ind.period) for d in table.index],
            ind.label: [ind.fmt.format(v) for v in table],
        }), hide_index=True, height=280)


def card(key: str, prefix: str) -> None:
    ind = INDICATORS[key]
    now = reading(ind, all_series()[key])
    if now is None:
        with ui.card(f"{prefix}_{key}", height="stretch"):
            ui.chip(ICONS[key], GROUP_OF[key], f"{prefix}_{key}")
            st.metric(ind.label, "No data yet")
        return
    with ui.card(f"{prefix}_{key}", height="stretch", gap="small"):
        ui.chip(ICONS[key], GROUP_OF[key], f"{prefix}_{key}")
        st.metric(
            ind.label, ui.text(now.value),
            coloured_change(now.change, now.direction, ind.good) if now.change else None,
            delta_color="off", delta_arrow=ARROW[now.direction],
            delta_description=f"since {now.previous}",
        )
        charts.show(charts.spark(now.recent, _hover(ind), ind.fmt.format, lambda d: date_label(d, ind.period)),
                    f"{ind.label}: the last {len(now.recent)} readings", key=f"spark_{prefix}_{key}")
        with st.container(horizontal_alignment="right"):
            if st.button("History", key=f"{prefix}_{key}", type="tertiary", icon=":material/show_chart:",
                         size="small", help=f"See the history of {ind.label} and what it means"):
                # called, not used as a decorator, so the panel is titled with the indicator
                st.dialog(ind.label, position="right", width="medium")(_details)(key)


def card_grid(keys: list[str], prefix: str, min_width: int = 250) -> None:
    grid = st.grid(min_column_width=min_width)
    for key in keys:
        with grid:
            card(key, prefix)
