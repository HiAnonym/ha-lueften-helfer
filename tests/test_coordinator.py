"""The room coordinator derives the window state from the contacts, or from the switch without contacts."""

from pytest_homeassistant.common import MockConfigEntry

from custom_components.lueftassistent.coordinator import RoomCoordinator
from homeassistant.const import STATE_OFF, STATE_ON, STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant


def _coordinator(entry: MockConfigEntry, subentry_id: str) -> RoomCoordinator:
    return entry.runtime_data.rooms[subentry_id]


async def test_any_open_contact_opens_the_window(hass: HomeAssistant, init_integration: MockConfigEntry) -> None:
    """The contacts are combined with OR."""
    room = _coordinator(init_integration, "room_bad")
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
    """A contact that is unavailable counts as closed and raises nothing."""
    room = _coordinator(init_integration, "room_bad")

    hass.states.async_set("binary_sensor.bad_fenster", STATE_UNAVAILABLE)
    await hass.async_block_till_done()

    assert room.last_update_success
    assert room.data.window_open is False


async def test_without_contacts_the_switch_is_the_window(init_integration: MockConfigEntry) -> None:
    """A room without contacts counts as open exactly while it ventilates."""
    room = _coordinator(init_integration, "room_buero")
    assert room.data.window_open is False

    await room.async_set_ventilating(ventilating=True)
    assert room.data.ventilating is True
    assert room.data.window_open is True

    await room.async_set_ventilating(ventilating=False)
    assert room.data.window_open is False


async def test_switch_does_not_open_a_window_with_contacts(init_integration: MockConfigEntry) -> None:
    """With contacts, ventilating alone does not make the window open."""
    room = _coordinator(init_integration, "room_bad")

    await room.async_set_ventilating(ventilating=True)

    assert room.data.ventilating is True
    assert room.data.window_open is False
