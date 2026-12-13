"""Subentry flow for one room: devices first, then target values pre-filled from the room type."""

from typing import Any

from custom_components.lueftassistent.const import CONF_ROOM_NAME, CONF_ROOM_TYPE
from custom_components.lueftassistent.utils.room_types import template_values
from homeassistant.config_entries import ConfigSubentryFlow, SubentryFlowResult

from .schemas import get_room_devices_schema, get_room_targets_schema
from .validators import validate_room_targets


class RoomSubentryFlowHandler(ConfigSubentryFlow):
    """Create or change one room."""

    def __init__(self) -> None:
        """Start without any collected input."""
        super().__init__()
        self._devices: dict[str, Any] = {}

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> SubentryFlowResult:
        """
        Collect the room's name, area, type and entities.

        Returns:
            The form, or the target step once the input is complete.

        """
        return await self._async_devices_step("user", user_input, {})

    async def async_step_reconfigure(self, user_input: dict[str, Any] | None = None) -> SubentryFlowResult:
        """
        Change an existing room, starting with its entities.

        Returns:
            The form, or the target step once the input is complete.

        """
        return await self._async_devices_step("reconfigure", user_input, self._get_reconfigure_subentry().data)

    async def async_step_targets(self, user_input: dict[str, Any] | None = None) -> SubentryFlowResult:
        """
        Collect the target values; they start from the room type template.

        Returns:
            The form, or the created or updated room.

        """
        errors: dict[str, str] = {}

        if user_input is not None:
            errors = validate_room_targets(user_input)
            if not errors:
                data = {**self._devices, **user_input}
                title = data[CONF_ROOM_NAME]
                if self.source == "reconfigure":
                    return self.async_update_and_abort(
                        self._get_entry(),
                        self._get_reconfigure_subentry(),
                        title=title,
                        data=data,
                    )
                return self.async_create_entry(title=title, data=data)

        return self.async_show_form(
            step_id="targets",
            data_schema=self.add_suggested_values_to_schema(
                get_room_targets_schema(),
                user_input or self._target_defaults(),
            ),
            errors=errors,
        )

    async def _async_devices_step(
        self,
        step_id: str,
        user_input: dict[str, Any] | None,
        current: Any,
    ) -> SubentryFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            if self._name_taken(user_input[CONF_ROOM_NAME]):
                errors[CONF_ROOM_NAME] = "name_exists"
            else:
                self._devices = user_input
                return await self.async_step_targets()

        return self.async_show_form(
            step_id=step_id,
            data_schema=self.add_suggested_values_to_schema(get_room_devices_schema(), user_input or current),
            errors=errors,
        )

    def _name_taken(self, name: str) -> bool:
        """
        Tell whether another room of the house already has this name, ignoring case and surrounding spaces.

        Returns:
            True when the name is used by a room other than the one being changed.

        """
        own = self._get_reconfigure_subentry().subentry_id if self.source == "reconfigure" else None
        wanted = name.strip().casefold()
        return any(
            subentry.subentry_id != own and subentry.title.strip().casefold() == wanted
            for subentry in self._get_entry().subentries.values()
        )

    def _target_defaults(self) -> dict[str, Any]:
        """
        Return the stored targets of a room whose type is unchanged, otherwise the type's template.

        Returns:
            The values to suggest in the target form.

        """
        room_type = self._devices[CONF_ROOM_TYPE]
        if self.source == "reconfigure":
            stored = self._get_reconfigure_subentry().data
            if stored.get(CONF_ROOM_TYPE) == room_type:
                return dict(stored)
        return template_values(room_type)


__all__ = ["RoomSubentryFlowHandler"]
