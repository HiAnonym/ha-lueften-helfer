"""Write the protocol to a CSV or JSONL file below the configuration folder (specification 9.4)."""

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any

from custom_components.lueftassistent.const import DOMAIN
from custom_components.lueftassistent.utils.protocol_format import CSV_ENCODING, start_time, to_csv, to_jsonl
from homeassistant.exceptions import HomeAssistantError
from homeassistant.util import dt as dt_util

if TYPE_CHECKING:
    from custom_components.lueftassistent.data import LueftassistentConfigEntry
    from homeassistant.core import HomeAssistant

EXPORT_DIRECTORY = "export"
FILE_PREFIX = "protokoll-"
FORMATS = ("csv", "jsonl")


@dataclass(frozen=True, slots=True)
class ExportResult:
    """The file an export wrote."""

    path: Path
    count: int


def export_directory(hass: HomeAssistant) -> Path:
    """
    Return the folder the exports go to.

    Returns:
        The folder below the configuration directory; it need not exist yet.

    """
    return Path(hass.config.path(DOMAIN, EXPORT_DIRECTORY))


def collect(
    entry: LueftassistentConfigEntry,
    *,
    room: str | None = None,
    since: datetime | None = None,
    until: datetime | None = None,
) -> list[dict[str, Any]]:
    """
    Gather the runs and openings of every room, including the archive of deleted rooms, oldest first.

    Args:
        entry: The loaded house entry.
        room: Only this room, by name ignoring case or by ID; all rooms when empty.
        since: Only runs that started at or after this time.
        until: Only runs that started at or before this time.

    Returns:
        The matching entries.

    """
    state = entry.runtime_data.state
    entries = [
        item
        for coordinator in entry.runtime_data.rooms.values()
        for item in (*coordinator.protocol, *coordinator.openings)
    ]
    entries += [
        item for archived in state.archive.values() for item in (*archived["protocol"], *archived.get("openings", []))
    ]
    wanted = (room or "").strip().casefold()
    found = []
    for item in entries:
        started = start_time(item)
        if started is None or (since is not None and started < since) or (until is not None and started > until):
            continue
        if wanted and wanted not in {str(item.get("raum", "")).casefold(), str(item.get("raum_id", "")).casefold()}:
            continue
        found.append(item)
    return sorted(found, key=lambda item: start_time(item) or dt_util.utc_from_timestamp(0))


def _write(directory: Path, name: str, text: str, encoding: str) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / name
    for counter in range(1, 1000):
        try:
            with path.open("x", encoding=encoding, newline="") as handle:
                handle.write(text)
        except FileExistsError:
            path = directory / f"{Path(name).stem}-{counter}{Path(name).suffix}"
        else:
            return path
    msg = f"No free file name for {name}"
    raise OSError(msg)


async def async_export(
    hass: HomeAssistant,
    entry: LueftassistentConfigEntry,
    *,
    file_format: str,
    room: str | None = None,
    since: datetime | None = None,
    until: datetime | None = None,
) -> ExportResult:
    """
    Write the matching entries to a new file; the name carries the time, so no export overwrites another.

    Args:
        hass: Home Assistant.
        entry: The loaded house entry.
        file_format: "csv" or "jsonl".
        room: Only this room, by name or ID.
        since: Only runs that started at or after this time.
        until: Only runs that started at or before this time.

    Returns:
        The path of the file and the number of entries in it.

    Raises:
        HomeAssistantError: The file could not be written.

    """
    entries = collect(entry, room=room, since=since, until=until)
    if file_format == "csv":
        text, encoding = to_csv(entries), CSV_ENCODING
    else:
        text, encoding = to_jsonl(entries), "utf-8"
    name = f"{FILE_PREFIX}{dt_util.utcnow():%Y%m%d-%H%M%S}.{file_format}"
    try:
        path = await hass.async_add_executor_job(_write, export_directory(hass), name, text, encoding)
    except OSError as err:
        raise HomeAssistantError(
            translation_domain=DOMAIN,
            translation_key="export_write_failed",
            translation_placeholders={"error": str(err)},
        ) from err
    return ExportResult(path, len(entries))
