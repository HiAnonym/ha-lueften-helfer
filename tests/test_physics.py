"""The formulas of specification 9.3 and the moisture target of 10.3."""

import math

import pytest

from custom_components.lueftassistent.utils.physics import (
    absolute_humidity,
    air_change_rate,
    air_changes,
    heat_loss_kwh,
    humidity_target,
    return_moisture_share,
)


def test_absolute_humidity() -> None:
    """20 °C and 50 % is about 8.6 g/m³."""
    assert absolute_humidity(20, 50) == pytest.approx(8.64, abs=0.05)
    assert absolute_humidity(21.1, 64) == pytest.approx(11.8, abs=0.2)


def test_air_changes_follow_the_log_ratio() -> None:
    """N is the log of the ratio of the humidity above the outdoor value."""
    assert air_changes(15.0, 11.8, 4.6) == pytest.approx(math.log(10.4 / 7.2))


@pytest.mark.parametrize(
    ("start", "closed", "outdoor"),
    [(5.0, 4.8, 4.5), (15.0, 15.0, 4.6), (12.0, 14.0, 4.6), (15.0, 4.7, 4.6)],
)
def test_air_changes_unknown_when_the_measurement_is_too_small(start: float, closed: float, outdoor: float) -> None:
    """Too little difference, no drop at all or a closing value at the outdoor level give no result."""
    assert air_changes(start, closed, outdoor) is None


def test_air_change_rate_per_hour() -> None:
    """0.6 changes in 9 minutes is 4 per hour."""
    assert air_change_rate(0.6, 540) == pytest.approx(4.0)
    assert air_change_rate(0.6, 0) is None


def test_heat_loss_needs_a_positive_result() -> None:
    """The heat loss is volume times changes times the temperature difference; never negative."""
    assert heat_loss_kwh(50, 0.57, 21.5, 2) == pytest.approx(0.000335 * 50 * 0.57 * 19.5)
    assert heat_loss_kwh(50, 0.57, 10, 20) is None


def test_return_moisture_share() -> None:
    """Half of the removed moisture coming back is a share of 0.5; a tiny removal gives no result."""
    assert return_moisture_share(15.0, 11.0, 13.0) == pytest.approx(0.5)
    assert return_moisture_share(11.2, 11.0, 11.1) is None


def test_humidity_target_is_lowered_by_the_return_moisture() -> None:
    """A bathroom has to dry further than a living room, because moisture comes back."""
    plain, _ = humidity_target(limit_ah=11.9, start_ah=15.0, return_moisture=0.0, outdoor_ah=4.6)
    bath, _ = humidity_target(limit_ah=11.9, start_ah=15.0, return_moisture=0.3, outdoor_ah=4.6)
    assert plain == pytest.approx(11.9)
    assert bath == pytest.approx((11.9 - 0.3 * 15.0) / 0.7)
    assert bath < plain


def test_humidity_target_stays_above_the_outdoor_air() -> None:
    """The reachable target never drops below the outdoor humidity plus half a gram; without outdoor data it is the limit."""
    corrected, reachable = humidity_target(limit_ah=6.0, start_ah=15.0, return_moisture=0.5, outdoor_ah=5.5)
    assert corrected < 6.0
    assert reachable == pytest.approx(6.0)
    assert humidity_target(limit_ah=6.0, start_ah=15.0, return_moisture=0.0, outdoor_ah=None) == (6.0, 6.0)


def test_return_moisture_is_capped() -> None:
    """A share above 0.8 is treated as 0.8."""
    capped, _ = humidity_target(limit_ah=10.0, start_ah=15.0, return_moisture=2.0, outdoor_ah=None)
    assert capped == pytest.approx((10.0 - 0.8 * 15.0) / 0.2)
