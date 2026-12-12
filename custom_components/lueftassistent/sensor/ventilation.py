"""Ventilation sensor descriptions for lueftassistent."""

from custom_components.lueftassistent.const import Status
from homeassistant.components.sensor import SensorDeviceClass, SensorStateClass
from homeassistant.const import UnitOfTime

from .entity import LueftassistentSensorEntityDescription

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
)
