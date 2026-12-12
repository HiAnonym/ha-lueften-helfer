"""The rule-of-thumb duration (specification 5.7)."""

import pytest

from custom_components.lueftassistent.utils.duration import recommended_minutes


@pytest.mark.parametrize(
    ("outdoor", "maximum", "expected"),
    [
        (10.0, 30, 15),
        (2.0, 30, 7),
        (0.0, 30, 5),
        (-4.0, 30, 1),
        (-5.0, 30, 1),
        (-20.0, 30, 1),
        (40.0, 30, 30),
        (None, 30, 30),
        (None, 20, 20),
        (7.4, 30, 12),
    ],
)
def test_recommended_minutes(outdoor: float | None, maximum: int, expected: int) -> None:
    """Five minutes plus one per °C outside, at least one minute; without an outdoor value the maximum applies."""
    assert recommended_minutes(outdoor_temperature=outdoor, max_minutes=maximum) == expected
