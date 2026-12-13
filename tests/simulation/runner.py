"""Run a scenario against the real integration in the test environment and record a timeline."""

from datetime import timedelta
from itertools import pairwise
from typing import Any

from freezegun.api import FrozenDateTimeFactory
from pytest_homeassistant.common import MockConfigEntry, async_fire_time_changed, async_mock_service

from custom_components.lueftassistent.const import (
    CONF_AREA,
    CONF_HEATING_LIMIT,
    CONF_HUMIDITY,
    CONF_MOBILE_DEVICES,
    CONF_OUTDOOR_ABSOLUTE_HUMIDITY,
    CONF_OUTDOOR_TEMPERATURE,
    CONF_ROOM_NAME,
    CONF_ROOM_TYPE,
    CONF_TEMPERATURE,
    CONF_VOLUME,
    CONF_WINDOW_CONTACTS,
    CONF_ZONE,
    DOMAIN,
    SUBENTRY_TYPE_ROOM,
)
from custom_components.lueftassistent.utils.room_types import template_values
from homeassistant.config_entries import ConfigSubentryData
from homeassistant.const import ATTR_ENTITY_ID, EVENT_CALL_SERVICE, STATE_OFF, STATE_ON
from homeassistant.core import Event, HomeAssistant
from homeassistant.helpers import device_registry as dr

from .scenarios import Action, Keyframe, Scenario
from .texts import TEXTS, ui
from .timeline import HINT_TEXT, STATUS_TEXT, Row, Timeline, describe_values, end_reason_text, number, remaining_text

TEMPERATURE = "sensor.raum_temperature"
HUMIDITY = "sensor.raum_humidity"
OUT_TEMPERATURE = "sensor.out_temperature"
OUT_HUMIDITY = "sensor.out_absolute_humidity"
CONTACT = "binary_sensor.raum_fenster"
STATUS = "sensor.raum_ventilation_status"
REMAINING = "sensor.raum_ventilation_remaining_time"
RECOMMENDED = "sensor.raum_ventilation_recommended_duration"
SWITCH = "switch.raum_ventilation_airing"

STEP_SECONDS = 30
ROOM_ID = "room_1"


def setting_line(scenario: Scenario) -> str:
    """Return the one line that names the room and the outdoor air."""
    return ui(
        "room",
        type=TEXTS["room_type"].get(scenario.room_type, scenario.room_type),
        contact=ui("with_contact" if scenario.contact else "without_contact"),
        temperature=number(scenario.outdoor_temperature),
        humidity=number(scenario.outdoor_absolute_humidity),
    )


def _phone(hass: HomeAssistant) -> str:
    """Register a phone of the Companion app with its notify service and return its device id."""
    mobile = MockConfigEntry(domain="mobile_app", data={"device_name": "Handy"})
    mobile.add_to_hass(hass)
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=mobile.entry_id, identifiers={("mobile_app", "Handy")}, name="Handy"
    )
    async_mock_service(hass, "notify", "mobile_app_handy")
    return device.id


def _entry(scenario: Scenario, phone: str) -> MockConfigEntry:
    room: dict[str, Any] = {
        CONF_ROOM_NAME: "Raum",
        CONF_AREA: "raum",
        CONF_ROOM_TYPE: scenario.room_type,
        CONF_TEMPERATURE: TEMPERATURE,
        CONF_HUMIDITY: HUMIDITY,
        CONF_VOLUME: 50,
        **template_values(scenario.room_type),
        **scenario.room_settings,
    }
    if scenario.contact:
        room[CONF_WINDOW_CONTACTS] = [CONTACT]
    return MockConfigEntry(
        domain=DOMAIN,
        title="Lüftassistent",
        data={
            CONF_ZONE: "zone.home",
            CONF_MOBILE_DEVICES: [phone],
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


def _interpolate(curve: tuple[Keyframe, ...], minute: float) -> tuple[float, float]:
    """Return temperature and humidity at a minute, linear between keyframes and constant outside them."""
    if minute <= curve[0].minute:
        return curve[0].temperature, curve[0].humidity
    for before, after in pairwise(curve):
        if minute <= after.minute:
            share = (minute - before.minute) / (after.minute - before.minute)
            return (
                before.temperature + share * (after.temperature - before.temperature),
                before.humidity + share * (after.humidity - before.humidity),
            )
    return curve[-1].temperature, curve[-1].humidity


async def _act(hass: HomeAssistant, action: Action) -> str:
    if action.kind == "switch_on":
        await hass.services.async_call("switch", "turn_on", {ATTR_ENTITY_ID: SWITCH}, blocking=True)
        return ui("switch_on")
    if action.kind == "switch_off":
        await hass.services.async_call("switch", "turn_off", {ATTR_ENTITY_ID: SWITCH}, blocking=True)
        return ui("switch_off")
    hass.states.async_set(CONTACT, STATE_ON if action.kind == "window_open" else STATE_OFF)
    return ui("window_open" if action.kind == "window_open" else "window_close")


async def set_up_room(hass: HomeAssistant, scenario: Scenario) -> MockConfigEntry:
    """
    Set up the integration with the scenario's room and its first sensor values.

    Returns:
        The loaded config entry.

    """
    _set_sensors(hass, scenario)
    entry = _entry(scenario, _phone(hass))
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    hass.config.language = "de"
    return entry


def _set_sensors(hass: HomeAssistant, scenario: Scenario) -> None:
    hass.states.async_set(OUT_TEMPERATURE, scenario.outdoor_temperature)
    hass.states.async_set(OUT_HUMIDITY, scenario.outdoor_absolute_humidity)
    temperature, humidity = _interpolate(scenario.curve, 0)
    hass.states.async_set(TEMPERATURE, temperature)
    hass.states.async_set(HUMIDITY, humidity)
    if scenario.contact:
        hass.states.async_set(CONTACT, STATE_OFF)


async def run_scenario(hass: HomeAssistant, freezer: FrozenDateTimeFactory, scenario: Scenario) -> Timeline:
    """
    Set up the room and play one scenario.

    Args:
        hass: The test Home Assistant instance.
        freezer: The frozen clock; only the test environment's time is moved.
        scenario: What to play.

    Returns:
        The recorded timeline.

    """
    entry = await set_up_room(hass, scenario)
    return await play_scenario(hass, freezer, scenario, entry)


async def play_scenario(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, scenario: Scenario, entry: MockConfigEntry
) -> Timeline:
    """
    Play one scenario in an already set up room, with the clock moved on in steps of 30 seconds.

    Args:
        hass: The test Home Assistant instance.
        freezer: The frozen clock; only the test environment's time is moved.
        scenario: What to play.
        entry: The loaded config entry of the room.

    Returns:
        The recorded timeline; its protocol holds the whole protocol of the room so far.

    """
    timeline = Timeline()
    notifications: list[str] = []

    def _record_service(event: Event) -> None:
        if event.data.get("domain") == "notify":
            data = event.data.get("service_data", {})
            if data.get("message") == "clear_notification":
                notifications.append(ui("notification_cleared"))
                return
            message = " / ".join(str(data.get("message", "")).splitlines())
            notifications.append(ui("notification", title=data.get("title", ""), message=message))

    hass.bus.async_listen(EVENT_CALL_SERVICE, _record_service)

    _set_sensors(hass, scenario)
    await hass.async_block_till_done()

    pending = sorted(scenario.actions, key=lambda action: action.minute)
    previous: tuple[str, tuple[str, ...], tuple[str, ...]] = ("idle", (), ())
    last_row = -10_000
    last_remaining = ""
    airing_seen = False
    second = 0
    while second <= scenario.minutes * 60:
        temperature, humidity = _interpolate(scenario.curve, second / 60)
        hass.states.async_set(TEMPERATURE, round(temperature, 2))
        hass.states.async_set(HUMIDITY, round(humidity, 1))
        notes: list[str] = []
        while pending and pending[0].minute * 60 <= second:
            notes.append(await _act(hass, pending.pop(0)))
        await hass.async_block_till_done()

        status = hass.states.get(STATUS)
        state = status.state
        attributes = status.attributes
        hints = tuple(attributes.get("hints", []))
        open_values = tuple(attributes.get("open_values", []))
        current = (state, hints, open_values)

        if state != previous[0]:
            notes.extend(_transition(previous[0], state, attributes, hass.states.get(RECOMMENDED).state))
            if (
                previous[0] in ("airing", "waiting_for_open")
                and state != "airing"
                and timeline.end_reason is None
                and airing_seen
            ):
                timeline.end_reason = attributes.get("end_reason")
                timeline.end_second = second
                timeline.end_humidity = humidity
                timeline.end_hints = hints
                timeline.end_open_values = open_values
        if state == "airing":
            airing_seen = True
            timeline.fresh_air = bool(attributes.get("fresh_air"))
        remaining = remaining_text(hass.states.get(REMAINING).state, state)
        if state == "airing" and previous[0] == "airing":
            if remaining == "unbekannt" and last_remaining != "unbekannt":
                notes.append(ui("recommended_over", values=describe_values(open_values)))
            elif current[2] != previous[2]:
                notes.append(ui("still_open_now", values=describe_values(open_values) or ui("nothing")))
        last_remaining = remaining
        notes.extend(notifications)
        notifications.clear()

        spacing = 300 if state in ("airing", "waiting_for_open") else 600
        if notes or (state != "idle" and second - last_row >= spacing):
            timeline.rows.append(
                Row(
                    second,
                    state,
                    remaining,
                    temperature,
                    humidity,
                    "; ".join(notes),
                )
            )
            last_row = second
        previous = current
        freezer.tick(timedelta(seconds=STEP_SECONDS))
        async_fire_time_changed(hass)
        await hass.async_block_till_done()
        second += STEP_SECONDS

    timeline.protocol = list(entry.runtime_data.state.room(ROOM_ID)["protocol"])
    return timeline


def _transition(before: str, after: str, attributes: Any, recommended: str) -> list[str]:
    """Return the German sentences for a status change."""
    if after == "airing":
        key = "airing_begins_fresh" if attributes.get("fresh_air") else "airing_begins"
        return [ui(key, minutes=recommended)]
    if before == "airing" and after in ("waiting_for_close", "observing"):
        hints = tuple(attributes.get("hints", []))
        parts = [ui("airing_ends", reason=end_reason_text(attributes.get("end_reason"), hints))]
        parts.extend(HINT_TEXT.get(hint, hint) for hint in hints)
        return parts
    if after == "idle":
        return [ui("run_finished" if before == "observing" else "idle")]
    return [ui("status_change", name=STATUS_TEXT.get(after, after))]
