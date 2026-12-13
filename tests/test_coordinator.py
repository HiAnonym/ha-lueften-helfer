"""The room coordinator derives the window state from the contacts, or from the switch without contacts."""

from datetime import timedelta

from freezegun.api import FrozenDateTimeFactory
from pytest_homeassistant.common import MockConfigEntry, async_fire_time_changed

from custom_components.lueftassistent.coordinator import RoomCoordinator
from homeassistant.const import STATE_OFF, STATE_ON, STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util


def _coordinator(entry: MockConfigEntry, subentry_id: str) -> RoomCoordinator:
    return entry.runtime_data.rooms[subentry_id]


async def test_any_open_contact_opens_the_window(hass: HomeAssistant, init_integration: MockConfigEntry) -> None:
    """The contacts are combined with OR."""
    room = _coordinator(init_integration, "room_bad")
    hass.states.async_set("binary_sensor.bad_fenster", STATE_OFF)
    hass.states.async_set("binary_sensor.bad_dach", STATE_OFF)
    await hass.async_block_till_done()
    assert room.data.window_open is False

    hass.states.async_set("binary_sensor.bad_dach", STATE_ON)
    await hass.async_block_till_done()
    assert room.data.window_open is True

    hass.states.async_set("binary_sensor.bad_fenster", STATE_ON)
    hass.states.async_set("binary_sensor.bad_dach", STATE_OFF)
    await hass.async_block_till_done()
    assert room.data.window_open is True

    hass.states.async_set("binary_sensor.bad_fenster", STATE_OFF)
    await hass.async_block_till_done()
    assert room.data.window_open is False


async def test_unavailable_contact_is_no_error(hass: HomeAssistant, init_integration: MockConfigEntry) -> None:
    """A contact that is unavailable leaves the window state unknown and raises nothing."""
    room = _coordinator(init_integration, "room_bad")

    hass.states.async_set("binary_sensor.bad_fenster", STATE_UNAVAILABLE)
    await hass.async_block_till_done()

    assert room.last_update_success
    assert room.data.window_open is None

    hass.states.async_set("binary_sensor.bad_dach", STATE_ON)
    await hass.async_block_till_done()
    assert room.data.window_open is True


async def test_without_contacts_the_switch_is_the_window(init_integration: MockConfigEntry) -> None:
    """A room without contacts counts as open exactly while it ventilates."""
    room = _coordinator(init_integration, "room_buero")
    assert room.data.window_open is False

    await room.async_set_ventilating(ventilating=True)
    assert room.data.ventilating is True
    assert room.data.window_open is True

    await room.async_set_ventilating(ventilating=False)
    assert room.data.window_open is False


async def test_switch_does_not_open_a_window_with_contacts(
    hass: HomeAssistant, init_integration: MockConfigEntry
) -> None:
    """With contacts, ventilating alone does not make the window open."""
    room = _coordinator(init_integration, "room_bad")
    hass.states.async_set("binary_sensor.bad_fenster", STATE_OFF)
    hass.states.async_set("binary_sensor.bad_dach", STATE_OFF)
    await hass.async_block_till_done()

    await room.async_set_ventilating(ventilating=True)

    assert room.data.ventilating is True
    assert room.data.window_open is False


async def test_recommended_duration_follows_the_outdoor_temperature(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
) -> None:
    """Without an outdoor sensor the maximum duration applies; with one, the rule of thumb."""
    room = _coordinator(init_integration, "room_buero")
    assert room.data.recommended_minutes == 30

    hass.config_entries.async_update_entry(
        init_integration,
        options={**init_integration.options, "outdoor_temperature": "sensor.carport_temperature"},
    )
    await hass.async_block_till_done()
    hass.states.async_set("sensor.carport_temperature", "6")
    await hass.async_block_till_done()
    room = _coordinator(init_integration, "room_buero")
    assert room.data.recommended_minutes == 11

    hass.states.async_set("sensor.carport_temperature", STATE_UNAVAILABLE)
    await hass.async_block_till_done()
    assert room.data.recommended_minutes == 30


async def test_status_and_remaining_time_while_ventilating(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Contacts decide between waiting and airing; the remaining time counts down from the window opening."""
    room = _coordinator(init_integration, "room_bad")
    assert room.data.status == "idle"
    assert room.data.remaining is None

    await room.async_set_ventilating(ventilating=True)
    assert room.data.status == "waiting_for_open"
    assert room.data.ends_at is None

    hass.states.async_set("binary_sensor.bad_fenster", STATE_ON)
    await hass.async_block_till_done()
    assert room.data.status == "airing"
    assert room.data.remaining == timedelta(minutes=30)
    assert room.data.ends_at == dt_util.utcnow() + timedelta(minutes=30)

    freezer.tick(timedelta(minutes=10))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert room.data.remaining == timedelta(minutes=20)

    await room.async_set_ventilating(ventilating=False)
    assert room.data.status == "idle"
    assert room.data.ends_at is None


async def test_outdoor_temperature_is_read_in_celsius(hass: HomeAssistant, init_integration: MockConfigEntry) -> None:
    """A Fahrenheit sensor is converted; a non-finite value counts as unknown."""
    hass.config_entries.async_update_entry(
        init_integration,
        options={**init_integration.options, "outdoor_temperature": "sensor.carport_temperature"},
    )
    await hass.async_block_till_done()
    room = _coordinator(init_integration, "room_buero")

    hass.states.async_set("sensor.carport_temperature", "50", {"unit_of_measurement": "°F"})
    await hass.async_block_till_done()
    assert room.data.recommended_minutes == 15

    hass.states.async_set("sensor.carport_temperature", "nan", {"unit_of_measurement": "°C"})
    await hass.async_block_till_done()
    assert room.data.recommended_minutes == 30


async def test_unchanged_data_does_not_notify_the_entities(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
) -> None:
    """An outdoor update that leaves the recommendation unchanged writes nothing."""
    hass.config_entries.async_update_entry(
        init_integration,
        options={**init_integration.options, "outdoor_temperature": "sensor.carport_temperature"},
    )
    await hass.async_block_till_done()
    room = _coordinator(init_integration, "room_buero")
    hass.states.async_set("sensor.carport_temperature", "6.0")
    await hass.async_block_till_done()

    notified: list[None] = []
    room.async_add_listener(lambda: notified.append(None))
    hass.states.async_set("sensor.carport_temperature", "6.2")
    await hass.async_block_till_done()
    assert notified == []

    hass.states.async_set("sensor.carport_temperature", "9")
    await hass.async_block_till_done()
    assert len(notified) == 1


async def test_clearing_the_outdoor_sensor_in_the_options_takes_effect(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
) -> None:
    """A field left out of the saved options is cleared, even though the setup data still holds it."""
    hass.config_entries.async_update_entry(
        init_integration,
        data={**init_integration.data, "outdoor_temperature": "sensor.carport_temperature"},
    )
    await hass.async_block_till_done()
    hass.states.async_set("sensor.carport_temperature", "6")
    await hass.async_block_till_done()
    assert _coordinator(init_integration, "room_buero").data.recommended_minutes == 11

    hass.config_entries.async_update_entry(init_integration, options={"zone": "zone.home", "mobile_devices": ["a"]})
    await hass.async_block_till_done()

    assert _coordinator(init_integration, "room_buero").data.recommended_minutes == 30
