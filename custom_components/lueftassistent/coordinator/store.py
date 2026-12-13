"""Persistent state of all rooms: the running ventilation run and the protocol (specification 5.6 and 9.2)."""

from collections.abc import Callable
from typing import TYPE_CHECKING, Any

from custom_components.lueftassistent.const import DOMAIN
from homeassistant.helpers.storage import Store

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

STORE_VERSION = 1
STORAGE_KEY = f"{DOMAIN}.state"
SAVE_DELAY_S = 1
MAX_PROTOCOL_ENTRIES = 1000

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
        self.unavailable: dict[str, str] = {}

    async def async_load(self) -> None:
        """Read the stored state; a missing file is an empty state."""
        stored = await self._store.async_load()
        self._rooms = dict(stored.get("rooms", {})) if stored else {}
        self.unavailable = dict(stored.get("unavailable", {})) if stored else {}

    def room(self, room_id: str) -> dict[str, Any]:
        """
        Return the state of one room, created empty on first use.

        Returns:
            The mutable state: "run", "helper_open", "guard" and "protocol".

        """
        room = self._rooms.setdefault(room_id, {"run": None, "helper_open": False, "protocol": []})
        room.setdefault("guard", {})
        return room

    def prune(self, room_ids: set[str]) -> None:
        """Forget every room that no longer exists."""
        for room_id in set(self._rooms) - room_ids:
            del self._rooms[room_id]

    def save(self) -> None:
        """Schedule a save; several changes within a second become one write."""
        self._store.async_delay_save(self._snapshot, SAVE_DELAY_S)

    async def async_flush(self) -> None:
        """Write the state now."""
        await self._store.async_save(self._snapshot())

    def _snapshot(self) -> dict[str, Any]:
        return {"rooms": self._rooms, "unavailable": self.unavailable}
