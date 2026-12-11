"""Validation of the house form."""

from collections.abc import Mapping
from typing import Any

from custom_components.lueftassistent.const import CONF_MOBILE_DEVICES


def validate_house(user_input: Mapping[str, Any]) -> dict[str, str]:
    """
    Check the house form.

    Returns:
        The errors for the form; empty when the input is valid.

    """
    if not user_input.get(CONF_MOBILE_DEVICES):
        return {CONF_MOBILE_DEVICES: "no_mobile_devices"}
    return {}
