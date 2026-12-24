"""Today: the verdict, what changed, and the numbers that matter most."""

import streamlit as st

import cards
import data
import signal_model
import ui
from briefing import build_briefing
from indicators import TODAY


def summary(series: dict) -> str:
    """Two sentences built from the readings, so they can never go stale."""
    inflation, jobless = series["inflation"], series["unemployment_rate"]
    text = f"Prices are {inflation.iloc[-1]:.1f}% higher than a year ago and unemployment is {jobless.iloc[-1]:.1f}%."
    pay = series["real_wages"]
    if not pay.empty:
        change = round(float(pay.iloc[-1]), 1)
        if change < 0:
            text += f" Pay has not kept up: an average hour of work buys {abs(change):.1f}% less than it did a year ago."
        elif change > 0:
            text += f" Pay is ahead of prices: an average hour of work buys {change:.1f}% more than it did a year ago."
        else:
            text += " Pay is rising at the same speed as prices."
    return text


def render(risk_page) -> None:
    df = data.load("economic")
    row = signal_model.latest_complete(df)
    score, watch = int(row["signal_score"]), bool(row["recession_watch"])
    title, status = signal_model.headline(score, watch)
    ui.header(title, summary(cards.all_series()))

    left, right = st.columns([3, 2], gap="medium")
    with left:
        # the briefing always reads the full history: "lowest since 2009"
        # means nothing against a filtered window
        b = build_briefing(df)
        with st.card(f"What changed in {b.latest_label}", caption=f"Compared with {b.previous_label}", key="card_changed"):
            for item in b.items:
                st.markdown(f"{ui.TONE_ICON[item.tone]} {ui.html_to_markdown(item.text)}")
            if b.quiet:
                st.caption(f"Little change in {_join(b.quiet)}.")
    with right:
        with st.card("Recession signal", caption=f"As of {row['date']:%b %Y}", key="card_signal"):
            color, icon = ui.STATUS_BADGE[status]
            with st.container(horizontal=True, vertical_alignment="center"):
                st.metric("Warning signs", f"{score} of 7", label_visibility="collapsed", width="content")
                st.badge("Recession watch" if watch else "Below the alarm level", color=color, icon=icon)
            on = [f.name for f in signal_model.FLAGS if bool(row[f.column])]
            st.markdown("\n".join(f"- {name}" for name in on) if on else "None of the seven signs is on.")
            st.caption(f"{signal_model.WATCH_AT} or more signs turn on the recession watch. It is a stress gauge, not a forecast.")
            st.page_link(risk_page, label="See how close each sign is", icon=":material/arrow_forward:")

    st.subheader("The numbers that matter most", anchor=False)
    cards.card_grid(TODAY, "today")


def _join(names: list[str]) -> str:
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]
