"""Compose the notifications of a room: title, text and Companion app data (specification 7)."""

from datetime import datetime
from typing import Any

from custom_components.lueftassistent.const import DOMAIN
from custom_components.lueftassistent.coordinator.notifier import Texts
from custom_components.lueftassistent.coordinator.run import HINT_HUMIDITY_OUTDOOR, HINT_TEMPERATURE_OUTDOOR, Run
from custom_components.lueftassistent.utils.airing import EndReason, Reading
from homeassistant.util import dt as dt_util, slugify

ACTION_PREFIX = f"{DOMAIN.upper()}_WINDOW_CLOSED_"
COUNTDOWN_ICON = "mdi:window-open-variant"
LIVE_SUFFIX = "_live"
ALARM_CHANNEL = "Fensteralarm"

type Message = tuple[str, str, dict[str, Any]]

TITLE_KEY = {EndReason.DONE: "done_title", EndReason.COLD: "cold_title", EndReason.TIMEOUT: "timeout_title"}
HINT_KEY = {HINT_HUMIDITY_OUTDOOR: "hint_humidity", HINT_TEMPERATURE_OUTDOOR: "hint_temperature"}
DETAILS = (
    ("temperature", "detail_temperature", 1),
    ("humidity", "detail_humidity", 0),
    ("voc", "detail_voc", 0),
    ("pm25", "detail_pm25", 0),
    ("pm10", "detail_pm10", 0),
    ("co2", "detail_co2", 0),
)


def action_id(room_id: str) -> str:
    """
    Return the action ID of the "window is closed" button, unique per room.

    Returns:
        The ID the Companion app reports back in ``mobile_app_notification_action``.

    """
    return f"{ACTION_PREFIX}{room_id}"


def tag(room_id: str, suffix: str = "") -> str:
    """
    Return the notification tag of a room: ``<domain>_<room ID>`` plus a suffix for the other kinds.

    The ID, not the name, so that rooms never share a tag and a rename keeps the notification.

    Returns:
        The tag.

    """
    return f"{DOMAIN}_{slugify(room_id)}{suffix}"


def _actions(texts: Texts, room_id: str) -> list[dict[str, str]]:
    return [{"action": action_id(room_id), "title": texts.get("action_window_closed")}]


def _labels(texts: Texts, keys: tuple[str, ...] | list[str]) -> str:
    return ", ".join(texts.get(f"label_{key}") for key in keys)


def countdown(
    texts: Texts,
    *,
    room: str,
    room_id: str,
    run: Run,
    ends_at: datetime | None,
    open_values: tuple[str, ...],
    fresh_air: bool,
    now: datetime,
    first: bool,
) -> Message:
    """
    Compose the live countdown while a room is being ventilated (specification 7.2).

    Returns:
        The title, text and notification data.

    """
    minutes = texts.minutes(run.recommended_s / 60)
    overdue = ends_at is None and run.started_at is not None
    until = ""
    if ends_at is not None:
        until = f" {texts.get('countdown_until', time=dt_util.as_local(ends_at).strftime('%H:%M'))}"
    if first and fresh_air:
        message = texts.get("countdown_start_fresh", minutes=minutes)
    elif first:
        message = texts.get("countdown_start", minutes=minutes)
    elif overdue and open_values:
        message = texts.get("countdown_overdue", values=_labels(texts, open_values))
    elif overdue:
        message = texts.get("countdown_overdue_plain")
    elif fresh_air:
        message = texts.get("countdown_update_fresh", until=until)
    else:
        message = texts.get("countdown_update", values=_labels(texts, open_values), until=until)
    data: dict[str, Any] = {
        "tag": tag(room_id, LIVE_SUFFIX),
        "live_update": True,
        "chronometer": ends_at is not None,
        "alert_once": True,
        "silent": True,
        "push": {"interruption-level": "passive"},
        "notification_icon": COUNTDOWN_ICON,
    }
    if ends_at is not None and run.started_at is not None:
        data |= {
            "when": int(ends_at.timestamp()),
            "when_relative": False,
            "progress": min(max(int((now - run.started_at).total_seconds()), 0), run.recommended_s),
            "progress_max": run.recommended_s,
        }
    elif overdue:
        data |= {"progress": run.recommended_s, "progress_max": run.recommended_s}
    return texts.get("countdown_title", room=room), message.strip(), data


def not_opened(texts: Texts, *, room: str, room_id: str) -> Message:
    """
    Compose the message for a start where no window was opened in time (specification 5.1).

    Returns:
        The title, text and notification data.

    """
    return texts.get("no_window_title", room=room), texts.get("no_window_message"), {"tag": tag(room_id)}


def _main_text(texts: Texts, run: Run, reason: EndReason, limit: float, minutes: str) -> str:
    match reason:
        case EndReason.COLD:
            return texts.get("cold_message", limit=texts.number(limit))
        case EndReason.TIMEOUT:
            return texts.get("timeout_message", minutes=minutes, values=_labels(texts, run.open_at_end))
    if run.unreadable_at_end:
        return texts.get("done_unreadable", minutes=minutes)
    if not run.exceeded_at_start:
        return texts.get("done_fresh")
    if run.hints:
        return texts.get("done_pointless")
    return texts.get("done_message")


def ending(
    texts: Texts,
    *,
    room: str,
    room_id: str,
    run: Run,
    reason: EndReason,
    reading: Reading,
    temperature_min: float,
    outdoor_temperature: float | None,
    heat_kwh: float | None,
    has_contacts: bool,
) -> Message:
    """
    Compose the message that tells the window can be closed (specification 7.3).

    Returns:
        The title, text and notification data.

    """
    elapsed = 0.0
    if run.started_at is not None and run.notified_at is not None:
        elapsed = (run.notified_at - run.started_at).total_seconds()
    text = _main_text(texts, run, reason, temperature_min, texts.minutes(elapsed / 60))
    hints = [] if reason is EndReason.DONE else [texts.get(HINT_KEY[hint]) for hint in run.hints]
    if not has_contacts:
        hints.append(texts.get("hint_helper"))
    first_line = " ".join([text, *hints])

    parts = [
        texts.get(key, value=texts.number(value, digits))
        for attribute, key, digits in DETAILS
        if (value := getattr(reading, attribute)) is not None
    ]
    if outdoor_temperature is not None:
        parts.append(texts.get("detail_outdoor", value=texts.number(outdoor_temperature)))
    if heat_kwh is not None:
        parts.append(texts.get("detail_heat", value=texts.number(heat_kwh, 2)))

    data: dict[str, Any] = {"tag": tag(room_id), "priority": "high", "ttl": 0}
    if not has_contacts:
        data["actions"] = _actions(texts, room_id)
    message = first_line if not parts else f"{first_line}\n{' · '.join(parts)}"
    return texts.get(TITLE_KEY[reason], room=room), message, data


def alarm(texts: Texts, *, room: str, room_id: str, kind: str, has_contacts: bool, **placeholders: str) -> Message:
    """
    Compose an alarm of the window guard or the reminder to confirm a closed window (specification 7.4).

    Returns:
        The title, text and notification data.

    """
    data: dict[str, Any] = {
        "tag": tag(room_id, "_alarm"),
        "priority": "high",
        "ttl": 0,
        "channel": ALARM_CHANNEL,
        "push": {"interruption-level": "time-sensitive"},
    }
    if not has_contacts:
        data["actions"] = _actions(texts, room_id)
    return (
        texts.get(f"{kind}_title", room=room, **placeholders),
        texts.get(f"{kind}_message", room=room, **placeholders),
        data,
    )
