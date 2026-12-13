"""Subentry flow for one room: area, type, sensors taken from the area, then target values from the room type."""

from typing import Any

from custom_components.lueftassistent.const import CONF_AREA, CONF_ROOM_NAME, CONF_ROOM_TYPE
from custom_components.lueftassistent.utils.area_suggestions import suggest_room_type, suggest_sensors
from custom_components.lueftassistent.utils.room_types import template_values
from homeassistant.config_entries import ConfigSubentryFlow, SubentryFlowResult
from homeassistant.helpers import area_registry as ar

from .schemas import get_room_area_schema, get_room_sensors_schema, get_room_targets_schema, get_room_type_schema
from .validators import validate_room_targets


class RoomSubentryFlowHandler(ConfigSubentryFlow):
    """Create or change one room; a room is made of exactly one area."""

    def __init__(self) -> None:
        """Start without any collected input."""
        super().__init__()
        self._collected: dict[str, Any] = {}

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> SubentryFlowResult:
        """
        Collect the area of a new room.

        Returns:
            The form, or the type step once the area is valid.

        """
        return await self._async_area_step("user", user_input, {})

    async def async_step_reconfigure(self, user_input: dict[str, Any] | None = None) -> SubentryFlowResult:
        """
        Change an existing room, starting with its area.

        Returns:
            The form, or the type step once the area is valid.

        """
        return await self._async_area_step("reconfigure", user_input, self._stored())

    async def async_step_type(self, user_input: dict[str, Any] | None = None) -> SubentryFlowResult:
        """
        Collect the room type and an optional name; the type starts from a guess based on the area name.

        Returns:
            The form, or the sensors step once the input is valid.

        """
        errors: dict[str, str] = {}
        if user_input is not None:
            name = user_input.get(CONF_ROOM_NAME, "").strip()
            if self._name_taken(name or self._area_name()):
                errors[CONF_ROOM_NAME] = "name_exists"
            else:
                self._collected[CONF_ROOM_TYPE] = user_input[CONF_ROOM_TYPE]
                self._collected.pop(CONF_ROOM_NAME, None)
                if name:
                    self._collected[CONF_ROOM_NAME] = name
                return await self.async_step_sensors()

        stored = self._stored()
        suggested = {
            CONF_ROOM_TYPE: stored.get(CONF_ROOM_TYPE) or suggest_room_type(self._area_name()),
            CONF_ROOM_NAME: stored.get(CONF_ROOM_NAME),
        }
        return self.async_show_form(
            step_id="type",
            data_schema=self.add_suggested_values_to_schema(get_room_type_schema(), user_input or suggested),
            description_placeholders={"area": self._area_name()},
            errors=errors,
        )

    async def async_step_sensors(self, user_input: dict[str, Any] | None = None) -> SubentryFlowResult:
        """
        Collect the sensors; a new room starts from what its area contains.

        Returns:
            The form, or the target step once the input is complete.

        """
        if user_input is not None:
            self._collected.update(user_input)
            return await self.async_step_targets()

        stored = self._stored()
        same_area = stored.get(CONF_AREA) == self._collected[CONF_AREA]
        suggested = dict(stored) if same_area else suggest_sensors(self.hass, self._collected[CONF_AREA])
        return self.async_show_form(
            step_id="sensors",
            data_schema=self.add_suggested_values_to_schema(get_room_sensors_schema(), suggested),
            description_placeholders={"area": self._area_name()},
        )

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
                data = {**self._collected, **user_input}
                title = data.get(CONF_ROOM_NAME) or self._area_name()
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

    async def _async_area_step(
        self,
        step_id: str,
        user_input: dict[str, Any] | None,
        current: Any,
    ) -> SubentryFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            if self._area_taken(user_input[CONF_AREA]):
                errors[CONF_AREA] = "area_exists"
            else:
                self._collected = {CONF_AREA: user_input[CONF_AREA]}
                return await self.async_step_type()

        return self.async_show_form(
            step_id=step_id,
            data_schema=self.add_suggested_values_to_schema(get_room_area_schema(), user_input or current),
            errors=errors,
        )

    def _stored(self) -> dict[str, Any]:
        """Return the data of the room being changed, or nothing for a new room."""
        return dict(self._get_reconfigure_subentry().data) if self.source == "reconfigure" else {}

    def _area_name(self) -> str:
        area_id = self._collected[CONF_AREA]
        area = ar.async_get(self.hass).async_get_area(area_id)
        return area.name if area else area_id

    def _other_rooms(self) -> list[Any]:
        own = self._get_reconfigure_subentry().subentry_id if self.source == "reconfigure" else None
        return [subentry for subentry in self._get_entry().subentries.values() if subentry.subentry_id != own]

    def _area_taken(self, area_id: str) -> bool:
        """
        Tell whether another room of the house is already made of this area.

        Returns:
            True when the area belongs to a room other than the one being changed.

        """
        return any(subentry.data.get(CONF_AREA) == area_id for subentry in self._other_rooms())

    def _name_taken(self, name: str) -> bool:
        """
        Tell whether another room of the house already has this name, ignoring case and surrounding spaces.

        Returns:
            True when the name is used by a room other than the one being changed.

        """
        wanted = name.strip().casefold()
        return any(subentry.title.strip().casefold() == wanted for subentry in self._other_rooms())

    def _target_defaults(self) -> dict[str, Any]:
        """
        Return the stored targets of a room whose type is unchanged, otherwise the type's template.

        Returns:
            The values to suggest in the target form.

        """
        room_type = self._collected[CONF_ROOM_TYPE]
        stored = self._stored()
        if stored.get(CONF_ROOM_TYPE) == room_type:
            return stored
        return template_values(room_type)


__all__ = ["RoomSubentryFlowHandler"]
