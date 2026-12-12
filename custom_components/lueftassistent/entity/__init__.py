"""
Entity package for lueftassistent.

Architecture:
    All platform entities inherit from (PlatformEntity, LueftassistentEntity).
    MRO order matters — platform-specific class first, then the integration base.
    Entities read data from coordinator.data and never reach past the coordinator.
    Unique IDs follow the pattern: {subentry_id}_{description.key}

See entity/base.py for the LueftassistentEntity base class.
"""

from .base import LueftassistentEntity

__all__ = ["LueftassistentEntity"]
