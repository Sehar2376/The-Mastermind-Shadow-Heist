"""Give a story level its puzzle rules: the extra stops and order rules the clue chain creates.

`load_level_mission` is the one way the story should load a level map: it returns the mission
with the clue-chain rules added (any-order levels only), so the planner, the route builder and
the screens all see the same rules.
"""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import settings
from mission.loader import load_mission
from mission.models import Mission
from puzzles.loader import PuzzleBook
from puzzles.rules import route_rules

_book: PuzzleBook | None = None


def puzzle_book() -> PuzzleBook:
    """The puzzle data, read once."""
    global _book
    if _book is None:
        _book = PuzzleBook.load(settings.PUZZLE_FILE)
    return _book


def add_puzzle_rules(mission: Mission, level_code: str, book: PuzzleBook | None = None) -> Mission:
    """Return the mission with clue-chain rules added. A fixed-order mission is returned unchanged."""
    if mission.checkpoint_order == settings.CHECKPOINT_ORDER_FIXED:
        return mission
    extras, rules = route_rules((book or puzzle_book()).board(level_code), mission.start, mission.checkpoints)
    return replace(mission, checkpoints=mission.checkpoints + extras, before=rules)


def load_level_mission(path: Path | str, level_code: str) -> Mission:
    """Load a level's map and add its puzzle rules."""
    return add_puzzle_rules(load_mission(path), level_code)
