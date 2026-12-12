"""Ventilation duration from the rule of thumb, before any learned values exist (specification 5.7 and 6)."""

from datetime import timedelta

BASE_MINUTES = 5


def recommended_minutes(
    *,
    outdoor_temperature: float | None,
    adapt_to_outdoor: bool,
    min_minutes: float,
    max_minutes: float,
) -> int:
    """
    Return the recommended ventilation duration by the rule of thumb.

    With a known outdoor temperature and the adaptation on, it is 5 minutes plus one minute per °C outside, at least
    5. Otherwise it is the maximum duration. The room's minimum and maximum duration always bound it.

    Args:
        outdoor_temperature: Outdoor temperature in °C, or None when unknown.
        adapt_to_outdoor: Whether the duration follows the outdoor temperature.
        min_minutes: The room's minimum duration.
        max_minutes: The room's maximum duration.

    Returns:
        The duration in whole minutes.

    """
    if adapt_to_outdoor and outdoor_temperature is not None:
        minutes = max(BASE_MINUTES + outdoor_temperature, BASE_MINUTES)
    else:
        minutes = max_minutes
    return round(min(max(minutes, min_minutes), max_minutes))


def prior_remaining(*, recommended: timedelta, elapsed: timedelta) -> timedelta:
    """
    Return the time left according to the recommended duration alone, without any measurement.

    Returns:
        The remaining time, never negative.

    """
    return max(recommended - elapsed, timedelta(0))
