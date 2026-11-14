"""Keypad puzzle: enter a 3 to 8 digit code.

Spaces and dashes are ignored, so "4-7-2" and "472" are the same entry. Anything else that is
not a digit, or a code of the wrong length, is refused without using an attempt.
"""

from __future__ import annotations

from typing import Any

from core.errors import PuzzleDataError
from puzzles.base import Puzzle, read_text

MIN_DIGITS = 3
MAX_DIGITS = 8
_IGNORED = " -"


def clean_digits(text: str) -> str:
    """Remove spaces and dashes from a typed code."""
    return "".join(ch for ch in text if ch not in _IGNORED)


class KeypadPuzzle(Puzzle):
    kind = "keypad"

    def __init__(self, puzzle_id: str, title: str, code: str, **options: Any) -> None:
        super().__init__(puzzle_id, title, **options)
        cleaned = clean_digits(code)
        if not (cleaned.isascii() and cleaned.isdigit() and MIN_DIGITS <= len(cleaned) <= MAX_DIGITS):
            raise PuzzleDataError(f"{puzzle_id}: code must be {MIN_DIGITS} to {MAX_DIGITS} digits")
        self._code = cleaned

    @property
    def length(self) -> int:
        """How many digits the code has (shown on screen so the crew knows what to look for)."""
        return len(self._code)

    def solution(self) -> str:
        return self._code

    def instructions(self) -> str:
        return f"Enter the {len(self._code)}-digit code. Digits only; spaces and dashes are ignored."

    def _format_problem(self, answer: str) -> str | None:
        cleaned = clean_digits(answer)
        if not (cleaned.isascii() and cleaned.isdigit()):
            return "Digits only."
        if len(cleaned) != len(self._code):
            return f"The code has {len(self._code)} digits."
        return None

    def _is_correct(self, answer: str) -> bool:
        return clean_digits(answer) == self._code

    @classmethod
    def from_spec(cls, spec: dict[str, Any], where: str) -> KeypadPuzzle:
        here = f"{where}/{spec.get('id', '?')}"
        return cls(
            read_text(spec, "id", here),
            read_text(spec, "title", here),
            read_text(spec, "code", here),
            **cls._common(spec, here),
        )
