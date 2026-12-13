"""The download of an export: a link that needs a login, in the form of a short-lived signed path."""

from datetime import timedelta
from http import HTTPStatus
import re
from typing import TYPE_CHECKING

from aiohttp import web

from custom_components.lueftassistent.const import DOMAIN
from homeassistant.components.http import HomeAssistantView
from homeassistant.components.http.auth import async_sign_path
from homeassistant.helpers.http import KEY_HASS

from .export import FILE_PREFIX, export_directory

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

URL = f"/api/{DOMAIN}/export/{{name}}"
NAME_PATTERN = re.compile(rf"^{FILE_PREFIX}[0-9]{{8}}-[0-9]{{6}}(-[0-9]+)?\.(csv|jsonl)$")
LINK_LIFETIME = timedelta(minutes=15)


def signed_link(hass: HomeAssistant, name: str) -> str:
    """
    Return the path of an export with a signature, valid for 15 minutes.

    Returns:
        The path with its query, to be opened on this Home Assistant.

    """
    return async_sign_path(hass, URL.format(name=name), LINK_LIFETIME)


class ExportDownloadView(HomeAssistantView):
    """Serve a file of the export folder to a signed or logged-in request."""

    url = URL
    name = f"api:{DOMAIN}:export"
    requires_auth = True

    async def get(self, request: web.Request, name: str) -> web.StreamResponse:
        """
        Return the file, or a 404 for any name that is not an export file.

        Returns:
            The file as a download.

        """
        if not NAME_PATTERN.fullmatch(name):
            return web.Response(status=HTTPStatus.NOT_FOUND)
        hass = request.app[KEY_HASS]
        path = export_directory(hass) / name
        if not await hass.async_add_executor_job(path.is_file):
            return web.Response(status=HTTPStatus.NOT_FOUND)
        return web.FileResponse(path, headers={"Content-Disposition": f'attachment; filename="{name}"'})
