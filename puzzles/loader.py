"""Load the puzzle file (data/story/puzzles.json) and build a fresh PuzzleBoard per level.

File shape:
    {"levels": {"1.1": {"clues": {id: text}, "free_clues": {room: [id]},
                        "goal_needs": [id], "puzzles": [{kind, id, room, needs, gives, ...}]}}}
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from core.errors import PuzzleDataError
from puzzles.chain import PuzzleBoard, Slot
from puzzles.factory import build_puzzle
from puzzles.parsing import is_name

_MAX_CLUE_TEXT = 300


def _ids(value: Any, where: str, key: str) -> tuple[str, ...]:
    if value is None:
        return ()
    if not isinstance(value, list) or not all(isinstance(v, str) and is_name(v) for v in value):
        raise PuzzleDataError(f"{where}: '{key}' must be a list of clue ids")
    return tuple(value)


def read_puzzle_file(path: Path) -> dict[str, Any]:
    """Read and parse the puzzle file. Raises PuzzleDataError when it is missing or not JSON."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise PuzzleDataError(f"{path}: cannot read puzzle file ({exc})") from exc
    levels = data.get("levels") if isinstance(data, dict) else None
    if not isinstance(levels, dict) or not levels:
        raise PuzzleDataError(f"{path}: needs a 'levels' object")
    return levels


def build_board(level: str, data: Any) -> PuzzleBoard:
    """Build a fresh board for one level's data, or raise PuzzleDataError."""
    where = f"puzzles.json[{level}]"
    if not isinstance(data, dict):
        raise PuzzleDataError(f"{where}: must be an object")
    raw_clues = data.get("clues")
    if not isinstance(raw_clues, dict) or not raw_clues:
        raise PuzzleDataError(f"{where}: needs 'clues'")
    clues: dict[str, str] = {}
    for clue_id, text in raw_clues.items():
        if not is_name(clue_id) or not isinstance(text, str) or not text.strip() or len(text) > _MAX_CLUE_TEXT:
            raise PuzzleDataError(f"{where}: bad clue {clue_id!r}")
        clues[clue_id] = text.strip()
    free: dict[str, tuple[str, ...]] = {}
    raw_free = data.get("free_clues", {})
    if not isinstance(raw_free, dict):
        raise PuzzleDataError(f"{where}: 'free_clues' must be an object")
    for room, ids in raw_free.items():
        free[room] = _ids(ids, where, "free_clues")
    goal_needs = _ids(data.get("goal_needs"), where, "goal_needs")
    raw_puzzles = data.get("puzzles")
    if not isinstance(raw_puzzles, list) or not raw_puzzles:
        raise PuzzleDataError(f"{where}: needs a 'puzzles' list")
    slots = []
    for spec in raw_puzzles:
        if not isinstance(spec, dict) or not isinstance(spec.get("room"), str):
            raise PuzzleDataError(f"{where}: every puzzle needs a 'room'")
        slots.append(Slot(spec["room"], build_puzzle(spec, where), _ids(spec.get("needs"), where, "needs"),
                          _ids(spec.get("gives"), where, "gives")))
    unknown = {c for s in slots for c in (*s.needs, *s.gives)} | {c for ids in free.values() for c in ids} | set(goal_needs)
    if unknown - set(clues):
        raise PuzzleDataError(f"{where}: unknown clue ids {sorted(unknown - set(clues))}")
    return PuzzleBoard(level, slots, clues, free, goal_needs)


class PuzzleBook:
    """Every level's puzzle data. `board(level)` returns a NEW board each time, so replays start clean."""

    def __init__(self, levels: dict[str, Any]) -> None:
        self._levels = levels
        for code, data in levels.items():  # fail early: build every board once
            build_board(code, data)

    @classmethod
    def load(cls, path: Path) -> PuzzleBook:
        return cls(read_puzzle_file(path))

    @property
    def level_codes(self) -> tuple[str, ...]:
        return tuple(self._levels)

    def board(self, level: str) -> PuzzleBoard:
        if level not in self._levels:
            raise PuzzleDataError(f"no puzzles for level {level!r}")
        return build_board(level, self._levels[level])
