"""Symbols puzzle: press symbols in the right order.

Answer format: `moon star sun` (symbol names, spaces or commas between). The panel offers the
symbols of the sequence plus some decoys. A symbol may appear more than once in the sequence.
"""

from __future__ import annotations

from typing import Any

from core.errors import PuzzleDataError
from puzzles.base import Puzzle, read_text
from puzzles.parsing import read_names, words


class SymbolsPuzzle(Puzzle):
    kind = "symbols"

    def __init__(self, puzzle_id: str, title: str, sequence: list[str], decoys: list[str] | None = None, **options: Any) -> None:
        super().__init__(puzzle_id, title, **options)
        decoys = decoys or []
        if not 2 <= len(sequence) <= 8:
            raise PuzzleDataError(f"{puzzle_id}: the sequence needs 2 to 8 symbols")
        if set(decoys) & set(sequence):
            raise PuzzleDataError(f"{puzzle_id}: a decoy cannot also be in the sequence")
        self._sequence = list(sequence)
        self._panel = tuple(sorted(set(sequence) | set(decoys)))

    @property
    def panel(self) -> tuple[str, ...]:
        """The symbols on the panel, in alphabetical order (the answer order is NOT shown)."""
        return self._panel

    @property
    def length(self) -> int:
        return len(self._sequence)

    def solution(self) -> str:
        return " ".join(self._sequence)

    def instructions(self) -> str:
        return f"Press {len(self._sequence)} symbols in the right order. Type their names with spaces between."

    def facts(self) -> tuple[str, ...]:
        return ("Symbols on the panel: " + ", ".join(self._panel),)

    def _format_problem(self, answer: str) -> str | None:
        symbols = words(answer)
        if len(symbols) != len(self._sequence):
            return f"Press {len(self._sequence)} symbols."
        if not set(symbols) <= set(self._panel):
            return "Not on the panel. Symbols: " + ", ".join(self._panel) + "."
        return None

    def _is_correct(self, answer: str) -> bool:
        return words(answer) == self._sequence

    @classmethod
    def from_spec(cls, spec: dict[str, Any], where: str) -> SymbolsPuzzle:
        here = f"{where}/{spec.get('id', '?')}"
        sequence = read_names(spec, "sequence", here, low=2, high=8)
        decoys = read_names(spec, "decoys", here, required=False, low=0, high=6)
        return cls(read_text(spec, "id", here), read_text(spec, "title", here), sequence, decoys, **cls._common(spec, here))
