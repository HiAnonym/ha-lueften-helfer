"""Sensor descriptions for the openings nobody started a run for; only rooms with a window contact have them."""

from typing import Any

from custom_components.lueftassistent.coordinator import RoomData
from homeassistant.const import EntityCategory

from .entity import LueftassistentSensorEntityDescription


def _attributes(data: RoomData) -> dict[str, Any]:
    last = {key: value for key, value in (data.last_opening or {}).items() if key != "reason"}
    return {"short_openings": data.short_opening_count, **last}


OPENING_DESCRIPTIONS: tuple[LueftassistentSensorEntityDescription, ...] = (
    LueftassistentSensorEntityDescription(
        key="opening_count",
        translation_key="opening_count",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda data: data.opening_count,
        attributes_fn=_attributes,
    ),
)
