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


def _event(entry: dict[str, Any]) -> CalendarEvent | None:
    start = dt_util.parse_datetime(entry.get("start", ""))
    end = dt_util.parse_datetime(entry.get("ende", ""))  # codespell:ignore ende
    if start is None or end is None or start.tzinfo is None or end.tzinfo is None:
        return None
    return CalendarEvent(
        start=start,
        end=end,
        summary=f"{entry.get('raum', '')}: {logbook_message(entry)}",
        description=logbook_message(entry),
    )


class LueftassistentVentilationCalendar(CalendarEntity, LueftassistentEntity):
    """Every ventilation run of the room as an appointment from its start to its end."""

    def __init__(self, coordinator: RoomCoordinator) -> None:
        """Initialize the calendar."""
        super().__init__(coordinator, DESCRIPTION)

    @property
    def event(self) -> CalendarEvent | None:
        """Return the latest run while it is still ahead of or within the current time, else nothing."""
        protocol = self.coordinator.protocol
        event = _event(protocol[-1]) if protocol else None
        return event if event is not None and event.end > dt_util.utcnow() else None

    async def async_get_events(
        self, hass: HomeAssistant, start_date: datetime, end_date: datetime
    ) -> list[CalendarEvent]:
        """
        Return the runs that overlap the time span.

        Returns:
            The calendar events, oldest first.

        """
        events = (_event(entry) for entry in self.coordinator.protocol)
        return [event for event in events if event is not None and event.start < end_date and event.end > start_date]
