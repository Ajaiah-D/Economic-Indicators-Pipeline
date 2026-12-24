import pandas as pd
import pytest

import cards
import revisions_view
import signal_model
import states_view
from briefing import _unemployment
from indicators import GROUPS, INDICATORS, TODAY, monthly_payment, reading
from living_view import LOAN


@pytest.fixture(scope="module")
def national() -> pd.DataFrame:
    from pathlib import Path

    df = pd.read_parquet(Path(__file__).resolve().parent.parent / "data" / "economic_dashboard.parquet")
    df["date"] = pd.to_datetime(df["date"])
    return df.sort_values("date").reset_index(drop=True)


def _series(*values) -> pd.Series:
    return pd.Series(values, index=pd.date_range("2026-01-01", periods=len(values), freq="MS"), dtype=float)


# --- the explained flags must agree with the stored ones, or the page lies
@pytest.mark.parametrize("flag", signal_model.FLAGS, ids=lambda f: f.column)
def test_explained_flag_matches_the_stored_flag_in_every_month(national, flag):
    values = signal_model.flag_values(national)[flag.column]
    on = values > flag.threshold if flag.above else values < flag.threshold
    assert national["date"][on != national[flag.column]].tolist() == []


def test_headline_covers_every_score():
    assert signal_model.headline(0, False)[1] == "good"
    assert signal_model.headline(2, False)[1] == "good"
    assert signal_model.headline(3, False)[1] == "caution"
    assert signal_model.headline(4, True) == ("Recession watch is on", "bad")


def test_every_indicator_is_on_the_living_page_once():
    shown = [k for keys in GROUPS.values() for k in keys]
    assert sorted(shown) == sorted(INDICATORS)
    assert set(TODAY) <= set(shown)


def test_reading_reports_the_change_and_its_date():
    r = reading(INDICATORS["unemployment_rate"], _series(4.1, 4.3))
    assert (r.value, r.change, r.direction) == ("4.3%", "+0.2 pts", 1)
    assert (r.as_of, r.previous) == ("Feb 2026", "Jan 2026")


def test_a_change_that_prints_as_zero_is_no_change():
    r = reading(INDICATORS["unemployment_rate"], _series(4.10, 4.08))
    assert (r.change, r.direction) == ("0.0 pts", 0)


def test_no_data_gives_no_reading():
    assert reading(INDICATORS["gas"], pd.Series(dtype=float)) is None


@pytest.mark.parametrize("direction, good, colour", [
    (1, "up", "green"), (-1, "up", "red"), (1, "down", "red"), (-1, "down", "green"), (1, "none", None), (0, "up", None),
])
def test_changes_are_coloured_by_what_is_good(direction, good, colour):
    assert cards.coloured_change("x", direction, good) == (f":{colour}[x]" if colour else "x")


def test_monthly_payment_matches_the_standard_formula():
    assert monthly_payment(100_000, 6) == pytest.approx(599.55, abs=0.01)
    assert monthly_payment(LOAN, 0) == pytest.approx(LOAN / 360)


def test_a_tenth_of_a_point_in_unemployment_is_news():
    # 4.1 - 4.0 is just under 0.1 in floating point, which used to hide it
    item, notable = _unemployment(pd.DataFrame({
        "date": pd.date_range("2026-01-01", periods=5, freq="MS"), "unemployment_rate": [4.0, 4.2, 4.0, 4.1, 4.0],
    }))
    assert "fell to 4.0%" in item.text and notable


# --- states
def test_every_state_has_its_own_tile():
    df = pd.read_parquet(revisions_view.data.DATA_DIR / "state_dashboard.parquet")
    assert set(states_view.TILES) == set(df["state"])
    assert len(set(states_view.TILES.values())) == 51


def test_rank_counts_from_the_nearer_end():
    values, ends = pd.Series([1.0, 2.0, 3.0, 4.0, 5.0]), ("lowest", "highest")
    assert states_view.rank_phrase(1.0, values, ends) == "Lowest of 5"
    assert states_view.rank_phrase(2.0, values, ends) == "2nd lowest of 5"
    assert states_view.rank_phrase(4.0, values, ends) == "2nd highest of 5"


def test_blend_and_label_contrast():
    assert states_view.blend(["#000000", "#ffffff"], 0.5) == "#808080"
    assert states_view.text_on("#ffffff") == "#0b0c0c" and states_view.text_on("#004148") == "#ffffff"


def test_revision_facts():
    rev = pd.DataFrame({
        "date": pd.to_datetime(["2008-07-01", "2008-10-01", "2009-01-01"]),
        "revision_pp": [0.5, -1.2, 0.1], "sign_flip": [False, True, False],
    })
    flips, largest, typical = revisions_view.revision_facts(rev)
    assert flips[1] == "1 of 3"
    assert largest[1:] == ("-1.2 pts", "To growth in Q4 2008")
    assert typical[1] == "0.60 pts"
