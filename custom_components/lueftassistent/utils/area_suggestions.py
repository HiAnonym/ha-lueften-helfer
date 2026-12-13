"""Suggestions for a new room taken from its area: the room type and the sensors that belong to it."""

from collections.abc import Iterable
from typing import Any

from custom_components.lueftassistent.const import (
    CONF_CO2,
    CONF_HUMIDITY,
    CONF_PM10,
    CONF_PM25,
    CONF_TEMPERATURE,
    CONF_THERMOSTAT,
    CONF_VOC,
    CONF_WINDOW_CONTACTS,
    DOMAIN,
)
from custom_components.lueftassistent.utils.room_types import DEFAULT_ROOM_TYPE
from homeassistant.components.binary_sensor import BinarySensorDeviceClass
from homeassistant.components.sensor import SensorDeviceClass
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er

ROOM_TYPE_KEYWORDS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("children_room", ("kinder", "child", "kids")),
    ("bedroom", ("schlaf", "bedroom")),
    ("bathroom", ("bad", "bath", "dusche", "shower")),
    ("kitchen", ("küche", "kueche", "kuche", "kitchen")),
    ("office", ("büro", "buero", "arbeit", "office", "study")),
    ("living_room", ("wohn", "living")),
)

WINDOW_CLASSES = frozenset(
    {BinarySensorDeviceClass.WINDOW, BinarySensorDeviceClass.DOOR, BinarySensorDeviceClass.OPENING}
)
VOC_CLASSES = frozenset(
    {SensorDeviceClass.VOLATILE_ORGANIC_COMPOUNDS, SensorDeviceClass.VOLATILE_ORGANIC_COMPOUNDS_PARTS}
)


def suggest_room_type(area_name: str) -> str:
    """
    Guess the room type from the name of the area.

    Returns:
        The matching room type, or the default type when no keyword fits.

    """
    name = area_name.casefold()
    for room_type, keywords in ROOM_TYPE_KEYWORDS:
        if any(keyword in name for keyword in keywords):
            return room_type
    return DEFAULT_ROOM_TYPE


def _entities_of_area(hass: HomeAssistant, area_id: str) -> list[er.RegistryEntry]:
    """Return the usable entities of other integrations in the area, directly or through their device."""
    entity_registry = er.async_get(hass)
    device_registry = dr.async_get(hass)
    found: list[er.RegistryEntry] = []
    for entry in entity_registry.entities.values():
        if entry.platform == DOMAIN or entry.disabled_by or entry.hidden_by:
            continue
        device = device_registry.async_get(entry.device_id) if entry.device_id else None
        if (entry.area_id or (device.area_id if device else None)) == area_id:
            found.append(entry)
    return sorted(found, key=lambda entry: entry.entity_id)


def _device_class(entry: er.RegistryEntry) -> str | None:
    return entry.device_class or entry.original_device_class


def _first(entries: Iterable[er.RegistryEntry]) -> str | None:
    return next((entry.entity_id for entry in entries), None)


def suggest_sensors(hass: HomeAssistant, area_id: str) -> dict[str, Any]:
    """
    Pick the sensors of the area for the room form.

    Temperature and humidity come from one device that measures both when there is one. Every window, door and
    opening contact of the area is taken. What the area does not have is left out.

    Returns:
        The suggested values keyed by the room's configuration keys.

    """
    entries = _entities_of_area(hass, area_id)
    sensors = [entry for entry in entries if entry.domain == "sensor"]

    def of_class(*classes: str) -> list[er.RegistryEntry]:
        return [entry for entry in sensors if _device_class(entry) in classes]

    temperatures = of_class(SensorDeviceClass.TEMPERATURE)
    humidities = of_class(SensorDeviceClass.HUMIDITY)
    temperature = _first(temperatures)
    humidity = _first(humidities)
    humidity_devices = {entry.device_id: entry for entry in reversed(humidities) if entry.device_id}
    for candidate in temperatures:
        if candidate.device_id in humidity_devices:
            temperature = candidate.entity_id
            humidity = humidity_devices[candidate.device_id].entity_id
            break

    voc = of_class(*VOC_CLASSES) or [entry for entry in sensors if "voc" in entry.entity_id.casefold()]
    contacts = [
        entry.entity_id
        for entry in entries
        if entry.domain == "binary_sensor" and _device_class(entry) in WINDOW_CLASSES
    ]
    suggestions: dict[str, Any] = {
        CONF_TEMPERATURE: temperature,
        CONF_HUMIDITY: humidity,
        CONF_WINDOW_CONTACTS: contacts or None,
        CONF_VOC: _first(voc),
        CONF_PM25: _first(of_class(SensorDeviceClass.PM25)),
        CONF_PM10: _first(of_class(SensorDeviceClass.PM10)),
        CONF_CO2: _first(of_class(SensorDeviceClass.CO2)),
        CONF_THERMOSTAT: _first(entry for entry in entries if entry.domain == "climate"),
    }
    return {key: value for key, value in suggestions.items() if value is not None}


__all__ = ["suggest_room_type", "suggest_sensors"]
