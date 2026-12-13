"""The calendar of the ventilation runs of a room."""

from datetime import datetime
from typing import TYPE_CHECKING, Any

from custom_components.lueftassistent.coordinator.protocol_sink import logbook_message
from custom_components.lueftassistent.entity import LueftassistentEntity
from homeassistant.components.calendar import CalendarEntity, CalendarEntityDescription, CalendarEvent
from homeassistant.util import dt as dt_util

if TYPE_CHECKING:
    from custom_components.lueftassistent.coordinator import RoomCoordinator
    from homeassistant.core import HomeAssistant

DESCRIPTION = CalendarEntityDescription(key="ventilation_calendar", translation_key="ventilation_calendar")


def _event(entry: dict[str, Any]) -> CalendarEvent:
    return CalendarEvent(
        start=dt_util.parse_datetime(entry["start"]) or dt_util.utcnow(),
        end=dt_util.parse_datetime(entry["ende"]) or dt_util.utcnow(),  # codespell:ignore ende
        summary=f"{entry['raum']}: {logbook_message(entry)}",
        description=logbook_message(entry),
    )


class LueftassistentVentilationCalendar(CalendarEntity, LueftassistentEntity):
    """Every ventilation run of the room as an appointment from its start to its end."""

    def __init__(self, coordinator: RoomCoordinator) -> None:
        """Initialize the calendar."""
        super().__init__(coordinator, DESCRIPTION)

    @property
    def event(self) -> CalendarEvent | None:
        """Return the latest run, which the calendar shows as its current or next event."""
        protocol = self.coordinator.protocol
        return _event(protocol[-1]) if protocol else None

    async def async_get_events(
        self, hass: HomeAssistant, start_date: datetime, end_date: datetime
    ) -> list[CalendarEvent]:
        """
        Return the runs that overlap the time span.

        Returns:
            The calendar events, oldest first.

        """
        events = (_event(entry) for entry in self.coordinator.protocol)
        return [event for event in events if event.start < end_date and event.end > start_date]
