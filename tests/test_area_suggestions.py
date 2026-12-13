"""Room type and sensor suggestions taken from an area."""

import pytest
from pytest_homeassistant.common import MockConfigEntry

from custom_components.lueftassistent.const import DOMAIN
from custom_components.lueftassistent.utils.area_suggestions import suggest_room_type, suggest_sensors
from homeassistant.core import HomeAssistant
from homeassistant.helpers import area_registry as ar, device_registry as dr, entity_registry as er


@pytest.mark.parametrize(
    ("area_name", "room_type"),
    [
        ("Bad", "bathroom"),
        ("Badezimmer OG", "bathroom"),
        ("Küche", "kitchen"),
        ("Kinderzimmer", "children_room"),
        ("Kinderschlafzimmer", "children_room"),
        ("Schlafzimmer", "bedroom"),
        ("Büro", "office"),
        ("Arbeitszimmer", "office"),
        ("Wohnzimmer", "living_room"),
        ("Flur", "other"),
    ],
)
def test_room_type_from_the_area_name(area_name: str, room_type: str) -> None:
    """The area name decides the suggested type; unknown names fall back to the default."""
    assert suggest_room_type(area_name) == room_type


def _add(
    hass: HomeAssistant,
    domain: str,
    object_id: str,
    device_class: str | None,
    *,
    device_id: str | None = None,
    area_id: str | None = None,
    platform: str = "test",
    **kwargs: object,
) -> None:
    er.async_get(hass).async_get_or_create(
        domain,
        platform,
        object_id,
        suggested_object_id=object_id,
        device_id=device_id,
        original_device_class=device_class,
        **kwargs,
    )
    if area_id:
        er.async_get(hass).async_update_entity(f"{domain}.{object_id}", area_id=area_id)


async def test_sensors_come_from_the_area(hass: HomeAssistant) -> None:
    """Only the area's entities count, a device that measures both is preferred, and all window contacts are taken."""
    config_entry = MockConfigEntry(domain="test")
    config_entry.add_to_hass(hass)
    area = ar.async_get(hass).async_create("Testbad").id
    other_area = ar.async_get(hass).async_create("Testküche").id
    devices = dr.async_get(hass)
    both = devices.async_get_or_create(config_entry_id=config_entry.entry_id, identifiers={("test", "both")})
    devices.async_update_device(both.id, area_id=area)

    _add(hass, "sensor", "a_alone_temperature", "temperature", area_id=area)
    _add(hass, "sensor", "b_both_temperature", "temperature", device_id=both.id)
    _add(hass, "sensor", "b_both_humidity", "humidity", device_id=both.id)
    _add(hass, "sensor", "c_alone_humidity", "humidity", area_id=area)
    _add(hass, "sensor", "kitchen_co2", "carbon_dioxide", area_id=other_area)
    _add(hass, "sensor", "bad_co2", "carbon_dioxide", area_id=area)
    _add(hass, "sensor", "bad_pm25", "pm25", area_id=area)
    _add(hass, "sensor", "bad_pm10", "pm10", area_id=area)
    _add(hass, "sensor", "bad_voc", None, area_id=area)
    _add(hass, "binary_sensor", "window", "window", area_id=area)
    _add(hass, "binary_sensor", "door", "door", area_id=area)
    _add(hass, "binary_sensor", "roof", "opening", area_id=area)
    _add(hass, "binary_sensor", "motion", "motion", area_id=area)
    _add(hass, "binary_sensor", "hidden_window", "window", area_id=area, hidden_by=er.RegistryEntryHider.USER)
    _add(hass, "binary_sensor", "own_window", "window", area_id=area, platform=DOMAIN)
    _add(hass, "climate", "bad_heater", None, area_id=area)

    assert suggest_sensors(hass, area) == {
        "temperature": "sensor.b_both_temperature",
        "humidity": "sensor.b_both_humidity",
        "window_contacts": ["binary_sensor.door", "binary_sensor.roof", "binary_sensor.window"],
        "voc": "sensor.bad_voc",
        "pm25": "sensor.bad_pm25",
        "pm10": "sensor.bad_pm10",
        "co2": "sensor.bad_co2",
        "thermostat": "climate.bad_heater",
    }


async def test_an_empty_area_suggests_nothing(hass: HomeAssistant) -> None:
    """Without matching entities no key is suggested."""
    area = ar.async_get(hass).async_create("Flur").id

    assert suggest_sensors(hass, area) == {}
