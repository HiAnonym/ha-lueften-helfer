"""Constants for lueftassistent."""

from enum import StrEnum
from logging import Logger, getLogger

LOGGER: Logger = getLogger(__package__)

DOMAIN = "lueftassistent"

SUBENTRY_TYPE_ROOM = "room"


class Status(StrEnum):
    """The states of a ventilation run."""

    IDLE = "idle"
    WAITING_FOR_OPEN = "waiting_for_open"
    AIRING = "airing"
    WAITING_FOR_CLOSE = "waiting_for_close"
    OBSERVING = "observing"


# House settings (config entry data and options).
CONF_OUTDOOR_TEMPERATURE = "outdoor_temperature"
CONF_OUTDOOR_ABSOLUTE_HUMIDITY = "outdoor_absolute_humidity"
CONF_OUTDOOR_RELATIVE_HUMIDITY = "outdoor_relative_humidity"
CONF_WEATHER = "weather"
CONF_ZONE = "zone"
CONF_MOBILE_DEVICES = "mobile_devices"
CONF_HEATING_LIMIT = "heating_limit"
CONF_PROTOCOL_COPY = "protocol_copy"
CONF_RECORD_OPENINGS = "record_openings"
CONF_MIN_OPENING = "min_opening"
CONF_START_BUFFER = "start_buffer"

DEFAULT_HEATING_LIMIT = 15.0
DEFAULT_PROTOCOL_COPY = True
DEFAULT_RECORD_OPENINGS = True
DEFAULT_MIN_OPENING = 1.0
DEFAULT_START_BUFFER = 30
DEFAULT_LEARN_FROM_OPENINGS = True

# Room settings (subentry data).
CONF_ROOM_NAME = "name"
CONF_AREA = "area"
CONF_ROOM_TYPE = "room_type"
CONF_WINDOW_CONTACTS = "window_contacts"
CONF_TEMPERATURE = "temperature"
CONF_HUMIDITY = "humidity"
CONF_VOC = "voc"
CONF_PM25 = "pm25"
CONF_PM10 = "pm10"
CONF_CO2 = "co2"
CONF_THERMOSTAT = "thermostat"
CONF_VOLUME = "volume"
CONF_TEMPERATURE_MIN = "temperature_min"
CONF_TEMPERATURE_MAX = "temperature_max"
CONF_HUMIDITY_MAX = "humidity_max"
CONF_CO2_MAX = "co2_max"
CONF_VOC_MAX = "voc_max"
CONF_PM25_MAX = "pm25_max"
CONF_PM10_MAX = "pm10_max"
CONF_MAX_DURATION = "max_duration"
CONF_MAX_OPEN_DURATION = "max_open_duration"
CONF_ALARM_MIN_TEMPERATURE = "alarm_min_temperature"
CONF_OBSERVATION = "observation"
CONF_COUNTDOWN_NOTIFICATION = "countdown_notification"

# Suggestions for the house form; applied only when the entity exists.
HOUSE_SUGGESTIONS: dict[str, str] = {
    CONF_OUTDOOR_TEMPERATURE: "sensor.outdoor_temperature",
    CONF_OUTDOOR_ABSOLUTE_HUMIDITY: "sensor.outdoor_absolute_humidity",
    CONF_OUTDOOR_RELATIVE_HUMIDITY: "sensor.outdoor_humidity",
    CONF_WEATHER: "weather.home",
    CONF_ZONE: "zone.home",
}
