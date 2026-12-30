"""Ventilation sensor descriptions for lueftassistent."""

from typing import Any

from custom_components.lueftassistent.const import Status
from custom_components.lueftassistent.coordinator import RoomData
from homeassistant.components.sensor import SensorDeviceClass, SensorStateClass
from homeassistant.const import PERCENTAGE, EntityCategory, UnitOfEnergy, UnitOfTime
from homeassistant.util import dt as dt_util

from .entity import LueftassistentSensorEntityDescription


def _exchange_attributes(data: RoomData) -> dict[str, Any]:
    attributes: dict[str, Any] = {"k": data.exchange_k, "entries": data.exchange_count}
    if data.learn_from_openings is not None:
        attributes["k_started"], attributes["entries_started"] = data.exchange_started
        attributes["k_with_openings"], attributes["entries_with_openings"] = data.exchange_all
    return attributes


ENTITY_DESCRIPTIONS: tuple[LueftassistentSensorEntityDescription, ...] = (
    LueftassistentSensorEntityDescription(
        key="status",
        translation_key="status",
        device_class=SensorDeviceClass.ENUM,
        options=[status.value for status in Status],
        value_fn=lambda data: data.status,
        attributes_fn=lambda data: {
            "end_reason": data.reason,
            "open_values": list(data.open_values),
            "hints": list(data.hints),
            "fresh_air": data.fresh_air,
        },
    ),
    LueftassistentSensorEntityDescription(
        key="ends_at",
        translation_key="ends_at",
        device_class=SensorDeviceClass.TIMESTAMP,
        value_fn=lambda data: data.ends_at,
    ),
    LueftassistentSensorEntityDescription(
        key="remaining",
        translation_key="remaining",
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.MINUTES,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=0,
        value_fn=lambda data: None if data.remaining is None else round(data.remaining.total_seconds() / 60, 1),
    ),
    LueftassistentSensorEntityDescription(
        key="recommended_duration",
        translation_key="recommended_duration",
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.MINUTES,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=0,
        value_fn=lambda data: data.recommended_minutes,
    ),
    LueftassistentSensorEntityDescription(
        key="heat_loss_last",
        translation_key="heat_loss_last",
        device_class=SensorDeviceClass.ENERGY,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        suggested_display_precision=2,
        value_fn=lambda data: data.heat_last_kwh,
    ),
    LueftassistentSensorEntityDescription(
        key="heat_loss_total",
        translation_key="heat_loss_total",
        device_class=SensorDeviceClass.ENERGY,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        state_class=SensorStateClass.TOTAL_INCREASING,
        suggested_display_precision=2,
        value_fn=lambda data: data.heat_total_kwh,
    ),
    LueftassistentSensorEntityDescription(
        key="run_count",
        translation_key="run_count",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda data: data.run_count,
    ),
    LueftassistentSensorEntityDescription(
        key="exchange_rate",
        translation_key="exchange_rate",
        entity_category=EntityCategory.DIAGNOSTIC,
        native_unit_of_measurement="1/h",
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        value_fn=lambda data: data.exchange_rate,
        attributes_fn=_exchange_attributes,
    ),
    LueftassistentSensorEntityDescription(
        key="return_moisture",
        translation_key="return_moisture",
        entity_category=EntityCategory.DIAGNOSTIC,
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=0,
        value_fn=lambda data: round(data.return_moisture * 100, 1),
        attributes_fn=lambda data: {"entries": data.return_moisture_count},
    ),
    LueftassistentSensorEntityDescription(
        key="last_run",
        translation_key="last_run",
        device_class=SensorDeviceClass.TIMESTAMP,
        value_fn=lambda data: None if data.last_run is None else dt_util.parse_datetime(data.last_run["ended"]),
        attributes_fn=lambda data: data.last_run or {},
    ),
)
