"""Cost of living & jobs: is pay keeping up, and what is getting dearer?"""

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import cards
import charts
import data
import theme
import ui
from indicators import GROUPS, INDICATORS, monthly_payment

LOAN = 400_000


def _pay_vs_prices(series: dict, context: pd.DataFrame) -> None:
    pay = context[context["label"] == "hourly_earnings"].set_index("date")["yoy_pct"].dropna()
    with st.card("Is pay keeping up with prices?", caption="Change from a year earlier", key="card_pay"):
        charts.show(charts.lines(
            {"Average hourly pay": charts.clip(pay, 120), "Prices (CPI)": charts.clip(series["inflation"], 120)},
            "%{y:.1f}%", height=300,
        ), "Yearly growth in average hourly pay and in consumer prices, last ten years")
        st.caption("When the price line is on top, the average paycheck is losing ground.")


def _price_changes(series: dict, context: pd.DataFrame) -> None:
    gas = context[context["label"] == "gas_price"].set_index("date")["yoy_pct"].dropna()
    rows = {"Gas": gas, "Groceries": series["groceries"], "Rent": series["rent"], "All prices": series["inflation"]}
    latest = pd.Series({k: s.iloc[-1] for k, s in rows.items() if not s.empty}).sort_values()
    with st.card("What is getting more expensive?", caption="Latest change from a year earlier", key="card_prices"):
        t = theme.tokens()
        fig = go.Figure(go.Bar(
            x=latest, y=latest.index, orientation="h", width=0.42,
            marker=dict(color=theme.series_color(0), cornerradius=4),
            text=[f"{v:+.1f}%" for v in latest], textposition="outside", cliponaxis=False,
            textfont=dict(color=t["INK"], size=14), hovertemplate="%{y}: %{x:+.1f}%<extra></extra>",
        ))
        theme.plotly_layout(fig, height=300, hovermode="closest")
        span = max(abs(latest.min()), abs(latest.max()))
        fig.update_xaxes(ticksuffix="%", range=[
            latest.min() - 0.25 * span if latest.min() < 0 else 0,
            latest.max() + 0.25 * span if latest.max() > 0 else 0,
        ])
        fig.update_yaxes(showgrid=False, tickfont=dict(color=t["INK"], size=14))
        fig.update_layout(margin=dict(l=0, r=8, t=8, b=0))
        charts.show(fig, "Yearly price change for gas, groceries, rent and all prices")


def _mortgage_note(context: pd.DataFrame) -> None:
    rows = context[context["label"] == "mortgage_rate"].dropna(subset=["value_year_ago"])
    now = rows.iloc[-1]
    pay_now, pay_then = monthly_payment(LOAN, now["value"]), monthly_payment(LOAN, now["value_year_ago"])
    more = pay_now - pay_then
    st.info(ui.text(
        f"A new ${LOAN:,} 30-year loan at {now['value']:.2f}% costs **${pay_now:,.0f} a month** before taxes and "
        f"insurance. That is ${abs(more):,.0f} {'more' if more >= 0 else 'less'} than a year ago, when the rate "
        f"was {now['value_year_ago']:.2f}%."
    ), icon=":material/home:")


def _download(series: dict) -> None:
    long = pd.concat([
        pd.DataFrame({"indicator": INDICATORS[k].label, "date": s.index.strftime("%Y-%m-%d"), "value": s.to_numpy()})
        for k, s in series.items() if not s.empty
    ])
    st.download_button("Download every series (CSV)", long.to_csv(index=False), "us-economic-indicators.csv",
                       "text/csv", icon=":material/download:")


def render() -> None:
    ui.header(
        "Cost of living & jobs",
        "What prices, pay, work and borrowing look like for households. "
        "Open History on any card to see its past and what it means.",
    )
    context, series = data.load("context"), cards.all_series()
    if context is None:
        st.info("Prices by category, pay and mortgage rates appear after the next daily refresh.")
    else:
        left, right = st.columns([3, 2], gap="medium")
        with left:
            _pay_vs_prices(series, context)
        with right:
            _price_changes(series, context)
    for group, keys in GROUPS.items():
        st.subheader(group, anchor=False)
        if group == "Borrowing and housing" and context is not None:
            _mortgage_note(context)
        cards.card_grid(keys, group.split()[0].lower(), min_width=320)
    _download(series)
