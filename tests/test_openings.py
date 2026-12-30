"""Openings nobody started a run for: detection, minimum time, start buffer, separate log (scenarios T17 to T21)."""

from datetime import timedelta
import json
from pathlib import Path
from typing import Any

from freezegun.api import FrozenDateTimeFactory
import pytest
from pytest_homeassistant.common import MockConfigEntry, async_capture_events, async_fire_time_changed

from custom_components.lueftassistent.const import (
    CONF_AREA,
    CONF_HEATING_LIMIT,
    CONF_HUMIDITY,
    CONF_MAX_DURATION,
    CONF_MIN_OPENING,
    CONF_MOBILE_DEVICES,
    CONF_OUTDOOR_ABSOLUTE_HUMIDITY,
    CONF_OUTDOOR_TEMPERATURE,
    CONF_RECORD_OPENINGS,
    CONF_ROOM_NAME,
    CONF_ROOM_TYPE,
    CONF_START_BUFFER,
    CONF_TEMPERATURE,
    CONF_VOLUME,
    CONF_WINDOW_CONTACTS,
    CONF_ZONE,
    DOMAIN,
    SUBENTRY_TYPE_ROOM,
)
from custom_components.lueftassistent.coordinator.protocol_sink import EVENT_PROTOCOL, LOGBOOK_EVENT, copy_path
from custom_components.lueftassistent.coordinator.store import (
    MAX_OPENINGS_PER_KIND,
    StateStore,
    merge_entries,
    trim_openings,
)
from custom_components.lueftassistent.diagnostics import async_get_config_entry_diagnostics
from custom_components.lueftassistent.service_actions.export import collect
from custom_components.lueftassistent.utils.protocol_format import flatten, parse_jsonl, to_jsonl
from custom_components.lueftassistent.utils.room_types import template_values
from homeassistant.config_entries import ConfigSubentryData
from homeassistant.const import ATTR_ENTITY_ID, STATE_OFF, STATE_ON, STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util

TEMPERATURE = "sensor.raum_temperature"
HUMIDITY = "sensor.raum_humidity"
CONTACT = "binary_sensor.raum_fenster"
STATUS = "sensor.raum_ventilation_status"
SWITCH = "switch.raum_ventilation_airing"
RUN_COUNT = "sensor.raum_ventilation_ventilation_runs"
LEARN = "switch.raum_ventilation_learn_from_openings_without_a_start"
RATE = "sensor.raum_ventilation_learned_air_exchange_rate"
RECOMMENDED = "sensor.raum_ventilation_recommended_duration"
OPENINGS = "sensor.raum_ventilation_ventilation_without_a_start"


def _entry(*, contact: bool = True, **house: Any) -> MockConfigEntry:
    room: dict[str, Any] = {
        CONF_ROOM_NAME: "Raum",
        CONF_AREA: "raum",
        CONF_ROOM_TYPE: "other",
        CONF_TEMPERATURE: TEMPERATURE,
        CONF_HUMIDITY: HUMIDITY,
        CONF_VOLUME: 50,
        **template_values("other"),
    }
    if contact:
        room[CONF_WINDOW_CONTACTS] = [CONTACT]
    return MockConfigEntry(
        domain=DOMAIN,
        title="Lüftassistent",
        data={
            CONF_ZONE: "zone.home",
            CONF_MOBILE_DEVICES: ["device_a"],
            CONF_HEATING_LIMIT: 15.0,
            CONF_OUTDOOR_TEMPERATURE: "sensor.out_temperature",
            CONF_OUTDOOR_ABSOLUTE_HUMIDITY: "sensor.out_absolute_humidity",
            **house,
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


async def _setup(hass: HomeAssistant, entry: MockConfigEntry, contact: str = STATE_OFF) -> MockConfigEntry:
    hass.states.async_set("sensor.out_temperature", 2)
    hass.states.async_set("sensor.out_absolute_humidity", 4.6)
    hass.states.async_set(CONTACT, contact)
    _set(hass, 21, 60)
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def _wait(hass: HomeAssistant, freezer: FrozenDateTimeFactory, seconds: int) -> None:
    """Let time pass, firing the room's timer at least every 30 seconds."""
    while seconds > 0:
        step = min(seconds, 30)
        freezer.tick(timedelta(seconds=step))
        async_fire_time_changed(hass)
        await hass.async_block_till_done()
        seconds -= step


async def _contact(hass: HomeAssistant, state: str) -> None:
    hass.states.async_set(CONTACT, state)
    await hass.async_block_till_done()


async def _turn(hass: HomeAssistant, service: str) -> None:
    await hass.services.async_call("switch", service, {ATTR_ENTITY_ID: SWITCH}, blocking=True)
    await hass.async_block_till_done()


async def _air(hass: HomeAssistant, freezer: FrozenDateTimeFactory, seconds: int) -> None:
    """Open the window without starting a run, and close it after the given time."""
    await _contact(hass, STATE_ON)
    await _wait(hass, freezer, seconds)
    await _contact(hass, STATE_OFF)


def _room(entry: MockConfigEntry) -> dict[str, Any]:
    return entry.runtime_data.state.room("room_1")


def _kinds(entry: MockConfigEntry) -> list[str]:
    return [item["art"] for item in _room(entry)["openings"]]


async def test_t17_an_opening_without_a_start_is_logged_apart_from_the_runs(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """T17: five minutes without a start become an observed opening that touches no figure of the started runs."""
    notifications = async_capture_events(hass, "call_service")
    events = [async_capture_events(hass, name) for name in (EVENT_PROTOCOL, LOGBOOK_EVENT)]
    entry = await _setup(hass, _entry())
    before = dict(entry.runtime_data.rooms["room_1"].learned)

    opened_at = dt_util.utcnow()
    await _contact(hass, STATE_ON)
    await _wait(hass, freezer, 300)
    _set(hass, 19.5, 50)
    await _contact(hass, STATE_OFF)
    assert hass.states.get(STATUS).state == "idle"
    await _wait(hass, freezer, 29 * 60)
    assert _room(entry)["openings"] == []
    await _wait(hass, freezer, 60)

    (opening,) = _room(entry)["openings"]
    assert opening["art"] == "beobachtet"
    assert opening["start"] == opened_at.isoformat()
    assert opening["dauer_s"] == 300
    assert opening["nachbeobachtung_s"] == 1800
    assert opening["grund"] is None
    assert opening["person"] is None
    assert opening["werte_start"]["rh"] == 60
    assert opening["werte_ende"]["rh"] == 50
    assert opening["umgebung"]["t_aussen"] == 2
    assert opening["ergebnis"]["luftwechsel_pro_h"] > 0

    assert _room(entry)["protocol"] == []
    assert _room(entry)["heat_total_kwh"] == 0
    learned = entry.runtime_data.rooms["room_1"].learned
    assert learned["exchange_all"] > 0
    assert learned["exchange_all_count"] == 1
    assert dict(learned, exchange_all=None, exchange_all_count=0) == before
    assert hass.states.get(RUN_COUNT).state == "0"
    assert not notifications
    assert events == [[], []]

    sensor = hass.states.get(OPENINGS)
    assert sensor.state == "1"
    assert sensor.attributes["short_openings"] == 0
    assert sensor.attributes["duration_minutes"] == 5
    assert "reason" not in sensor.attributes


async def test_t18_a_short_opening_is_logged_but_is_no_ventilation(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """T18: ten seconds are a short opening, observed for ten minutes only."""
    entry = await _setup(hass, _entry())

    await _air(hass, freezer, 10)
    await _wait(hass, freezer, 9 * 60)
    assert _kinds(entry) == []
    await _wait(hass, freezer, 60)

    assert _kinds(entry) == ["kurz"]
    assert _room(entry)["openings"][0]["nachbeobachtung_s"] == 600
    sensor = hass.states.get(OPENINGS)
    assert sensor.state == "0"
    assert sensor.attributes["short_openings"] == 1


@pytest.mark.parametrize(
    ("minimum", "seconds", "kind"),
    [(1.0, 59, "kurz"), (1.0, 60, "beobachtet"), (2.0, 90, "kurz"), (0.5, 30, "beobachtet")],
)
async def test_the_minimum_time_decides_what_counts(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, minimum: float, seconds: int, kind: str
) -> None:
    """The minimum time of the house settings separates a short opening from ventilation, the limit included."""
    entry = await _setup(hass, _entry(**{CONF_MIN_OPENING: minimum}))

    await _air(hass, freezer, seconds)
    await _wait(hass, freezer, 1800)

    assert _kinds(entry) == [kind]


@pytest.mark.parametrize("delay", [20, 30])
async def test_t19_a_start_within_the_buffer_begins_at_the_opening(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, delay: int
) -> None:
    """T19: opening first and starting within 30 seconds makes one run that begins with the values of the opening."""
    entry = await _setup(hass, _entry())
    opened_at = dt_util.utcnow()
    await _contact(hass, STATE_ON)
    await _wait(hass, freezer, delay)
    _set(hass, 20.5, 57)

    await _turn(hass, "turn_on")
    assert hass.states.get(STATUS).state == "airing"
    await _wait(hass, freezer, 240)
    _set(hass, 19.5, 50)
    await _contact(hass, STATE_OFF)
    await _wait(hass, freezer, 1800)

    (run,) = _room(entry)["protocol"]
    assert run["art"] == "gestartet"
    assert run["start"] == opened_at.isoformat()
    assert run["dauer_s"] == 240 + delay
    assert run["werte_start"]["rh"] == 60
    assert "verlauf" not in run
    assert _room(entry)["openings"] == []
    assert _room(entry)["opening"] is None


async def test_a_start_after_the_buffer_begins_at_the_start(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """A later start is a run of its own from that moment, and the time before is not logged."""
    entry = await _setup(hass, _entry())
    await _contact(hass, STATE_ON)
    await _wait(hass, freezer, 31)
    started_at = dt_util.utcnow()

    await _turn(hass, "turn_on")
    await _wait(hass, freezer, 240)
    await _contact(hass, STATE_OFF)
    await _wait(hass, freezer, 1800)

    (run,) = _room(entry)["protocol"]
    assert run["start"] == started_at.isoformat()
    assert _room(entry)["openings"] == []


async def test_the_buffer_can_be_changed(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    """A buffer of 0 seconds lets every run begin at its start."""
    await _setup(hass, entry := _entry(**{CONF_START_BUFFER: 0}))
    await _contact(hass, STATE_ON)
    await _wait(hass, freezer, 10)
    await _turn(hass, "turn_on")

    assert entry.runtime_data.state.room("room_1")["run"]["started_at"] == dt_util.utcnow().isoformat()


async def test_a_start_during_the_observation_ends_it(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    """The opening is logged as interrupted and the new run waits for the window."""
    entry = await _setup(hass, _entry())
    await _air(hass, freezer, 120)
    await _wait(hass, freezer, 300)

    await _turn(hass, "turn_on")

    assert _kinds(entry) == ["beobachtet"]
    assert _room(entry)["openings"][0]["unterbrochen"] is True
    assert hass.states.get(STATUS).state == "waiting_for_open"


async def test_opening_again_starts_a_new_opening(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    """An opening during the observation interrupts it and is recorded on its own."""
    entry = await _setup(hass, _entry())
    await _air(hass, freezer, 120)
    await _wait(hass, freezer, 60)
    await _air(hass, freezer, 20)
    await _wait(hass, freezer, 600)

    assert _kinds(entry) == ["beobachtet", "kurz"]
    assert [item["unterbrochen"] for item in _room(entry)["openings"]] == [True, False]


async def test_opening_during_the_observation_of_a_run_is_recorded(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """The run is logged as interrupted, as before, and the opening follows on its own."""
    entry = await _setup(hass, _entry())
    await _turn(hass, "turn_on")
    await _air(hass, freezer, 240)
    await _wait(hass, freezer, 300)
    await _air(hass, freezer, 90)
    await _wait(hass, freezer, 1800)

    assert [item["unterbrochen"] for item in _room(entry)["protocol"]] == [True]
    assert _kinds(entry) == ["beobachtet"]


async def test_a_window_left_open_after_a_stopped_run_is_no_new_opening(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """Only a window that was closed before counts as opened."""
    entry = await _setup(hass, _entry())
    await _turn(hass, "turn_on")
    await _contact(hass, STATE_ON)
    await _wait(hass, freezer, 60)
    await _turn(hass, "turn_off")
    await _wait(hass, freezer, 120)
    assert _room(entry)["opening"] is None
    await _contact(hass, STATE_OFF)
    await _wait(hass, freezer, 60)
    await _contact(hass, STATE_ON)

    assert _room(entry)["opening"] is not None


@pytest.mark.parametrize("before", [STATE_UNAVAILABLE, STATE_ON])
async def test_an_opening_of_unknown_time_is_not_recorded(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, before: str
) -> None:
    """A window already open at the start, or found open after its contact was unavailable, has no known opening time."""
    entry = await _setup(hass, _entry(), contact=before)
    await _contact(hass, STATE_ON)
    await _wait(hass, freezer, 120)
    await _contact(hass, STATE_OFF)
    await _wait(hass, freezer, 1800)

    assert _kinds(entry) == []


async def test_a_contact_that_drops_out_keeps_the_opening(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    """A contact that is unavailable for a moment neither closes the window nor starts a second opening."""
    entry = await _setup(hass, _entry())
    await _contact(hass, STATE_ON)
    await _wait(hass, freezer, 60)
    await _contact(hass, STATE_UNAVAILABLE)
    await _wait(hass, freezer, 60)
    await _contact(hass, STATE_ON)
    await _wait(hass, freezer, 60)
    await _contact(hass, STATE_OFF)
    await _wait(hass, freezer, 1800)

    assert [item["dauer_s"] for item in _room(entry)["openings"]] == [180]


async def test_t20_an_opening_survives_a_restart(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    """T20: after a reload the opening goes on and is marked as continued."""
    entry = await _setup(hass, _entry())
    opened_at = dt_util.utcnow()
    await _contact(hass, STATE_ON)
    await _wait(hass, freezer, 60)

    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    await _wait(hass, freezer, 60)
    await _contact(hass, STATE_OFF)
    await _wait(hass, freezer, 1800)

    (opening,) = _room(entry)["openings"]
    assert opening["start"] == opened_at.isoformat()
    assert opening["dauer_s"] == 120
    assert opening["fortgesetzt"] is True


async def test_recording_can_be_switched_off(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    """Without recording nothing is logged, and the start buffer still works."""
    entry = await _setup(hass, _entry(**{CONF_RECORD_OPENINGS: False}))
    await _air(hass, freezer, 120)
    await _wait(hass, freezer, 1800)
    assert _kinds(entry) == []

    opened_at = dt_util.utcnow()
    await _contact(hass, STATE_ON)
    await _wait(hass, freezer, 10)
    await _turn(hass, "turn_on")
    assert _room(entry)["run"]["started_at"] == opened_at.isoformat()


async def test_the_humidity_limit_is_watched_after_closing(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    """The observation notes when the humidity is above the limit again, as for a started run."""
    entry = await _setup(hass, _entry())
    await _contact(hass, STATE_ON)
    await _wait(hass, freezer, 120)
    _set(hass, 20, 45)
    await _contact(hass, STATE_OFF)
    await _wait(hass, freezer, 300)
    _set(hass, 20.5, 58)
    await _wait(hass, freezer, 1800)

    assert _room(entry)["openings"][0]["ueber_grenze_nach_s"] == 300


async def test_a_humidity_above_the_limit_at_closing_counts_from_zero(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """A room that is still too humid when the window closes is above the limit after 0 seconds."""
    entry = await _setup(hass, _entry())
    await _air(hass, freezer, 120)
    _set(hass, 21, 50)
    await _wait(hass, freezer, 1800)

    assert _room(entry)["openings"][0]["ueber_grenze_nach_s"] == 0


async def test_an_opening_with_an_unknown_closing_time_is_dropped(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """A contact that drops out while the window is open and comes back closed leaves the duration unknown."""
    entry = await _setup(hass, _entry())
    await _contact(hass, STATE_ON)
    await _wait(hass, freezer, 5)
    await _contact(hass, STATE_UNAVAILABLE)
    await _wait(hass, freezer, 3600)
    await _contact(hass, STATE_OFF)
    assert _room(entry)["opening"] is None
    await _wait(hass, freezer, 1800)

    assert _kinds(entry) == []


async def test_a_room_without_contact_has_no_openings(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, entity_registry: er.EntityRegistry
) -> None:
    """Without a contact there is nothing to detect, and the sensor of a room that lost its contacts is removed."""
    entity_registry.async_get_or_create("sensor", DOMAIN, "room_1_opening_count")
    entry = await _setup(hass, _entry(contact=False))
    await _turn(hass, "turn_on")
    await _wait(hass, freezer, 120)
    await _turn(hass, "turn_off")
    await _wait(hass, freezer, 1800)

    assert len(_room(entry)["protocol"]) == 1
    assert _kinds(entry) == []
    assert entity_registry.async_get_entity_id("sensor", DOMAIN, "room_1_opening_count") is None


async def test_the_curve_holds_changes_of_the_first_minutes(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """Temperature and humidity are kept with the seconds since the opening, for ten minutes after opening and closing."""
    entry = await _setup(hass, _entry())
    await _contact(hass, STATE_ON)
    await _wait(hass, freezer, 90)
    _set(hass, 20, 55)
    await _wait(hass, freezer, 900)
    _set(hass, 18, 45)
    await _wait(hass, freezer, 30)
    await _contact(hass, STATE_OFF)
    await _wait(hass, freezer, 60)
    _set(hass, 18.5, 47)
    await _wait(hass, freezer, 1800)

    curve = _room(entry)["openings"][0]["verlauf"]
    readings = [[0, 21, 60], [90, 20, 55], [1020, 18, 45], [1080, 18.5, 47]]
    assert [point for point in curve if point in readings] == readings
    assert all(second <= 120 or second in {1020, 1080, 1110} for second, *_ in curve)


async def test_the_copy_holds_openings_and_can_be_imported_again(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """Runs and openings share the readable copy, and an import sorts them back into their own lists."""
    entry = await _setup(hass, _entry())
    await _air(hass, freezer, 120)
    await _wait(hass, freezer, 1800)
    await _turn(hass, "turn_on")
    await _air(hass, freezer, 240)
    await _wait(hass, freezer, 1800)

    path = copy_path(hass)
    entries = parse_jsonl(await hass.async_add_executor_job(path.read_text, "utf-8"))
    assert [item["art"] for item in entries] == ["beobachtet", "gestartet"]
    assert collect(entry) == entries
    assert [flatten(item)["art"] for item in entries] == ["beobachtet", "gestartet"]

    room, coordinator = _room(entry), entry.runtime_data.rooms["room_1"]
    before = json.loads(json.dumps(room))
    assert coordinator.async_import_entries(entries) == 0
    room["protocol"].clear()
    room["openings"].clear()
    assert coordinator.async_import_entries(entries) == 2
    assert room["protocol"] == before["protocol"]
    assert room["openings"] == before["openings"]


async def test_an_unwritable_copy_does_not_disturb(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """The opening is stored even when the readable copy cannot be written."""
    (tmp_path / DOMAIN).write_text("a file where the folder should be")
    entry = await _setup(hass, _entry())
    await _air(hass, freezer, 120)
    await _wait(hass, freezer, 1800)

    assert _kinds(entry) == ["beobachtet"]
    assert "Could not append to the protocol copy" in caplog.text


def _logged(kind: str, minute: int) -> dict[str, Any]:
    start = dt_util.utc_from_timestamp(1_800_000_000 + minute * 60).isoformat()
    return {"raum": "Bad", "art": kind, "start": start, "ende": start, "ergebnis": {}}  # codespell:ignore ende


def test_many_short_openings_displace_no_long_one() -> None:
    """The size limit counts per kind, so a door used all day does not push out ventilation."""
    openings = [_logged("beobachtet", 0)]
    added = merge_entries(
        openings, [_logged("kurz", minute) for minute in range(1, MAX_OPENINGS_PER_KIND + 11)], trim_openings
    )

    assert len(added) == MAX_OPENINGS_PER_KIND
    assert openings[0] == _logged("beobachtet", 0)
    assert openings[1] == _logged("kurz", 11)


async def test_the_archive_keeps_the_openings_of_a_deleted_room(hass: HomeAssistant) -> None:
    """A deleted room that only has openings is archived too, and an import adds to them."""
    state = StateStore(hass)
    await state.async_load()
    state.room("gone")["openings"].append(_logged("beobachtet", 0))
    state.prune(set())

    assert state.archive["gone"]["name"] == "Bad"
    imported = parse_jsonl(to_jsonl([_logged("beobachtet", 0), _logged("kurz", 5), _logged("gestartet", 9)]))
    assert state.add_to_archive("Bad", imported) == 2
    assert [item["art"] for item in state.archive["gone"]["openings"]] == ["beobachtet", "kurz"]
    assert [item["art"] for item in state.archive["gone"]["protocol"]] == ["gestartet"]


async def test_diagnostics_hold_the_openings(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    """The last openings are part of the diagnostics."""
    entry = await _setup(hass, _entry())
    await _air(hass, freezer, 120)
    await _wait(hass, freezer, 1800)

    diagnostics = await async_get_config_entry_diagnostics(hass, entry)

    assert [item["art"] for item in diagnostics["rooms"]["room_1"]["openings"]] == ["beobachtet"]


def _taught(rate: float, day: int, **changes: Any) -> dict[str, Any]:
    """Return an entry with ΔT 16 K, so k is a quarter of the rate."""
    return {
        "start": f"2026-01-0{day}T08:00:00+00:00",
        "ende": f"2026-01-0{day}T08:10:00+00:00",  # codespell:ignore ende
        "modus": "kontakt",
        "fortgesetzt": False,
        "grund": "done",
        "unterbrochen": False,
        "nachbeobachtung_s": 1800,
        "dauer_s": 600,
        "werte_start": {"t": 21.0},
        "werte_ende": {"t": 21.0},
        "umgebung": {"t_aussen": 5.0},
        "ergebnis": {"luftwechsel_pro_h": rate, "rueckfeuchte_anteil": 0.0},
        **changes,
    }


async def test_t21_a_switch_decides_whether_openings_count_for_the_recommendation(hass: HomeAssistant) -> None:
    """T21: both versions of k are always kept; switching changes the one in use at once and survives a reload."""
    entry = await _setup(hass, _entry())
    _set(hass, 21, 40)
    assert hass.states.get(LEARN).state == STATE_ON
    _room(entry)["protocol"].extend(_taught(12, day) for day in (1, 2, 3))
    _room(entry)["openings"].extend(_taught(24, day, art="beobachtet", grund=None) for day in (4, 5, 6))
    await entry.runtime_data.rooms["room_1"].async_relearn()
    await hass.async_block_till_done()

    with_openings = hass.states.get(RATE).attributes
    assert with_openings["k_started"] == pytest.approx(3.0)
    assert with_openings["entries_started"] == 3
    assert with_openings["k_with_openings"] == with_openings["k"] == pytest.approx(4.0)
    assert with_openings["entries_with_openings"] == with_openings["entries"] == 6
    assert hass.states.get(RECOMMENDED).state == "3"

    await hass.services.async_call("switch", "turn_off", {ATTR_ENTITY_ID: LEARN}, blocking=True)
    await hass.async_block_till_done()
    started_only = hass.states.get(RATE).attributes
    assert (started_only["k"], started_only["entries"]) == (pytest.approx(3.0), 3)
    assert started_only["k_with_openings"] == with_openings["k_with_openings"]
    assert hass.states.get(RECOMMENDED).state == "5"

    await entry.runtime_data.state.async_flush()
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get(LEARN).state == STATE_OFF
    assert hass.states.get(RECOMMENDED).state == "5"

    await hass.services.async_call("switch", "turn_on", {ATTR_ENTITY_ID: LEARN}, blocking=True)
    await hass.async_block_till_done()
    assert hass.states.get(RATE).attributes["k"] == with_openings["k"]
    assert hass.states.get(RECOMMENDED).state == "3"


async def test_an_opening_longer_than_the_maximum_teaches_nothing(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """The maximum duration of the room is the limit, because the air was exchanged long before the window closed."""
    entry = await _setup(hass, _entry())
    max_minutes = template_values("other")[CONF_MAX_DURATION]
    await _contact(hass, STATE_ON)
    await _wait(hass, freezer, 300)
    _set(hass, 19.5, 50)
    await _wait(hass, freezer, int(max_minutes * 60) - 240)
    await _contact(hass, STATE_OFF)
    await _wait(hass, freezer, 1800)

    assert _kinds(entry) == ["beobachtet"]
    assert _room(entry)["learned"]["exchange_all_count"] == 0


async def test_imported_openings_teach_at_once(hass: HomeAssistant) -> None:
    """An import with nothing but openings recomputes the version of k that takes them into account."""
    entry = await _setup(hass, _entry())
    entry.runtime_data.rooms["room_1"].async_import_entries([_taught(12, 1, art="beobachtet", grund=None)])

    learned = _room(entry)["learned"]
    assert (learned["exchange_count"], learned["exchange_all_count"]) == (0, 1)


async def test_a_room_without_contact_has_no_learning_switch(
    hass: HomeAssistant, entity_registry: er.EntityRegistry
) -> None:
    """Without a contact there is nothing to choose; a switch left from before is removed."""
    entry = _entry(contact=False)
    entry.add_to_hass(hass)
    entity_registry.async_get_or_create("switch", DOMAIN, "room_1_learn_from_openings", config_entry=entry)
    await _setup(hass, entry)

    assert entity_registry.async_get_entity_id("switch", DOMAIN, "room_1_learn_from_openings") is None
    assert "k_started" not in hass.states.get(RATE).attributes
