from __future__ import annotations

from collections.abc import Hashable, Mapping
from typing import TypeVar

Key = TypeVar("Key", bound=Hashable)


def places(values: Mapping[Key, float], *, lowest_first: bool = False) -> dict[Key, int]:
    """The place of each value, highest first. Equal values share the place, and the next one down is counted from how many lie above.

    Nearly every fifth place in the league is shared: averages of a few whole numbers are often exactly the same."""
    out: dict[Key, int] = {}
    place, last = 0, float("nan")
    # Rounded, so that the same average reached by two ways of adding is one place.
    ordered = sorted(((round(value, 9), key) for key, value in values.items()), key=lambda row: row[0], reverse=not lowest_first)
    for position, (value, key) in enumerate(ordered, start=1):
        if value != last:
            place, last = position, value
        out[key] = place
    return out
