"""
Runtime data types for lueftassistent.

Access pattern: entry.runtime_data.client / entry.runtime_data.coordinator
"""

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry
    from homeassistant.loader import Integration

    from .api import LueftassistentApiClient
    from .coordinator import LueftassistentDataUpdateCoordinator


type LueftassistentConfigEntry = ConfigEntry[LueftassistentData]


@dataclass
class LueftassistentData:
    """Runtime data stored on the config entry after a successful setup."""

    client: LueftassistentApiClient
    coordinator: LueftassistentDataUpdateCoordinator
    integration: Integration
