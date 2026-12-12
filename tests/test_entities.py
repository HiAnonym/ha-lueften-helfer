"""One device per room carries the ventilation switch and the window sensor."""

from pytest_homeassistant.common import MockConfigEntry

from custom_components.lueftassistent.const import DOMAIN
from homeassistant.const import ATTR_ENTITY_ID, SERVICE_TOGGLE, SERVICE_TURN_OFF, SERVICE_TURN_ON, STATE_OFF, STATE_ON
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er


async def test_each_room_is_one_device_owned_by_its_subentry(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
) -> None:
    """A room is a single device of the house entry and of its own subentry."""
    device_registry = dr.async_get(hass)
    devices = dr.async_entries_for_config_entry(device_registry, init_integration.entry_id)

    assert {device.name for device in devices} == {"Bad", "Büro"}
    for subentry_id in ("room_bad", "room_buero"):
        device = device_registry.async_get_device_by_identifier((DOMAIN, subentry_id), init_integration.entry_id)
        assert device is not None
        assert device.config_entry_id == init_integration.entry_id
        assert device.config_subentry_id == subentry_id


async def test_each_room_has_both_entities(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    entity_registry: er.EntityRegistry,
) -> None:
    """Every room gets a switch and a window sensor with unique IDs per room."""
    unique_ids = {
        entry.unique_id for entry in er.async_entries_for_config_entry(entity_registry, init_integration.entry_id)
    }

    assert unique_ids == {
        "room_bad_ventilation",
        "room_bad_window_open",
        "room_buero_ventilation",
        "room_buero_window_open",
    }


async def test_switch_toggles_ventilation(hass: HomeAssistant, init_integration: MockConfigEntry) -> None:
    """The switch turns on, off and toggles, as a double tap on a dashboard does."""
    entity_id = "switch.bad_ventilation"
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
    assert hass.states.get("binary_sensor.bad_window_open").state == STATE_ON

    await hass.services.async_call(
        "switch", SERVICE_TURN_ON, {ATTR_ENTITY_ID: "switch.buro_ventilation"}, blocking=True
    )
    assert hass.states.get("binary_sensor.buro_window_open").state == STATE_ON
