"""Small page furniture shared by every page."""

from __future__ import annotations

import re

import streamlit as st

import data
import theme

PAGE_KEY = "page"
SOURCE = "Source: Federal Reserve Economic Data (FRED), St. Louis Fed."
PIPELINE = "Pipeline: FRED → S3 → pandas → dbt (DuckDB) → Streamlit, refreshed daily by GitHub Actions."

TONE_ICON = {
    "warn": ":orange[:material/warning:]",
    "good": ":green[:material/check_circle:]",
    "neutral": ":gray[:material/remove:]",
}
STATUS_BADGE = {
    "good": ("green", ":material/check:"),
    "caution": ("orange", ":material/warning:"),
    "bad": ("red", ":material/priority_high:"),
}


def slug(group: str) -> str:
    return group.lower().replace(" ", "-")


def styles() -> str:
    """The few looks Streamlit has no option for, hung on container keys.
    light-dark() follows Streamlit's own colour scheme, so a switch is instant."""
    band = theme.BAND
    # the header filter turns the GitHub logo Streamlit Cloud adds white: it is a
    # background image, so it ignores the text colour
    chips = "".join(
        f'[class*="st-key-chip_{slug(group)}_"] p{{background:light-dark({fill},{dark_fill});'
        f"color:light-dark({ink},{dark_ink})}}"
        for group, (fill, ink, dark_fill, dark_ink) in theme.CHIPS.items()
    )
    return f"""<style>
.stApp.stApp{{background:light-dark({theme.LIGHT["PAGE"]},{theme.DARK["PAGE"]})}}
.st-key-{PAGE_KEY},.st-key-nav{{max-width:1180px;margin-inline:auto}}
.st-key-nav,.st-key-band{{background:{band["fill"]};box-shadow:0 0 0 100vmax {band["fill"]};clip-path:inset(-1px -100vmax 0)}}
.st-key-nav{{clip-path:inset(-2rem -100vmax -1px)}}
.stApp header{{background:{band["fill"]};color:{band["ink"]}}}
.stApp header button,.stApp header button *{{color:{band["ink"]}}}
.stApp header button div{{filter:brightness(0) invert(1)}}
.st-key-nav{{padding:0 0 1rem}}
.st-key-menu{{background:{band["menu"]};border-radius:2rem;padding:.4rem;margin-inline:auto;max-width:100%}}
.st-key-menu a{{padding:.6rem 1.1rem;border-radius:2rem;background:transparent}}
.st-key-menu a *{{color:{band["menu_ink"]};font-size:1.1rem}}
.st-key-menu a:hover{{background:{band["fill"]}}}
.st-key-menu a:focus-visible{{outline:2px solid {band["ink"]};outline-offset:2px}}
.st-key-menu_on a,.st-key-menu_on a:hover{{background:{band["ink"]}}}
.st-key-menu_on a *{{color:{band["fill"]};font-weight:600}}
.st-key-band{{padding:1.25rem 0 2.5rem;text-align:center}}
.st-key-band h1,.st-key-band p{{color:{band["ink"]};text-align:center}}
.st-key-band p{{font-size:1.15rem}}
[class*="st-key-card_"]{{background:light-dark({theme.LIGHT["CARD"]},{theme.DARK["CARD"]});border-radius:.5rem}}
[class*="st-key-chip_"] p{{display:inline-flex;padding:.45rem;border-radius:.6rem;font-size:1.35rem;line-height:1}}
{chips}
@media (max-width:860px){{
.st-key-menu{{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:0;align-items:center;border-radius:1rem;width:100%}}
.st-key-menu div{{width:100%;min-width:0}}
.st-key-menu a{{flex-direction:column;gap:.2rem;padding:.5rem .1rem;border-radius:.75rem;width:100%;justify-content:center}}
.st-key-menu a *{{font-size:.75rem;line-height:1.2;text-align:center;white-space:normal;overflow:visible}}
.st-key-menu a [translate="no"]{{font-size:1.35rem}}
}}
</style>"""


def menu(pages: list, current) -> None:
    """The site menu. Streamlit's own top menu can't be centred or enlarged."""
    with st.container(key="nav", horizontal_alignment="center"):
        with st.container(key="menu", horizontal=True, horizontal_alignment="center", gap="xxsmall", width="content"):
            for i, page in enumerate(pages):
                on = page.url_path == current.url_path
                with st.container(key="menu_on" if on else f"menu_{i}", width="content"):
                    st.page_link(page)


def page_container():
    return st.container(key=PAGE_KEY, gap="medium")


def card(key: str, **options):
    """A bordered container on the card colour. Keys are unique per page."""
    return st.container(border=True, key=f"card_{key}", **options)


def chip(icon: str, group: str, key: str) -> None:
    with st.container(key=f"chip_{slug(group)}_{key}"):
        st.markdown(icon)


def text(value: str) -> str:
    """Escape what Markdown would otherwise read as maths."""
    return value.replace("$", "\\$")


def html_to_markdown(value: str) -> str:
    """briefing.py marks emphasis with <strong>; everything else is plain text."""
    return text(re.sub(r"</?strong>", "**", value))


def header(title: str, lede: str) -> None:
    """The page's title and introduction, on the navy band."""
    with st.container(key="band", horizontal_alignment="center"):
        st.title(title, anchor=False)
        st.markdown(text(lede), width=760)


def footer() -> None:
    st.divider()
    changed = data.last_changed()
    st.caption(f"{SOURCE} {f'Data last changed {changed}. ' if changed else ''}{PIPELINE}")
