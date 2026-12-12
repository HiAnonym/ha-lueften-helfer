"""Constants for lueftassistent."""

from logging import Logger, getLogger

LOGGER: Logger = getLogger(__package__)

DOMAIN = "lueftassistent"

SUBENTRY_TYPE_ROOM = "room"

STATUS_IDLE = "idle"
STATUS_WAITING_FOR_OPEN = "waiting_for_open"
STATUS_AIRING = "airing"
STATUS_WAITING_FOR_CLOSE = "waiting_for_close"
STATUS_OBSERVING = "observing"
STATUSES = (
    STATUS_IDLE,
    STATUS_WAITING_FOR_OPEN,
    STATUS_AIRING,
    STATUS_WAITING_FOR_CLOSE,
    STATUS_OBSERVING,
)

# House settings (config entry data and options).
CONF_OUTDOOR_TEMPERATURE = "outdoor_temperature"
CONF_OUTDOOR_ABSOLUTE_HUMIDITY = "outdoor_absolute_humidity"
CONF_OUTDOOR_RELATIVE_HUMIDITY = "outdoor_relative_humidity"
CONF_WEATHER = "weather"
CONF_ZONE = "zone"
CONF_MOBILE_DEVICES = "mobile_devices"
CONF_HEATING_LIMIT = "heating_limit"

DEFAULT_HEATING_LIMIT = 15.0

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
CONF_MIN_DURATION = "min_duration"
CONF_MAX_DURATION = "max_duration"
CONF_MAX_OPEN_DURATION = "max_open_duration"
CONF_ALARM_MIN_TEMPERATURE = "alarm_min_temperature"
CONF_OBSERVATION = "observation"
CONF_ADAPT_TO_OUTDOOR = "adapt_to_outdoor"
CONF_COUNTDOWN_NOTIFICATION = "countdown_notification"

# Suggestions for the house form; applied only when the entity exists.
HOUSE_SUGGESTIONS: dict[str, str] = {
    CONF_OUTDOOR_TEMPERATURE: "sensor.carport_temperature",
    CONF_OUTDOOR_ABSOLUTE_HUMIDITY: "sensor.carport_absolute_luftfeuchtigkeit",
    CONF_OUTDOOR_RELATIVE_HUMIDITY: "sensor.carport_humidity",
    CONF_WEATHER: "weather.forecast_home",
    CONF_ZONE: "zone.home",
}
