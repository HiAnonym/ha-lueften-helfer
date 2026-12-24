"""Event, log book, JSONL copy, heat-loss sensors, calendar, diagnostics and archive of the protocol."""

from datetime import timedelta
import json
from pathlib import Path

from freezegun.api import FrozenDateTimeFactory
import pytest
from pytest_homeassistant.common import MockConfigEntry, async_capture_events, async_fire_time_changed

from custom_components.lueftassistent.const import (
    CONF_AREA,
    CONF_HEATING_LIMIT,
    CONF_HUMIDITY,
    CONF_HUMIDITY_MAX,
    CONF_MOBILE_DEVICES,
    CONF_OUTDOOR_ABSOLUTE_HUMIDITY,
    CONF_OUTDOOR_TEMPERATURE,
    CONF_PROTOCOL_COPY,
    CONF_ROOM_NAME,
    CONF_ROOM_TYPE,
    CONF_TEMPERATURE,
    CONF_VOLUME,
    CONF_ZONE,
    DOMAIN,
    SUBENTRY_TYPE_ROOM,
)
from custom_components.lueftassistent.coordinator.protocol_sink import EVENT_PROTOCOL, logbook_message
from custom_components.lueftassistent.coordinator.store import StateStore
from custom_components.lueftassistent.diagnostics import async_get_config_entry_diagnostics
from custom_components.lueftassistent.utils.room_types import template_values
from homeassistant.config_entries import ConfigSubentryData
from homeassistant.const import ATTR_ENTITY_ID
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

TEMPERATURE = "sensor.raum_temperature"
HUMIDITY = "sensor.raum_humidity"
SWITCH = "switch.raum_ventilation_airing"
HEAT_TOTAL = "sensor.raum_ventilation_heat_loss_total"
HEAT_LAST = "sensor.raum_ventilation_heat_loss_of_last_run"
RUN_COUNT = "sensor.raum_ventilation_ventilation_runs"
LAST_RUN = "sensor.raum_ventilation_last_ventilation"


def _entry() -> MockConfigEntry:
    room = {
        CONF_ROOM_NAME: "Raum",
        CONF_AREA: "raum",
        CONF_ROOM_TYPE: "other",
        CONF_TEMPERATURE: TEMPERATURE,
        CONF_HUMIDITY: HUMIDITY,
        CONF_VOLUME: 50,
        **template_values("other"),
        CONF_HUMIDITY_MAX: 65,
    }
    return MockConfigEntry(
        domain=DOMAIN,
        title="Lüftassistent",
        data={
            CONF_ZONE: "zone.home",
            CONF_MOBILE_DEVICES: ["device_a"],
            CONF_HEATING_LIMIT: 15.0,
            CONF_OUTDOOR_TEMPERATURE: "sensor.out_temperature",
            CONF_OUTDOOR_ABSOLUTE_HUMIDITY: "sensor.out_absolute_humidity",
        },
        subentries_data=[
            ConfigSubentryData(
                data=room, subentry_type=SUBENTRY_TYPE_ROOM, title="Raum", unique_id=None, subentry_id="room_1"
            ),
        ],
    )


def _set(hass: HomeAssistant, temperature: float, humidity: float) -> None:
    hass.states.async_set(TEMPERATURE, temperature)
    hass.states.async_set(HUMIDITY, humidity)


async def _setup(hass: HomeAssistant, entry: MockConfigEntry) -> MockConfigEntry:
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def _turn(hass: HomeAssistant, service: str) -> None:
    await hass.services.async_call("switch", service, {ATTR_ENTITY_ID: SWITCH}, blocking=True)


async def _wait(hass: HomeAssistant, freezer: FrozenDateTimeFactory, seconds: int) -> None:
    for _ in range(seconds // 30):
        freezer.tick(timedelta(seconds=30))
        async_fire_time_changed(hass)
        await hass.async_block_till_done()


async def _winter_run(hass: HomeAssistant, freezer: FrozenDateTimeFactory, entry: MockConfigEntry) -> None:
    """Run scenario T1 to its protocol entry: 82 % falling to 64 % in the first minutes."""
    await _turn(hass, "turn_on")
    await _wait(hass, freezer, 7 * 60)
    _set(hass, 21.5, 64)
    await _wait(hass, freezer, 2 * 60)
    _set(hass, 21.1, 64)
    await _turn(hass, "turn_off")
    _set(hass, 21.0, 67)
    await _wait(hass, freezer, 31 * 60)


async def _setup_winter(hass: HomeAssistant, tmp_path: Path, **house: object) -> MockConfigEntry:
    hass.config.config_dir = str(tmp_path)
    hass.states.async_set("sensor.out_temperature", 2)
    hass.states.async_set("sensor.out_absolute_humidity", 4.6)
    _set(hass, 22, 82)
    entry = _entry()
    entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(entry, data={**entry.data, **house})
    return await _setup(hass, entry)


async def test_a_finished_run_reaches_the_event_the_log_book_and_the_copy(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, tmp_path: Path
) -> None:
    """Each entry fires the protocol event, adds a log book entry and appends one JSON line to the copy."""
    entry = await _setup_winter(hass, tmp_path)
    events = async_capture_events(hass, EVENT_PROTOCOL)
    logbook = async_capture_events(hass, "logbook_entry")

    await _winter_run(hass, freezer, entry)

    (stored,) = entry.runtime_data.state.room("room_1")["protocol"]
    assert [event.data for event in events] == [stored]
    assert logbook[0].data["name"] == "Raum"
    assert logbook[0].data["message"].startswith("9 min gelüftet – fertig · Feuchte 82 → 64 %")
    lines = (tmp_path / DOMAIN / "protokoll.jsonl").read_text(encoding="utf-8").splitlines()
    assert [json.loads(line) for line in lines] == [stored]


async def test_the_copy_can_be_switched_off(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, tmp_path: Path
) -> None:
    """With the option off no file is written, but the event still fires."""
    entry = await _setup_winter(hass, tmp_path, **{CONF_PROTOCOL_COPY: False})
    events = async_capture_events(hass, EVENT_PROTOCOL)

    await _winter_run(hass, freezer, entry)

    assert len(events) == 1
    assert not (tmp_path / DOMAIN).exists()


async def test_an_unwritable_copy_is_logged_and_does_not_disturb(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """A copy that cannot be written is a warning; the entry is stored and the room returns to rest."""
    blocker = tmp_path / "blocked"
    blocker.write_text("not a directory", encoding="utf-8")
    entry = await _setup_winter(hass, tmp_path)
    hass.config.config_dir = str(blocker)

    await _winter_run(hass, freezer, entry)

    assert len(entry.runtime_data.state.room("room_1")["protocol"]) == 1
    assert hass.states.get("sensor.raum_ventilation_status").state == "idle"
    assert "Could not append to the protocol copy" in caplog.text


async def test_the_sensors_show_heat_loss_run_count_and_last_run(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, tmp_path: Path
) -> None:
    """The heat loss of the last run and the total follow the protocol; the last run carries its key figures."""
    entry = await _setup_winter(hass, tmp_path)
    assert hass.states.get(RUN_COUNT).state == "0"
    assert hass.states.get(HEAT_TOTAL).state == "0"
    assert hass.states.get(HEAT_LAST).state == "unknown"

    await _winter_run(hass, freezer, entry)

    (stored,) = entry.runtime_data.state.room("room_1")["protocol"]
    heat = stored["ergebnis"]["waerme_kwh"]
    assert heat > 0
    assert float(hass.states.get(HEAT_LAST).state) == pytest.approx(heat, abs=0.01)
    assert float(hass.states.get(HEAT_TOTAL).state) == pytest.approx(heat, abs=0.01)
    assert hass.states.get(RUN_COUNT).state == "1"
    last = hass.states.get(LAST_RUN)
    assert last.attributes["reason"] == "done"
    assert last.attributes["humidity_start"] == 82


async def test_the_total_does_not_fall_when_old_entries_drop_out(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, tmp_path: Path
) -> None:
    """The running total is kept apart from the protocol, which keeps only 1000 entries."""
    entry = await _setup_winter(hass, tmp_path)
    room = entry.runtime_data.state.room("room_1")
    room["protocol"].extend(
        {
            "start": "2026-01-01T00:00:00+00:00",
            "ende": "2026-01-01T00:05:00+00:00",  # codespell:ignore ende
            "dauer_s": 300,
            "ergebnis": {"waerme_kwh": 0.01},
        }
        for _ in range(1000)
    )
    room["heat_total_kwh"] = 10.0

    await _winter_run(hass, freezer, entry)

    assert room["heat_total_kwh"] > 10.0
    assert len(room["protocol"]) == 1000


async def test_the_calendar_lists_runs_as_appointments(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, tmp_path: Path
) -> None:
    """Each run is an appointment from its start to its end."""
    entry = await _setup_winter(hass, tmp_path)
    started = dt_util.utcnow()
    await _winter_run(hass, freezer, entry)

    response = await hass.services.async_call(
        "calendar",
        "get_events",
        {
            "entity_id": "calendar.raum_ventilation_ventilation_runs",
            "start_date_time": started - timedelta(hours=1),
            "end_date_time": started + timedelta(hours=2),
        },
        blocking=True,
        return_response=True,
    )

    (event,) = response["calendar.raum_ventilation_ventilation_runs"]["events"]
    assert event["summary"].startswith("Raum: 9 min gelüftet")


def test_the_log_book_line_leaves_out_what_is_missing() -> None:
    """Without humidity or heat loss the line holds the duration and the reason only."""
    line = logbook_message({"dauer_s": 300, "grund": "cold", "werte_start": {}, "werte_ende": {}, "ergebnis": {}})
    assert line == "5 min gelüftet – zu kalt"


async def test_diagnostics_hold_the_last_fifty_entries_without_names(hass: HomeAssistant) -> None:
    """The protocol is part of the diagnostics, limited to 50 entries, and the person is redacted."""
    entry = _entry()
    entry.add_to_hass(hass)
    await _setup(hass, entry)
    entry.runtime_data.state.room("room_1")["protocol"].extend({"n": n, "person": "Kai"} for n in range(60))
    entry.runtime_data.state.archive["gone"] = {"name": "Keller", "protocol": [{"n": 1}], "heat_total_kwh": 0.0}

    diagnostics = await async_get_config_entry_diagnostics(hass, entry)

    room = diagnostics["rooms"]["room_1"]
    assert [item["n"] for item in room["protocol"]] == list(range(10, 60))
    assert {item["person"] for item in room["protocol"]} == {"**REDACTED**"}
    assert diagnostics["archive"] == {"gone": {"name": "Keller", "entries": 1, "openings": 0}}


async def test_a_deleted_room_keeps_its_protocol_in_the_archive(hass: HomeAssistant) -> None:
    """Pruning drops the running state of a removed room but archives its protocol and heat total."""
    state = StateStore(hass)
    await state.async_load()
    state.room("a")["run"] = {"status": "airing"}
    state.room("a")["heat_total_kwh"] = 0.5
    state.room("a")["protocol"].append({"raum": "Bad", "ergebnis": {"waerme_kwh": 0.5}})
    state.room("empty")
    state.room("b")

    state.prune({"b"})

    assert state.archive == {
        "a": {
            "name": "Bad",
            "protocol": [{"raum": "Bad", "ergebnis": {"waerme_kwh": 0.5}}],
            "openings": [],
            "heat_total_kwh": 0.5,
        }
    }
    assert state.room("a")["run"] is None
    assert state.room("a")["protocol"] == []


async def test_the_archive_and_the_heat_total_survive_a_save(hass: HomeAssistant) -> None:
    """The archive is stored, and a room stored without a total gets it from its protocol."""
    state = StateStore(hass)
    await state.async_load()
    state.archive["gone"] = {"name": "Keller", "protocol": [{"n": 1}], "heat_total_kwh": 1.5}
    await state.async_flush()
    state.room("old")["protocol"].extend({"ergebnis": {"waerme_kwh": 0.25}} for _ in range(2))
    del state.room("old")["heat_total_kwh"]

    reloaded = StateStore(hass)
    await reloaded.async_load()
    assert reloaded.archive["gone"]["name"] == "Keller"
    assert state.room("old")["heat_total_kwh"] == pytest.approx(0.5)


async def test_an_entry_without_a_result_does_not_break_the_room(hass: HomeAssistant) -> None:
    """A stored entry lacking its result block is shown without heat loss instead of failing the update."""
    entry = _entry()
    entry.add_to_hass(hass)
    await _setup(hass, entry)
    coordinator = entry.runtime_data.rooms["room_1"]
    coordinator.protocol.append(
        {
            "start": "2026-01-01T00:00:00+00:00",
            "ende": "2026-01-01T00:05:00+00:00",  # codespell:ignore ende
            "dauer_s": 300,
        }
    )
    await coordinator.async_refresh()

    assert hass.states.get(HEAT_LAST).state == "unknown"
    assert hass.states.get(RUN_COUNT).state == "1"
    assert hass.states.get(LAST_RUN).state != "unknown"
