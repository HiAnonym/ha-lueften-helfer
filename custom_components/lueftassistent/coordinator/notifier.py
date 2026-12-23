"""Deliver notifications to the phones of the house (specification 7.1)."""

import asyncio
from typing import TYPE_CHECKING, Any

from custom_components.lueftassistent.const import CONF_MOBILE_DEVICES, DOMAIN, LOGGER
from custom_components.lueftassistent.data import house_settings
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.helpers.translation import async_get_translations
from homeassistant.util import slugify

if TYPE_CHECKING:
    from custom_components.lueftassistent.data import LueftassistentConfigEntry
    from homeassistant.core import HomeAssistant

MOBILE_APP = "mobile_app"
CLEAR_NOTIFICATION = "clear_notification"
SEND_TIMEOUT_S = 20


class Texts:
    """The notification texts in one language, with numbers written the way that language writes them."""

    def __init__(self, language: str, strings: dict[str, str]) -> None:
        """Keep the strings of the ``exceptions`` section of the translations."""
        self.language = language
        self._strings = strings

    def get(self, key: str, **placeholders: str) -> str:
        """
        Return a text with its placeholders filled in.

        Returns:
            The text, or the key itself when the translation is missing.

        """
        template = self._strings.get(f"component.{DOMAIN}.exceptions.{key}.message", key)
        return template.format(**placeholders)

    def minutes(self, value: float) -> str:
        """
        Format a duration in whole minutes with the singular or plural word.

        Returns:
            For example "1 minute" or "5 minutes".

        """
        count = round(value)
        return self.get("minutes_one" if count == 1 else "minutes_other", count=str(count))

    def number(self, value: float, digits: int = 1) -> str:
        """
        Format a number; a German text takes a decimal comma.

        Returns:
            The number without trailing zeros.

        """
        text = f"{value:.{digits}f}".rstrip("0").rstrip(".") if digits else f"{round(value)}"
        return text.replace(".", ",") if self.language.startswith("de") else text


class Notifier:
    """Find the phones to tell and send them a notification through the Companion app's notify services."""

    def __init__(self, hass: HomeAssistant, entry: LueftassistentConfigEntry) -> None:
        """Remember the house entry that lists the phones."""
        self._hass = hass
        self._entry = entry
        self._locks: dict[str, asyncio.Lock] = {}

    async def async_texts(self) -> Texts:
        """
        Load the texts in the language of Home Assistant.

        Returns:
            The texts.

        """
        language = self._hass.config.language
        strings = await async_get_translations(self._hass, language, "exceptions", [DOMAIN])
        return Texts(language, strings)

    def everyone(self) -> list[str]:
        """
        Return the notify services of all phones of the house.

        Returns:
            The service names that exist right now.

        """
        devices = dr.async_get(self._hass)
        found = (
            self._service(device)
            for device_id in house_settings(self._entry).get(CONF_MOBILE_DEVICES, [])
            if (device := devices.async_get(device_id)) is not None
        )
        return [service for service in found if service]

    def person(self, user_id: str | None) -> list[str]:
        """
        Return the notify services of the phones of the person behind a user, or of everyone when that fails.

        Returns:
            The service names.

        """
        everyone = self.everyone()
        if user_id is None:
            return everyone
        devices = dr.async_get(self._hass)
        registry = er.async_get(self._hass)
        allowed = set(house_settings(self._entry).get(CONF_MOBILE_DEVICES, []))
        found: list[str] = []
        for person in self._hass.states.async_all("person"):
            if person.attributes.get("user_id") != user_id:
                continue
            for tracker in person.attributes.get("device_trackers") or []:
                item = registry.async_get(tracker)
                device_id = None if item is None else item.device_id
                device = devices.async_get(device_id) if device_id in allowed and device_id else None
                if device is not None and (service := self._service(device)) and service not in found:
                    found.append(service)
        return found or everyone

    def service_of(self, device_id: str) -> str | None:
        """
        Return the notify service of one phone of the house.

        Returns:
            The service name, or None when the device or its service does not exist.

        """
        device = dr.async_get(self._hass).async_get(device_id)
        return None if device is None else self._service(device)

    def _service(self, device: dr.AnyDeviceEntry) -> str | None:
        entry = self._hass.config_entries.async_get_entry(device.config_entry_id)
        if entry is None or entry.domain != MOBILE_APP or not (name := entry.data.get("device_name")):
            return None
        service = f"{MOBILE_APP}_{slugify(name)}"
        return service if self._hass.services.has_service("notify", service) else None

    async def async_send(self, services: list[str], title: str, message: str, data: dict[str, Any]) -> None:
        """Hand one notification to each service; a phone that does not answer holds back only itself."""
        if not services:
            LOGGER.warning("No phone to notify for '%s': none of the house's phones has a notify service", title)
            return
        for service in services:
            self._deliver(service, {"title": title, "message": message, "data": data})

    async def async_clear(self, services: list[str], tag: str) -> None:
        """Remove the notification with this tag from each phone."""
        for service in services:
            self._deliver(service, {"message": CLEAR_NOTIFICATION, "data": {"tag": tag}})

    def _deliver(self, service: str, payload: dict[str, Any]) -> None:
        self._entry.async_create_task(self._hass, self._call(service, payload), f"{DOMAIN} notify {service}")

    async def _call(self, service: str, payload: dict[str, Any]) -> None:
        try:
            async with self._locks.setdefault(service, asyncio.Lock()), asyncio.timeout(SEND_TIMEOUT_S):
                await self._hass.services.async_call("notify", service, payload, blocking=True)
        except HomeAssistantError as err:
            LOGGER.warning("Notification through notify.%s failed: %s", service, err)
        except TimeoutError:
            LOGGER.warning("Notification through notify.%s got no answer within %s seconds", service, SEND_TIMEOUT_S)
