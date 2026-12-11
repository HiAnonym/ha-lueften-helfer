"""Validation of the room target form."""

from collections.abc import Mapping
from typing import Any

from custom_components.lueftassistent.const import (
    CONF_MAX_DURATION,
    CONF_MIN_DURATION,
    CONF_TEMPERATURE_MAX,
    CONF_TEMPERATURE_MIN,
)


def validate_room_targets(user_input: Mapping[str, Any]) -> dict[str, str]:
    """
    Check that the ranges in the target form are consistent.

    Returns:
        The errors for the form; empty when the input is valid.

    """
    errors: dict[str, str] = {}
    if user_input[CONF_TEMPERATURE_MIN] >= user_input[CONF_TEMPERATURE_MAX]:
        errors[CONF_TEMPERATURE_MAX] = "temperature_range"
    if user_input[CONF_MIN_DURATION] > user_input[CONF_MAX_DURATION]:
        errors[CONF_MAX_DURATION] = "duration_range"
    return errors
