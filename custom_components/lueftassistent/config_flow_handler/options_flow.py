"""Options flow for lueftassistent: the house settings and the import of a protocol file."""

from pathlib import Path
from typing import TYPE_CHECKING, Any

import probatio

from custom_components.lueftassistent.coordinator.notifier import Notifier, Texts
from custom_components.lueftassistent.coordinator.protocol_sink import copy_path
from custom_components.lueftassistent.data import house_settings
from custom_components.lueftassistent.utils.protocol_format import adopt, parse_jsonl
from homeassistant import config_entries
from homeassistant.helpers import selector

from .schemas import get_house_schema
from .validators import validate_house

if TYPE_CHECKING:
    from custom_components.lueftassistent.data import LueftassistentConfigEntry

CONF_PATH = "path"
TARGET_ARCHIVE = "__archive__"
TARGET_SKIP = "__skip__"


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


class LueftassistentOptionsFlow(config_entries.OptionsFlow):
    """Change the house settings after setup, or import a protocol file."""

    config_entry: LueftassistentConfigEntry

    def __init__(self) -> None:
        """Start without a file."""
        self._groups: dict[str, list[dict[str, Any]]] = {}

    async def async_step_init(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> config_entries.ConfigFlowResult:
        """
        Offer the house settings and the protocol import.

        Returns:
            The menu.

        """
        return self.async_show_menu(step_id="init", menu_options=["house", "import_protocol"])

    async def async_step_house(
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
            step_id="house",
            data_schema=self.add_suggested_values_to_schema(
                get_house_schema(),
                user_input or house_settings(self.config_entry),
            ),
            errors=errors,
        )

    async def async_step_import_protocol(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> config_entries.ConfigFlowResult:
        """
        Ask for a JSONL file and read it; lines that are no entry, such as the header lines of the file integration, are skipped.

        Returns:
            The form for the path, or the step that assigns the rooms.

        """
        if self.config_entry.state is not config_entries.ConfigEntryState.LOADED:
            return self.async_abort(reason="not_loaded")
        errors: dict[str, str] = {}
        default = str(copy_path(self.hass))
        if user_input is not None:
            default = user_input[CONF_PATH]
            path = Path(default)
            if not await self.hass.async_add_executor_job(self.hass.config.is_allowed_path, default):
                errors[CONF_PATH] = "path_not_allowed"
            elif not await self.hass.async_add_executor_job(path.is_file):
                errors[CONF_PATH] = "file_not_found"
            else:
                try:
                    text = await self.hass.async_add_executor_job(_read, path)
                except OSError:
                    errors[CONF_PATH] = "file_unreadable"
                else:
                    entries = parse_jsonl(text)
                    if not entries:
                        errors[CONF_PATH] = "no_entries"
                    else:
                        self._groups = {}
                        for entry in entries:
                            self._groups.setdefault(entry["raum"], []).append(entry)
                        return await self.async_step_import_rooms()

        return self.async_show_form(
            step_id="import_protocol",
            data_schema=self.add_suggested_values_to_schema(
                probatio.Schema({probatio.Required(CONF_PATH): selector.TextSelector()}),
                {CONF_PATH: default},
            ),
            errors=errors,
        )

    async def async_step_import_rooms(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> config_entries.ConfigFlowResult:
        """
        Let the user assign every room name of the file to a room, keep it as a deleted room, or discard it.

        Runs already stored for a room, found by their start, are not added a second time.

        Returns:
            The form with one field per room name, or the end of the import.

        """
        texts = await Notifier(self.hass, self.config_entry).async_texts()
        rooms = {subentry_id: subentry.title for subentry_id, subentry in self._room_subentries().items()}
        if user_input is not None:
            added = duplicates = 0
            for name, target in user_input.items():
                entries = self._groups[name]
                count = self._import(name, target, entries)
                added += count
                duplicates += len(entries) - count if target != TARGET_SKIP else 0
            return self.async_abort(
                reason="import_done",
                description_placeholders={"added": str(added), "duplicates": str(duplicates)},
            )

        by_title = {title.casefold(): subentry_id for subentry_id, title in rooms.items()}
        fields = {
            probatio.Required(name, default=by_title.get(name.casefold(), TARGET_SKIP)): selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=self._target_options(rooms, texts), mode=selector.SelectSelectorMode.DROPDOWN
                )
            )
            for name in self._groups
        }
        overview = ", ".join(f"{name} ({len(entries)})" for name, entries in self._groups.items())
        return self.async_show_form(
            step_id="import_rooms",
            data_schema=probatio.Schema(fields),
            description_placeholders={
                "rooms": overview,
                "total": str(sum(len(entries) for entries in self._groups.values())),
            },
        )

    def _room_subentries(self) -> dict[str, Any]:
        return {
            subentry_id: subentry
            for subentry_id, subentry in self.config_entry.subentries.items()
            if subentry_id in self.config_entry.runtime_data.rooms
        }

    @staticmethod
    def _target_options(rooms: dict[str, str], texts: Texts) -> list[selector.SelectOptionDict]:
        return [
            *(selector.SelectOptionDict(value=subentry_id, label=title) for subentry_id, title in rooms.items()),
            selector.SelectOptionDict(value=TARGET_ARCHIVE, label=texts.get("import_target_archive")),
            selector.SelectOptionDict(value=TARGET_SKIP, label=texts.get("import_target_skip")),
        ]

    def _import(self, name: str, target: str, entries: list[dict[str, Any]]) -> int:
        data = self.config_entry.runtime_data
        if target == TARGET_SKIP:
            return 0
        if target == TARGET_ARCHIVE:
            return data.state.add_to_archive(name, [adopt(entry, room=name, room_id="") for entry in entries])
        room = data.rooms.get(target)
        return 0 if room is None else room.async_import_entries(entries)


__all__ = ["LueftassistentOptionsFlow"]
