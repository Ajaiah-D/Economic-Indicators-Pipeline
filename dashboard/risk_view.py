"""Recession risk: the seven signs, how close each is, and the track record."""

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import charts
import data
import signal_model
import theme
import ui
from backtest import backtest


@st.cache_data(ttl=3600)
def _backtest() -> dict:
    return backtest(data.load("economic"))


def _signs(df: pd.DataFrame, row: pd.Series) -> None:
    values = signal_model.flag_values(df)
    now = values[values["date"] == row["date"]].iloc[0]
    st.subheader("The seven warning signs", anchor=False)
    # signs that are on come first; the order is otherwise fixed
    rows = st.container(gap="small")
    for flag in sorted(signal_model.FLAGS, key=lambda f: not bool(row[f.column])):
        on = bool(row[flag.column])
        with rows, ui.card(flag.column, horizontal=True, vertical_alignment="center", gap="medium"):
            st.badge("On" if on else "Off", color="orange" if on else "gray",
                     icon=":material/warning:" if on else ":material/check:", width=70)
            value = now[flag.column]
            sentence = flag.now.format(value=f"**{flag.fmt.format(value)}**") if pd.notna(value) else "No reading yet"
            st.markdown(f"**{flag.name}**  \n{sentence}", width="stretch")
            st.caption(flag.trips, width=230)


def _history(df: pd.DataFrame) -> None:
    st.subheader("The score over time", anchor=False)
    months = charts.range_picker("risk_range", default="20Y")
    s = charts.clip(df[df["date"] >= "1959-01-01"].set_index("date")["signal_score"], months)
    color = theme.series_color(0)
    fig = go.Figure(go.Scatter(
        x=s.index, y=s.to_numpy(), mode="lines", line=dict(color=color, width=2, shape="hv"),
        fill="tozeroy", fillcolor=theme.rgba(color, 0.10), hovertemplate="%{y} of 7 signs on<extra></extra>",
        name="Warning signs on",
    ))
    theme.plotly_layout(fig, height=300)
    charts.recession_bands(fig, s.index[0], s.index[-1])
    charts.reference_line(fig, signal_model.WATCH_AT, f"Recession watch ({signal_model.WATCH_AT} or more)")
    fig.update_layout(showlegend=True)
    fig.update_yaxes(range=[0, 7.2], dtick=1, title="Signs on, out of 7")
    with ui.card("score"):
        charts.show(fig, "Number of warning signs on, month by month")
        st.caption("Recessions are as dated by the National Bureau of Economic Research (NBER).")


def _lead(months: int | None) -> str:
    if months is None:
        return "Missed"
    if months <= 0:
        late = abs(months)
        return f"{late} month{'s' if late > 1 else ''} after it began" if late else "The month it began"
    return f"{months} month{'s' if months > 1 else ''} before" + (" or more" if months == 6 else "")


def _track_record(result: dict) -> None:
    st.subheader("How well has it worked?", anchor=False)
    grid = st.grid(min_column_width=300)
    for label, value, note in [
        ("Recessions caught since 1959", f"{result['recall']} of {result['recessions']}", None),
        ("Alarms that were false", f"{100 - result['precision_pct']:.0f}%",
         "Share of recession-watch months that were not within six months before a recession, or during one."),
        ("Time spent on watch", f"{result['flagged_pct']:.0f}%",
         "Share of all months since 1959 with four or more signs on."),
    ]:
        with grid, ui.card(f"record_{label}", height="stretch"):
            st.metric(label, value, help=note)
    left, right = st.columns([3, 2], gap="medium")
    with left:
        st.dataframe(pd.DataFrame({
            "Recession began": [f"{pd.Timestamp(r['peak']):%b %Y}" for r in result["per_recession"]],
            "Watch turned on": [_lead(r["lead_months"]) for r in result["per_recession"]],
        }), hide_index=True, height="content")
    with right:
        st.markdown(
            "**Read this with care.**\n\n"
            "- The thresholds were tuned on these same recessions, so this record flatters the signal.\n"
            "- It uses today's corrected data. People at the time saw first drafts, which were often different.\n"
            "- Twice, the watch came on only after the recession had started.\n\n"
            "Treat it as one input among many, not something to act on alone."
        )


def render() -> None:
    df = data.load("economic")
    row = signal_model.latest_complete(df)
    score = int(row["signal_score"])
    ui.header(
        "Recession risk",
        f"In {row['date']:%B %Y}, **{score} of 7** warning signs were on. "
        f"At {signal_model.WATCH_AT} or more, the recession watch turns on.",
    )
    _signs(df, row)
    _history(df)
    _track_record(_backtest())
