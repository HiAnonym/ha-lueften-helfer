"""Ventilation sensor descriptions for lueftassistent."""

from custom_components.lueftassistent.const import STATUSES
from homeassistant.components.sensor import SensorDeviceClass, SensorStateClass
from homeassistant.const import UnitOfTime

from .entity import LueftassistentSensorEntityDescription

ENTITY_DESCRIPTIONS: tuple[LueftassistentSensorEntityDescription, ...] = (
    LueftassistentSensorEntityDescription(
        key="status",
        translation_key="status",
        device_class=SensorDeviceClass.ENUM,
        options=list(STATUSES),
        value_fn=lambda data: data.status,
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
        value_fn=lambda data: data.remaining_minutes,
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
