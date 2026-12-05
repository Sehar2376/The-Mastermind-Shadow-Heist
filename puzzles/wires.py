"""Wires puzzle: connect every wire to its terminal.

Answer format: `red:a blue:b green:c` (a colon or an equals sign between wire and terminal).
Each wire and each terminal is used once. Cost: O(number of wires).
"""

from __future__ import annotations

from typing import Any

from core.errors import PuzzleDataError
from puzzles.base import Puzzle, read_text
from puzzles.parsing import read_mapping, words


def _pairs(answer: str) -> list[tuple[str, str]] | None:
    """Split 'red:a blue=b' into pairs, or None when a piece is not a pair."""
    result = []
    for token in words(answer):
        parts = token.replace("=", ":").split(":")
        if len(parts) != 2 or not parts[0] or not parts[1]:
            return None
        result.append((parts[0], parts[1]))
    return result


class WiresPuzzle(Puzzle):
    kind = "wires"

    def __init__(self, puzzle_id: str, title: str, connections: dict[str, str], **options: Any) -> None:
        super().__init__(puzzle_id, title, **options)
        if not 2 <= len(connections) <= 8 or len(set(connections.values())) != len(connections):
            raise PuzzleDataError(f"{puzzle_id}: needs 2 to 8 wires, each to its own terminal")
        self._connections = dict(connections)

    @property
    def wires(self) -> tuple[str, ...]:
        return tuple(self._connections)

    @property
    def terminals(self) -> tuple[str, ...]:
        return tuple(sorted(self._connections.values()))

    def solution(self) -> str:
        return " ".join(f"{wire}:{terminal}" for wire, terminal in self._connections.items())

    def instructions(self) -> str:
        return (f"Connect all {len(self._connections)} wires. Type each pair as wire:terminal, "
                f"for example {next(iter(self._connections))}:{self.terminals[0]}. Use each wire and terminal once.")

    def facts(self) -> tuple[str, ...]:
        return ("Wires: " + ", ".join(self.wires), "Terminals: " + ", ".join(self.terminals))

    def _format_problem(self, answer: str) -> str | None:
        pairs = _pairs(answer)
        if pairs is None or not pairs:
            return "Write each connection as wire:terminal, for example red:a."
        if len(pairs) != len(self._connections):
            return f"Connect all {len(self._connections)} wires."
        wires = [wire for wire, _ in pairs]
        terminals = [terminal for _, terminal in pairs]
        if len(set(wires)) != len(wires) or len(set(terminals)) != len(terminals):
            return "Use each wire and each terminal once."
        if not set(wires) <= set(self._connections):
            return "Unknown wire. Wires: " + ", ".join(self.wires) + "."
        if not set(terminals) <= set(self.terminals):
            return "Unknown terminal. Terminals: " + ", ".join(self.terminals) + "."
        return None

    def _is_correct(self, answer: str) -> bool:
        return dict(_pairs(answer) or []) == self._connections

    @classmethod
    def from_spec(cls, spec: dict[str, Any], where: str) -> WiresPuzzle:
        here = f"{where}/{spec.get('id', '?')}"
        connections = read_mapping(spec, "connections", here, values="text", low=2, high=8)
        return cls(read_text(spec, "id", here), read_text(spec, "title", here), connections, **cls._common(spec, here))
