"""Repair issues for a configured sensor that no longer exists and for a phone that can no longer be notified."""

from datetime import timedelta
from typing import Any

from freezegun.api import FrozenDateTimeFactory
from pytest_homeassistant.common import MockConfigEntry, async_fire_time_changed, async_mock_service

from custom_components.lueftassistent.const import (
    CONF_AREA,
    CONF_HEATING_LIMIT,
    CONF_HUMIDITY,
    CONF_MOBILE_DEVICES,
    CONF_OUTDOOR_TEMPERATURE,
    CONF_ROOM_NAME,
    CONF_ROOM_TYPE,
    CONF_TEMPERATURE,
    CONF_THERMOSTAT,
    CONF_WEATHER,
    CONF_ZONE,
    DOMAIN,
    SUBENTRY_TYPE_ROOM,
)
from custom_components.lueftassistent.utils.room_types import template_values
from homeassistant.config_entries import ConfigSubentryData
from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, issue_registry as ir

TEMPERATURE = "sensor.raum_temperature"
HUMIDITY = "sensor.raum_humidity"
OUTDOOR = "sensor.out_temperature"
PHONE = "Anna Phone"
PHONE_SERVICE = "mobile_app_anna_phone"


def _phone(hass: HomeAssistant, *, service: bool = True) -> str:
    mobile = MockConfigEntry(domain="mobile_app", data={"device_name": PHONE})
    mobile.add_to_hass(hass)
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=mobile.entry_id, identifiers={("mobile_app", PHONE)}, name=PHONE
    )
    if service:
        async_mock_service(hass, "notify", PHONE_SERVICE)
    return device.id


def _entry(devices: list[str], **house: Any) -> MockConfigEntry:
    room = {
        CONF_ROOM_NAME: "Raum",
        CONF_AREA: "raum",
        CONF_ROOM_TYPE: "other",
        CONF_TEMPERATURE: TEMPERATURE,
        CONF_HUMIDITY: HUMIDITY,
        CONF_THERMOSTAT: "climate.raum",
        **template_values("other"),
    }
    return MockConfigEntry(
        domain=DOMAIN,
        title="Lüftassistent",
        data={
            CONF_ZONE: "zone.home",
            CONF_WEATHER: "weather.home",
            CONF_MOBILE_DEVICES: devices,
            CONF_HEATING_LIMIT: 15.0,
            CONF_OUTDOOR_TEMPERATURE: OUTDOOR,
            **house,
        },
        subentries_data=[
            ConfigSubentryData(
                data=room, subentry_type=SUBENTRY_TYPE_ROOM, title="Raum", unique_id=None, subentry_id="room_1"
            )
        ],
    )


def _sensors(hass: HomeAssistant) -> None:
    hass.states.async_set(TEMPERATURE, 21)
    hass.states.async_set(HUMIDITY, 50)
    hass.states.async_set(OUTDOOR, 2)


async def _setup(hass: HomeAssistant, entry: MockConfigEntry) -> MockConfigEntry:
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def _wait(hass: HomeAssistant, freezer: FrozenDateTimeFactory, minutes: int) -> None:
    freezer.tick(timedelta(minutes=minutes))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()


def _issues(hass: HomeAssistant) -> set[str]:
    return {issue_id for (domain, issue_id) in ir.async_get(hass).issues if domain == DOMAIN}


async def test_a_room_sensor_gone_for_an_hour_raises_an_issue_that_clears_when_it_is_back(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """A deleted or renamed room sensor has no state; after an hour that is a repair issue naming room and sensor."""
    _sensors(hass)
    hass.states.async_remove(HUMIDITY)
    await _setup(hass, _entry([_phone(hass)]))
    issue_id = f"sensor_missing_{HUMIDITY}"

    await _wait(hass, freezer, 59)
    assert issue_id not in _issues(hass)
    await _wait(hass, freezer, 2)
    issue = ir.async_get(hass).async_get_issue(DOMAIN, issue_id)
    assert issue is not None
    assert issue.translation_key == "sensor_missing"
    assert issue.translation_placeholders == {"sensor": HUMIDITY, "room": "Raum"}
    assert issue.is_fixable is False

    hass.states.async_set(HUMIDITY, 55)
    await hass.async_block_till_done()
    assert issue_id not in _issues(hass)


async def test_an_unavailable_sensor_is_not_missing(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    """A sensor that is only unavailable still exists, so no issue is raised, however long it lasts."""
    _sensors(hass)
    hass.states.async_set(TEMPERATURE, STATE_UNAVAILABLE)
    hass.states.async_set(OUTDOOR, STATE_UNAVAILABLE)
    await _setup(hass, _entry([_phone(hass)]))

    await _wait(hass, freezer, 3 * 60)

    assert _issues(hass) == set()


async def test_weather_zone_and_thermostat_never_raise_an_issue(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """Only room and outdoor sensors and phones are watched; the weather, the zone and the thermostat are not."""
    _sensors(hass)
    await _setup(hass, _entry([_phone(hass)]))

    await _wait(hass, freezer, 2 * 60)

    assert _issues(hass) == set()


async def test_a_missing_outdoor_sensor_raises_its_own_issue(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """The outdoor sensor of the house points to the house settings, not to a room."""
    _sensors(hass)
    hass.states.async_remove(OUTDOOR)
    await _setup(hass, _entry([_phone(hass)]))

    await _wait(hass, freezer, 61)

    issue = ir.async_get(hass).async_get_issue(DOMAIN, f"outdoor_sensor_missing_{OUTDOOR}")
    assert issue is not None
    assert issue.translation_key == "outdoor_sensor_missing"
    assert issue.translation_placeholders == {"sensor": OUTDOOR}


async def test_missing_since_survives_a_reload(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    """The hour counts from when the sensor went away, not from the last restart."""
    _sensors(hass)
    hass.states.async_remove(HUMIDITY)
    entry = await _setup(hass, _entry([_phone(hass)]))
    await _wait(hass, freezer, 40)

    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    await _wait(hass, freezer, 21)

    assert f"sensor_missing_{HUMIDITY}" in _issues(hass)


async def test_a_phone_without_notify_service_raises_an_issue_after_an_hour(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """A phone whose Companion app no longer offers a notify service is reported once an hour has passed."""
    _sensors(hass)
    device_id = _phone(hass, service=False)
    await _setup(hass, _entry([device_id]))
    issue_id = f"phone_missing_{device_id}"

    await _wait(hass, freezer, 30)
    assert issue_id not in _issues(hass)
    await _wait(hass, freezer, 31)
    issue = ir.async_get(hass).async_get_issue(DOMAIN, issue_id)
    assert issue is not None
    assert issue.translation_key == "phone_missing"
    assert issue.translation_placeholders == {"phone": PHONE}

    async_mock_service(hass, "notify", PHONE_SERVICE)
    await hass.async_block_till_done()
    assert issue_id not in _issues(hass)


async def test_a_phone_whose_service_comes_late_after_a_start_raises_nothing(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """The Companion app registers its services after Home Assistant started; within the hour that is no problem."""
    _sensors(hass)
    device_id = _phone(hass, service=False)
    await _setup(hass, _entry([device_id]))

    await _wait(hass, freezer, 10)
    async_mock_service(hass, "notify", PHONE_SERVICE)
    await hass.async_block_till_done()
    await _wait(hass, freezer, 2 * 60)

    assert _issues(hass) == set()


async def test_a_deleted_phone_raises_an_issue_with_its_device_id(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """A phone whose device is gone can only be named by the ID the house settings still hold."""
    _sensors(hass)
    await _setup(hass, _entry(["gone_device"]))

    await _wait(hass, freezer, 61)

    issue = ir.async_get(hass).async_get_issue(DOMAIN, "phone_missing_gone_device")
    assert issue is not None
    assert issue.translation_placeholders == {"phone": "gone_device"}


async def test_issues_of_things_no_longer_configured_are_removed(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """Taking a missing phone out of the house settings removes its issue with the next start."""
    _sensors(hass)
    entry = await _setup(hass, _entry(["gone_device"]))
    await _wait(hass, freezer, 61)
    assert "phone_missing_gone_device" in _issues(hass)

    hass.config_entries.async_update_entry(entry, options={**entry.data, CONF_MOBILE_DEVICES: []})
    await hass.async_block_till_done()

    assert _issues(hass) == set()
