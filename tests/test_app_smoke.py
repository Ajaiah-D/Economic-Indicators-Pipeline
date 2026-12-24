"""Every dashboard page renders from the committed data/ snapshot, offline.

AppTest cannot switch between st.navigation pages that are functions
(switch_page only takes file paths), so each page function is called
directly through AppTest.from_function; one more test runs the real entry
point, which renders the default (Today) page through st.navigation.
"""

import socket
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

APP = Path(__file__).resolve().parent.parent / "dashboard" / "app.py"
PAGES = ["today_page", "risk_page", "living_page", "states_page", "revisions_page"]


_REAL_GETADDRINFO = socket.getaddrinfo
_LOCAL_HOSTS = (None, "localhost", "127.0.0.1", "::1")


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    # Every outside connection (boto3/S3, urllib, requests) resolves a host
    # name first, so refusing non-local lookups blocks the network. Patching
    # socket.connect instead would break asyncio's local self-pipe on Windows,
    # which AppTest needs.
    def guarded_getaddrinfo(host, *args, **kwargs):
        if host not in _LOCAL_HOSTS:
            raise OSError(f"network access attempted during a smoke test: {host}")
        return _REAL_GETADDRINFO(host, *args, **kwargs)

    monkeypatch.setattr(socket, "getaddrinfo", guarded_getaddrinfo)


def _render(page_name: str) -> None:
    # runs inside AppTest: only names imported here are available
    import app

    getattr(app, page_name)()


def _run_page(page_name: str) -> AppTest:
    at = AppTest.from_function(_render, args=(page_name,), default_timeout=60)
    at.run()
    return at


@pytest.mark.parametrize("page_name", PAGES)
def test_page_renders_without_exceptions(page_name):
    at = _run_page(page_name)
    assert not at.exception, [e.value for e in at.exception]
    assert len(at.markdown) > 0


def test_entry_point_renders_the_default_page():
    at = AppTest.from_file(str(APP), default_timeout=60)
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    assert len(at.markdown) > 0


def test_the_menu_links_to_all_five_pages():
    at = AppTest.from_file(str(APP), default_timeout=60).run()
    links = [e.proto.label for e in at.get("page_link")]
    assert links[:5] == ["Today", "Recession risk", "Cost of living & jobs", "States", "Data revisions"]


def _text(at: AppTest) -> str:
    return "\n".join(e.value for kind in ("title", "markdown", "caption") for e in getattr(at, kind))


@pytest.mark.parametrize("page_name", PAGES)
def test_every_page_has_one_title_and_the_source(page_name):
    at = _run_page(page_name)
    assert len(at.title) == 1
    text = _text(at)
    assert "Federal Reserve Economic Data" in text
    # the footer names the pipeline that actually runs, not the Airflow DAG
    assert "GitHub Actions" in text and "Airflow" not in text


def test_today_shows_a_card_for_each_headline_number():
    from indicators import INDICATORS, TODAY

    labels = [m.label for m in _run_page("today_page").metric]
    assert labels == ["Warning signs"] + [INDICATORS[k].label for k in TODAY]


def test_history_opens_the_details_panel():
    at = _run_page("today_page")
    at.button(key="today_mortgage_rate").click().run()
    assert not at.exception, [e.value for e in at.exception]
    assert "Freddie Mac" in _text(at)


def test_comparing_two_states_shows_both():
    at = _run_page("states_page")
    at.selectbox(key="state").set_value("Texas").run()
    at.selectbox(key="compare").set_value("Florida").run()
    assert not at.exception, [e.value for e in at.exception]
    assert [s.value for s in at.subheader][:2] == ["Texas", "Florida"]
    assert len(at.metric) == 6


@pytest.mark.parametrize("page_name", ["today_page", "living_page"])
def test_pages_still_work_before_the_new_series_arrive(page_name, monkeypatch):
    import streamlit as st

    import data

    real = data.load
    monkeypatch.setattr(data, "load", lambda name: None if name == "context" else real(name))
    st.cache_data.clear()
    try:
        at = _run_page(page_name)
        assert not at.exception, [e.value for e in at.exception]
        assert "No data yet" in [m.value for m in at.metric]
    finally:
        st.cache_data.clear()


def test_streamlit_floor_supports_cards():
    requirements = (APP.parent.parent / "requirements.txt").read_text(encoding="utf-8")
    assert "\nstreamlit>=1.69,<2\n" in requirements
