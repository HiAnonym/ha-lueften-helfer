"""Config flow for lueftassistent: the house entry, which then holds one subentry per room."""

from collections.abc import Mapping
from typing import Any

from custom_components.lueftassistent.const import DOMAIN, HOUSE_SUGGESTIONS, SUBENTRY_TYPE_ROOM
from homeassistant import config_entries
from homeassistant.core import HomeAssistant

from .options_flow import LueftassistentOptionsFlow
from .schemas import get_house_schema
from .subentry_flow import RoomSubentryFlowHandler
from .validators import validate_house


def house_suggestions(hass: HomeAssistant) -> dict[str, str]:
    """
    Return the house suggestions whose entity exists, so no form is pre-filled with a missing entity.

    Returns:
        The existing suggested entity IDs keyed by form field.

    """
    return {
        field: entity_id for field, entity_id in HOUSE_SUGGESTIONS.items() if hass.states.get(entity_id) is not None
    }


class LueftassistentConfigFlowHandler(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle the config flow for lueftassistent."""

    VERSION = 1

    @staticmethod
    def async_get_options_flow(
        config_entry: config_entries.ConfigEntry,
    ) -> LueftassistentOptionsFlow:
        """
        Return the options flow for this handler.

        Returns:
            The options flow instance.

        """
        return LueftassistentOptionsFlow()

    @classmethod
    def async_get_supported_subentry_types(
        cls,
        config_entry: config_entries.ConfigEntry,
    ) -> dict[str, type[config_entries.ConfigSubentryFlow]]:
        """
        Return the subentry types: one room per subentry.

        Returns:
            The room subentry flow, keyed by its type.

        """
        return {SUBENTRY_TYPE_ROOM: RoomSubentryFlowHandler}

    async def async_step_user(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> config_entries.ConfigFlowResult:
        """
        Handle a flow started by the user.

        Returns:
            The form, or the created config entry.

        """
        errors: dict[str, str] = {}

        if user_input is not None:
            errors = validate_house(user_input)
            if not errors:
                return self.async_create_entry(title="Lüftassistent", data=user_input)

        suggested: Mapping[str, Any] = user_input or house_suggestions(self.hass)
        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(get_house_schema(), suggested),
            errors=errors,
        )


__all__ = ["LueftassistentConfigFlowHandler"]
