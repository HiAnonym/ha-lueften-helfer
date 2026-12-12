"""Room type templates that pre-fill the target values of a room."""

from dataclasses import dataclass
from typing import Any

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

ROOM_TYPES: tuple[str, ...] = (
    "living_room",
    "bedroom",
    "children_room",
    "office",
    "kitchen",
    "bathroom",
    "other",
)
DEFAULT_ROOM_TYPE = "other"

DEFAULT_VOC_MAX = 150
DEFAULT_PM25_MAX = 15
DEFAULT_PM10_MAX = 45
DEFAULT_MAX_DURATION = 30
DEFAULT_OBSERVATION = 30


@dataclass(frozen=True, slots=True)
class RoomTemplate:
    """Target values of one room type."""

    temperature_min: float
    temperature_max: float
    humidity_max: float
    co2_max: int
    alarm_min_temperature: float
    max_open_duration: int
    return_moisture: float


_TEMPLATES: dict[str, RoomTemplate] = {
    "living_room": RoomTemplate(19, 24, 55, 800, 17, 15, 0),
    "bedroom": RoomTemplate(16, 20, 55, 700, 15, 15, 0),
    "children_room": RoomTemplate(19, 23, 55, 700, 17, 10, 0),
    "office": RoomTemplate(19, 24, 55, 800, 17, 15, 0),
    "kitchen": RoomTemplate(17, 25, 60, 1000, 16, 20, 0.1),
    "bathroom": RoomTemplate(20, 26, 65, 1000, 18, 15, 0.3),
    "other": RoomTemplate(19, 24, 55, 800, 16, 15, 0),
}


def template_values(room_type: str) -> dict[str, Any]:
    """
    Return the pre-filled target values for a room type.

    Args:
        room_type: One of ROOM_TYPES; an unknown type falls back to "other".

    Returns:
        The values keyed by the room's configuration keys.

    """
    template = _TEMPLATES.get(room_type, _TEMPLATES[DEFAULT_ROOM_TYPE])
    return {
        CONF_TEMPERATURE_MIN: template.temperature_min,
        CONF_TEMPERATURE_MAX: template.temperature_max,
        CONF_HUMIDITY_MAX: template.humidity_max,
        CONF_CO2_MAX: template.co2_max,
        CONF_VOC_MAX: DEFAULT_VOC_MAX,
        CONF_PM25_MAX: DEFAULT_PM25_MAX,
        CONF_PM10_MAX: DEFAULT_PM10_MAX,
        CONF_MAX_DURATION: DEFAULT_MAX_DURATION,
        CONF_MAX_OPEN_DURATION: template.max_open_duration,
        CONF_ALARM_MIN_TEMPERATURE: template.alarm_min_temperature,
        CONF_OBSERVATION: DEFAULT_OBSERVATION,
    }


def return_moisture_start(room_type: str) -> float:
    """
    Return the start value of the return moisture share for a room type.

    Args:
        room_type: One of ROOM_TYPES; an unknown type falls back to "other".

    Returns:
        The share of the removed moisture that comes back after closing, 0 to 0.8.

    """
    return _TEMPLATES.get(room_type, _TEMPLATES[DEFAULT_ROOM_TYPE]).return_moisture
