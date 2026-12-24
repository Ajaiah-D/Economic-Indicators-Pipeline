"""
Design tokens, theme selection, chart palettes and chart helpers for every
dashboard page.

LIGHT and DARK mirror the [theme.light] / [theme.dark] tables in
.streamlit/config.toml; tests/test_theme.py fails if they drift. tokens()
picks one set per script run from st.context.theme.type. Streamlit's own
elements follow a theme switch at once; Plotly figures use tokens() and
follow it on the next rerun (Streamlit only reports the theme with a rerun).
"""

from __future__ import annotations

import plotly.graph_objects as go
import streamlit as st

FONT = '"Source Sans", "Source Sans Pro", sans-serif'  # what Streamlit's "sans-serif" resolves to

# PAGE is the tint behind everything, painted by ui.styles(). Streamlit's own
# background is CARD, because tables and sparklines paint themselves with it.
# SURFACE fills inputs. CAUTION is the amber middle step, always next to its text label.
LIGHT = {
    "PAGE": "#eef3f9",
    "CARD": "#ffffff",
    "SURFACE": "#ffffff",
    "HEADING": "#2e3f52",
    "INK": "#0b0c0c",
    "INK_2": "#505a5f",
    "BORDER": "#cdd9e6",
    "ACCENT": "#2b5f8a",
    "GOOD": "#00703c",
    "BAD": "#c2361f",
    "NEUTRAL": "#505a5f",
    "CAUTION": "#8a5a00",
}
DARK = {
    "PAGE": "#0e1723",
    "CARD": "#182434",
    "SURFACE": "#1f2e41",
    "HEADING": "#eef1f4",
    "INK": "#eef1f4",
    "INK_2": "#a8b3bf",
    "BORDER": "#33455a",
    "ACCENT": "#9fc1e0",
    "GOOD": "#5cc98f",
    "BAD": "#ff8a78",
    "NEUTRAL": "#a8b3bf",
    "CAUTION": "#e0a43a",
}


def _theme_type() -> str | None:
    """"light" or "dark" as the browser last reported it. None (or "") before
    it has reported, outside a script run, and under AppTest."""
    return st.context.theme.type


def mode() -> str:
    return "dark" if _theme_type() == "dark" else "light"


def tokens(theme_mode: str | None = None) -> dict[str, str]:
    return DARK if (theme_mode or mode()) == "dark" else LIGHT


# --------------------------------------------------------------------------- #
# Chart palettes, one list per mode. Validated with the dataviz skill's
# validate_palette.js against each mode's PAGE and CARD (civic-ui plan,
# Task 3); re-run it after changing any hex.
#   light vs #eef3f9 and #ffffff: all PASS; worst adjacent CVD dE 18.1
#     (#009b9f/#7a6100, deutan), normal-vision dE 20.8, all >= 3:1
#   dark vs #0e1723 and #182434: all PASS; worst adjacent CVD dE 16.7
#     (#5e8fed/#b3487e, deutan), normal-vision dE 20.9, all >= 3:1
#   every sequential ramp and diverging arm: --ordinal ALL CHECKS PASS on
#     CARD. The light teal ramp misses 2:1 on PAGE, so the map sits on a card.
# Series never reuse GOOD/BAD (OKLab dE >= 12 from both, in either mode);
# no slot is a pure blue. Pages take slots in order.
# --------------------------------------------------------------------------- #
SERIES = {
    # 0 violet, 1 ochre, 2 plum, 3 olive, 4 magenta, 5 slate blue, 6 dark gold, 7 teal
    "light": ["#654db6", "#b27a00", "#8e3b94", "#7f9200", "#a2316d", "#4e82e5", "#7a6100", "#009b9f"],
    "dark": ["#7561c5", "#c18500", "#9f51a4", "#8b9e0f", "#b3487e", "#5e8fed", "#8d7200", "#00a8ad"],
}

# Sequential ramps (choropleth magnitude), low -> high. In dark mode the
# anchor flips: low values sit near the dark surface, high values are light.
SEQ_TEAL = {
    "light": ["#26c0cf", "#009fac", "#007e89", "#005e66", "#004148"],
    "dark": ["#00646d", "#00818c", "#009fac", "#3abbc8", "#5ed9e6"],
}
SEQ_PURPLE = {
    "light": ["#bf93f1", "#a074d0", "#8256af", "#65398f", "#491a70"],
    "dark": ["#694191", "#835bae", "#9f76cb", "#bb92e9", "#d5b2fe"],
}
# Diverging (polarity): ochre arm for negative, neutral grey midpoint, slate
# arm for positive; both arms recede toward the midpoint.
DIVERGING = {
    "light": ["#875800", "#b37903", "#da9e3f", "#eef0f2", "#73b0ee", "#4984bf", "#1d5b92"],
    "dark": ["#d79f4c", "#b07a20", "#875800", "#2a333d", "#32669a", "#558ac0", "#79b0e8"],
}

# The header band is the same navy in both modes, so it never lags a switch.
BAND = {"fill": "#12355b", "ink": "#ffffff", "menu": "#0c2745", "menu_ink": "#d5e3f2"}
# Icon chips on the indicator cards, by group: (light fill, light ink, dark fill, dark ink).
# None is red or green, which on this site mean bad and good.
CHIPS = {
    "Prices": ("#faeeda", "#854f0b", "#4a3510", "#fac775"),
    "Jobs and pay": ("#e0f2f3", "#0b5d5e", "#0f4044", "#8adbe0"),
    "Borrowing and housing": ("#eeedfe", "#534ab7", "#33306b", "#cecbf6"),
    "Growth and mood": ("#fbeaf0", "#993556", "#572038", "#f4c0d1"),
}

PLOTLY_CONFIG = {"displayModeBar": False}


def series_palette(theme_mode: str | None = None) -> list[str]:
    return list(SERIES[theme_mode or mode()])


def series_color(slot: int, theme_mode: str | None = None) -> str:
    return series_palette(theme_mode)[slot]


def colorscale(steps: list[str]) -> list[list]:
    """Evenly spaced Plotly colorscale from a list of hex steps."""
    last = len(steps) - 1
    return [[round(i / last, 4), colour] for i, colour in enumerate(steps)]


def rgba(hex_color: str, alpha: float) -> str:
    h = hex_color.lstrip("#")
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    return f"rgba({r},{g},{b},{alpha})"


def plotly_layout(fig: go.Figure, height: int, *, hovermode: str = "x unified",
                  theme_mode: str | None = None) -> go.Figure:
    """The one chart look: transparent background, hairline y grid in
    BORDER, no x grid, unified hover. Callers pass PLOTLY_CONFIG to
    st.plotly_chart to hide the modebar."""
    t = tokens(theme_mode)
    fig.update_layout(
        height=height,
        font=dict(family=FONT, color=t["INK_2"], size=12),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0,
                    font=dict(color=t["INK_2"]), bgcolor="rgba(0,0,0,0)"),
        margin=dict(l=0, r=8, t=34, b=0),
        hovermode=hovermode,
        dragmode=False,  # so a swipe on a phone scrolls the page
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
        hoverlabel=dict(bgcolor=t["SURFACE"], bordercolor=t["BORDER"],
                        font=dict(family=FONT, color=t["INK"])),
    )
    fig.update_xaxes(showgrid=False, showline=True, linecolor=t["BORDER"], zeroline=False,
                     tickfont=dict(color=t["INK_2"]))
    fig.update_yaxes(showgrid=True, gridcolor=t["BORDER"], gridwidth=1, zeroline=False,
                     showline=False, tickfont=dict(color=t["INK_2"]))
    return fig
