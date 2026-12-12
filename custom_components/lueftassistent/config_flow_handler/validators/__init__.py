"""Validation of config flow input."""

from .house import validate_house
from .room import validate_room_targets

__all__ = ["validate_house", "validate_room_targets"]
