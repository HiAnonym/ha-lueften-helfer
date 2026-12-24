"""Hand a finished protocol entry to the outside: the event, the log book and the JSONL copy (specification 9.2, 9.4)."""

import json
from pathlib import Path
from typing import TYPE_CHECKING, Any

from custom_components.lueftassistent.const import DOMAIN, LOGGER

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

EVENT_PROTOCOL = f"{DOMAIN}_protokoll"
COPY_DIRECTORY = DOMAIN
COPY_FILE = "protokoll.jsonl"
LOGBOOK_EVENT = "logbook_entry"

REASON_TEXT = {"done": "fertig", "cold": "zu kalt", "timeout": "Maximaldauer", "closed": "früh geschlossen"}


def copy_path(hass: HomeAssistant) -> Path:
    """
    Return where the readable copy of the protocol is kept.

    Returns:
        The JSONL file below the configuration directory.

    """
    return Path(hass.config.path(COPY_DIRECTORY, COPY_FILE))


def logbook_message(entry: dict[str, Any]) -> str:
    """
    Describe a run in one line for the log book: duration, reason, humidity before and after, heat loss.

    Returns:
        The message text.

    """
    minutes = round(entry["dauer_s"] / 60)
    parts = [f"{minutes} min gelüftet – {REASON_TEXT.get(entry.get('grund') or '', 'beendet')}"]
    start, end = entry.get("werte_start", {}), entry.get("werte_ende", {})
    if "rh" in start and "rh" in end:
        parts.append(f"Feuchte {_number(start['rh'])} → {_number(end['rh'])} %")
    if (heat := entry.get("ergebnis", {}).get("waerme_kwh")) is not None:
        parts.append(f"≈ {_number(heat, 2)} kWh")
    return " · ".join(parts)


def _number(value: float, digits: int = 0) -> str:
    return f"{value:.{digits}f}".replace(".", ",")


def _append_line(path: Path, entry: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(entry, ensure_ascii=False, separators=(",", ":")) + "\n")


async def async_publish(hass: HomeAssistant, entry: dict[str, Any], *, write_copy: bool) -> None:
    """
    Fire the protocol event, add the log book entry and append the entry to the JSONL copy.

    Args:
        hass: Home Assistant.
        entry: The protocol entry as stored.
        write_copy: Whether to append the entry to the JSONL copy.

    """
    hass.bus.async_fire(EVENT_PROTOCOL, dict(entry))
    hass.bus.async_fire(
        LOGBOOK_EVENT,
        {"name": entry["raum"], "message": logbook_message(entry), "domain": DOMAIN},
    )
    if write_copy:
        await async_append_copy(hass, entry)


async def async_append_copy(hass: HomeAssistant, entry: dict[str, Any]) -> None:
    """Append the entry to the JSONL copy; a copy that cannot be written is logged and never disturbs the run."""
    try:
        await hass.async_add_executor_job(_append_line, copy_path(hass), entry)
    except OSError as error:
        LOGGER.warning("Could not append to the protocol copy %s: %s", copy_path(hass), error)
