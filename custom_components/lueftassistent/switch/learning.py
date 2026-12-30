"""The switch that lets a room learn from openings nobody started a run for; only rooms with a window contact have it."""

from typing import Any

from custom_components.lueftassistent.entity import LueftassistentEntity
from homeassistant.components.switch import SwitchEntity, SwitchEntityDescription
from homeassistant.const import EntityCategory

ENTITY_DESCRIPTIONS: tuple[SwitchEntityDescription, ...] = (
    SwitchEntityDescription(
        key="learn_from_openings",
        translation_key="learn_from_openings",
        entity_category=EntityCategory.CONFIG,
    ),
)


class LueftassistentLearnFromOpeningsSwitch(SwitchEntity, LueftassistentEntity):
    """On while the values learned with the openings are in use; both versions keep learning either way."""

    @property
    def is_on(self) -> bool | None:
        """Return whether the room uses what it learned from openings."""
        return self.coordinator.data.learn_from_openings

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Use the values learned from started runs and openings."""
        await self.coordinator.async_set_learn_from_openings(enabled=True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Use the values learned from started runs alone."""
        await self.coordinator.async_set_learn_from_openings(enabled=False)
