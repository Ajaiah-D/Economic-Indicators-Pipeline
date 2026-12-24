"""Entry point: page setup and navigation. Each page lives in its own *_view.py."""

from pathlib import Path

import streamlit as st

import data
import living_view
import revisions_view
import risk_view
import states_view
import today_view
import ui

# an SVG with its own light and dark colours, so it shows on any browser tab
ICON = Path(__file__).with_name("icon.svg")

st.set_page_config(page_title="U.S. Economy Today", page_icon=ICON, layout="wide")


def _page(render, *args) -> None:
    with ui.page_container():
        if data.load("economic") is None:
            st.error("No data found. Run the pipeline, then scripts/export_dashboard_snapshot.py.")
            return
        render(*args)
        ui.footer()


def today_page() -> None:
    _page(today_view.render, RISK)


def risk_page() -> None:
    _page(risk_view.render)


def living_page() -> None:
    _page(living_view.render)


def states_page() -> None:
    _page(states_view.render)


def revisions_page() -> None:
    _page(revisions_view.render)


RISK = st.Page(risk_page, title="Recession risk", icon=":material/speed:", url_path="risk")


def main() -> None:
    pages = [
        st.Page(today_page, title="Today", icon=":material/today:", url_path="national", default=True),
        RISK,
        st.Page(living_page, title="Cost of living & jobs", icon=":material/shopping_cart:", url_path="living"),
        st.Page(states_page, title="States", icon=":material/map:", url_path="states"),
        st.Page(revisions_page, title="Data revisions", icon=":material/history:", url_path="revisions"),
    ]
    current = st.navigation(pages, position="hidden")
    st.html(ui.styles())
    with st.container(gap=None):  # the menu and the page title share one band
        ui.menu(pages, current)
        current.run()


if __name__ == "__main__":
    main()
