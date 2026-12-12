"""The rule-of-thumb duration and the prior remaining time (specification 5.7 and 6)."""

from datetime import timedelta

import pytest

from custom_components.lueftassistent.utils.duration import prior_remaining, recommended_minutes


@pytest.mark.parametrize(
    ("outdoor", "adapt", "minimum", "maximum", "expected"),
    [
        (10.0, True, 5, 30, 15),
        (2.0, True, 5, 30, 7),
        (-8.0, True, 5, 30, 5),
        (40.0, True, 5, 30, 30),
        (2.0, True, 10, 30, 10),
        (None, True, 5, 30, 30),
        (10.0, False, 5, 30, 30),
        (7.4, True, 5, 30, 12),
    ],
)
def test_recommended_minutes(
    outdoor: float | None,
    adapt: bool,
    minimum: int,
    maximum: int,
    expected: int,
) -> None:
    """Five minutes plus one per °C outside; the room's limits and a missing outdoor value are respected."""
    assert (
        recommended_minutes(
            outdoor_temperature=outdoor,
            adapt_to_outdoor=adapt,
            min_minutes=minimum,
            max_minutes=maximum,
        )
        == expected
    )


def test_prior_remaining_counts_down_and_stops_at_zero() -> None:
    """The remaining time shrinks with the elapsed time and never goes negative."""
    recommended = timedelta(minutes=10)

    assert prior_remaining(recommended=recommended, elapsed=timedelta(minutes=4)) == timedelta(minutes=6)
    assert prior_remaining(recommended=recommended, elapsed=timedelta(minutes=12)) == timedelta(0)
