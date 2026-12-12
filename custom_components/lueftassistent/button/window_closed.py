"""The button that confirms a window is closed, for rooms without window contacts."""

from custom_components.lueftassistent.entity import LueftassistentEntity
from homeassistant.components.button import ButtonEntity, ButtonEntityDescription

ENTITY_DESCRIPTIONS: tuple[ButtonEntityDescription, ...] = (
    ButtonEntityDescription(key="window_closed", translation_key="window_closed"),
)


class LueftassistentWindowClosedButton(ButtonEntity, LueftassistentEntity):
    """Without a contact, the user tells the room that the window is closed."""

    async def async_press(self) -> None:
        """Confirm the closed window, which ends the ventilation run."""
        await self.coordinator.async_set_ventilating(ventilating=False)
