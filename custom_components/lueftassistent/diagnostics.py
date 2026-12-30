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
PROTOCOL_ENTRIES = 50
PROTOCOL_REDACT = {"person"}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant,
    entry: LueftassistentConfigEntry,
) -> dict[str, Any]:
    """
    Return diagnostics for a config entry.

    Returns:
        The redacted house settings, the configuration, state, learned values, last 50 protocol entries and last 50 openings of each room, and the archive.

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
                "run_count": coordinator.data.run_count,
                "heat_total_kwh": coordinator.data.heat_total_kwh,
                "learned": dict(coordinator.learned),
                "learn_from_openings": coordinator.data.learn_from_openings,
                "protocol": async_redact_data(coordinator.protocol[-PROTOCOL_ENTRIES:], PROTOCOL_REDACT),
                "openings": async_redact_data(coordinator.openings[-PROTOCOL_ENTRIES:], PROTOCOL_REDACT),
            }
            for subentry_id, coordinator in entry.runtime_data.rooms.items()
        },
        "archive": {
            room_id: {
                "name": archived["name"],
                "entries": len(archived["protocol"]),
                "openings": len(archived.get("openings", [])),
            }
            for room_id, archived in entry.runtime_data.state.archive.items()
        },
    }
