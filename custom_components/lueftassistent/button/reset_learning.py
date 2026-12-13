"""The button that resets what a room has learned."""

from custom_components.lueftassistent.entity import LueftassistentEntity
from homeassistant.components.button import ButtonEntity, ButtonEntityDescription
from homeassistant.const import EntityCategory

ENTITY_DESCRIPTIONS: tuple[ButtonEntityDescription, ...] = (
    ButtonEntityDescription(
        key="reset_learning",
        translation_key="reset_learning",
        entity_category=EntityCategory.CONFIG,
    ),
)


class LueftassistentResetLearningButton(ButtonEntity, LueftassistentEntity):
    """Set the room's learned values back to their start values."""

    async def async_press(self) -> None:
        """Reset the learned values."""
        await self.coordinator.async_reset_learning()
