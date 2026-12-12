"""The ventilation switch of a room."""

from typing import Any

from custom_components.lueftassistent.entity import LueftassistentEntity
from homeassistant.components.switch import SwitchEntity, SwitchEntityDescription

ENTITY_DESCRIPTIONS: tuple[SwitchEntityDescription, ...] = (
    SwitchEntityDescription(key="ventilation", translation_key="ventilation"),
)


class LueftassistentVentilationSwitch(SwitchEntity, LueftassistentEntity):
    """On while a ventilation run is in progress; the target of the double tap on the dashboard."""

    @property
    def is_on(self) -> bool:
        """Return whether a ventilation run is in progress."""
        return self.coordinator.data.ventilating

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Start a ventilation run."""
        await self.coordinator.async_set_ventilating(ventilating=True, user_id=self._user_id())

    def _user_id(self) -> str | None:
        return None if self._context is None else self._context.user_id

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Stop the ventilation run."""
        await self.coordinator.async_set_ventilating(ventilating=False)
