"""Small helpers shared by the puzzle types: reading typed answers and reading JSON fields."""

from __future__ import annotations

import re
from typing import Any

from core.errors import PuzzleDataError

_NAME = re.compile(r"^[a-z0-9_]{1,20}$")
MAX_ITEMS = 12


def words(text: str) -> list[str]:
    """Split a typed answer into lower-case words; commas count as spaces."""
    return text.casefold().replace(",", " ").split()


def is_name(value: str) -> bool:
    """A name is 1 to 20 lower-case letters, digits or underscores (no spaces)."""
    return bool(_NAME.match(value))


def read_names(spec: dict[str, Any], key: str, where: str, *, required: bool = True, low: int = 1, high: int = MAX_ITEMS) -> list[str]:
    """Read a list of names (see is_name) from a spec, or raise PuzzleDataError."""
    value = spec.get(key)
    if value is None and not required:
        return []
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise PuzzleDataError(f"{where}: '{key}' must be a list of names")
    names = [item.strip().casefold() for item in value]
    if not low <= len(names) <= high or not all(is_name(name) for name in names):
        raise PuzzleDataError(f"{where}: '{key}' needs {low} to {high} names of lower-case letters, digits or _")
    return names


def read_mapping(spec: dict[str, Any], key: str, where: str, *, values: str, low: int, high: int) -> dict[str, Any]:
    """Read an object of name -> text ('text') or name -> whole number ('int') from a spec."""
    value = spec.get(key)
    if not isinstance(value, dict) or not low <= len(value) <= high:
        raise PuzzleDataError(f"{where}: '{key}' must be an object with {low} to {high} entries")
    result: dict[str, Any] = {}
    for name, item in value.items():
        clean = name.strip().casefold()
        if not is_name(clean) or clean in result:
            raise PuzzleDataError(f"{where}: bad or repeated name {name!r} in '{key}'")
        if values == "int":
            if isinstance(item, bool) or not isinstance(item, int) or not 0 <= item <= 9:
                raise PuzzleDataError(f"{where}: '{key}.{name}' must be a whole number from 0 to 9")
            result[clean] = item
        else:
            if not isinstance(item, str) or not is_name(item.strip().casefold()):
                raise PuzzleDataError(f"{where}: '{key}.{name}' must be a name")
            result[clean] = item.strip().casefold()
    return result
