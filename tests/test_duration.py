"""The rule-of-thumb duration (specification 5.7)."""

import pytest

from custom_components.lueftassistent.utils.duration import recommended_minutes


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
