"""Password puzzle: type a word or phrase built from clues.

Upper and lower case do not matter, and extra spaces are ignored. A password can be given
whole, or as fragments that the crew collected in different rooms (`from_fragments`).
"""

from __future__ import annotations

from typing import Any, Sequence

from core.errors import PuzzleDataError
from puzzles.base import Puzzle, read_text

MAX_LENGTH = 40


def normalize(text: str) -> str:
    """Lower-case the text and squeeze runs of spaces into one."""
    return " ".join(text.casefold().split())


class PasswordPuzzle(Puzzle):
    kind = "password"

    def __init__(self, puzzle_id: str, title: str, answer: str, **options: Any) -> None:
        super().__init__(puzzle_id, title, **options)
        cleaned = normalize(answer)
        if not cleaned or len(cleaned) > MAX_LENGTH:
            raise PuzzleDataError(f"{puzzle_id}: password must be 1 to {MAX_LENGTH} characters")
        self._answer = cleaned

    @classmethod
    def from_fragments(cls, puzzle_id: str, title: str, fragments: Sequence[str], *, joiner: str = "", **options: Any) -> PasswordPuzzle:
        """Build a password out of the pieces found in earlier rooms, in the order given."""
        if not fragments or any(not part.strip() for part in fragments):
            raise PuzzleDataError(f"{puzzle_id}: every fragment must be non-empty")
        return cls(puzzle_id, title, joiner.join(part.strip() for part in fragments), **options)

    @property
    def length(self) -> int:
        """How many characters the password has (spaces count)."""
        return len(self._answer)

    def solution(self) -> str:
        return self._answer

    def instructions(self) -> str:
        spaces = "spaces count" if " " in self._answer else "no spaces"
        return f"Type the password ({len(self._answer)} characters, {spaces}). Capital letters do not matter."

    def _format_problem(self, answer: str) -> str | None:
        cleaned = normalize(answer)
        if not cleaned:
            return "Type something."
        if len(cleaned) > MAX_LENGTH:
            return f"At most {MAX_LENGTH} characters."
        return None

    def _is_correct(self, answer: str) -> bool:
        return normalize(answer) == self._answer

    @classmethod
    def from_spec(cls, spec: dict[str, Any], where: str) -> PasswordPuzzle:
        here = f"{where}/{spec.get('id', '?')}"
        puzzle_id, title = read_text(spec, "id", here), read_text(spec, "title", here)
        options = cls._common(spec, here)
        fragments = spec.get("fragments")
        if fragments is not None:
            if not isinstance(fragments, list) or not all(isinstance(part, str) for part in fragments):
                raise PuzzleDataError(f"{here}: 'fragments' must be a list of text")
            joiner = read_text(spec, "joiner", here, required=False, strip=False)  # a joiner may be a single space
            return cls.from_fragments(puzzle_id, title, fragments, joiner=joiner, **options)
        return cls(puzzle_id, title, read_text(spec, "answer", here), **options)
