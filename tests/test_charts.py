import pandas as pd
import pytest

import charts
import states_view
from indicators import INDICATORS

MONTHS = pd.Series([2.0, 3.0, 2.5], index=pd.to_datetime(["2020-01-01", "2020-03-01", "2020-06-01"]))


def _legend(fig) -> list[str]:
    return [t.name for t in fig.data if t.showlegend is not False]


@pytest.mark.parametrize("hover, prefix, suffix, tickformat", [
    ("%{y:+.1f}%", "", "%", None), ("$%{y:.2f}", "$", "", ".2f"),
    ("%{y:+,.0f}K", "", "K", ","), ("%{y:.1f}", "", "", None),
])
def test_axis_ticks_carry_the_unit(hover, prefix, suffix, tickformat):
    unit = charts.axis_unit(hover)
    assert (unit["tickprefix"], unit["ticksuffix"], unit.get("tickformat")) == (prefix, suffix, tickformat)


@pytest.mark.parametrize("ind", INDICATORS.values(), ids=lambda i: i.key)
def test_every_indicator_format_gives_an_axis_unit(ind):
    unit = charts.axis_unit(ind.fmt.replace("{:", "%{y:"))
    assert ind.fmt.startswith(unit["tickprefix"]) and ind.fmt.endswith(unit["ticksuffix"])


def test_one_line_still_gets_a_legend_naming_everything_drawn():
    fig = charts.lines({"Inflation": MONTHS}, "%{y:.1f}%", reference=(2.0, "2% goal"))
    assert fig.layout.showlegend is True
    assert _legend(fig) == ["Inflation", "Recession", "2% goal"]


def test_no_recession_in_the_legend_when_none_is_shown():
    quiet = pd.Series([1.0, 2.0], index=pd.to_datetime(["2015-01-01", "2015-06-01"]))
    assert _legend(charts.lines({"A": quiet}, "%{y}")) == ["A"]


def test_card_chart_is_labelled_with_its_range_and_dates():
    fig = charts.spark(MONTHS, "%{y:.1f}%", "{:.1f}%".format, lambda d: f"{d:%b %Y}")
    assert list(fig.layout.yaxis.ticktext) == ["2.0%", "3.0%"]
    assert [a.text for a in fig.layout.annotations] == ["Jan 2020", "Jun 2020"]


def test_card_chart_of_a_flat_series_has_one_tick():
    fig = charts.spark(MONTHS * 0 + 4, "%{y:.1f}%", "{:.1f}%".format, lambda d: f"{d:%b %Y}")
    assert list(fig.layout.yaxis.ticktext) == ["4.0%"]


@pytest.mark.parametrize("metric", states_view.METRICS)
def test_the_map_has_a_colour_key_covering_every_state(metric):
    spec = states_view.METRICS[metric]
    df = pd.read_parquet(states_view.data.DATA_DIR / "state_dashboard.parquet").sort_values(["state", "date"])
    latest = states_view.latest_by_state(df, spec["col"])
    states, dots = states_view.us_map(latest, spec, ["TX"]).data
    assert states.colorbar.title.text == spec["key"]
    assert states.zmin <= latest[spec["col"]].min() and states.zmax >= latest[spec["col"]].max()
    assert (dots.marker.cmin, dots.marker.cmax) == (states.zmin, states.zmax)
    assert len(set(states.locations)) == 51
    assert {row[0] for row in dots.customdata} == {"Delaware", "District of Columbia", "Rhode Island"}
    # the chosen state is outlined, and drawn last so its neighbours don't cover the outline
    assert states.locations[-1] == "TX" and states.marker.line.width[-1] == 3
