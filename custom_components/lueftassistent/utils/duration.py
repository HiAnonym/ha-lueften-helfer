"""Ventilation duration from the rule of thumb, used until the room has learned its own values (specification 5.7)."""

BASE_MINUTES = 5
MIN_MINUTES = 1


def recommended_minutes(*, outdoor_temperature: float | None, max_minutes: float) -> int:
    """
    Return the recommended ventilation duration by the rule of thumb.

    It is 5 minutes plus one minute per °C outside, at least one minute and at most the room's maximum duration.
    Without an outdoor temperature it is the maximum duration.

    Args:
        outdoor_temperature: Outdoor temperature in °C, or None when unknown.
        max_minutes: The room's maximum duration.

    Returns:
        The duration in whole minutes.

    """
    if outdoor_temperature is None:
        return round(max_minutes)
    return round(min(max(BASE_MINUTES + outdoor_temperature, MIN_MINUTES), max_minutes))
