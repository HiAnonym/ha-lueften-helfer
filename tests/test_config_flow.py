"""Setup of the house, its options, and creating, changing and deleting rooms through the UI."""

from typing import Any
from unittest.mock import patch

from pytest_homeassistant.common import MockConfigEntry

from custom_components.lueftassistent import async_setup_entry
from custom_components.lueftassistent.config_flow_handler.config_flow import house_suggestions
from custom_components.lueftassistent.config_flow_handler.schemas import get_room_devices_schema
from custom_components.lueftassistent.const import (
    CONF_ALARM_MIN_TEMPERATURE,
    CONF_AREA,
    CONF_HEATING_LIMIT,
    CONF_HUMIDITY,
    CONF_MAX_DURATION,
    CONF_MOBILE_DEVICES,
    CONF_OUTDOOR_TEMPERATURE,
    CONF_ROOM_NAME,
    CONF_ROOM_TYPE,
    CONF_TEMPERATURE,
    CONF_TEMPERATURE_MAX,
    CONF_TEMPERATURE_MIN,
    CONF_ZONE,
    DOMAIN,
    SUBENTRY_TYPE_ROOM,
)
from custom_components.lueftassistent.utils.room_types import template_values
from homeassistant.config_entries import SOURCE_USER
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import device_registry as dr

SETUP_ENTRY = "custom_components.lueftassistent.async_setup_entry"

NEW_ROOM_DEVICES: dict[str, Any] = {
    CONF_ROOM_NAME: "Schlafzimmer",
    CONF_AREA: "bedroom",
    CONF_ROOM_TYPE: "bedroom",
    CONF_TEMPERATURE: "sensor.schlaf_temperature",
    CONF_HUMIDITY: "sensor.schlaf_humidity",
}


def _devices(data: Any) -> dict[str, Any]:
    """Return only the fields the first room form offers, as the UI would submit them."""
    fields = {str(key) for key in get_room_devices_schema().schema}
    return {key: value for key, value in data.items() if key in fields}


def _suggested(result: dict[str, Any]) -> dict[str, Any]:
    """Return the values a form pre-fills, keyed by field."""
    return {
        str(key): key.description["suggested_value"]
        for key in result["data_schema"].schema
        if key.description and "suggested_value" in key.description
    }


async def test_house_setup_creates_the_entry(hass: HomeAssistant) -> None:
    """The house is set up from the form without any room."""
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert result["type"] is FlowResultType.FORM

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {CONF_ZONE: "zone.home", CONF_MOBILE_DEVICES: ["device_a"], CONF_HEATING_LIMIT: 15},
    )

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"][CONF_MOBILE_DEVICES] == ["device_a"]
    assert not result["result"].subentries


async def test_house_setup_needs_a_phone(hass: HomeAssistant) -> None:
    """At least one phone is required; the form stays open with an error."""
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {CONF_ZONE: "zone.home", CONF_MOBILE_DEVICES: [], CONF_HEATING_LIMIT: 15},
    )

    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {CONF_MOBILE_DEVICES: "no_mobile_devices"}


async def test_house_can_only_be_set_up_once(hass: HomeAssistant, house_entry: MockConfigEntry) -> None:
    """A second house entry is refused."""
    house_entry.add_to_hass(hass)

    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "single_instance_allowed"


async def test_suggestions_only_for_existing_entities(hass: HomeAssistant) -> None:
    """A suggested entity is pre-filled only when it exists in this installation."""
    assert house_suggestions(hass) == {}

    hass.states.async_set("sensor.carport_temperature", "4")
    hass.states.async_set("zone.home", "0")

    assert house_suggestions(hass) == {
        CONF_OUTDOOR_TEMPERATURE: "sensor.carport_temperature",
        CONF_ZONE: "zone.home",
    }

    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert _suggested(result) == house_suggestions(hass)


async def test_options_change_the_house_and_reload_once(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
) -> None:
    """New house settings take effect through one reload."""
    with patch(SETUP_ENTRY, wraps=async_setup_entry) as setup_entry:
        result = await hass.config_entries.options.async_init(init_integration.entry_id)
        assert result["type"] is FlowResultType.MENU
        result = await hass.config_entries.options.async_configure(result["flow_id"], {"next_step_id": "house"})
        assert _suggested(result)[CONF_HEATING_LIMIT] == 15.0

        result = await hass.config_entries.options.async_configure(
            result["flow_id"],
            {CONF_ZONE: "zone.home", CONF_MOBILE_DEVICES: ["device_a", "device_b"], CONF_HEATING_LIMIT: 12},
        )
        await hass.async_block_till_done()

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert init_integration.options[CONF_HEATING_LIMIT] == 12
    assert init_integration.options[CONF_MOBILE_DEVICES] == ["device_a", "device_b"]
    assert setup_entry.call_count == 1


async def test_create_room_prefills_targets_from_the_room_type(
    hass: HomeAssistant,
    house_entry: MockConfigEntry,
) -> None:
    """A new room is created in two steps; the second starts from the room type's template."""
    house_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(house_entry.entry_id)
    await hass.async_block_till_done()

    result = await hass.config_entries.subentries.async_init(
        (house_entry.entry_id, SUBENTRY_TYPE_ROOM),
        context={"source": SOURCE_USER},
    )
    assert result["step_id"] == "user"

    result = await hass.config_entries.subentries.async_configure(result["flow_id"], NEW_ROOM_DEVICES)
    assert result["step_id"] == "targets"
    assert _suggested(result)[CONF_TEMPERATURE_MAX] == 20
    assert _suggested(result)[CONF_ALARM_MIN_TEMPERATURE] == 15

    result = await hass.config_entries.subentries.async_configure(result["flow_id"], template_values("bedroom"))
    await hass.async_block_till_done()

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Schlafzimmer"
    (subentry,) = house_entry.subentries.values()
    assert subentry.subentry_type == SUBENTRY_TYPE_ROOM
    assert subentry.data[CONF_ROOM_TYPE] == "bedroom"
    assert subentry.data[CONF_TEMPERATURE] == "sensor.schlaf_temperature"

    device = dr.async_get(hass).async_get_device_by_identifier((DOMAIN, subentry.subentry_id), house_entry.entry_id)
    assert device is not None
    assert device.name == "Schlafzimmer"


async def test_room_names_are_unique_ignoring_case(hass: HomeAssistant, init_integration: MockConfigEntry) -> None:
    """A new room may not take the name of another room, whatever its capitals; a room may keep its own name."""
    result = await hass.config_entries.subentries.async_init(
        (init_integration.entry_id, SUBENTRY_TYPE_ROOM),
        context={"source": SOURCE_USER},
    )
    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"], {**NEW_ROOM_DEVICES, CONF_ROOM_NAME: " bad "}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {CONF_ROOM_NAME: "name_exists"}

    result = await init_integration.start_subentry_reconfigure_flow(hass, "room_bad")
    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"], _devices(init_integration.subentries["room_bad"].data)
    )
    assert result["step_id"] == "targets"


async def test_room_targets_are_validated(hass: HomeAssistant, house_entry: MockConfigEntry) -> None:
    """Inconsistent ranges keep the target form open."""
    house_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(house_entry.entry_id)
    result = await hass.config_entries.subentries.async_init(
        (house_entry.entry_id, SUBENTRY_TYPE_ROOM),
        context={"source": SOURCE_USER},
    )
    result = await hass.config_entries.subentries.async_configure(result["flow_id"], NEW_ROOM_DEVICES)

    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"],
        {**template_values("bedroom"), CONF_TEMPERATURE_MIN: 21},
    )

    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {CONF_TEMPERATURE_MAX: "temperature_range"}


async def test_reconfigure_keeps_stored_targets_for_the_same_type(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
) -> None:
    """Changing a room keeps its own target values while the room type stays."""
    subentry = init_integration.subentries["room_bad"]
    stored = {**dict(subentry.data), CONF_TEMPERATURE_MIN: 21.5}
    hass.config_entries.async_update_subentry(init_integration, subentry, data=stored)
    await hass.async_block_till_done()

    result = await init_integration.start_subentry_reconfigure_flow(hass, "room_bad")
    assert result["step_id"] == "reconfigure"
    assert _suggested(result)[CONF_ROOM_NAME] == "Bad"

    result = await hass.config_entries.subentries.async_configure(result["flow_id"], _devices(stored))
    assert result["step_id"] == "targets"
    assert _suggested(result)[CONF_TEMPERATURE_MIN] == 21.5

    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"],
        {key: stored[key] for key in template_values("bathroom")} | {CONF_MAX_DURATION: 8},
    )
    await hass.async_block_till_done()

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    assert init_integration.subentries["room_bad"].data[CONF_MAX_DURATION] == 8
    assert init_integration.subentries["room_bad"].data[CONF_TEMPERATURE_MIN] == 21.5


async def test_reconfigure_with_a_new_type_uses_its_template(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
) -> None:
    """Changing the room type pre-fills the targets of the new type."""
    result = await init_integration.start_subentry_reconfigure_flow(hass, "room_bad")

    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"],
        {**_devices(init_integration.subentries["room_bad"].data), CONF_ROOM_TYPE: "bedroom"},
    )

    assert _suggested(result)[CONF_TEMPERATURE_MAX] == 20
    assert _suggested(result)[CONF_ALARM_MIN_TEMPERATURE] == 15


async def test_delete_room_removes_its_device_and_entities(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
) -> None:
    """Deleting a room removes its device; the other room stays."""
    hass.config_entries.async_remove_subentry(init_integration, "room_bad")
    await hass.async_block_till_done()

    device_registry = dr.async_get(hass)
    assert device_registry.async_get_device_by_identifier((DOMAIN, "room_bad"), init_integration.entry_id) is None
    assert device_registry.async_get_device_by_identifier((DOMAIN, "room_buero"), init_integration.entry_id) is not None
    assert hass.states.get("switch.bad_ventilation") is None
    assert hass.states.get("switch.buro_ventilation") is not None
