"""Humidity and air exchange formulas (specification 9.3 and 10.3)."""

import math

MIN_OUTDOOR_MARGIN = 0.5
MAX_RETURN_MOISTURE = 0.8
HEAT_KWH_PER_M3_K = 0.000335


def absolute_humidity(temperature: float, relative_humidity: float) -> float:
    """
    Convert temperature and relative humidity into absolute humidity.

    Args:
        temperature: Air temperature in °C.
        relative_humidity: Relative humidity in %.

    Returns:
        The absolute humidity in g/m³.

    """
    return (
        216.7
        * relative_humidity
        / 100
        * 6.112
        * math.exp(17.62 * temperature / (243.12 + temperature))
        / (273.15 + temperature)
    )


def air_changes(ah_start: float, ah_closed: float, ah_outdoor: float) -> float | None:
    """
    Return the number of air changes that dried the room, from the humidity at start and at closing.

    Args:
        ah_start: Absolute humidity at the start in g/m³.
        ah_closed: Absolute humidity when the window closed in g/m³.
        ah_outdoor: Absolute outdoor humidity in g/m³.

    Returns:
        N, or None when the measurement is too small or inconsistent to tell.

    """
    if ah_start - ah_outdoor < 1 or ah_closed - ah_outdoor <= 0.2 or ah_start <= ah_closed:
        return None
    return math.log((ah_start - ah_outdoor) / (ah_closed - ah_outdoor))


def air_change_rate(changes: float, duration_s: float) -> float | None:
    """
    Return the air change rate per hour.

    Returns:
        The rate in 1/h, or None for a zero duration.

    """
    if duration_s <= 0:
        return None
    return changes * 3600 / duration_s


def heat_loss_kwh(
    volume: float, changes: float, mean_room_temperature: float, outdoor_temperature: float
) -> float | None:
    """
    Return the heat that left with the exchanged air.

    Returns:
        The heat loss in kWh, or None when it is not positive.

    """
    loss = HEAT_KWH_PER_M3_K * volume * changes * (mean_room_temperature - outdoor_temperature)
    return loss if loss > 0 else None


def return_moisture_share(ah_start: float, ah_closed: float, ah_after: float) -> float | None:
    """
    Return the share of the removed moisture that came back after closing.

    Returns:
        The share, or None when too little moisture was removed to tell.

    """
    removed = ah_start - ah_closed
    if removed <= 0.3:
        return None
    return (ah_after - ah_closed) / removed


def humidity_target(
    *,
    limit_ah: float,
    start_ah: float,
    return_moisture: float,
    outdoor_ah: float | None,
) -> tuple[float, float]:
    """
    Return the absolute humidity ventilation has to reach, corrected for the moisture that comes back.

    Args:
        limit_ah: Absolute humidity at the humidity limit and the current room temperature.
        start_ah: Absolute room humidity when ventilating started.
        return_moisture: Share of the removed moisture that returns after closing, 0 to 0.8.
        outdoor_ah: Absolute outdoor humidity, or None when unknown.

    Returns:
        The corrected limit (never above the plain limit) and the same limit raised to the outdoor humidity plus 0.5,
        below which ventilating cannot dry the room any further.

    """
    share = min(max(return_moisture, 0.0), MAX_RETURN_MOISTURE)
    corrected = min((limit_ah - share * start_ah) / (1 - share), limit_ah)
    reachable = corrected if outdoor_ah is None else max(corrected, outdoor_ah + MIN_OUTDOOR_MARGIN)
    return corrected, reachable
