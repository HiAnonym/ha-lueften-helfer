"""German formatting of the simulation timeline."""

import pytest

from .texts import TEXTS, ui
from .timeline import clock, end_reason_text, number, remaining_text


@pytest.mark.parametrize(
    ("value", "digits", "expected"),
    [(21.5, 1, "21,5"), (22.0, 1, "22"), (64.4, 0, "64"), (0.153, 2, "0,15")],
)
def test_numbers_use_a_decimal_comma(value: float, digits: int, expected: str) -> None:
    """Numbers print with a decimal comma and without trailing zeros."""
    assert number(value, digits) == expected


def test_clock_shows_minutes_and_seconds() -> None:
    """A run time is mm:ss."""
    assert clock(7 * 60 + 30) == "07:30"


def test_remaining_time_is_only_shown_while_airing() -> None:
    """Outside airing there is no countdown, and an unknown one is said so."""
    assert remaining_text("4.5", "airing") == ui("minutes", value="4,5")
    assert remaining_text("unknown", "airing") == ui("unknown")
    assert remaining_text("unknown", "observing") == "–"


def test_a_hint_turns_done_into_nothing_to_gain() -> None:
    """With a hint the values are not good, airing just no longer helps."""
    assert end_reason_text("done", ()) == TEXTS["reason"]["done"]
    assert end_reason_text("done", ("humidity_outdoor",)) == TEXTS["reason"]["nothing_to_gain"]
