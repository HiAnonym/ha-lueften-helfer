"""Ventilation runs with simulated sensor curves and frozen time (scenarios T1 to T9, T14 and T16)."""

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
    CONF_MAX_DURATION,
    CONF_MOBILE_DEVICES,
    CONF_OUTDOOR_ABSOLUTE_HUMIDITY,
    CONF_OUTDOOR_TEMPERATURE,
    CONF_ROOM_NAME,
    CONF_ROOM_TYPE,
    CONF_TEMPERATURE,
    CONF_VOC,
    CONF_VOLUME,
    CONF_WINDOW_CONTACTS,
    CONF_ZONE,
    DOMAIN,
    SUBENTRY_TYPE_ROOM,
)
from custom_components.lueftassistent.utils.physics import absolute_humidity, air_changes
from custom_components.lueftassistent.utils.room_types import template_values
from homeassistant.config_entries import ConfigSubentryData
from homeassistant.const import ATTR_ENTITY_ID, STATE_OFF, STATE_ON, STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant

TEMPERATURE = "sensor.raum_temperature"
HUMIDITY = "sensor.raum_humidity"
VOC = "sensor.raum_voc"
OUT_TEMPERATURE = "sensor.out_temperature"
OUT_HUMIDITY = "sensor.out_absolute_humidity"
CONTACT = "binary_sensor.raum_fenster"
STATUS = "sensor.raum_ventilation_status"
SWITCH = "switch.raum_ventilation_airing"


def _entry(
    *,
    room_type: str = "other",
    contact: bool = False,
    extra: dict[str, Any] | None = None,
) -> MockConfigEntry:
    room: dict[str, Any] = {
        CONF_ROOM_NAME: "Raum",
        CONF_AREA: "raum",
        CONF_ROOM_TYPE: room_type,
        CONF_TEMPERATURE: TEMPERATURE,
        CONF_HUMIDITY: HUMIDITY,
        CONF_VOC: VOC,
        CONF_VOLUME: 50,
        **template_values(room_type),
        **(extra or {}),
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
            CONF_OUTDOOR_TEMPERATURE: OUT_TEMPERATURE,
            CONF_OUTDOOR_ABSOLUTE_HUMIDITY: OUT_HUMIDITY,
        },
        subentries_data=[
            ConfigSubentryData(
                data=room,
                subentry_type=SUBENTRY_TYPE_ROOM,
                title="Raum",
                unique_id=None,
                subentry_id="room_1",
            ),
        ],
    )


def _set(hass: HomeAssistant, temperature: float, humidity: float, **others: float) -> None:
    hass.states.async_set(TEMPERATURE, temperature)
    hass.states.async_set(HUMIDITY, humidity)
    for entity_id, value in others.items():
        hass.states.async_set(f"sensor.raum_{entity_id}", value)


def _outdoor(hass: HomeAssistant, temperature: float | str, absolute: float | str) -> None:
    hass.states.async_set(OUT_TEMPERATURE, temperature)
    hass.states.async_set(OUT_HUMIDITY, absolute)


async def _setup(hass: HomeAssistant, entry: MockConfigEntry) -> MockConfigEntry:
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def _wait(hass: HomeAssistant, freezer: FrozenDateTimeFactory, seconds: int) -> None:
    """Let time pass in steps of 30 seconds, as the room's timer would fire them."""
    for _ in range(seconds // 30):
        freezer.tick(timedelta(seconds=30))
        async_fire_time_changed(hass)
        await hass.async_block_till_done()


async def _turn(hass: HomeAssistant, service: str) -> None:
    await hass.services.async_call("switch", service, {ATTR_ENTITY_ID: SWITCH}, blocking=True)


def _status(hass: HomeAssistant) -> str:
    return hass.states.get(STATUS).state


def _protocol(entry: MockConfigEntry) -> list[dict[str, Any]]:
    return entry.runtime_data.state.room("room_1")["protocol"]


async def test_t1_winter_with_high_humidity_without_contact(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
) -> None:
    """T1: the run ends after the recommended 7 minutes once the humidity is fine, and is logged after 30 minutes."""
    _outdoor(hass, 2, 4.6)
    _set(hass, 22, 82)
    entry = await _setup(hass, _entry(extra={CONF_HUMIDITY_MAX: 65}))

    await _turn(hass, "turn_on")
    assert _status(hass) == "airing"
    assert hass.states.get("sensor.raum_ventilation_recommended_duration").state == "7"

    await _wait(hass, freezer, 7 * 60)
    assert _status(hass) == "airing"

    _set(hass, 21.5, 64)
    await _wait(hass, freezer, 30)
    assert _status(hass) == "waiting_for_close"
    assert hass.states.get(SWITCH).state == STATE_ON

    await _wait(hass, freezer, 90)
    _set(hass, 21.1, 64)
    await _turn(hass, "turn_off")
    assert _status(hass) == "observing"
    assert hass.states.get(SWITCH).state == STATE_OFF

    await _wait(hass, freezer, 15 * 60)
    _set(hass, 21.0, 67)
    await _wait(hass, freezer, 15 * 60 + 30)
    assert _status(hass) == "idle"

    (entry_log,) = _protocol(entry)
    assert entry_log["grund"] == "done"
    assert entry_log["meldung_nach_s"] == 7 * 60
    assert entry_log["dauer_s"] == 9 * 60
    assert entry_log["empfohlen_s"] == 7 * 60
    assert entry_log["fortgesetzt"] is False
    assert entry_log["unterbrochen"] is False
    assert entry_log["modus"] == "helfer"
    assert entry_log["ueber_grenze_nach_s"] == 15 * 60
    expected = air_changes(absolute_humidity(22, 82), absolute_humidity(21.1, 64), 4.6)
    assert entry_log["ergebnis"]["luftwechsel"] == pytest.approx(expected, abs=0.001)
    assert entry_log["ergebnis"]["waerme_kwh"] > 0
    assert entry_log["umgebung"]["t_aussen"] == 2


async def test_t2_window_closed_early_with_contact(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    """T2: closing the window before the values are good ends the run as closed, without an end message time."""
    _outdoor(hass, 2, 4.6)
    _set(hass, 21, 50, voc=210)
    hass.states.async_set(CONTACT, STATE_OFF)
    entry = await _setup(hass, _entry(contact=True))

    await _turn(hass, "turn_on")
    assert _status(hass) == "waiting_for_open"
    hass.states.async_set(CONTACT, STATE_ON)
    await hass.async_block_till_done()
    assert _status(hass) == "airing"

    await _wait(hass, freezer, 8 * 60)
    _set(hass, 20.5, 50, voc=160)
    hass.states.async_set(CONTACT, STATE_OFF)
    await hass.async_block_till_done()
    assert _status(hass) == "observing"
    assert hass.states.get(SWITCH).state == STATE_OFF

    await _wait(hass, freezer, 31 * 60)
    assert _status(hass) == "idle"
    (entry_log,) = _protocol(entry)
    assert entry_log["grund"] == "closed"
    assert entry_log["meldung_nach_s"] is None
    assert entry_log["modus"] == "kontakt"
    assert entry_log["dauer_s"] == 8 * 60


async def test_t3_humid_outdoor_air_ends_the_run_with_a_hint(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """T3: when the outdoor air is wetter than the room, humidity stops counting and the run ends as done."""
    _outdoor(hass, 22, 18)
    _set(hass, 24, 75)
    await _setup(hass, _entry())

    await _turn(hass, "turn_on")
    await _wait(hass, freezer, 30)
    assert _status(hass) == "airing"
    await _wait(hass, freezer, 60)

    assert _status(hass) == "waiting_for_close"
    attributes = hass.states.get(STATUS).attributes
    assert attributes["end_reason"] == "done"
    assert attributes["hints"] == ["humidity_outdoor"]


async def test_t4_warm_outdoor_air_ends_the_run(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    """T4: a room above the upper limit does not keep the window open when it is warmer outside."""
    _outdoor(hass, 28, 5)
    _set(hass, 26, 35)
    await _setup(hass, _entry())

    await _turn(hass, "turn_on")
    await _wait(hass, freezer, 90)

    assert _status(hass) == "waiting_for_close"
    assert hass.states.get(STATUS).attributes["hints"] == ["temperature_outdoor"]


async def test_t5_without_outdoor_sensors(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    """T5: unavailable outdoor sensors give the maximum duration, no error and None in the protocol."""
    _outdoor(hass, "unavailable", "unavailable")
    _set(hass, 21, 50)
    entry = await _setup(hass, _entry())
    assert hass.states.get("sensor.raum_ventilation_recommended_duration").state == "30"

    await _turn(hass, "turn_on")
    await _wait(hass, freezer, 30 * 60)
    assert _status(hass) == "waiting_for_close"
    await _turn(hass, "turn_off")
    await _wait(hass, freezer, 31 * 60)

    (entry_log,) = _protocol(entry)
    assert entry_log["umgebung"]["t_aussen"] is None
    assert entry_log["umgebung"]["ah_aussen"] is None
    assert entry_log["ergebnis"]["luftwechsel"] is None
    assert entry_log["ergebnis"]["waerme_kwh"] is None


async def test_t6_cold_room(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    """T6: a room that gets colder than the lower limit ends the run, but not within the first minute."""
    _outdoor(hass, 2, 4.6)
    _set(hass, 21, 80)
    await _setup(hass, _entry())

    await _turn(hass, "turn_on")
    _set(hass, 18, 80)
    await _wait(hass, freezer, 30)
    assert _status(hass) == "airing"

    await _wait(hass, freezer, 60)
    assert _status(hass) == "waiting_for_close"
    assert hass.states.get(STATUS).attributes["end_reason"] == "cold"


async def test_t7_timeout_with_unknown_remaining_time(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    """T7: after the recommended duration the countdown is unknown, and the maximum duration ends the run."""
    _outdoor(hass, 2, 4.6)
    _set(hass, 21, 85, voc=300)
    await _setup(hass, _entry(extra={CONF_HUMIDITY_MAX: 65}))

    await _turn(hass, "turn_on")
    await _wait(hass, freezer, 3 * 60)
    assert float(hass.states.get("sensor.raum_ventilation_remaining_time").state) == pytest.approx(4, abs=0.1)

    await _wait(hass, freezer, 5 * 60)
    assert _status(hass) == "airing"
    assert hass.states.get("sensor.raum_ventilation_remaining_time").state == "unknown"
    assert hass.states.get("sensor.raum_ventilation_done_at").state == "unknown"

    await _wait(hass, freezer, 22 * 60)
    assert _status(hass) == "waiting_for_close"
    attributes = hass.states.get(STATUS).attributes
    assert attributes["end_reason"] == "timeout"
    assert attributes["open_values"] == ["humidity", "voc"]


async def test_t8_no_window_opened(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    """T8: without an opened window the run is cancelled after two minutes and nothing is logged."""
    _outdoor(hass, 2, 4.6)
    _set(hass, 21, 50)
    hass.states.async_set(CONTACT, STATE_OFF)
    entry = await _setup(hass, _entry(contact=True))

    await _turn(hass, "turn_on")
    await _wait(hass, freezer, 90)
    assert _status(hass) == "waiting_for_open"
    assert hass.states.get(SWITCH).state == STATE_ON

    await _wait(hass, freezer, 60)
    assert _status(hass) == "idle"
    assert hass.states.get(SWITCH).state == STATE_OFF
    assert _protocol(entry) == []


async def test_t9_restart_during_airing_and_observing(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    """T9: a run survives a reload while airing and while observing, and is marked as continued."""
    _outdoor(hass, 2, 4.6)
    _set(hass, 21, 50)
    entry = await _setup(hass, _entry())

    await _turn(hass, "turn_on")
    await _wait(hass, freezer, 2 * 60)
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert _status(hass) == "airing"
    assert hass.states.get(SWITCH).state == STATE_ON

    await _wait(hass, freezer, 6 * 60)
    assert _status(hass) == "waiting_for_close"
    await _turn(hass, "turn_off")
    await _wait(hass, freezer, 10 * 60)
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert _status(hass) == "observing"

    await _wait(hass, freezer, 21 * 60)
    assert _status(hass) == "idle"
    (entry_log,) = _protocol(entry)
    assert entry_log["fortgesetzt"] is True


async def test_t14_fresh_air_ventilation(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    """T14: with every value already fine, the run lasts the recommended 5 minutes at 0 °C, not one minute."""
    _outdoor(hass, 0, 3.5)
    _set(hass, 21, 40)
    await _setup(hass, _entry())

    await _turn(hass, "turn_on")
    await _wait(hass, freezer, 90)
    assert _status(hass) == "airing"
    await _wait(hass, freezer, 3 * 60)
    assert _status(hass) == "airing"

    await _wait(hass, freezer, 30)
    assert _status(hass) == "waiting_for_close"


async def test_t16_bathroom_dries_further_than_other_rooms(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    """T16: the humidity target of a room that gets moisture back is stricter than the plain limit."""
    _outdoor(hass, 2, 4.6)
    _set(hass, 22, 82)
    await _setup(hass, _entry(room_type="bathroom"))

    await _turn(hass, "turn_on")
    await _wait(hass, freezer, 7 * 60)
    _set(hass, 21.5, 62)
    await _wait(hass, freezer, 60)
    assert _status(hass) == "airing"

    _set(hass, 21.5, 55)
    await _wait(hass, freezer, 30)
    assert _status(hass) == "waiting_for_close"


async def test_same_humidity_is_enough_in_a_living_room(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    """The contrast to T16: a room without return moisture is done at the plain limit."""
    _outdoor(hass, 2, 4.6)
    _set(hass, 22, 82)
    await _setup(hass, _entry(extra={CONF_HUMIDITY_MAX: 65}))

    await _turn(hass, "turn_on")
    await _wait(hass, freezer, 7 * 60)
    _set(hass, 21.5, 62)
    await _wait(hass, freezer, 30)
    assert _status(hass) == "waiting_for_close"


async def test_contact_room_without_open_window_aborts_the_run_on_switch_off(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Switching off while the window is still open drops the run without a protocol, for the window guard to take over."""
    _outdoor(hass, 2, 4.6)
    _set(hass, 21, 80)
    hass.states.async_set(CONTACT, STATE_ON)
    entry = await _setup(hass, _entry(contact=True))

    await _turn(hass, "turn_on")
    await _wait(hass, freezer, 120)
    await _turn(hass, "turn_off")

    assert _status(hass) == "idle"
    assert _protocol(entry) == []


async def test_a_new_start_ends_the_observation_early(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    """Starting again during the observation ends it as interrupted and begins a new run."""
    _outdoor(hass, 2, 4.6)
    _set(hass, 21, 50)
    entry = await _setup(hass, _entry())

    await _turn(hass, "turn_on")
    await _wait(hass, freezer, 6 * 60)
    await _turn(hass, "turn_off")
    assert _status(hass) == "observing"
    await _wait(hass, freezer, 5 * 60)

    await _turn(hass, "turn_on")
    assert _status(hass) == "airing"
    (entry_log,) = _protocol(entry)
    assert entry_log["unterbrochen"] is True


async def test_waiting_for_open_resumes_with_the_window_open_after_a_restart(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
) -> None:
    """A run that waited for the window starts airing, as continued, when it is open after the reload."""
    _outdoor(hass, 2, 4.6)
    _set(hass, 21, 50)
    hass.states.async_set(CONTACT, STATE_OFF)
    entry = await _setup(hass, _entry(contact=True))

    await _turn(hass, "turn_on")
    await _wait(hass, freezer, 30)
    hass.states.async_set(CONTACT, STATE_ON)
    await hass.config_entries.async_unload(entry.entry_id)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    assert _status(hass) == "airing"


async def test_changing_a_room_keeps_its_run(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    """Changing the settings of a room takes effect without interrupting the run in progress."""
    _outdoor(hass, 2, 4.6)
    _set(hass, 21, 80)
    entry = await _setup(hass, _entry(extra={CONF_HUMIDITY_MAX: 65}))
    await _turn(hass, "turn_on")
    await _wait(hass, freezer, 60)

    subentry = entry.subentries["room_1"]
    hass.config_entries.async_update_subentry(entry, subentry, data={**subentry.data, CONF_MAX_DURATION: 20})
    await hass.async_block_till_done()

    assert _status(hass) == "airing"
    assert hass.states.get("sensor.raum_ventilation_recommended_duration").state == "7"
    assert hass.states.get(SWITCH).state == STATE_ON


async def test_renaming_a_room_keeps_its_run(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    """A change that needs the entities set up again still brings the run back from the stored state."""
    _outdoor(hass, 2, 4.6)
    _set(hass, 21, 80)
    entry = await _setup(hass, _entry(extra={CONF_HUMIDITY_MAX: 65}))
    await _turn(hass, "turn_on")
    await _wait(hass, freezer, 60)

    subentry = entry.subentries["room_1"]
    hass.config_entries.async_update_subentry(entry, subentry, title="Raum neu")
    await hass.async_block_till_done()

    assert hass.states.get(STATUS).state == "airing"


async def test_values_that_become_unreadable_do_not_count_as_in_range(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
) -> None:
    """A value that was too high and cannot be read any more ends the run after the recommended duration."""
    _outdoor(hass, 2, 4.6)
    _set(hass, 21, 80, voc=200)
    entry = await _setup(hass, _entry(extra={CONF_HUMIDITY_MAX: 65}))
    await _turn(hass, "turn_on")

    hass.states.async_set(HUMIDITY, STATE_UNAVAILABLE)
    hass.states.async_set(VOC, STATE_UNAVAILABLE)
    hass.states.async_set(TEMPERATURE, STATE_UNAVAILABLE)
    await _wait(hass, freezer, 5 * 60)
    assert _status(hass) == "airing"

    await _wait(hass, freezer, 2 * 60)
    assert _status(hass) == "waiting_for_close"
    assert hass.states.get(SWITCH).state == STATE_ON
    run = entry.runtime_data.state.room("room_1")["run"]
    assert run["reason"] == "done"
    assert run["unreadable_at_end"] == ["humidity", "voc"]


async def test_values_that_were_fine_and_become_unreadable_end_like_fresh_air(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Sensors that fail during a fresh-air run change nothing: it ends after the recommended duration."""
    _outdoor(hass, 2, 4.6)
    _set(hass, 21, 50, voc=20)
    await _setup(hass, _entry())
    await _turn(hass, "turn_on")

    hass.states.async_set(HUMIDITY, STATE_UNAVAILABLE)
    hass.states.async_set(VOC, STATE_UNAVAILABLE)
    await _wait(hass, freezer, 6 * 60)
    assert _status(hass) == "airing"
    await _wait(hass, freezer, 60)
    assert _status(hass) == "waiting_for_close"


async def test_waiting_for_close_with_contact_ends_after_four_hours(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
) -> None:
    """A window that stays open for four hours after the message ends the run without a protocol."""
    _outdoor(hass, 2, 4.6)
    _set(hass, 21, 50)
    hass.states.async_set(CONTACT, STATE_ON)
    entry = await _setup(hass, _entry(contact=True))
    await _turn(hass, "turn_on")
    await _wait(hass, freezer, 8 * 60)
    assert _status(hass) == "waiting_for_close"

    await _wait(hass, freezer, 4 * 3600)

    assert _status(hass) == "idle"
    assert _protocol(entry) == []


async def test_waiting_for_close_without_contact_ends_after_six_hours_and_keeps_the_switch(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Without confirmation the run ends after six hours, the switch stays on, and a later switch-off confirms."""
    _outdoor(hass, 2, 4.6)
    _set(hass, 21, 50)
    entry = await _setup(hass, _entry())
    await _turn(hass, "turn_on")
    await _wait(hass, freezer, 8 * 60)
    assert _status(hass) == "waiting_for_close"

    await _wait(hass, freezer, 6 * 3600)
    assert _status(hass) == "idle"
    assert hass.states.get(SWITCH).state == STATE_ON
    assert hass.states.get("binary_sensor.raum_ventilation_window_open").state == STATE_ON
    assert _protocol(entry) == []

    await _turn(hass, "turn_off")
    assert hass.states.get(SWITCH).state == STATE_OFF


async def test_protocol_keeps_the_latest_thousand_entries(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    """The oldest entries fall out of the stored protocol."""
    _outdoor(hass, 2, 4.6)
    _set(hass, 21, 50)
    entry = await _setup(hass, _entry())
    entry.runtime_data.state.room("room_1")["protocol"].extend(
        {
            "n": n,
            "start": "2026-01-01T00:00:00+00:00",
            "ende": "2026-01-01T00:05:00+00:00",  # codespell:ignore ende
            "dauer_s": 300,
            "ergebnis": {},
        }
        for n in range(1000)
    )

    await _turn(hass, "turn_on")
    await _wait(hass, freezer, 8 * 60)
    await _turn(hass, "turn_off")
    await _wait(hass, freezer, 31 * 60)

    protocol = _protocol(entry)
    assert len(protocol) == 1000
    assert protocol[0]["n"] == 1
    assert protocol[-1]["raum"] == "Raum"


async def test_an_unknown_contact_does_not_end_a_run(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    """A contact that is unavailable is not known to be closed: the run goes on until it reports closed."""
    _outdoor(hass, 2, 4.6)
    _set(hass, 21, 80)
    hass.states.async_set(CONTACT, STATE_ON)
    entry = await _setup(hass, _entry(contact=True, extra={CONF_HUMIDITY_MAX: 65}))
    await _turn(hass, "turn_on")
    await _wait(hass, freezer, 60)

    hass.states.async_set(CONTACT, STATE_UNAVAILABLE)
    await _wait(hass, freezer, 60)
    assert _status(hass) == "airing"

    hass.states.async_set(CONTACT, STATE_OFF)
    await hass.async_block_till_done()
    assert _status(hass) == "observing"
    assert _protocol(entry) == []


async def test_a_contact_that_is_not_there_yet_after_a_restart_keeps_the_run(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
) -> None:
    """After a restart the contact's integration may not have created its state yet; the run must survive that."""
    _outdoor(hass, 2, 4.6)
    _set(hass, 21, 80)
    hass.states.async_set(CONTACT, STATE_ON)
    entry = await _setup(hass, _entry(contact=True, extra={CONF_HUMIDITY_MAX: 65}))
    await _turn(hass, "turn_on")
    await _wait(hass, freezer, 60)

    await hass.config_entries.async_unload(entry.entry_id)
    hass.states.async_remove(CONTACT)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert _status(hass) == "airing"

    hass.states.async_set(CONTACT, STATE_ON)
    await hass.async_block_till_done()
    assert _status(hass) == "airing"


async def test_a_restart_waits_for_sensors_that_are_not_back_yet(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
) -> None:
    """After a restart the sensors are unavailable for a while; the run must not end on that, only on lasting silence."""
    _outdoor(hass, 2, 4.6)
    _set(hass, 21, 88)
    entry = await _setup(hass, _entry(room_type="bathroom", contact=True))
    hass.states.async_set(CONTACT, STATE_ON)
    await _turn(hass, "turn_on")
    await _wait(hass, freezer, 6 * 60)
    assert _status(hass) == "airing"

    await hass.config_entries.async_unload(entry.entry_id)
    for entity_id in (TEMPERATURE, HUMIDITY, OUT_TEMPERATURE, OUT_HUMIDITY):
        hass.states.async_set(entity_id, STATE_UNAVAILABLE)
    freezer.tick(timedelta(minutes=2))
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert _status(hass) == "airing"

    await _wait(hass, freezer, 90)
    _outdoor(hass, 2, 4.6)
    _set(hass, 21, 80)
    await hass.async_block_till_done()
    await _wait(hass, freezer, 60)
    assert _status(hass) == "airing"


async def test_sensors_that_stay_silent_after_a_restart_end_the_run(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Values that stay unreadable for the grace period after a restart count as unreadable again."""
    _outdoor(hass, 2, 4.6)
    _set(hass, 21, 88)
    entry = await _setup(hass, _entry(room_type="bathroom", contact=True))
    hass.states.async_set(CONTACT, STATE_ON)
    await _turn(hass, "turn_on")
    await _wait(hass, freezer, 6 * 60)

    await hass.config_entries.async_unload(entry.entry_id)
    for entity_id in (TEMPERATURE, HUMIDITY):
        hass.states.async_set(entity_id, STATE_UNAVAILABLE)
    freezer.tick(timedelta(minutes=2))
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert _status(hass) == "airing"

    await _wait(hass, freezer, 4 * 60)
    assert _status(hass) == "waiting_for_close"
