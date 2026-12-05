"""Build a puzzle from a JSON-style dict by its `kind`.

A new puzzle type only needs adding to REGISTRY.
"""

from __future__ import annotations

from typing import Any

from core.errors import PuzzleDataError
from puzzles.base import Puzzle
from puzzles.chemicals import ChemicalsPuzzle
from puzzles.cipher import CipherPuzzle
from puzzles.gears import GearsPuzzle
from puzzles.keypad import KeypadPuzzle
from puzzles.ordering import OrderingPuzzle
from puzzles.password import PasswordPuzzle
from puzzles.symbols import SymbolsPuzzle
from puzzles.wires import WiresPuzzle

REGISTRY: dict[str, type[Puzzle]] = {
    KeypadPuzzle.kind: KeypadPuzzle,
    PasswordPuzzle.kind: PasswordPuzzle,
    WiresPuzzle.kind: WiresPuzzle,
    SymbolsPuzzle.kind: SymbolsPuzzle,
    ChemicalsPuzzle.kind: ChemicalsPuzzle,
    OrderingPuzzle.kind: OrderingPuzzle,
    CipherPuzzle.kind: CipherPuzzle,
    GearsPuzzle.kind: GearsPuzzle,
}


def build_puzzle(spec: Any, where: str = "puzzle") -> Puzzle:
    """Create the puzzle a spec describes, or raise PuzzleDataError."""
    if not isinstance(spec, dict):
        raise PuzzleDataError(f"{where}: a puzzle must be an object")
    kind = spec.get("kind")
    puzzle_class = REGISTRY.get(kind) if isinstance(kind, str) else None
    if puzzle_class is None:
        known = ", ".join(sorted(REGISTRY))
        raise PuzzleDataError(f"{where}: unknown puzzle kind {kind!r} (known: {known})")
    return puzzle_class.from_spec(spec, where)
