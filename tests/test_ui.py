from pathlib import Path

import pytest

import theme
import ui
from indicators import GROUPS, ICONS, INDICATORS


def test_dollars_do_not_become_maths():
    assert ui.text("$5 to $6") == "\\$5 to \\$6"


def test_briefing_emphasis_becomes_markdown():
    assert ui.html_to_markdown("<strong>Gas</strong> at $3") == "**Gas** at \\$3"


def test_every_tone_and_status_has_an_icon():
    assert set(ui.TONE_ICON) == {"warn", "good", "neutral"}
    assert set(ui.STATUS_BADGE) == {"good", "caution", "bad"}


def _contrast(a: str, b: str) -> float:
    def luminance(colour: str) -> float:
        rgb = [int(colour[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        r, g, b = (c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb)
        return 0.2126 * r + 0.7152 * g + 0.0722 * b

    hi, lo = sorted((luminance(a), luminance(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


@pytest.mark.parametrize("tokens", [theme.LIGHT, theme.DARK], ids=["light", "dark"])
def test_text_is_readable_on_the_page_and_on_cards(tokens):
    for ink in ("INK", "INK_2", "ACCENT", "GOOD", "BAD", "CAUTION"):
        for back in ("PAGE", "CARD", "SURFACE"):
            assert _contrast(tokens[ink], tokens[back]) >= 4.5, (ink, back)


def test_the_band_and_menu_are_readable():
    band = theme.BAND
    assert _contrast(band["ink"], band["fill"]) >= 4.5
    assert _contrast(band["menu_ink"], band["menu"]) >= 4.5
    assert _contrast(band["menu_ink"], band["fill"]) >= 4.5  # hovered


def test_every_card_has_an_icon_and_every_group_a_colour():
    assert set(ICONS) == set(INDICATORS)
    assert set(theme.CHIPS) == set(GROUPS)
    for fill, ink, dark_fill, dark_ink in theme.CHIPS.values():
        assert _contrast(fill, ink) >= 4.5 and _contrast(dark_fill, dark_ink) >= 4.5


def test_the_tab_icon_has_a_light_and_a_dark_version():
    icon = (Path(ui.__file__).parent / "icon.svg").read_text(encoding="utf-8")
    assert icon.startswith("<svg ") and "prefers-color-scheme: dark" in icon
    assert theme.BAND["fill"] in icon and theme.BAND["menu_ink"] in icon
