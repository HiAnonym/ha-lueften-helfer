"""
Diagnostics support for lueftassistent.

https://contributors.home-assistant.io/core/integrations/diagnostics/
"""

from typing import TYPE_CHECKING, Any

from homeassistant.helpers.redact import async_redact_data

from .const import CONF_MOBILE_DEVICES

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

    from .data import LueftassistentConfigEntry

TO_REDACT = {CONF_MOBILE_DEVICES}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant,
    entry: LueftassistentConfigEntry,
) -> dict[str, Any]:
    """
    Return diagnostics for a config entry.

    Returns:
        The redacted house settings and the configuration and state of each room.

    """
    return {
        "entry": {
            "version": entry.version,
            "state": str(entry.state),
            "data": async_redact_data(entry.data, TO_REDACT),
            "options": async_redact_data(entry.options, TO_REDACT),
        },
        "rooms": {
            subentry_id: {
                "config": dict(coordinator.subentry.data),
                "ventilating": coordinator.data.ventilating,
                "window_open": coordinator.data.window_open,
            }
            for subentry_id, coordinator in entry.runtime_data.rooms.items()
        },
    }
