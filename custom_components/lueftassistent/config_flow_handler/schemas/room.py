"""Schemas of the room forms: area, type, sensors and target values."""

import probatio

from custom_components.lueftassistent.const import (
    CONF_ALARM_MIN_TEMPERATURE,
    CONF_AREA,
    CONF_CO2,
    CONF_CO2_MAX,
    CONF_COUNTDOWN_NOTIFICATION,
    CONF_HUMIDITY,
    CONF_HUMIDITY_MAX,
    CONF_MAX_DURATION,
    CONF_MAX_OPEN_DURATION,
    CONF_OBSERVATION,
    CONF_PM10,
    CONF_PM10_MAX,
    CONF_PM25,
    CONF_PM25_MAX,
    CONF_ROOM_NAME,
    CONF_ROOM_TYPE,
    CONF_TEMPERATURE,
    CONF_TEMPERATURE_MAX,
    CONF_TEMPERATURE_MIN,
    CONF_THERMOSTAT,
    CONF_VOC,
    CONF_VOC_MAX,
    CONF_VOLUME,
    CONF_WINDOW_CONTACTS,
)
from custom_components.lueftassistent.utils.room_types import DEFAULT_ROOM_TYPE, ROOM_TYPES
from homeassistant.components.sensor import SensorDeviceClass
from homeassistant.helpers import selector


def _sensor(device_class: SensorDeviceClass | None = None) -> selector.EntitySelector:
    if device_class is None:
        return selector.EntitySelector(selector.EntitySelectorConfig(domain="sensor"))
    return selector.EntitySelector(selector.EntitySelectorConfig(domain="sensor", device_class=device_class))


def _number(
    minimum: float,
    maximum: float,
    step: float,
    unit: str | None = None,
) -> selector.NumberSelector:
    config = selector.NumberSelectorConfig(min=minimum, max=maximum, step=step, mode=selector.NumberSelectorMode.BOX)
    if unit is not None:
        config["unit_of_measurement"] = unit
    return selector.NumberSelector(config)


def get_room_area_schema() -> probatio.Schema:
    """
    Build the schema of the first room form: the area the room is made of.

    Returns:
        The probatio schema.

    """
    return probatio.Schema({probatio.Required(CONF_AREA): selector.AreaSelector()})


def get_room_type_schema() -> probatio.Schema:
    """
    Build the schema of the second room form: room type and an optional name.

    Returns:
        The probatio schema; the suggested type is applied by the flow.

    """
    return probatio.Schema(
        {
            probatio.Required(CONF_ROOM_TYPE, default=DEFAULT_ROOM_TYPE): selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=list(ROOM_TYPES),
                    translation_key="room_type",
                    mode=selector.SelectSelectorMode.DROPDOWN,
                ),
            ),
            probatio.Optional(CONF_ROOM_NAME): selector.TextSelector(),
        },
    )


def get_room_sensors_schema() -> probatio.Schema:
    """
    Build the schema of the third room form: the entities to watch.

    Returns:
        The probatio schema; suggested values are applied by the flow.

    """
    return probatio.Schema(
        {
            probatio.Optional(CONF_WINDOW_CONTACTS): selector.EntitySelector(
                selector.EntitySelectorConfig(domain="binary_sensor", multiple=True),
            ),
            probatio.Required(CONF_TEMPERATURE): _sensor(SensorDeviceClass.TEMPERATURE),
            probatio.Required(CONF_HUMIDITY): _sensor(SensorDeviceClass.HUMIDITY),
            probatio.Optional(CONF_VOC): _sensor(),
            probatio.Optional(CONF_PM25): _sensor(SensorDeviceClass.PM25),
            probatio.Optional(CONF_PM10): _sensor(SensorDeviceClass.PM10),
            probatio.Optional(CONF_CO2): _sensor(SensorDeviceClass.CO2),
            probatio.Optional(CONF_THERMOSTAT): selector.EntitySelector(
                selector.EntitySelectorConfig(domain="climate"),
            ),
            probatio.Optional(CONF_VOLUME): _number(0, 1000, 1, "m³"),
        },
    )


def get_room_targets_schema() -> probatio.Schema:
    """
    Build the schema of the second room form: target values and behaviour.

    Returns:
        The probatio schema; suggested values come from the room type template.

    """
    return probatio.Schema(
        {
            probatio.Required(CONF_TEMPERATURE_MIN): _number(5, 30, 0.5, "°C"),
            probatio.Required(CONF_TEMPERATURE_MAX): _number(10, 35, 0.5, "°C"),
            probatio.Required(CONF_HUMIDITY_MAX): _number(30, 90, 1, "%"),
            probatio.Required(CONF_CO2_MAX): _number(400, 3000, 50, "ppm"),
            probatio.Required(CONF_VOC_MAX): _number(1, 500, 1),
            probatio.Required(CONF_PM25_MAX): _number(1, 200, 1, "µg/m³"),
            probatio.Required(CONF_PM10_MAX): _number(1, 400, 1, "µg/m³"),
            probatio.Required(CONF_MAX_DURATION): _number(5, 120, 1, "min"),
            probatio.Required(CONF_MAX_OPEN_DURATION): _number(5, 120, 1, "min"),
            probatio.Required(CONF_ALARM_MIN_TEMPERATURE): _number(5, 25, 0.5, "°C"),
            probatio.Required(CONF_OBSERVATION): _number(5, 120, 5, "min"),
            probatio.Required(CONF_COUNTDOWN_NOTIFICATION, default=True): selector.BooleanSelector(),
        },
    )


__all__ = ["get_room_area_schema", "get_room_sensors_schema", "get_room_targets_schema", "get_room_type_schema"]
