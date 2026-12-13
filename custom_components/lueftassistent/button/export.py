"""The button that exports the protocol and offers the file for download."""

from typing import TYPE_CHECKING

from custom_components.lueftassistent.const import DOMAIN
from custom_components.lueftassistent.coordinator.notifier import Notifier
from custom_components.lueftassistent.service_actions.download import signed_link
from custom_components.lueftassistent.service_actions.export import async_export, collect
from homeassistant.components.button import ButtonEntity, ButtonEntityDescription
from homeassistant.components.persistent_notification import async_create
from homeassistant.const import EntityCategory
from homeassistant.helpers.device_registry import DeviceInfo

if TYPE_CHECKING:
    from custom_components.lueftassistent.data import LueftassistentConfigEntry
    from homeassistant.core import HomeAssistant

DESCRIPTION = ButtonEntityDescription(
    key="export_protocol",
    translation_key="export_protocol",
    entity_category=EntityCategory.CONFIG,
)
NOTIFICATION_ID = f"{DOMAIN}_export"


class LueftassistentExportButton(ButtonEntity):
    """Write the whole protocol as a CSV file and show a notification with a download link."""

    _attr_has_entity_name = True
    entity_description = DESCRIPTION

    def __init__(self, hass: HomeAssistant, entry: LueftassistentConfigEntry) -> None:
        """Initialize the button on the device of the house."""
        self._hass = hass
        self._entry = entry
        self._attr_unique_id = f"{entry.entry_id}_{DESCRIPTION.key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title,
            manufacturer="Lüftassistent",
            model="House",
        )

    async def async_press(self) -> None:
        """Export the protocol and leave a notification that stays until it is dismissed."""
        texts = await Notifier(self._hass, self._entry).async_texts()
        if not collect(self._entry):
            message = texts.get("export_empty")
        else:
            result = await async_export(self._hass, self._entry, file_format="csv")
            message = texts.get(
                "export_done",
                count=str(result.count),
                link=signed_link(self._hass, result.path.name),
                path=str(result.path),
            )
        async_create(self._hass, message, texts.get("export_title"), NOTIFICATION_ID)
