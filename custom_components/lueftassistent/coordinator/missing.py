"""Watch the configured sensors and phones: one that is gone for an hour becomes a repair issue."""

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from functools import partial
from typing import TYPE_CHECKING

from custom_components.lueftassistent.const import (
    CONF_CO2,
    CONF_HUMIDITY,
    CONF_MOBILE_DEVICES,
    CONF_OUTDOOR_ABSOLUTE_HUMIDITY,
    CONF_OUTDOOR_RELATIVE_HUMIDITY,
    CONF_OUTDOOR_TEMPERATURE,
    CONF_PM10,
    CONF_PM25,
    CONF_TEMPERATURE,
    CONF_VOC,
    DOMAIN,
    SUBENTRY_TYPE_ROOM,
)
from custom_components.lueftassistent.data import house_settings
from homeassistant.const import EVENT_SERVICE_REGISTERED, EVENT_SERVICE_REMOVED
from homeassistant.core import CALLBACK_TYPE, Event, EventStateChangedData, callback
from homeassistant.helpers import device_registry as dr, issue_registry as ir
from homeassistant.helpers.event import async_track_point_in_utc_time, async_track_state_change_event
from homeassistant.util import dt as dt_util

from .notifier import Notifier

if TYPE_CHECKING:
    from custom_components.lueftassistent.coordinator.store import StateStore
    from custom_components.lueftassistent.data import LueftassistentConfigEntry
    from homeassistant.core import HomeAssistant

MISSING_FOR = timedelta(hours=1)
SENSOR_PREFIX = "sensor_missing_"
OUTDOOR_PREFIX = "outdoor_sensor_missing_"
PHONE_PREFIX = "phone_missing_"
ROOM_SENSORS = (CONF_TEMPERATURE, CONF_HUMIDITY, CONF_VOC, CONF_PM25, CONF_PM10, CONF_CO2)
OUTDOOR_SENSORS = (CONF_OUTDOOR_TEMPERATURE, CONF_OUTDOOR_ABSOLUTE_HUMIDITY, CONF_OUTDOOR_RELATIVE_HUMIDITY)


@dataclass(slots=True)
class _Watched:
    translation_key: str
    placeholders: dict[str, str] = field(default_factory=dict)


class MissingWatch:
    """
    Remember since when a configured sensor has no state at all or a phone has no notify service, and raise an issue after an hour.

    A sensor that is only unavailable still has a state and is not missing; it was deleted or renamed when it has none.
    """

    def __init__(self, hass: HomeAssistant, entry: LueftassistentConfigEntry, state: StateStore) -> None:
        """Collect the sensors of all rooms and of the house, and the phones of the house."""
        self._hass = hass
        self._state = state
        self._notifier = Notifier(hass, entry)
        self._sensors: dict[str, _Watched] = {}
        self._phones: dict[str, _Watched] = {}
        rooms: dict[str, list[str]] = {}
        for subentry in entry.subentries.values():
            if subentry.subentry_type == SUBENTRY_TYPE_ROOM:
                for key in ROOM_SENSORS:
                    if entity_id := subentry.data.get(key):
                        rooms.setdefault(entity_id, []).append(subentry.title)
        for entity_id, titles in rooms.items():
            self._sensors[f"{SENSOR_PREFIX}{entity_id}"] = _Watched(
                "sensor_missing", {"sensor": entity_id, "room": ", ".join(titles)}
            )
        settings = house_settings(entry)
        for key in OUTDOOR_SENSORS:
            if entity_id := settings.get(key):
                self._sensors[f"{OUTDOOR_PREFIX}{entity_id}"] = _Watched(
                    "outdoor_sensor_missing", {"sensor": entity_id}
                )
        devices = dr.async_get(hass)
        for device_id in settings.get(CONF_MOBILE_DEVICES, []):
            device = devices.async_get(device_id)
            name = (device.name_by_user or device.name) if device else None
            self._phones[f"{PHONE_PREFIX}{device_id}"] = _Watched("phone_missing", {"phone": name or device_id})
        self._timers: dict[str, CALLBACK_TYPE] = {}

    @callback
    def async_start(self) -> CALLBACK_TYPE:
        """
        Check everything now, whenever a watched sensor changes, and whenever a notify service comes or goes.

        Returns:
            The callback that stops watching.

        """
        watched = set(self._sensors) | set(self._phones)
        for issue_id in set(self._state.missing) - watched:
            self._present(issue_id)
        entity_ids = sorted({item.placeholders["sensor"] for item in self._sensors.values()})
        stops = [
            async_track_state_change_event(self._hass, entity_ids, self._sensor_changed),
            self._hass.bus.async_listen(EVENT_SERVICE_REGISTERED, self._services_changed),
            self._hass.bus.async_listen(EVENT_SERVICE_REMOVED, self._services_changed),
            self._hass.bus.async_listen(dr.EVENT_DEVICE_REGISTRY_UPDATED, self._devices_changed),
        ]
        now = dt_util.utcnow()
        for issue_id in watched:
            self._check(issue_id, now)

        @callback
        def _stop() -> None:
            for stop in stops:
                stop()
            for cancel in self._timers.values():
                cancel()
            self._timers.clear()

        return _stop

    @callback
    def _sensor_changed(self, event: Event[EventStateChangedData]) -> None:
        entity_id = event.data["entity_id"]
        now = dt_util.utcnow()
        for prefix in (SENSOR_PREFIX, OUTDOOR_PREFIX):
            if (issue_id := f"{prefix}{entity_id}") in self._sensors:
                self._check(issue_id, now)

    @callback
    def _services_changed(self, event: Event) -> None:
        self._check_phones()

    @callback
    def _devices_changed(self, event: Event[dr.EventDeviceRegistryUpdatedData]) -> None:
        self._check_phones()

    def _check_phones(self) -> None:
        now = dt_util.utcnow()
        for issue_id in self._phones:
            self._check(issue_id, now)

    def _exists(self, issue_id: str) -> bool:
        if (sensor := self._sensors.get(issue_id)) is not None:
            return self._hass.states.get(sensor.placeholders["sensor"]) is not None
        return self._notifier.service_of(issue_id.removeprefix(PHONE_PREFIX)) is not None

    @callback
    def _check(self, issue_id: str, now: datetime) -> None:
        if self._exists(issue_id):
            self._present(issue_id)
            return
        since = dt_util.parse_datetime(self._state.missing.get(issue_id, ""))
        if since is None:
            since = now
            self._state.missing[issue_id] = now.isoformat()
            self._state.save()
        if now >= since + MISSING_FOR:
            self._raise(issue_id)
        elif issue_id not in self._timers:
            self._timers[issue_id] = async_track_point_in_utc_time(
                self._hass, partial(self._due, issue_id), since + MISSING_FOR
            )

    @callback
    def _due(self, issue_id: str, now: datetime) -> None:
        self._timers.pop(issue_id, None)
        self._check(issue_id, now)

    def _raise(self, issue_id: str) -> None:
        watched = self._sensors.get(issue_id) or self._phones[issue_id]
        ir.async_create_issue(
            self._hass,
            DOMAIN,
            issue_id,
            is_fixable=False,
            severity=ir.IssueSeverity.WARNING,
            translation_key=watched.translation_key,
            translation_placeholders=watched.placeholders,
        )

    def _present(self, issue_id: str) -> None:
        if cancel := self._timers.pop(issue_id, None):
            cancel()
        if self._state.missing.pop(issue_id, None) is not None:
            self._state.save()
        ir.async_delete_issue(self._hass, DOMAIN, issue_id)
