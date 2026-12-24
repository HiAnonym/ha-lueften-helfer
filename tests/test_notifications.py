"""Notifications, window guard and the repair issue for a window contact (T3, T8, T10, T11, specification 7 and 8)."""

import asyncio
from datetime import timedelta
import itertools
import time
from typing import Any

from freezegun.api import FrozenDateTimeFactory
import pytest
from pytest_homeassistant.common import MockConfigEntry, async_fire_time_changed, async_mock_service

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
    CONF_START_BUFFER,
    CONF_TEMPERATURE,
    CONF_VOC,
    CONF_VOLUME,
    CONF_WINDOW_CONTACTS,
    CONF_ZONE,
    DOMAIN,
    SUBENTRY_TYPE_ROOM,
)
from custom_components.lueftassistent.coordinator.messages import action_id
from custom_components.lueftassistent.coordinator.notifier import Texts
from custom_components.lueftassistent.utils.room_types import template_values
from homeassistant.config_entries import ConfigSubentryData
from homeassistant.const import ATTR_ENTITY_ID, STATE_OFF, STATE_ON, STATE_UNAVAILABLE
from homeassistant.core import Context, HomeAssistant, ServiceCall
from homeassistant.helpers import device_registry as dr, entity_registry as er, issue_registry as ir

TEMPERATURE = "sensor.raum_temperature"
HUMIDITY = "sensor.raum_humidity"
VOC = "sensor.raum_voc"
OUT_TEMPERATURE = "sensor.out_temperature"
OUT_HUMIDITY = "sensor.out_absolute_humidity"
CONTACT = "binary_sensor.raum_fenster"
SWITCH = "switch.raum_ventilation_airing"
ZONE = "zone.home"

type Calls = list[ServiceCall]


def _phone(hass: HomeAssistant, name: str, person: str | None = None, user_id: str | None = None) -> tuple[str, Calls]:
    """Register a phone of the Companion app with its notify service; give it to a person when asked."""
    mobile = MockConfigEntry(domain="mobile_app", data={"device_name": name})
    mobile.add_to_hass(hass)
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=mobile.entry_id, identifiers={("mobile_app", name)}, name=name
    )
    service = f"mobile_app_{name.lower().replace(' ', '_')}"
    calls = async_mock_service(hass, "notify", service)
    if person is not None:
        tracker = er.async_get(hass).async_get_or_create(
            "device_tracker", "mobile_app", name, device_id=device.id, suggested_object_id=service
        )
        hass.states.async_set(
            f"person.{person}",
            "home",
            {"user_id": user_id, "device_trackers": [tracker.entity_id]},
        )
    return device.id, calls


def _entry(
    devices: list[str],
    *,
    contact: bool = False,
    extra: dict[str, Any] | None = None,
    house: dict[str, Any] | None = None,
) -> MockConfigEntry:
    room: dict[str, Any] = {
        CONF_ROOM_NAME: "Raum",
        CONF_AREA: "raum",
        CONF_ROOM_TYPE: "other",
        CONF_TEMPERATURE: TEMPERATURE,
        CONF_HUMIDITY: HUMIDITY,
        CONF_VOC: VOC,
        CONF_VOLUME: 50,
        **template_values("other"),
        CONF_HUMIDITY_MAX: 65,
        **(extra or {}),
    }
    if contact:
        room[CONF_WINDOW_CONTACTS] = [CONTACT]
    return MockConfigEntry(
        domain=DOMAIN,
        title="Lüftassistent",
        data={
            CONF_ZONE: ZONE,
            CONF_MOBILE_DEVICES: devices,
            CONF_HEATING_LIMIT: 15.0,
            CONF_OUTDOOR_TEMPERATURE: OUT_TEMPERATURE,
            CONF_OUTDOOR_ABSOLUTE_HUMIDITY: OUT_HUMIDITY,
            **(house or {}),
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


def _air(hass: HomeAssistant, temperature: float, humidity: float, **others: float) -> None:
    hass.states.async_set(TEMPERATURE, temperature)
    hass.states.async_set(HUMIDITY, humidity)
    for key, value in others.items():
        hass.states.async_set(f"sensor.raum_{key}", value)


def _outside(hass: HomeAssistant, temperature: float = 2, absolute: float = 4.6) -> None:
    hass.states.async_set(OUT_TEMPERATURE, temperature)
    hass.states.async_set(OUT_HUMIDITY, absolute)
    hass.states.async_set(ZONE, "1")


async def _setup(hass: HomeAssistant, entry: MockConfigEntry) -> MockConfigEntry:
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def _wait(hass: HomeAssistant, freezer: FrozenDateTimeFactory, seconds: int) -> None:
    for _ in range(seconds // 30):
        freezer.tick(timedelta(seconds=30))
        async_fire_time_changed(hass)
        await hass.async_block_till_done()


async def _turn_on(hass: HomeAssistant, user_id: str | None = None) -> None:
    await hass.services.async_call(
        "switch", "turn_on", {ATTR_ENTITY_ID: SWITCH}, blocking=True, context=Context(user_id=user_id)
    )
    await hass.async_block_till_done()


async def _user(hass: HomeAssistant, name: str) -> str:
    user = await hass.auth.async_create_user(name, group_ids=["system-admin"])
    return user.id


def _by_tag(calls: Calls, tag: str) -> list[dict[str, Any]]:
    return [call.data for call in calls if call.data.get("data", {}).get("tag") == tag]


async def test_t11_messages_go_to_the_person_who_started_otherwise_to_everyone(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
) -> None:
    """T11: a start by user A reaches only A's phone, a start without a user reaches every phone."""
    user_a, user_b = await _user(hass, "Anna"), await _user(hass, "Ben")
    anna, anna_calls = _phone(hass, "Anna Phone", "anna", user_a)
    ben, ben_calls = _phone(hass, "Ben Phone", "ben", user_b)
    _outside(hass)
    _air(hass, 21, 80)
    await _setup(hass, _entry([anna, ben]))

    await _turn_on(hass, user_a)
    assert [call.data["title"] for call in anna_calls] == ["🪟 Raum: Ventilating"]
    assert ben_calls == []

    await hass.services.async_call("switch", "turn_off", {ATTR_ENTITY_ID: SWITCH}, blocking=True)
    await hass.async_block_till_done()
    anna_calls.clear()
    await _turn_on(hass)
    assert len(anna_calls) == len(ben_calls) == 1


async def test_the_countdown_greets_a_start_that_begins_at_an_earlier_opening(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
) -> None:
    """With a long start buffer the first message is still the one for a start, though the run began a minute ago."""
    device, calls = _phone(hass, "Anna Phone")
    _outside(hass)
    _air(hass, 22, 82)
    hass.states.async_set(CONTACT, STATE_OFF)
    await _setup(hass, _entry([device], contact=True, house={CONF_START_BUFFER: 120}))
    hass.config.language = "de"
    hass.states.async_set(CONTACT, STATE_ON)
    await hass.async_block_till_done()
    await _wait(hass, freezer, 90)

    await _turn_on(hass)

    (live,) = _by_tag(calls, "lueftassistent_room_1_live")
    assert "Ich melde mich" in live["message"]


async def test_countdown_end_message_and_action_without_contact(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
) -> None:
    """The countdown starts, ends with the message and its action, and the action confirms the closed window."""
    device, calls = _phone(hass, "Anna Phone")
    _outside(hass)
    _air(hass, 22, 82)
    await _setup(hass, _entry([device]))
    hass.config.language = "de"

    await _turn_on(hass)
    (live,) = _by_tag(calls, "lueftassistent_room_1_live")
    assert live["title"] == "🪟 Raum: Lüften läuft"
    assert live["message"] == "Etwa 7 Minuten. Ich melde mich, sobald die Raumluft passt."  # codespell:ignore passt
    assert live["data"]["chronometer"] is True
    assert live["data"]["live_update"] is True
    assert live["data"]["silent"] is True

    _air(hass, 21.5, 64)
    await _wait(hass, freezer, 7 * 60)
    (end,) = _by_tag(calls, "lueftassistent_room_1")
    assert end["title"] == "✅ Raum: Lüften fertig"
    assert end["message"].startswith("Die Werte sind wieder im grünen Bereich – das Fenster kann zu. Danach bitte")
    assert "Temperatur 21,5 °C · Luftfeuchte 64 % · außen 2 °C" in end["message"]  # codespell:ignore temperatur
    assert end["data"]["priority"] == "high"
    assert end["data"]["ttl"] == 0
    assert end["data"]["actions"] == [
        {"action": action_id("room_1"), "title": "Fenster ist zu"}  # codespell:ignore ist
    ]  # codespell:ignore ist
    assert calls[-1].data["message"] == "clear_notification"
    assert calls[-1].data["data"] == {"tag": "lueftassistent_room_1_live"}

    hass.bus.async_fire("mobile_app_notification_action", {"action": action_id("room_1")})
    await hass.async_block_till_done()
    assert hass.states.get("sensor.raum_ventilation_status").state == "observing"
    assert hass.states.get(SWITCH).state == STATE_OFF


async def test_countdown_update_names_the_open_values_and_drops_the_time_when_the_end_is_unknown(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
) -> None:
    """After the recommended duration the countdown has no clock any more and names what it still waits for."""
    device, calls = _phone(hass, "Anna Phone")
    _outside(hass)
    _air(hass, 22, 82, voc=210)
    await _setup(hass, _entry([device]))
    hass.config.language = "de"
    await _turn_on(hass)

    await _wait(hass, freezer, 8 * 60)
    live = _by_tag(calls, "lueftassistent_room_1_live")
    assert live[-1]["message"] == "Dauert noch. Wartet noch auf: Luftfeuchte, VOC."
    assert live[-1]["data"]["chronometer"] is False
    assert "when" not in live[-1]["data"]
    assert live[-1]["data"]["progress"] == live[-1]["data"]["progress_max"] == 7 * 60
    sent = len(live)

    await _wait(hass, freezer, 5 * 60)
    assert len(_by_tag(calls, "lueftassistent_room_1_live")) == sent


async def test_the_countdown_moves_its_bar_once_a_minute(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    """While ventilating the countdown is sent again silently once a minute with the new progress, and no more often."""
    device, calls = _phone(hass, "Anna Phone")
    _outside(hass)
    _air(hass, 22, 82)
    await _setup(hass, _entry([device]))
    await _turn_on(hass)

    await _wait(hass, freezer, 4 * 60)

    live = _by_tag(calls, "lueftassistent_room_1_live")
    progress = [item["data"]["progress"] for item in live]
    assert len(live) == 5
    assert progress == sorted(progress)
    assert all(later - earlier >= 60 for earlier, later in itertools.pairwise(progress))
    assert all(item["data"]["alert_once"] is True and item["data"]["silent"] is True for item in live)
    assert all(item["data"]["progress_max"] == 7 * 60 for item in live)


async def test_a_swiped_away_countdown_comes_back_while_ventilating(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """Swiping the countdown away sends it again at once; another tag or a finished run brings nothing back."""
    device, calls = _phone(hass, "Anna Phone")
    _outside(hass)
    _air(hass, 22, 82)
    await _setup(hass, _entry([device]))
    await _turn_on(hass)
    sent = len(_by_tag(calls, "lueftassistent_room_1_live"))

    hass.bus.async_fire("mobile_app_notification_cleared", {"tag": "lueftassistent_room_1_live"})
    await hass.async_block_till_done()
    assert len(_by_tag(calls, "lueftassistent_room_1_live")) == sent + 1

    hass.bus.async_fire("mobile_app_notification_cleared", {"tag": "lueftassistent_room_1"})
    await hass.async_block_till_done()
    assert len(_by_tag(calls, "lueftassistent_room_1_live")) == sent + 1

    _air(hass, 21.5, 60)
    await _wait(hass, freezer, 7 * 60)
    after_end = len(_by_tag(calls, "lueftassistent_room_1_live"))
    hass.bus.async_fire("mobile_app_notification_cleared", {"tag": "lueftassistent_room_1_live"})
    await hass.async_block_till_done()
    assert len(_by_tag(calls, "lueftassistent_room_1_live")) == after_end


async def test_unreadable_value_gets_its_own_message(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    """A value that was too high and went missing ends the run without claiming the values are fine."""
    device, calls = _phone(hass, "Anna Phone")
    _outside(hass)
    _air(hass, 21, 80)
    await _setup(hass, _entry([device]))
    hass.config.language = "de"
    await _turn_on(hass)

    hass.states.async_set(HUMIDITY, STATE_UNAVAILABLE)
    await _wait(hass, freezer, 7 * 60 + 30)
    (end,) = _by_tag(calls, "lueftassistent_room_1")
    assert "grünen Bereich" not in end["message"]
    assert end["message"].startswith(
        "Ein Messwert war nicht lesbar. Nach 7 Minuten ist das Lüften beendet"  # codespell:ignore ist
    )  # codespell:ignore ist


async def test_t3_summer_message_says_ventilating_achieves_nothing(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
) -> None:
    """T3: when the outdoor air is wetter the run ends with the matching text."""
    device, calls = _phone(hass, "Anna Phone")
    _outside(hass, 24, 18)
    _air(hass, 24, 80)
    await _setup(hass, _entry([device]))
    hass.config.language = "de"
    await _turn_on(hass)

    await _wait(hass, freezer, 2 * 60)
    (end,) = _by_tag(calls, "lueftassistent_room_1")
    assert end["message"].startswith("Weiteres Lüften bringt gerade nichts – das Fenster kann zu.")


async def test_cold_and_timeout_messages(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    """The room that gets too cold and the one that reaches the maximum duration have their own titles."""
    device, calls = _phone(hass, "Anna Phone")
    _outside(hass, 2, 4.6)
    _air(hass, 21, 85, voc=210)
    await _setup(hass, _entry([device]))
    hass.config.language = "de"
    await _turn_on(hass)

    _air(hass, 18.5, 85, voc=210)
    await _wait(hass, freezer, 90)
    (end,) = _by_tag(calls, "lueftassistent_room_1")
    assert end["title"] == "🥶 Raum: Fenster schließen"
    assert end[
        "message"
    ].startswith(
        "Die Temperatur ist unter 19 °C gefallen – bitte das Fenster schließen."  # codespell:ignore ist,temperatur,unter
    )  # codespell:ignore ist,temperatur,unter


async def test_t8_no_window_opened_with_contact(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    """T8: switched on with a contact but no window opened within 2 minutes cancels with a message."""
    device, calls = _phone(hass, "Anna Phone")
    _outside(hass)
    _air(hass, 21, 50)
    hass.states.async_set(CONTACT, STATE_OFF)
    await _setup(hass, _entry([device], contact=True))
    hass.config.language = "de"
    await _turn_on(hass)

    await _wait(hass, freezer, 2 * 60)
    (message,) = _by_tag(calls, "lueftassistent_room_1")
    assert message["title"] == "Raum: Lüften abgebrochen"
    assert message["message"] == "Innerhalb von 2 Minuten wurde kein Fenster geöffnet."
    assert "actions" not in message["data"]


async def test_window_open_too_long_alarms_everyone_once(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    """A window open longer than allowed while it is cold outside alarms everyone, once per opening."""
    device, calls = _phone(hass, "Anna Phone")
    _outside(hass, 5)
    _air(hass, 21, 50)
    hass.states.async_set(CONTACT, STATE_OFF)
    await _setup(hass, _entry([device], contact=True))
    hass.config.language = "de"

    hass.states.async_set(CONTACT, STATE_ON, {"friendly_name": "Fenster Raum"})
    await hass.async_block_till_done()
    await _wait(hass, freezer, 14 * 60)
    assert calls == []

    await _wait(hass, freezer, 2 * 60)
    (alarm,) = _by_tag(calls, "lueftassistent_room_1_alarm")
    assert alarm["title"] == "🪟 Raum: Fenster noch offen"  # codespell:ignore offen
    assert alarm["message"] == "Seit über 15 Minuten offen: Fenster Raum."  # codespell:ignore offen
    assert alarm["data"]["channel"] == "Fensteralarm"
    assert alarm["data"]["push"] == {"interruption-level": "time-sensitive"}

    await _wait(hass, freezer, 10 * 60)
    assert len(calls) == 1


async def test_the_guard_counts_the_open_time_from_the_end_of_a_run(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """A window opened before the run is alarmed about only after the open time that follows the run."""
    device, calls = _phone(hass, "Anna Phone")
    _outside(hass, 5)
    _air(hass, 21, 50)
    hass.states.async_set(CONTACT, STATE_OFF)
    await _setup(hass, _entry([device], contact=True))

    hass.states.async_set(CONTACT, STATE_ON)
    await hass.async_block_till_done()
    await _wait(hass, freezer, 2 * 60)
    await _turn_on(hass)
    await _wait(hass, freezer, 10 * 60)
    assert hass.states.get("sensor.raum_ventilation_status").state == "waiting_for_close"

    await _wait(hass, freezer, 6 * 60)
    assert _by_tag(calls, "lueftassistent_room_1_alarm") == []
    await _wait(hass, freezer, 10 * 60)
    assert len(_by_tag(calls, "lueftassistent_room_1_alarm")) == 1


async def test_no_alarm_when_it_is_warm_outside(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    """Above the heating limit an open window costs nothing, so it raises no alarm."""
    device, calls = _phone(hass, "Anna Phone")
    _outside(hass, 20)
    _air(hass, 22, 50)
    hass.states.async_set(CONTACT, STATE_ON)
    await _setup(hass, _entry([device], contact=True))

    await _wait(hass, freezer, 30 * 60)
    assert calls == []


async def test_cooling_alarm_comes_again_only_after_the_room_was_warm_again(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
) -> None:
    """The cooling alarm is sent once, and again only after the temperature rose 0.5 K above the limit."""
    device, calls = _phone(hass, "Anna Phone")
    _outside(hass, 20)
    _air(hass, 22, 50)
    hass.states.async_set(CONTACT, STATE_ON, {"friendly_name": "Fenster Raum"})
    await _setup(hass, _entry([device], contact=True))
    hass.config.language = "de"

    _air(hass, 15.5, 50)
    await _wait(hass, freezer, 60)
    (alarm,) = _by_tag(calls, "lueftassistent_room_1_alarm")
    assert alarm["title"] == "🥶 Raum kühlt aus"
    assert alarm["message"] == "Nur noch 15,5 °C (Grenze 16 °C) – noch offen: Fenster Raum."  # codespell:ignore offen

    _air(hass, 15.8, 50)
    await _wait(hass, freezer, 60)
    _air(hass, 15.2, 50)
    await _wait(hass, freezer, 60)
    assert len(calls) == 1

    _air(hass, 16.6, 50)
    await _wait(hass, freezer, 60)
    _air(hass, 15.2, 50)
    await _wait(hass, freezer, 60)
    assert len(_by_tag(calls, "lueftassistent_room_1_alarm")) == 2


async def test_t10_everyone_leaves_with_a_window_open(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    """T10: the zone falls to zero people while a window is open: everyone is alarmed and the run ends unlogged."""
    user_a = await _user(hass, "Anna")
    anna, anna_calls = _phone(hass, "Anna Phone", "anna", user_a)
    ben, ben_calls = _phone(hass, "Ben Phone", "ben", await _user(hass, "Ben"))
    _outside(hass, 2)
    _air(hass, 21, 80)
    hass.states.async_set(CONTACT, STATE_ON, {"friendly_name": "Fenster Raum"})
    hass.states.async_set(ZONE, "2", {"friendly_name": "Zuhause"})
    entry = await _setup(hass, _entry([anna, ben], contact=True))
    hass.config.language = "de"
    await _turn_on(hass, user_a)
    assert hass.states.get("sensor.raum_ventilation_status").state == "airing"
    anna_calls.clear()

    hass.states.async_set(ZONE, "0", {"friendly_name": "Zuhause"})
    await hass.async_block_till_done()

    for calls in (anna_calls, ben_calls):
        (alarm,) = _by_tag(calls, "lueftassistent_room_1_alarm")
        assert alarm["title"] == "🏠 Fenster offen – niemand zu Hause"  # codespell:ignore offen
        assert (
            alarm["message"]
            == "Alle haben Zuhause verlassen, aber im Raum „Raum“ ist noch offen: Fenster Raum."  # codespell:ignore alle,ist,offen
        )  # codespell:ignore alle,ist,offen
    assert hass.states.get("sensor.raum_ventilation_status").state == "idle"
    assert entry.runtime_data.state.room("room_1")["protocol"] == []


async def test_reminder_to_confirm_the_closed_window_without_contact(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Without a contact an unconfirmed window gets one reminder after the maximum open duration."""
    device, calls = _phone(hass, "Anna Phone")
    _outside(hass, 5)
    _air(hass, 22, 50)
    await _setup(hass, _entry([device]))
    hass.config.language = "de"
    await _turn_on(hass)

    await _wait(hass, freezer, 24 * 60)
    assert _by_tag(calls, "lueftassistent_room_1_alarm") == []
    await _wait(hass, freezer, 2 * 60)
    (reminder,) = _by_tag(calls, "lueftassistent_room_1_alarm")
    assert reminder["title"] == "🪟 Raum: Fenster noch offen?"  # codespell:ignore offen
    assert reminder["data"]["actions"][0]["title"] == "Fenster ist zu"  # codespell:ignore ist


async def test_unavailable_contact_becomes_a_repair_issue_after_an_hour(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
) -> None:
    """A contact that stays unavailable for an hour raises an issue, which disappears when it is back."""
    _outside(hass)
    _air(hass, 21, 50)
    hass.states.async_set(CONTACT, STATE_UNAVAILABLE, {"friendly_name": "Fenster Raum"})
    await _setup(hass, _entry([], contact=True))
    issue_id = f"contact_unavailable_{CONTACT}"
    registry = ir.async_get(hass)

    await _wait(hass, freezer, 59 * 60)
    assert registry.async_get_issue(DOMAIN, issue_id) is None
    await _wait(hass, freezer, 90)
    issue = registry.async_get_issue(DOMAIN, issue_id)
    assert issue is not None
    assert issue.translation_placeholders == {"room": "Raum", "contact": "Fenster Raum"}
    assert issue.is_fixable is False

    hass.states.async_set(CONTACT, STATE_OFF)
    await hass.async_block_till_done()
    assert registry.async_get_issue(DOMAIN, issue_id) is None


async def test_unavailable_since_survives_a_reload(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    """The hour counts from when the contact went away, not from the last restart."""
    _outside(hass)
    _air(hass, 21, 50)
    hass.states.async_set(CONTACT, STATE_UNAVAILABLE)
    entry = await _setup(hass, _entry([], contact=True))
    await _wait(hass, freezer, 40 * 60)

    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    await _wait(hass, freezer, 21 * 60)
    assert ir.async_get(hass).async_get_issue(DOMAIN, f"contact_unavailable_{CONTACT}") is not None


async def test_cold_end_does_not_also_send_the_cooling_alarm(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """A run that ends because the room got cold sends one message, not the guard's cooling alarm on top."""
    device, calls = _phone(hass, "Anna Phone")
    _outside(hass, 2)
    _air(hass, 21, 85, voc=210)
    hass.states.async_set(CONTACT, STATE_ON, {"friendly_name": "Fenster Raum"})
    await _setup(hass, _entry([device], contact=True))
    await _turn_on(hass)

    _air(hass, 15.5, 85, voc=210)
    await _wait(hass, freezer, 2 * 60)
    assert _by_tag(calls, "lueftassistent_room_1_alarm") == []
    assert len(_by_tag(calls, "lueftassistent_room_1")) == 1


async def test_changing_the_contacts_of_a_room_reloads_the_watch(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
) -> None:
    """A contact that replaces another one is watched from then on."""
    _outside(hass)
    _air(hass, 21, 50)
    hass.states.async_set(CONTACT, STATE_OFF)
    hass.states.async_set("binary_sensor.neu", STATE_UNAVAILABLE)
    entry = await _setup(hass, _entry([], contact=True))
    subentry = entry.subentries["room_1"]

    hass.config_entries.async_update_subentry(
        entry, subentry, data={**subentry.data, CONF_WINDOW_CONTACTS: ["binary_sensor.neu"]}
    )
    await hass.async_block_till_done()
    await _wait(hass, freezer, 61 * 60)
    assert ir.async_get(hass).async_get_issue(DOMAIN, "contact_unavailable_binary_sensor.neu") is not None


def test_durations_use_singular_and_plural() -> None:
    """One minute is "1 Minute", every other count is in the plural."""
    texts = Texts(
        "de",
        {
            f"component.{DOMAIN}.exceptions.minutes_one.message": "{count} Minute",
            f"component.{DOMAIN}.exceptions.minutes_other.message": "{count} Minuten",
        },
    )

    assert [texts.minutes(value) for value in (1, 0.6, 5, 0)] == ["1 Minute", "1 Minute", "5 Minuten", "0 Minuten"]


async def test_a_hanging_phone_does_not_hold_back_the_others(hass: HomeAssistant) -> None:
    """A notify service that never answers does not hold back the other phones."""
    stuck, stuck_calls = _phone(hass, "Stuck Phone")
    fine, fine_calls = _phone(hass, "Fine Phone")
    release = asyncio.Event()

    async def _hang(call: ServiceCall) -> None:
        stuck_calls.append(call)
        await release.wait()

    hass.services.async_register("notify", "mobile_app_stuck_phone", _hang)
    _outside(hass, 5)
    _air(hass, 21, 80)
    await _setup(hass, _entry([stuck, fine], extra={CONF_HUMIDITY_MAX: 60}))

    await hass.services.async_call("switch", "turn_on", {ATTR_ENTITY_ID: SWITCH}, blocking=True)
    for _ in range(200):
        if fine_calls:
            break
        await hass.async_add_executor_job(time.sleep, 0.01)
    assert [call.data["title"] for call in fine_calls] == ["🪟 Raum: Ventilating"]
    assert len(stuck_calls) == 1

    release.set()
    await hass.async_block_till_done()


async def test_no_phone_to_notify_is_logged(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, caplog: pytest.LogCaptureFixture
) -> None:
    """A notification that reaches no phone leaves a warning in the log."""
    _outside(hass)
    _air(hass, 21, 80)
    await _setup(hass, _entry(["unknown_device"]))

    await _turn_on(hass)

    assert "No phone to notify for" in caplog.text


async def test_guard_state_survives_a_contact_that_drops_out(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """A contact that is briefly unavailable neither closes the window nor lets the alarm come again."""
    device, calls = _phone(hass, "Anna Phone")
    _outside(hass, 5)
    _air(hass, 21, 50)
    hass.states.async_set(CONTACT, STATE_OFF)
    await _setup(hass, _entry([device], contact=True))
    hass.states.async_set(CONTACT, STATE_ON, {"friendly_name": "Fenster Raum"})
    await hass.async_block_till_done()
    await _wait(hass, freezer, 16 * 60)
    assert len(_by_tag(calls, "lueftassistent_room_1_alarm")) == 1

    hass.states.async_set(CONTACT, STATE_UNAVAILABLE)
    await hass.async_block_till_done()
    assert hass.states.get("binary_sensor.raum_ventilation_window_open").state == "unknown"
    await _wait(hass, freezer, 60)
    hass.states.async_set(CONTACT, STATE_ON, {"friendly_name": "Fenster Raum"})
    await hass.async_block_till_done()
    await _wait(hass, freezer, 16 * 60)
    assert len(_by_tag(calls, "lueftassistent_room_1_alarm")) == 1


async def test_guard_state_survives_a_restart_with_a_late_contact(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """A contact that has no state yet when the integration starts does not reset the stored guard."""
    device, calls = _phone(hass, "Anna Phone")
    _outside(hass, 5)
    _air(hass, 21, 50)
    hass.states.async_set(CONTACT, STATE_OFF)
    entry = await _setup(hass, _entry([device], contact=True))
    hass.states.async_set(CONTACT, STATE_ON, {"friendly_name": "Fenster Raum"})
    await hass.async_block_till_done()
    await _wait(hass, freezer, 16 * 60)
    assert len(_by_tag(calls, "lueftassistent_room_1_alarm")) == 1

    await hass.config_entries.async_unload(entry.entry_id)
    hass.states.async_remove(CONTACT)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    hass.states.async_set(CONTACT, STATE_ON, {"friendly_name": "Fenster Raum"})
    await hass.async_block_till_done()
    await _wait(hass, freezer, 16 * 60)
    assert len(_by_tag(calls, "lueftassistent_room_1_alarm")) == 1
