"""
API package for lueftassistent.

Exception hierarchy:
    LueftassistentApiClientError (base)
    ├── LueftassistentApiClientCommunicationError (network/timeout)
    │   └── LueftassistentApiClientRateLimitError (429, carries retry_after)
    └── LueftassistentApiClientAuthenticationError (401/403)

The coordinator maps them onto ConfigEntryAuthFailed and UpdateFailed; nothing else
in the integration imports this package.
"""

from .client import (
    FAN_SPEEDS,
    LueftassistentApiClient,
    LueftassistentApiClientAuthenticationError,
    LueftassistentApiClientCommunicationError,
    LueftassistentApiClientError,
    LueftassistentApiClientRateLimitError,
)

__all__ = [
    "FAN_SPEEDS",
    "LueftassistentApiClient",
    "LueftassistentApiClientAuthenticationError",
    "LueftassistentApiClientCommunicationError",
    "LueftassistentApiClientError",
    "LueftassistentApiClientRateLimitError",
]
