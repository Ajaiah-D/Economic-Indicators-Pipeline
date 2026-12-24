"""The charts every page draws, all through theme.plotly_layout."""

from __future__ import annotations

import re
from collections.abc import Callable

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import theme
from backtest import NBER_RECESSIONS

RANGES = {"1Y": 12, "5Y": 60, "10Y": 120, "20Y": 240, "All": None}


def clip(series: pd.Series, months: int | None) -> pd.Series:
    if months is None or series.empty:
        return series
    return series[series.index >= series.index[-1] - pd.DateOffset(months=months)]


def _legend_entry(fig: go.Figure, name: str, **look) -> None:
    """Shapes have no legend entry of their own, so add an empty trace."""
    fig.add_trace(go.Scatter(x=[None], y=[None], name=name, showlegend=True, hoverinfo="skip", **look))


def recession_bands(fig: go.Figure, start: pd.Timestamp, end: pd.Timestamp) -> None:
    ink = theme.tokens()["INK_2"]
    shown = [(pd.Timestamp(p), pd.Timestamp(t)) for p, t in NBER_RECESSIONS
             if pd.Timestamp(t) >= start and pd.Timestamp(p) <= end]
    for peak, trough in shown:
        fig.add_vrect(x0=max(peak, start), x1=min(trough, end), fillcolor=theme.rgba(ink, 0.14),
                      line_width=0, layer="below")
    if shown:
        _legend_entry(fig, "Recession", mode="markers",
                      marker=dict(symbol="square", size=12, color=theme.rgba(ink, 0.25)))


def reference_line(fig: go.Figure, value: float, label: str) -> None:
    """A dashed line, named in the legend so its label never covers the data."""
    line = dict(color=theme.tokens()["INK_2"], width=1.5, dash="6px,4px")
    fig.add_hline(y=value, line=line, layer="below")
    _legend_entry(fig, label, mode="lines", line=line)


def axis_unit(value_format: str) -> dict:
    """Axis options that print ticks in the unit of a hover format:
    "$%{y:.2f}" gives $3.50, "%{y:+.1f}%" gives 4%."""
    prefix, number, suffix = re.fullmatch(r"(.*?)%\{y(?::([^}]*))?\}(.*)", value_format).groups()
    options = dict(tickprefix=prefix, ticksuffix=suffix)
    if prefix == "$":
        options["tickformat"] = number
    elif "," in (number or ""):
        options["tickformat"] = ","
    return options


def spark(series: pd.Series, hover: str, value: Callable[[float], str], date: Callable[[pd.Timestamp], str]) -> go.Figure:
    """A card's small chart: its scale is the lowest and highest value, and the first and last date."""
    t = theme.tokens()
    low, high = float(series.min()), float(series.max())
    fig = go.Figure(go.Scatter(x=series.index, y=series.to_numpy(), mode="lines", line=dict(color=t["ACCENT"], width=2),
                               customdata=[date(d) for d in series.index],
                               hovertemplate=f"%{{customdata}}: {hover}<extra></extra>", cliponaxis=False))
    theme.plotly_layout(fig, height=120, hovermode="closest")
    fig.update_layout(margin=dict(l=0, r=4, t=8, b=22), showlegend=False, hoverdistance=40)
    pad = (high - low) * 0.08 or 1
    ticks = [low, high] if value(low) != value(high) else [high]
    fig.update_yaxes(tickvals=ticks, ticktext=[value(v) for v in ticks], range=[low - pad, high + pad], automargin=True)
    fig.update_xaxes(showticklabels=False, range=[series.index[0], series.index[-1]])
    # tick labels centre on their tick and would be cut off at both ends
    for x, anchor, day in ((0, "left", series.index[0]), (1, "right", series.index[-1])):
        fig.add_annotation(x=x, y=0, xref="paper", yref="paper", xanchor=anchor, yanchor="top", yshift=-4,
                           showarrow=False, text=date(day), font=dict(color=t["INK_2"], size=12))
    return fig


def lines(series: dict[str, pd.Series], hover: str, *, height: int = 320, slots: dict[str, int] | None = None,
          muted: str | None = None, reference: tuple[float, str] | None = None,
          date_format: str = "%b %Y") -> go.Figure:
    """One line per named series on one axis. `hover` is a d3 format with any
    prefix or suffix around %{y}; `muted` names a comparison line drawn dotted."""
    fig = go.Figure()
    drawn = {name: s for name, s in series.items() if not s.empty}
    for i, (name, s) in enumerate(drawn.items()):
        is_muted = name == muted
        color = theme.tokens()["INK_2"] if is_muted else theme.series_color((slots or {}).get(name, i))
        prefix = f"{name}: " if len(drawn) > 1 else ""
        fig.add_trace(go.Scatter(
            x=s.index, y=s.to_numpy(), name=name, mode="lines",
            line=dict(color=color, width=2, dash="dot" if is_muted else "solid"),
            hovertemplate=f"{prefix}{hover}<extra></extra>",
        ))
    theme.plotly_layout(fig, height=height)
    fig.update_layout(showlegend=True)  # Plotly hides it for a single line
    fig.update_yaxes(**axis_unit(hover))
    fig.update_xaxes(hoverformat=date_format)
    if drawn:
        recession_bands(fig, min(s.index[0] for s in drawn.values()), max(s.index[-1] for s in drawn.values()))
    if reference:
        reference_line(fig, *reference)
    return fig


def show(fig: go.Figure, alt: str, key: str | None = None) -> None:
    st.plotly_chart(fig, config=theme.PLOTLY_CONFIG, alt=alt, key=key)


def range_picker(key: str, default: str = "10Y") -> int | None:
    choice = st.segmented_control("Period", list(RANGES), default=default, key=key, required=True,
                                  label_visibility="collapsed", bind="query-params")
    return RANGES[choice]
