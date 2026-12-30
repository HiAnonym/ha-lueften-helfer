"""One device per room carries the ventilation switch and the window sensor."""

from pytest_homeassistant.common import MockConfigEntry

from custom_components.lueftassistent.const import DOMAIN
from homeassistant.components.button import SERVICE_PRESS
from homeassistant.const import (
    ATTR_ENTITY_ID,
    SERVICE_TOGGLE,
    SERVICE_TURN_OFF,
    SERVICE_TURN_ON,
    STATE_OFF,
    STATE_ON,
    STATE_UNKNOWN,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er


async def test_each_room_is_one_device_owned_by_its_subentry(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
) -> None:
    """A room is a single device of the house entry and of its own subentry; the house has a device of its own."""
    device_registry = dr.async_get(hass)
    house = device_registry.async_get_device_by_identifier(
        (DOMAIN, init_integration.entry_id), init_integration.entry_id
    )
    assert house is not None
    devices = dr.async_entries_for_config_entry(device_registry, init_integration.entry_id)

    assert {device.name for device in devices} == {"Ventilation", "Lüftassistent"}
    for subentry_id in ("room_bad", "room_buero"):
        device = device_registry.async_get_device_by_identifier((DOMAIN, subentry_id), init_integration.entry_id)
        assert device is not None
        assert device.config_entry_id == init_integration.entry_id
        assert device.config_subentry_id == subentry_id
        assert device.via_device_id == house.id


async def test_the_house_device_exists_before_the_room_devices_point_at_it(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
) -> None:
    """The house device carries no parent itself and both rooms are reached through it."""
    device_registry = dr.async_get(hass)
    house = device_registry.async_get_device_by_identifier(
        (DOMAIN, init_integration.entry_id), init_integration.entry_id
    )

    assert house is not None
    assert house.via_device_id is None
    rooms = [
        device
        for device in dr.async_entries_for_config_entry(device_registry, init_integration.entry_id)
        if device.id != house.id
    ]
    assert {device.via_device_id for device in rooms} == {house.id}


async def test_each_room_has_both_entities(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    entity_registry: er.EntityRegistry,
) -> None:
    """Every room gets a switch and a window sensor with unique IDs per room."""
    unique_ids = {
        entry.unique_id for entry in er.async_entries_for_config_entry(entity_registry, init_integration.entry_id)
    }

    per_room = {
        "ventilation",
        "window_open",
        "status",
        "ends_at",
        "remaining",
        "recommended_duration",
        "heat_loss_last",
        "heat_loss_total",
        "run_count",
        "exchange_rate",
        "return_moisture",
        "reset_learning",
        "last_run",
        "ventilation_calendar",
    }
    assert unique_ids == {f"room_bad_{key}" for key in per_room} | {f"room_buero_{key}" for key in per_room} | {
        "room_bad_learn_from_openings",
        "room_bad_opening_count",
        "room_buero_window_closed",
        f"{init_integration.entry_id}_export_protocol",
    }


async def test_switch_toggles_ventilation(hass: HomeAssistant, init_integration: MockConfigEntry) -> None:
    """The switch turns on, off and toggles, as a double tap on a dashboard does."""
    entity_id = "switch.bad_ventilation_airing"
    assert hass.states.get(entity_id).state == STATE_OFF

    await hass.services.async_call("switch", SERVICE_TURN_ON, {ATTR_ENTITY_ID: entity_id}, blocking=True)
    assert hass.states.get(entity_id).state == STATE_ON

    await hass.services.async_call("switch", SERVICE_TOGGLE, {ATTR_ENTITY_ID: entity_id}, blocking=True)
    assert hass.states.get(entity_id).state == STATE_OFF

    await hass.services.async_call("switch", SERVICE_TURN_ON, {ATTR_ENTITY_ID: entity_id}, blocking=True)
    await hass.services.async_call("switch", SERVICE_TURN_OFF, {ATTR_ENTITY_ID: entity_id}, blocking=True)
    assert hass.states.get(entity_id).state == STATE_OFF


async def test_window_sensor_follows_contacts_and_switch(
    hass: HomeAssistant, init_integration: MockConfigEntry
) -> None:
    """With contacts the sensor follows them; without contacts it follows the switch."""
    hass.states.async_set("binary_sensor.bad_fenster", STATE_ON)
    await hass.async_block_till_done()
    assert hass.states.get("binary_sensor.bad_ventilation_window_open").state == STATE_ON

    await hass.services.async_call(
        "switch", SERVICE_TURN_ON, {ATTR_ENTITY_ID: "switch.buro_ventilation_airing"}, blocking=True
    )
    assert hass.states.get("binary_sensor.buro_ventilation_window_open").state == STATE_ON


async def test_ventilation_sensors_of_a_room(hass: HomeAssistant, init_integration: MockConfigEntry) -> None:
    """Status, end time, remaining time and recommended duration are provided per room."""
    assert hass.states.get("sensor.bad_ventilation_status").state == "idle"
    assert hass.states.get("sensor.bad_ventilation_done_at").state == STATE_UNKNOWN
    assert hass.states.get("sensor.bad_ventilation_remaining_time").state == STATE_UNKNOWN
    assert hass.states.get("sensor.bad_ventilation_recommended_duration").state == "30"

    hass.states.async_set("binary_sensor.bad_fenster", STATE_ON)
    await hass.services.async_call(
        "switch", SERVICE_TURN_ON, {ATTR_ENTITY_ID: "switch.bad_ventilation_airing"}, blocking=True
    )
    await hass.async_block_till_done()

    assert hass.states.get("sensor.bad_ventilation_status").state == "airing"
    assert hass.states.get("sensor.bad_ventilation_remaining_time").state == "30.0"
    assert hass.states.get("sensor.bad_ventilation_done_at").state != STATE_UNKNOWN


async def test_button_only_for_rooms_without_contacts(hass: HomeAssistant, init_integration: MockConfigEntry) -> None:
    """The confirmation button exists only where no contact reports the window, and it ends the run."""
    assert hass.states.get("button.bad_ventilation_window_is_closed") is None

    await hass.services.async_call(
        "switch", SERVICE_TURN_ON, {ATTR_ENTITY_ID: "switch.buro_ventilation_airing"}, blocking=True
    )
    assert hass.states.get("sensor.buro_ventilation_status").state == "airing"
    assert hass.states.get("binary_sensor.buro_ventilation_window_open").state == STATE_ON

    await hass.services.async_call(
        "button",
        SERVICE_PRESS,
        {ATTR_ENTITY_ID: "button.buro_ventilation_window_is_closed"},
        blocking=True,
    )

    assert hass.states.get("switch.buro_ventilation_airing").state == STATE_OFF
    assert hass.states.get("sensor.buro_ventilation_status").state == "observing"
    assert hass.states.get("binary_sensor.buro_ventilation_window_open").state == STATE_OFF


async def test_button_is_removed_when_a_room_gains_a_contact(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    entity_registry: er.EntityRegistry,
) -> None:
    """A room that now has a contact no longer keeps the confirmation button, not even as an unavailable entity."""
    assert entity_registry.async_get("button.buro_ventilation_window_is_closed") is not None
    subentry = init_integration.subentries["room_buero"]

    hass.config_entries.async_update_subentry(
        init_integration,
        subentry,
        data={**subentry.data, "window_contacts": ["binary_sensor.buro_fenster"]},
    )
    await hass.async_block_till_done()

    assert entity_registry.async_get("button.buro_ventilation_window_is_closed") is None
