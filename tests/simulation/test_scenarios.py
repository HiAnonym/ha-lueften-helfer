"""The scenarios of `script/simulate` as tests: each one must end the way its description says."""

import os
from pathlib import Path

from freezegun.api import FrozenDateTimeFactory
import pytest

from homeassistant.core import HomeAssistant

from .runner import run_scenario, setting_line
from .scenarios import SCENARIOS, Scenario
from .timeline import render

OUTPUT_VARIABLE = "LUEFTASSISTENT_SIMULATE_OUT"


def _append(target: str, text: str) -> None:
    with Path(target).open("a", encoding="utf-8") as file:
        file.write(text + "\n\n")


@pytest.mark.parametrize("scenario", SCENARIOS, ids=lambda scenario: scenario.key)
async def test_scenario(hass: HomeAssistant, freezer: FrozenDateTimeFactory, scenario: Scenario) -> None:
    """Play the scenario, print its timeline (shown by `script/simulate`, or by pytest on a failure) and check the end."""
    timeline = await run_scenario(hass, freezer, scenario)
    text = render(scenario.title, scenario.story, setting_line(scenario), timeline)
    if target := os.environ.get(OUTPUT_VARIABLE):
        _append(target, text)

    assert timeline.end_reason == scenario.expected_reason
    low, high = scenario.expected_end_minutes
    assert low * 60 <= (timeline.end_second or 0) <= high * 60
    assert timeline.end_hints == scenario.expected_hints
    assert timeline.fresh_air is scenario.expected_fresh_air
    if scenario.max_end_humidity is not None:
        assert timeline.end_humidity is not None
        assert timeline.end_humidity <= scenario.max_end_humidity
    assert len(timeline.protocol) == 1
