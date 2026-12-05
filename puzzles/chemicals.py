"""Chemicals puzzle: pour the right number of parts of each substance.

Answer format: `alpha=1 beta=7 gamma=2`. Every substance on the shelf is named (decoys get 0).
Each amount is 0 to 9. Cost: O(number of substances).
"""

from __future__ import annotations

from typing import Any

from core.errors import PuzzleDataError
from puzzles.base import Puzzle, read_text
from puzzles.parsing import read_mapping, read_names, words


class ChemicalsPuzzle(Puzzle):
    kind = "chemicals"

    def __init__(self, puzzle_id: str, title: str, recipe: dict[str, int], decoys: list[str] | None = None, **options: Any) -> None:
        super().__init__(puzzle_id, title, **options)
        decoys = decoys or []
        if not 1 <= len(recipe) <= 6 or sum(recipe.values()) == 0 or set(decoys) & set(recipe):
            raise PuzzleDataError(f"{puzzle_id}: needs 1 to 6 substances, at least one part, and decoys that are not in the recipe")
        self._recipe = {name: amount for name, amount in recipe.items() if amount > 0}
        self._shelf = tuple(sorted(set(recipe) | set(decoys)))

    @property
    def shelf(self) -> tuple[str, ...]:
        """Every substance the crew can pour (recipe and decoys), alphabetical."""
        return self._shelf

    def solution(self) -> str:
        return " ".join(f"{name}={amount}" for name, amount in self._recipe.items())

    def instructions(self) -> str:
        return ("Pour parts of each substance, 0 to 9. Type name=amount for each one you use, "
                f"for example {self._shelf[0]}=2.")

    def facts(self) -> tuple[str, ...]:
        return ("Shelf: " + ", ".join(self._shelf),)

    def _parse(self, answer: str) -> dict[str, int] | str:
        amounts: dict[str, int] = {}
        for token in words(answer):
            name, _, number = token.partition("=")
            if not name or not number.isascii() or not number.isdigit() or len(number) != 1:
                return "Write each substance as name=amount, amount 0 to 9, for example alpha=2."
            if name not in self._shelf:
                return "Unknown substance. Shelf: " + ", ".join(self._shelf) + "."
            if name in amounts:
                return f"{name} is written twice."
            amounts[name] = int(number)
        return amounts if amounts else "Write each substance as name=amount."

    def _format_problem(self, answer: str) -> str | None:
        parsed = self._parse(answer)
        return parsed if isinstance(parsed, str) else None

    def _is_correct(self, answer: str) -> bool:
        parsed = self._parse(answer)
        return isinstance(parsed, dict) and {name: amount for name, amount in parsed.items() if amount > 0} == self._recipe

    @classmethod
    def from_spec(cls, spec: dict[str, Any], where: str) -> ChemicalsPuzzle:
        here = f"{where}/{spec.get('id', '?')}"
        recipe = read_mapping(spec, "recipe", here, values="int", low=1, high=6)
        decoys = read_names(spec, "decoys", here, required=False, low=0, high=4)
        return cls(read_text(spec, "id", here), read_text(spec, "title", here), recipe, decoys, **cls._common(spec, here))
