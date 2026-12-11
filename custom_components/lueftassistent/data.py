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
    Return the house settings: the options override what the setup stored.

    Returns:
        The merged settings.

    """
    return {**entry.data, **entry.options}
