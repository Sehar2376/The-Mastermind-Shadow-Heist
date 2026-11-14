"""Gears puzzle: turn meshed gears until every dial points up.

Gears sit in a row. Each has `positions` notch positions (0 = pointing up). One click on gear i
moves gear i forward by one and its meshed neighbours back by one (meshed gears turn the other
way), all modulo `positions`. The start state is made by scrambling a solved row with the
secret `moves`, so a solution always exists. The crew types the clicks per gear, for example
`2 0 3`, and wins when the clicks bring every gear to 0. Any working set of clicks is accepted.

What the player gets (the puzzle logic and the accepted answers are unchanged):
  * a TEXT PICTURE of the row (`diagram`) with the gears, the dials and which gears mesh;
  * a free TEST RIG: `turn <gear>` clicks a gear on a practice copy, `rewind` puts the dials back. The rig costs
    nothing, uses no attempt and never submits anything; only a typed answer does;
  * FEEDBACK after a wrong answer: where those clicks would have left every dial (never the solution).

Cost: O(number of gears) per check.
"""

from __future__ import annotations

from typing import Any

from core.errors import PuzzleDataError
from puzzles.base import Puzzle, read_int, read_text
from puzzles.parsing import words


def apply_clicks(state: list[int], clicks: list[int], positions: int) -> list[int]:
    """Return the gear row after the given clicks per gear."""
    count = len(state)
    result = []
    for i in range(count):
        left = clicks[i - 1] if i > 0 else 0
        right = clicks[i + 1] if i < count - 1 else 0
        result.append((state[i] + clicks[i] - left - right) % positions)
    return result


class GearsPuzzle(Puzzle):
    kind = "gears"

    def __init__(self, puzzle_id: str, title: str, moves: list[int], positions: int = 6, **options: Any) -> None:
        super().__init__(puzzle_id, title, **options)
        if not 3 <= len(moves) <= 6 or not 4 <= positions <= 8 or not all(0 <= m < positions for m in moves):
            raise PuzzleDataError(f"{puzzle_id}: needs 3 to 6 gears, 4 to 8 positions and moves below the positions")
        self._positions = positions
        self._start = apply_clicks([0] * len(moves), moves, positions)
        if not any(self._start):
            raise PuzzleDataError(f"{puzzle_id}: these moves leave the gears already solved")
        self._solution = [(positions - m) % positions for m in moves]
        self._rig = [0] * len(moves)  # clicks made on the practice rig

    @property
    def start_state(self) -> tuple[int, ...]:
        """Where each gear points at the start (shown to the crew)."""
        return tuple(self._start)

    @property
    def positions(self) -> int:
        return self._positions

    def solution(self) -> str:
        return " ".join(str(c) for c in self._solution)

    def instructions(self) -> str:
        return (f"GOAL: every dial must read 0. RULE: one click on a gear turns it forward by 1 and turns each gear it "
                f"touches back by 1; dials wrap round ({self._positions - 1} + 1 = 0, 0 - 1 = {self._positions - 1}). "
                f"ANSWER: type how many clicks each gear needs, left to right, {len(self._start)} numbers from 0 to "
                f"{self._positions - 1}, for example: {' '.join('0' for _ in self._start)}.")

    def facts(self) -> tuple[str, ...]:
        return (f"Dials now: {' '.join(str(n) for n in self._start)}  ({self._positions} positions per dial; 0 = up)",)

    # ----- the picture and the test rig ------------------------------------------------------------------
    def diagram(self) -> tuple[str, ...]:
        return self._picture(self._start, "AT THE START", None) + ("",) + self._picture(self._rig_state(), "TEST RIG", self._rig)

    def _rig_state(self) -> list[int]:
        return apply_clicks(self._start, self._rig, self._positions)

    def _picture(self, dials: list[int], label: str, clicks: list[int] | None) -> tuple[str, ...]:
        cells = [f"(  {d}  )" for d in dials]
        top = " ".join(f"GEAR {i + 1}".center(7) for i in range(len(dials)))
        row = "=".join(cell for cell in cells)
        lines = [f"  {label}", f"   {top}", f"   {row}"]
        done = not any(dials)
        if clicks is not None:
            lines.append("   clicks so far: " + " ".join(str(c) for c in clicks) + ("   ALL DIALS AT 0" if done else ""))
        return tuple(lines)

    def practice_commands(self) -> tuple[tuple[str, str], ...]:
        return (("turn <gear>", "Click that gear once on the TEST RIG (free)"),
                ("rewind", "Put the test rig back to the start"))

    def practice(self, text: str) -> str | None:
        tokens = text.strip().lower().split()
        if not tokens or tokens[0] not in ("turn", "click", "crank", "rewind"):
            return None
        if tokens[0] == "rewind":
            self._rig = [0] * len(self._start)
            return "TEST RIG: the dials are back at the start. Nothing was submitted."
        if len(tokens) != 2 or not (tokens[1].isascii() and tokens[1].isdigit()) or not 1 <= int(tokens[1]) <= len(self._start):
            return f"TEST RIG: type turn 1 to turn {len(self._start)} to click that gear. Nothing was submitted."
        self._rig[int(tokens[1]) - 1] += 1
        self._rig[int(tokens[1]) - 1] %= self._positions  # more than a full turn of clicks is the same as fewer
        done = " All dials read 0: type those click counts as your answer." if not any(self._rig_state()) else ""
        return (f"TEST RIG: gear {tokens[1]} clicked. Dials now: {' '.join(str(n) for n in self._rig_state())}. "
                f"Clicks so far: {' '.join(str(c) for c in self._rig)}.{done} Nothing was submitted.")

    def feedback_for(self, answer: str) -> str:
        clicks = self._clicks(answer)
        if clicks is None:
            return ""
        left = apply_clicks(self._start, clicks, self._positions)
        return (f"Those clicks would leave the dials at {' '.join(str(n) for n in left)}. "
                "Every dial must read 0. Try the test rig to see how each gear moves its neighbours.")

    # ----- answers ---------------------------------------------------------------------------------------
    def _clicks(self, answer: str) -> list[int] | None:
        tokens = words(answer)
        if len(tokens) != len(self._start) or not all(t.isascii() and t.isdigit() for t in tokens):
            return None
        numbers = [int(t) for t in tokens]
        return numbers if all(n < self._positions for n in numbers) else None

    def _format_problem(self, answer: str) -> str | None:
        if self._clicks(answer) is None:
            return (f"Type {len(self._start)} click counts, one per gear from left to right, each 0 to "
                    f"{self._positions - 1}. (To practise first, use: turn <gear>.)")
        return None

    def _is_correct(self, answer: str) -> bool:
        clicks = self._clicks(answer)
        return clicks is not None and not any(apply_clicks(self._start, clicks, self._positions))

    @classmethod
    def from_spec(cls, spec: dict[str, Any], where: str) -> GearsPuzzle:
        here = f"{where}/{spec.get('id', '?')}"
        moves = spec.get("moves")
        if not isinstance(moves, list) or not all(isinstance(m, int) and not isinstance(m, bool) for m in moves):
            raise PuzzleDataError(f"{here}: 'moves' must be a list of whole numbers")
        return cls(read_text(spec, "id", here), read_text(spec, "title", here), moves,
                   read_int(spec, "positions", here, 6, 4, 8), **cls._common(spec, here))
