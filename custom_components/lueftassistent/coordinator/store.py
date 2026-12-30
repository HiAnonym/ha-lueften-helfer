"""Persistent state of all rooms: the running ventilation run and the protocol (specification 5.6 and 9.2)."""

from collections.abc import Callable
from typing import TYPE_CHECKING, Any
import uuid

from custom_components.lueftassistent.const import DOMAIN
from custom_components.lueftassistent.utils.protocol_format import OPENING_KINDS, is_opening, start_key
from homeassistant.helpers.storage import Store

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

STORE_VERSION = 1
STORAGE_KEY = f"{DOMAIN}.state"
SAVE_DELAY_S = 1
MAX_PROTOCOL_ENTRIES = 1000
MAX_OPENINGS_PER_KIND = 500


def heat_of(entry: dict[str, Any]) -> float:
    """
    Return the heat loss of an entry.

    Returns:
        The kWh, 0 when the entry has none.

    """
    return float((entry.get("ergebnis") or {}).get("waerme_kwh") or 0.0)


def trim_protocol(entries: list[dict[str, Any]]) -> None:
    """Drop the oldest runs beyond the size limit, in place."""
    del entries[:-MAX_PROTOCOL_ENTRIES]


def trim_openings(entries: list[dict[str, Any]]) -> None:
    """Drop the oldest openings beyond the size limit of their kind, in place, so many short ones displace no long one."""
    for kind in OPENING_KINDS:
        of_kind = [entry for entry in entries if entry.get("art") == kind]
        surplus = {id(entry) for entry in of_kind[:-MAX_OPENINGS_PER_KIND]}
        entries[:] = [entry for entry in entries if id(entry) not in surplus]


def split_openings(entries: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """
    Separate started runs from openings nobody started a run for.

    Returns:
        The runs and the openings, each in the given order.

    """
    return (
        [entry for entry in entries if not is_opening(entry)],
        [entry for entry in entries if is_opening(entry)],
    )


def merge_entries(
    protocol: list[dict[str, Any]],
    entries: list[dict[str, Any]],
    trim: Callable[[list[dict[str, Any]]], None] = trim_protocol,
) -> list[dict[str, Any]]:
    """
    Merge entries into a protocol in start order, skipping those whose start is already there, within the size limit.

    Args:
        protocol: The stored protocol, changed in place.
        entries: The entries to add.
        trim: Applies the size limit to the merged list, in place.

    Returns:
        The entries that were added.

    """
    known = {start_key(entry) for entry in protocol}
    added = []
    for entry in sorted(entries, key=lambda item: start_key(item) or 0):
        if (key := start_key(entry)) is not None and key not in known:
            known.add(key)
            added.append(entry)
    protocol.extend(added)
    protocol.sort(key=lambda item: start_key(item) or 0)
    trim(protocol)
    return [entry for entry in added if any(entry is kept for kept in protocol)]


type Migration = Callable[[dict[str, Any]], dict[str, Any]]

MIGRATIONS: dict[int, Migration] = {}


def migrate(version: int, data: dict[str, Any]) -> dict[str, Any]:
    """
    Bring stored data of an older version up to STORE_VERSION, one version step at a time.

    Args:
        version: The version the data was stored with.
        data: The stored data.

    Returns:
        The data in the current layout.

    Raises:
        NotImplementedError: The data comes from a newer version of the integration.

    """
    if version > STORE_VERSION:
        msg = f"State version {version} is newer than the supported version {STORE_VERSION}"
        raise NotImplementedError(msg)
    while version < STORE_VERSION:
        data = MIGRATIONS[version](data)
        version += 1
    return data


class _VersionedStore(Store[dict[str, Any]]):
    async def _async_migrate_func(
        self,
        old_major_version: int,
        old_minor_version: int,
        old_data: dict[str, Any],
    ) -> dict[str, Any]:
        return migrate(old_major_version, old_data)


class StateStore:
    """Keep the persistent state of every room in one file, saved a moment after a change."""

    def __init__(self, hass: HomeAssistant) -> None:
        """Create the store; call async_load before use."""
        self._store = _VersionedStore(hass, STORE_VERSION, STORAGE_KEY)
        self._rooms: dict[str, dict[str, Any]] = {}
        self.archive: dict[str, dict[str, Any]] = {}
        self.unavailable: dict[str, str] = {}
        self.missing: dict[str, str] = {}

    async def async_load(self) -> None:
        """Read the stored state; a missing file is an empty state."""
        stored = await self._store.async_load()
        self._rooms = dict(stored.get("rooms", {})) if stored else {}
        self.archive = dict(stored.get("archive", {})) if stored else {}
        self.unavailable = dict(stored.get("unavailable", {})) if stored else {}
        self.missing = dict(stored.get("missing", {})) if stored else {}

    def room(self, room_id: str) -> dict[str, Any]:
        """
        Return the state of one room, created empty on first use.

        Returns:
            The mutable state: "run", "helper_open", "guard", "protocol", "opening", "openings", "heat_total_kwh" and,
            once they exist, "learned" and "learn_from_openings".

        """
        room = self._rooms.setdefault(room_id, {"run": None, "helper_open": False, "protocol": []})
        room.setdefault("guard", {})
        room.setdefault("opening", None)
        room.setdefault("openings", [])
        if "heat_total_kwh" not in room:
            room["heat_total_kwh"] = round(
                sum(entry.get("ergebnis", {}).get("waerme_kwh") or 0.0 for entry in room["protocol"]), 4
            )
        return room

    def prune(self, room_ids: set[str]) -> None:
        """
        Drop the running state of every room that no longer exists and keep its protocol in the archive.

        Args:
            room_ids: The IDs of the rooms that exist; the name of a removed room is taken from its last entry.

        """
        for room_id in set(self._rooms) - room_ids:
            removed = self._rooms.pop(room_id)
            protocol, openings = removed.get("protocol", []), removed.get("openings", [])
            if protocol or openings:
                self.archive[room_id] = {
                    "name": str((protocol or openings)[-1].get("raum", room_id)),
                    "protocol": protocol,
                    "openings": openings,
                    "heat_total_kwh": removed.get("heat_total_kwh", 0.0),
                }

    def add_to_archive(self, name: str, entries: list[dict[str, Any]]) -> int:
        """
        Add entries to the archived room of that name, ignoring case, or to a new archived room.

        Entries whose start the archived room already has are skipped.

        Args:
            name: The name of the room the entries belong to.
            entries: Entries already adopted to the current schema; they get the archived room's ID.

        Returns:
            How many entries were added.

        """
        room_id = next(
            (key for key, archived in self.archive.items() if archived["name"].casefold() == name.casefold()),
            f"archive_{uuid.uuid4().hex[:12]}",
        )
        archived = self.archive.setdefault(room_id, {"name": name, "protocol": [], "heat_total_kwh": 0.0})
        runs, openings = split_openings([{**entry, "raum": archived["name"], "raum_id": room_id} for entry in entries])
        added = merge_entries(archived["protocol"], runs)
        added_openings = merge_entries(archived.setdefault("openings", []), openings, trim_openings)
        archived["heat_total_kwh"] = round(archived["heat_total_kwh"] + sum(heat_of(entry) for entry in added), 4)
        self.save()
        return len(added) + len(added_openings)

    def save(self) -> None:
        """Schedule a save; several changes within a second become one write."""
        self._store.async_delay_save(self._snapshot, SAVE_DELAY_S)

    async def async_flush(self) -> None:
        """Write the state now."""
        await self._store.async_save(self._snapshot())

    def _snapshot(self) -> dict[str, Any]:
        return {"rooms": self._rooms, "archive": self.archive, "unavailable": self.unavailable, "missing": self.missing}
