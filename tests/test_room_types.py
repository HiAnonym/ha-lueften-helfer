"""Room type templates match the table in the specification."""

import pytest

from custom_components.lueftassistent.const import (
    CONF_ALARM_MIN_TEMPERATURE,
    CONF_CO2_MAX,
    CONF_HUMIDITY_MAX,
    CONF_MAX_DURATION,
    CONF_MAX_OPEN_DURATION,
    CONF_OBSERVATION,
    CONF_PM10_MAX,
    CONF_PM25_MAX,
    CONF_TEMPERATURE_MAX,
    CONF_TEMPERATURE_MIN,
    CONF_VOC_MAX,
)
from custom_components.lueftassistent.utils.room_types import ROOM_TYPES, return_moisture_start, template_values


@pytest.mark.parametrize(
    ("room_type", "t_min", "t_max", "rh", "co2", "alarm", "max_open", "return_moisture"),
    [
        ("living_room", 19, 24, 55, 800, 17, 15, 0),
        ("bedroom", 16, 20, 55, 700, 15, 15, 0),
        ("children_room", 19, 23, 55, 700, 17, 10, 0),
        ("office", 19, 24, 55, 800, 17, 15, 0),
        ("kitchen", 17, 25, 60, 1000, 16, 20, 0.1),
        ("bathroom", 20, 26, 65, 1000, 18, 15, 0.3),
        ("other", 19, 24, 55, 800, 16, 15, 0),
    ],
)
def test_template_matches_specification(
    room_type: str,
    t_min: float,
    t_max: float,
    rh: float,
    co2: int,
    alarm: float,
    max_open: int,
    return_moisture: float,
) -> None:
    """Each room type pre-fills the values of the specification, with the shared defaults for the rest."""
    values = template_values(room_type)

    assert values[CONF_TEMPERATURE_MIN] == t_min
    assert values[CONF_TEMPERATURE_MAX] == t_max
    assert values[CONF_HUMIDITY_MAX] == rh
    assert values[CONF_CO2_MAX] == co2
    assert values[CONF_ALARM_MIN_TEMPERATURE] == alarm
    assert values[CONF_MAX_OPEN_DURATION] == max_open
    assert values[CONF_VOC_MAX] == 150
    assert values[CONF_PM25_MAX] == 15
    assert values[CONF_PM10_MAX] == 45
    assert values[CONF_MAX_DURATION] == 30
    assert values[CONF_OBSERVATION] == 30
    assert return_moisture_start(room_type) == return_moisture


def test_every_room_type_has_a_template() -> None:
    """The selector offers exactly the types that have a template, and an unknown type falls back to 'other'."""
    assert all(template_values(room_type) for room_type in ROOM_TYPES)
    assert template_values("unknown") == template_values("other")
