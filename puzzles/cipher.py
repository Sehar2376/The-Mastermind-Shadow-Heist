"""Cipher puzzle: decode a message written with a Caesar shift.

Every letter a-z moved `shift` places along the alphabet; other characters stay. The crew
sees `ciphertext` and types the plain message. The shift itself is a clue found elsewhere.
"""

from __future__ import annotations

from typing import Any

from core.errors import PuzzleDataError
from puzzles.base import Puzzle, read_int, read_text
from puzzles.password import normalize

MAX_LENGTH = 40


def caesar(text: str, shift: int) -> str:
    """Move every ASCII letter `shift` places forward (negative: backward). Case is kept."""
    out = []
    for ch in text:
        if "a" <= ch <= "z":
            out.append(chr((ord(ch) - 97 + shift) % 26 + 97))
        elif "A" <= ch <= "Z":
            out.append(chr((ord(ch) - 65 + shift) % 26 + 65))
        else:
            out.append(ch)
    return "".join(out)


class CipherPuzzle(Puzzle):
    kind = "cipher"

    def __init__(self, puzzle_id: str, title: str, plaintext: str, shift: int, **options: Any) -> None:
        super().__init__(puzzle_id, title, **options)
        plain = normalize(plaintext)
        if not plain or len(plain) > MAX_LENGTH or not any(ch.isalpha() for ch in plain):
            raise PuzzleDataError(f"{puzzle_id}: plaintext must be 1 to {MAX_LENGTH} characters with a letter in it")
        if not 1 <= shift <= 25:
            raise PuzzleDataError(f"{puzzle_id}: shift must be 1 to 25")
        self._plain = plain
        self._shift = shift

    @property
    def ciphertext(self) -> str:
        """The scrambled message shown to the crew."""
        return caesar(self._plain, self._shift)

    @property
    def shift(self) -> int:
        """The secret shift. The game never shows it; it is here for tests and clue writers."""
        return self._shift

    def solution(self) -> str:
        return self._plain

    def instructions(self) -> str:
        return "Every letter was moved along the alphabet. Work out the shift, then type the plain message."

    def facts(self) -> tuple[str, ...]:
        return (f"Scrambled message: {self.ciphertext}",)

    def _format_problem(self, answer: str) -> str | None:
        cleaned = normalize(answer)
        if not cleaned:
            return "Type the decoded message."
        if len(cleaned) > MAX_LENGTH:
            return f"At most {MAX_LENGTH} characters."
        return None

    def _is_correct(self, answer: str) -> bool:
        return normalize(answer) == self._plain

    @classmethod
    def from_spec(cls, spec: dict[str, Any], where: str) -> CipherPuzzle:
        here = f"{where}/{spec.get('id', '?')}"
        return cls(read_text(spec, "id", here), read_text(spec, "title", here), read_text(spec, "plaintext", here),
                   read_int(spec, "shift", here, 3, 1, 25), **cls._common(spec, here))
