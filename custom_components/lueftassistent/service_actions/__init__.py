"""Service actions of lueftassistent: the export of the protocol."""

from datetime import datetime
from typing import TYPE_CHECKING

import probatio

from custom_components.lueftassistent.const import DOMAIN
from homeassistant.core import ServiceCall, ServiceResponse, SupportsResponse, callback
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv, service
from homeassistant.util import dt as dt_util

from .export import FORMATS, async_export

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

SERVICE_EXPORT = "export"
ATTR_ROOM = "room"
ATTR_SINCE = "since"
ATTR_UNTIL = "until"
ATTR_FORMAT = "format"

EXPORT_SCHEMA = probatio.Schema(
    {
        probatio.Optional(ATTR_ROOM): cv.string,
        probatio.Optional(ATTR_SINCE): cv.datetime,
        probatio.Optional(ATTR_UNTIL): cv.datetime,
        probatio.Optional(ATTR_FORMAT, default="csv"): probatio.In(FORMATS),
    }
)


def _aware(value: datetime | None) -> datetime | None:
    """
    Read a time without a time zone as local time.

    Returns:
        The time with a time zone, or None.

    """
    return None if value is None else dt_util.as_local(value)


async def _async_export(call: ServiceCall) -> ServiceResponse:
    """
    Write the protocol to a file.

    Returns:
        The path of the file and the number of entries in it.

    """
    hass = call.hass
    since: datetime | None = _aware(call.data.get(ATTR_SINCE))
    until: datetime | None = _aware(call.data.get(ATTR_UNTIL))
    if since is not None and until is not None and since > until:
        raise ServiceValidationError(translation_domain=DOMAIN, translation_key="export_period")
    entries = hass.config_entries.async_loaded_entries(DOMAIN)
    if not entries:
        raise ServiceValidationError(translation_domain=DOMAIN, translation_key="export_not_loaded")
    result = await async_export(
        hass,
        entries[0],
        file_format=call.data[ATTR_FORMAT],
        room=call.data.get(ATTR_ROOM),
        since=since,
        until=until,
    )
    return {"path": str(result.path), "count": result.count}


@callback
def async_setup_services(hass: HomeAssistant) -> None:
    """Register the actions of the integration; this runs once when the integration is set up."""
    if hass.services.has_service(DOMAIN, SERVICE_EXPORT):
        return
    service.async_register_admin_service(
        hass,
        DOMAIN,
        SERVICE_EXPORT,
        _async_export,
        EXPORT_SCHEMA,
        SupportsResponse.OPTIONAL,
    )
