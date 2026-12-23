"""
Runtime data types for lueftassistent.

Access pattern: entry.runtime_data.rooms[subentry_id]
"""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from .const import DOMAIN

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry

    from .coordinator import RoomCoordinator, StateStore


type LueftassistentConfigEntry = ConfigEntry[LueftassistentData]


@dataclass
class LueftassistentData:
    """Runtime data stored on the house entry: one coordinator per room subentry and the shared state store."""

    rooms: dict[str, RoomCoordinator]
    state: StateStore
    house: dict[str, Any]


def house_settings(entry: ConfigEntry) -> Mapping[str, Any]:
    """
    Return the house settings: once the options were saved they replace the setup data as a whole.

    The options form always submits every field, so a field missing from it was cleared on purpose and must not fall
    back to the value the setup stored.

    Returns:
        The settings in force.

    """
    return entry.options or entry.data


def house_device_info(entry: ConfigEntry) -> dict[str, Any]:
    """
    Return the fields of the house device, the parent the room devices are reached through.

    Returns:
        The identifiers, name, manufacturer and model of the house device.

    """
    return {
        "identifiers": {(DOMAIN, entry.entry_id)},
        "name": entry.title,
        "manufacturer": "Lüftassistent",
        "model": "House",
    }
