"""
Runtime data types for lueftassistent.

Access pattern: entry.runtime_data.rooms[subentry_id]
"""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry

    from .coordinator import RoomCoordinator


type LueftassistentConfigEntry = ConfigEntry[LueftassistentData]


@dataclass
class LueftassistentData:
    """Runtime data stored on the house entry: one coordinator per room subentry."""

    rooms: dict[str, RoomCoordinator]


def house_settings(entry: ConfigEntry) -> Mapping[str, Any]:
    """
    Return the house settings: once the options were saved they replace the setup data as a whole.

    The options form always submits every field, so a field missing from it was cleared on purpose and must not fall
    back to the value the setup stored.

    Returns:
        The settings in force.

    """
    return entry.options or entry.data
