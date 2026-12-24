"""Schema of the house form, used for setup and for the options."""

import probatio

from custom_components.lueftassistent.const import (
    CONF_HEATING_LIMIT,
    CONF_MIN_OPENING,
    CONF_MOBILE_DEVICES,
    CONF_OUTDOOR_ABSOLUTE_HUMIDITY,
    CONF_OUTDOOR_RELATIVE_HUMIDITY,
    CONF_OUTDOOR_TEMPERATURE,
    CONF_PROTOCOL_COPY,
    CONF_RECORD_OPENINGS,
    CONF_START_BUFFER,
    CONF_WEATHER,
    CONF_ZONE,
    DEFAULT_HEATING_LIMIT,
    DEFAULT_MIN_OPENING,
    DEFAULT_PROTOCOL_COPY,
    DEFAULT_RECORD_OPENINGS,
    DEFAULT_START_BUFFER,
)
from homeassistant.components.sensor import SensorDeviceClass
from homeassistant.helpers import selector

_SENSOR = selector.EntitySelectorConfig(domain="sensor")


def get_house_schema() -> probatio.Schema:
    """
    Build the schema for the house settings.

    Returns:
        The probatio schema; suggested values are applied by the flow.

    """
    return probatio.Schema(
        {
            probatio.Optional(CONF_OUTDOOR_TEMPERATURE): selector.EntitySelector(
                selector.EntitySelectorConfig(domain="sensor", device_class=SensorDeviceClass.TEMPERATURE),
            ),
            probatio.Optional(CONF_OUTDOOR_ABSOLUTE_HUMIDITY): selector.EntitySelector(_SENSOR),
            probatio.Optional(CONF_OUTDOOR_RELATIVE_HUMIDITY): selector.EntitySelector(
                selector.EntitySelectorConfig(domain="sensor", device_class=SensorDeviceClass.HUMIDITY),
            ),
            probatio.Optional(CONF_WEATHER): selector.EntitySelector(
                selector.EntitySelectorConfig(domain="weather"),
            ),
            probatio.Required(CONF_ZONE): selector.EntitySelector(
                selector.EntitySelectorConfig(domain="zone"),
            ),
            probatio.Required(CONF_MOBILE_DEVICES): selector.DeviceSelector(
                selector.DeviceSelectorConfig(integration="mobile_app", multiple=True),
            ),
            probatio.Required(CONF_HEATING_LIMIT, default=DEFAULT_HEATING_LIMIT): selector.NumberSelector(
                selector.NumberSelectorConfig(
                    min=-10,
                    max=30,
                    step=0.5,
                    unit_of_measurement="°C",
                    mode=selector.NumberSelectorMode.BOX,
                ),
            ),
            probatio.Required(CONF_PROTOCOL_COPY, default=DEFAULT_PROTOCOL_COPY): selector.BooleanSelector(),
            probatio.Required(CONF_RECORD_OPENINGS, default=DEFAULT_RECORD_OPENINGS): selector.BooleanSelector(),
            probatio.Required(CONF_MIN_OPENING, default=DEFAULT_MIN_OPENING): selector.NumberSelector(
                selector.NumberSelectorConfig(
                    min=0.5,
                    max=10,
                    step=0.5,
                    unit_of_measurement="min",
                    mode=selector.NumberSelectorMode.BOX,
                ),
            ),
            probatio.Required(CONF_START_BUFFER, default=DEFAULT_START_BUFFER): selector.NumberSelector(
                selector.NumberSelectorConfig(
                    min=0,
                    max=300,
                    step=5,
                    unit_of_measurement="s",
                    mode=selector.NumberSelectorMode.BOX,
                ),
            ),
        },
    )


__all__ = ["get_house_schema"]
