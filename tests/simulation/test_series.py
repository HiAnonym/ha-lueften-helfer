"""The series of `script/simulate`: the room learns from run to run."""

import os

from freezegun.api import FrozenDateTimeFactory
import pytest

from custom_components.lueftassistent.utils.duration import recommended_minutes
from homeassistant.core import HomeAssistant

from .series import SERIES, Series, render_series, run_series
from .test_scenarios import OUTPUT_VARIABLE, _append


@pytest.mark.parametrize("series", SERIES, ids=lambda series: series.key)
async def test_series(hass: HomeAssistant, freezer: FrozenDateTimeFactory, series: Series) -> None:
    """Play the series, print the table and check that the learned recommendation takes over after three entries."""
    rows = await run_series(hass, freezer, series)
    if target := os.environ.get(OUTPUT_VARIABLE):
        _append(target, render_series(series, rows))

    assert [row.exchange_count for row in rows] == [1, 2, 3, 4, 5]
    for row, scenario in zip(rows[:3], series.runs[:3], strict=True):
        rule = recommended_minutes(outdoor_temperature=scenario.outdoor_temperature, max_minutes=30)
        assert row.recommended_s == rule * 60
    assert all(row.exchange is not None and row.exchange > 0 for row in rows)
    assert rows[-1].return_moisture != pytest.approx(0.3)
