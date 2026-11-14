"""Ordering puzzle: put valves, files or recordings in the right order.

`items` lists the correct order in the data file. The crew sees them alphabetically and types
the order, for example `r2 r3 r1`. Every item must be used exactly once.
"""

from __future__ import annotations

from typing import Any

from core.errors import PuzzleDataError
from puzzles.base import Puzzle, read_text
from puzzles.parsing import read_names, words


class OrderingPuzzle(Puzzle):
    kind = "ordering"

    def __init__(self, puzzle_id: str, title: str, items: list[str], **options: Any) -> None:
        super().__init__(puzzle_id, title, **options)
        if not 3 <= len(items) <= 8 or len(set(items)) != len(items):
            raise PuzzleDataError(f"{puzzle_id}: needs 3 to 8 different items")
        self._order = list(items)

    @property
    def items(self) -> tuple[str, ...]:
        """The items in alphabetical order (the answer order is NOT shown)."""
        return tuple(sorted(self._order))

    def solution(self) -> str:
        return " ".join(self._order)

    def instructions(self) -> str:
        return f"Put all {len(self._order)} items in the right order. Type their names with spaces between."

    def facts(self) -> tuple[str, ...]:
        return ("Items: " + ", ".join(self.items),)

    def _format_problem(self, answer: str) -> str | None:
        typed = words(answer)
        if len(typed) != len(self._order):
            return f"Put all {len(self._order)} items in order."
        if len(set(typed)) != len(typed):
            return "Use each item once."
        if not set(typed) <= set(self._order):
            return "Unknown item. Items: " + ", ".join(self.items) + "."
        return None

    def _is_correct(self, answer: str) -> bool:
        return words(answer) == self._order

    @classmethod
    def from_spec(cls, spec: dict[str, Any], where: str) -> OrderingPuzzle:
        here = f"{where}/{spec.get('id', '?')}"
        items = read_names(spec, "items", here, low=3, high=8)
        return cls(read_text(spec, "id", here), read_text(spec, "title", here), items, **cls._common(spec, here))
