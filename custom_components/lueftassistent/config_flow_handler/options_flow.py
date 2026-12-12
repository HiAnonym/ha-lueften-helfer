"""Options flow for lueftassistent: the house settings."""

from typing import Any

from custom_components.lueftassistent.data import house_settings
from homeassistant import config_entries

from .schemas import get_house_schema
from .validators import validate_house


class LueftassistentOptionsFlow(config_entries.OptionsFlow):
    """Change the house settings after setup."""

    async def async_step_init(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> config_entries.ConfigFlowResult:
        """
        Show and process the house form.

        Returns:
            The form, or the stored options.

        """
        errors: dict[str, str] = {}

        if user_input is not None:
            errors = validate_house(user_input)
            if not errors:
                return self.async_create_entry(title="", data=user_input)

        return self.async_show_form(
            step_id="init",
            data_schema=self.add_suggested_values_to_schema(
                get_house_schema(),
                user_input or house_settings(self.config_entry),
            ),
            errors=errors,
        )


__all__ = ["LueftassistentOptionsFlow"]
