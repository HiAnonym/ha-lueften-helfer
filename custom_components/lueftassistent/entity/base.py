"""Base entity class for lueftassistent."""

from custom_components.lueftassistent.const import CONF_AREA, DOMAIN
from custom_components.lueftassistent.coordinator import RoomCoordinator
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity import EntityDescription
from homeassistant.helpers.update_coordinator import CoordinatorEntity


class LueftassistentEntity(CoordinatorEntity[RoomCoordinator]):
    """Base entity of a room: one device per room, entity IDs unique per room subentry."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: RoomCoordinator, entity_description: EntityDescription) -> None:
        """Initialize the entity."""
        super().__init__(coordinator)
        self.entity_description = entity_description
        subentry = coordinator.subentry
        self._attr_unique_id = f"{subentry.subentry_id}_{entity_description.key}"

        area = ar.async_get(coordinator.hass).async_get_area(subentry.data.get(CONF_AREA, ""))
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, subentry.subentry_id)},
            translation_key="ventilation",
            manufacturer="Lüftassistent",
            model="Room",
            suggested_area=area.name if area else None,
        )
