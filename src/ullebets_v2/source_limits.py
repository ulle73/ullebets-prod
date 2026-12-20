"""Respect provider quota signals within one bounded import process."""
from __future__ import annotations

from collections.abc import Callable
from typing import TypeVar
from urllib.parse import urlparse

Response = TypeVar("Response")


def respect_exhausted_quota(transport: Callable[..., Response]) -> Callable[..., Response]:
    # Scope the circuit to the current import. A temporary response or a
    # per-second throttle must not disable later imports or other providers.
    exhausted = {}

    def fetch(url, headers, timeout_seconds):
        key = headers.get("x-rapidapi-key")
        identity = (urlparse(url).hostname, key)
        if key and identity in exhausted:
            return exhausted[identity]
        response = transport(url, headers, timeout_seconds)
        if key and response.status == 429:
            limits = {name.lower(): value for name, value in response.headers.items()}
            if str(limits.get("x-ratelimit-requests-remaining")) == "0":
                exhausted[identity] = response
        return response

    return fetch
