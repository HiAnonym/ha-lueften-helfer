"""The learned values of a room in the integration: update, persistence, reset, recompute and use (specification 10)."""

from datetime import timedelta
from typing import Any

from freezegun.api import FrozenDateTimeFactory
import pytest
from pytest_homeassistant.common import MockConfigEntry, async_fire_time_changed

from custom_components.lueftassistent.const import (
    CONF_AREA,
    CONF_HEATING_LIMIT,
    CONF_HUMIDITY,
    CONF_HUMIDITY_MAX,
    CONF_MOBILE_DEVICES,
    CONF_OUTDOOR_ABSOLUTE_HUMIDITY,
    CONF_OUTDOOR_TEMPERATURE,
    CONF_ROOM_NAME,
    CONF_ROOM_TYPE,
    CONF_TEMPERATURE,
    CONF_VOLUME,
    CONF_ZONE,
    DOMAIN,
    SUBENTRY_TYPE_ROOM,
)
from custom_components.lueftassistent.coordinator.learning_state import RoomLearning
from custom_components.lueftassistent.diagnostics import async_get_config_entry_diagnostics
from custom_components.lueftassistent.utils.learning import LEARNING_RULES
from custom_components.lueftassistent.utils.room_types import template_values
from homeassistant.config_entries import ConfigSubentryData
from homeassistant.const import ATTR_ENTITY_ID
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

TEMPERATURE = "sensor.raum_temperature"
HUMIDITY = "sensor.raum_humidity"
OUT_TEMPERATURE = "sensor.out_temperature"
OUT_HUMIDITY = "sensor.out_absolute_humidity"
SWITCH = "switch.raum_ventilation_airing"
RECOMMENDED = "sensor.raum_ventilation_recommended_duration"
RATE = "sensor.raum_ventilation_learned_air_exchange_rate"
RETURN_MOISTURE = "sensor.raum_ventilation_learned_return_moisture_share"
RESET = "button.raum_ventilation_reset_learned_values"
ROOM_ID = "room_1"


def _entry(room_type: str = "office") -> MockConfigEntry:
    room = {
        CONF_ROOM_NAME: "Raum",
        CONF_AREA: "raum",
        CONF_ROOM_TYPE: room_type,
        CONF_TEMPERATURE: TEMPERATURE,
        CONF_HUMIDITY: HUMIDITY,
        CONF_VOLUME: 50,
        **template_values(room_type),
        CONF_HUMIDITY_MAX: 65,
    }
    return MockConfigEntry(
        domain=DOMAIN,
        title="Lüftassistent",
        data={
            CONF_ZONE: "zone.home",
            CONF_MOBILE_DEVICES: ["device_a"],
            CONF_HEATING_LIMIT: 15.0,
            CONF_OUTDOOR_TEMPERATURE: OUT_TEMPERATURE,
            CONF_OUTDOOR_ABSOLUTE_HUMIDITY: OUT_HUMIDITY,
        },
        subentries_data=[
            ConfigSubentryData(
                data=room, subentry_type=SUBENTRY_TYPE_ROOM, title="Raum", unique_id=None, subentry_id=ROOM_ID
            ),
        ],
    )


async def _setup(
    hass: HomeAssistant, *, room_type: str = "office", room: float = 25, humidity: float = 40, outdoor: float = 0
) -> MockConfigEntry:
    hass.states.async_set(OUT_TEMPERATURE, outdoor)
    hass.states.async_set(OUT_HUMIDITY, 3.5)
    hass.states.async_set(TEMPERATURE, room)
    hass.states.async_set(HUMIDITY, humidity)
    entry = _entry(room_type)
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


def _protocol_entry(rate: float, *, start: str, share: float = 0.3) -> dict[str, Any]:
    """Return a valid entry with a mean room temperature of 21 °C and 5 °C outside, so ΔT is 16 K and k is rate / 4."""
    return {
        "raum": "Raum",
        "start": start,
        "ende": start,  # codespell:ignore ende
        "modus": "kontakt",
        "fortgesetzt": False,
        "grund": "done",
        "unterbrochen": False,
        "nachbeobachtung_s": 1800,
        "dauer_s": 600,
        "werte_start": {"t": 21.0},
        "werte_ende": {"t": 21.0},
        "umgebung": {"t_aussen": 5.0},
        "ergebnis": {"luftwechsel_pro_h": rate, "rueckfeuchte_anteil": share},
    }


async def test_t15_through_the_room(hass: HomeAssistant) -> None:
    """Three entries at 12/h and ΔT 16 K give k 3 and 4 min at ΔT 25 K; the fourth moves k to 3.25, the fifth counts 20 %."""
    entry = await _setup(hass)
    room = entry.runtime_data.rooms[ROOM_ID]
    assert hass.states.get(RATE).state == "unknown"

    room.protocol.extend(_protocol_entry(12, start=f"2026-01-0{day}T08:00:00+00:00") for day in (1, 2, 3))
    await room.async_relearn()
    await hass.async_block_till_done()

    assert room.learned["exchange"] == pytest.approx(3.0)
    assert room.learned["exchange_count"] == 3
    assert hass.states.get(RATE).attributes["k"] == pytest.approx(3.0)
    assert hass.states.get(RATE).attributes["entries"] == 3
    assert float(hass.states.get(RATE).state) == pytest.approx(15.0)
    assert hass.states.get(RECOMMENDED).state == "4"

    room.protocol.append(_protocol_entry(16, start="2026-01-04T08:00:00+00:00"))
    await room.async_relearn()
    assert room.learned["exchange"] == pytest.approx(3.25)

    room.protocol.append(_protocol_entry(20, start="2026-01-05T08:00:00+00:00"))
    await room.async_relearn()
    assert room.learned["exchange"] == pytest.approx(3.25 + 0.2 * (5.0 - 3.25))
    assert room.learned["exchange_count"] == 5


async def test_the_rule_of_thumb_holds_until_three_entries(hass: HomeAssistant) -> None:
    """With two entries the recommendation is still 5 minutes plus 1 per °C outside."""
    entry = await _setup(hass, outdoor=2)
    room = entry.runtime_data.rooms[ROOM_ID]
    room.protocol.extend(_protocol_entry(12, start=f"2026-01-0{day}T08:00:00+00:00") for day in (1, 2))
    await room.async_relearn()
    await hass.async_block_till_done()

    assert hass.states.get(RECOMMENDED).state == "7"


async def test_a_finished_run_updates_and_saves_the_learned_values(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, hass_storage: dict[str, Any]
) -> None:
    """A run that ends with a protocol entry teaches the room; the values are written to the store."""
    entry = await _setup(hass, room_type="other", room=22, humidity=82, outdoor=2)
    hass.states.async_set(OUT_HUMIDITY, 4.6)
    room = entry.runtime_data.rooms[ROOM_ID]

    await hass.services.async_call("switch", "turn_on", {ATTR_ENTITY_ID: SWITCH}, blocking=True)
    for step in range(1, 4 * 60 + 1):
        if step == 14:
            hass.states.async_set(TEMPERATURE, 21.3)
            hass.states.async_set(HUMIDITY, 64)
        if step == 18:
            await hass.services.async_call("switch", "turn_off", {ATTR_ENTITY_ID: SWITCH}, blocking=True)
        freezer.tick(timedelta(seconds=30))
        async_fire_time_changed(hass)
        await hass.async_block_till_done()
        if room.protocol:
            break
    assert len(room.protocol) == 1
    assert room.learned["exchange_count"] == 1
    assert room.learned["exchange"] > 0

    await entry.runtime_data.state.async_flush()
    saved = hass_storage["lueftassistent.state"]["data"]["rooms"][ROOM_ID]["learned"]
    assert saved["exchange"] == room.learned["exchange"]
    assert hass.states.get(RATE).attributes["entries"] == 1


async def test_reset_keeps_the_zero_counts_over_a_restart(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, hass_storage: dict[str, Any]
) -> None:
    """After the reset button a restart does not bring the old values back from the protocol; only newer entries count."""
    entry = await _setup(hass, room_type="bathroom")
    room = entry.runtime_data.rooms[ROOM_ID]
    room.protocol.extend(_protocol_entry(12, start=f"2026-01-0{day}T08:00:00+00:00") for day in (1, 2, 3))
    await room.async_relearn()
    assert room.learned["exchange_count"] == 3

    await hass.services.async_call("button", "press", {ATTR_ENTITY_ID: RESET}, blocking=True)
    await hass.async_block_till_done()

    assert room.learned["exchange"] is None
    assert room.learned["exchange_count"] == 0
    assert room.learned["return_moisture_count"] == 0
    assert room.learned["reset_at"] is not None
    assert hass.states.get(RATE).state == "unknown"
    assert float(hass.states.get(RETURN_MOISTURE).state) == pytest.approx(30.0)

    await entry.runtime_data.state.async_flush()
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    room = entry.runtime_data.rooms[ROOM_ID]
    assert len(room.protocol) == 3
    assert room.learned["exchange_count"] == 0
    assert room.learned["exchange"] is None

    await room.async_relearn()
    assert room.learned["exchange_count"] == 0

    freezer.tick(timedelta(days=400))
    room.protocol.append(_protocol_entry(12, start=dt_util.utcnow().isoformat()))
    await room.async_relearn()
    assert room.learned["exchange_count"] == 1
    assert room.learned["exchange"] == pytest.approx(3.0)


async def test_the_return_moisture_follows_the_room_type_until_learned() -> None:
    """Without a learned value r is the start value of the current room type."""
    stored: dict[str, Any] = {"protocol": []}
    learning = RoomLearning(stored, "bathroom")
    assert learning.values.return_moisture == pytest.approx(0.3)
    learning.room_type = "office"
    assert learning.values.return_moisture < 0.3

    learning.learn(_protocol_entry(12, start="2026-01-01T08:00:00+00:00", share=0.5))
    learning.room_type = "bathroom"
    assert learning.values.return_moisture_count == 1
    assert learning.values.return_moisture != pytest.approx(0.3)


async def test_a_room_without_learned_values_is_computed_from_its_protocol(hass: HomeAssistant) -> None:
    """A protocol from before the learning model is turned into learned values once, when the room is set up."""
    stored: dict[str, Any] = {
        "protocol": [_protocol_entry(12, start=f"2026-01-0{day}T08:00:00+00:00") for day in (1, 2, 3)]
    }
    learning = RoomLearning(stored, "office")
    assert learning.values.exchange == pytest.approx(3.0)
    assert learning.values.exchange_count == 3
    assert stored["learned"]["reset_at"] is None


async def test_a_higher_return_moisture_asks_for_longer_ventilation(hass: HomeAssistant) -> None:
    """The humidity target is lower when more of the removed moisture comes back, so the recommendation grows."""
    entry = await _setup(hass, room_type="bathroom", room=22, humidity=82, outdoor=2)
    hass.states.async_set(OUT_HUMIDITY, 4.6)
    room = entry.runtime_data.rooms[ROOM_ID]
    room.protocol.extend(_protocol_entry(4, start=f"2026-01-0{day}T08:00:00+00:00", share=0.3) for day in (1, 2, 3))
    await room.async_relearn()
    await hass.async_block_till_done()
    low = float(hass.states.get(RECOMMENDED).state)

    room.protocol.clear()
    room.protocol.extend(_protocol_entry(4, start=f"2026-01-0{day}T08:00:00+00:00", share=0.7) for day in (1, 2, 3))
    await room.async_relearn()
    await hass.async_block_till_done()

    assert float(hass.states.get(RECOMMENDED).state) > low


async def test_diagnostics_show_the_learned_values(hass: HomeAssistant) -> None:
    """The diagnostics download carries the learned values of each room."""
    entry = await _setup(hass)

    result = await async_get_config_entry_diagnostics(hass, entry)

    assert result["rooms"][ROOM_ID]["learned"]["exchange_count"] == 0


def _imported(start: str) -> dict[str, Any]:
    """A line of the old blueprint's log: ΔT is (22 + 21.1) / 2 - 2 K and n_h 3.8/h."""
    entry = _protocol_entry(3.8, start=start, share=0.1)
    entry["version"] = 1
    entry["werte_start"] = {"t": 22.0}
    entry["werte_ende"] = {"t": 21.1}
    entry["umgebung"] = {"t_aussen": 2.0}
    return entry


async def test_an_import_recomputes_the_learned_values(hass: HomeAssistant) -> None:
    """Imported entries teach the room at once; importing the same runs again changes nothing."""
    entry = await _setup(hass)
    room = entry.runtime_data.rooms[ROOM_ID]
    assert room.learned["exchange_count"] == 0

    added = room.async_import_entries([_imported(f"2026-01-0{day}T08:00:00+00:00") for day in (3, 1, 2)])
    await hass.async_block_till_done()

    assert added == 3
    assert room.learned["exchange_count"] == 3
    assert room.learned["return_moisture_count"] == 3
    assert room.learned["exchange"] == pytest.approx(3.8 / (21.55 - 2.0) ** 0.5)
    assert hass.states.get(RATE).attributes["entries"] == 3

    assert room.async_import_entries([_imported("2026-01-01T08:00:00+00:00")]) == 0
    assert room.learned["exchange_count"] == 3


def test_values_stamped_with_other_rules_are_recomputed_from_the_protocol() -> None:
    """Changing the learning rules, in either direction, recomputes k and r at the next start and leaves the protocol alone."""
    protocol = [_protocol_entry(12, start=f"2026-01-0{day}T08:00:00+00:00") for day in (1, 2, 3)]
    stale = {
        "exchange": 99.0,
        "exchange_count": 7,
        "return_moisture": 0.7,
        "return_moisture_count": 7,
        "reset_at": None,
    }
    stored: dict[str, Any] = {"protocol": list(protocol), "learned": dict(stale, rules=LEARNING_RULES + 1)}

    learning = RoomLearning(stored, "office")

    assert learning.values.exchange == pytest.approx(3.0)
    assert learning.values.exchange_count == 3
    assert stored["learned"]["rules"] == LEARNING_RULES
    assert stored["protocol"] == protocol

    stored["learned"]["exchange"] = 99.0
    RoomLearning(stored, "office")
    assert stored["learned"]["exchange"] == 99.0
