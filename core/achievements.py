"""Phase 2: achievements. What can be earned, what has been earned, and the progress toward counted goals.

Saved in achievements.json next to the player profile (save/achievements.json). A game with an in-memory profile
(tests, Auto-Play, the tutorial's sandbox) keeps them in memory only, so a demo never earns anything for the player.
Holds no screen code: the window shows the list (ui/achievements_view.py) and a toast when one is unlocked.
"""
from __future__ import annotations

import json
import logging
import time
from dataclasses import dataclass
from pathlib import Path

logger = logging.getLogger(__name__)
CATEGORIES = ("STORY", "PUZZLES", "SURVIVAL", "EXPLORER")


@dataclass(frozen=True)
class Achievement:
    id: str
    title: str
    description: str
    category: str
    goal: int = 1          # a counted goal (for example 10 puzzles); 1 = done once
    hidden: bool = False   # shown as HIDDEN ACHIEVEMENT until earned (story spoilers)


ALL: tuple[Achievement, ...] = (
    Achievement("first_steps", "First Steps", "Clear level 1.1, The Entrance.", "STORY"),
    Achievement("mission_1", "The Forgotten Facility", "Complete Mission 1.", "STORY"),
    Achievement("mission_2", "The Hidden Identity", "Complete Mission 2.", "STORY", hidden=True),
    Achievement("story_end", "The Final Vault", "Finish the story.", "STORY", hidden=True),
    Achievement("both_leads", "Both Sides of the Truth", "Finish the story as Emma and as Ryan.", "STORY", 2, hidden=True),
    Achievement("first_puzzle", "Code Breaker", "Solve your first puzzle.", "PUZZLES"),
    Achievement("puzzles_10", "Puzzle Master", "Solve 10 puzzles.", "PUZZLES", 10),
    Achievement("no_hint", "No Help Needed", "Solve a puzzle without asking for a hint.", "PUZZLES"),
    Achievement("puzzles_27", "Every Terminal", "Solve every puzzle of the story (27).", "PUZZLES", 27),
    Achievement("hide", "Into the Shadows", "Hide in a locker.", "SURVIVAL"),
    Achievement("breath", "Hold Your Breath", "Hold your breath while an infected is hunting you.", "SURVIVAL"),
    Achievement("treat", "Field Medic", "Treat a wound with a medical kit.", "SURVIVAL"),
    Achievement("untouched", "Untouched", "Clear a level without being wounded.", "SURVIVAL"),
    Achievement("survivor", "Still Standing", "Clear a level after being wounded.", "SURVIVAL"),
    Achievement("clues_10", "Note Taker", "Collect 10 entries in your clue notebook.", "EXPLORER", 10),
    Achievement("clues_40", "Archivist", "Collect 40 entries in your clue notebook.", "EXPLORER", 40),
    Achievement("levels_9", "Every Corner", "Clear all nine levels.", "EXPLORER", 9),
    Achievement("tutorial", "Ready for Anything", "Watch the tutorial to the end.", "EXPLORER"),
)
BY_ID = {a.id: a for a in ALL}


class AchievementBook:
    """Earned achievements and counters for one player profile."""

    def __init__(self, path: Path | None = None) -> None:
        self.path = path
        self.earned: dict[str, float] = {}       # id -> time earned
        self.progress: dict[str, int] = {}       # id -> count toward a counted goal
        self.sets: dict[str, list[str]] = {}     # distinct things counted (levels, puzzles, leads)
        self.new: list[Achievement] = []         # unlocked but not yet announced by the window
        self._load()

    @classmethod
    def for_profile(cls, profile) -> "AchievementBook":  # noqa: ANN001
        base = getattr(profile, "_path", None)
        return cls(None if base is None else Path(base).with_name("achievements.json"))

    # ----- saving -----------------------------------------------------------------------------------------------
    def _load(self) -> None:
        if self.path is None or not self.path.is_file():
            return
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            self.earned = {str(k): float(v) for k, v in data.get("earned", {}).items() if k in BY_ID}
            self.progress = {str(k): int(v) for k, v in data.get("progress", {}).items()}
            self.sets = {str(k): [str(x) for x in v] for k, v in data.get("sets", {}).items()}
        except (OSError, ValueError, TypeError, AttributeError) as exc:
            logger.warning("Ignoring the achievements file %s: %s", self.path, exc)
            self.earned, self.progress, self.sets = {}, {}, {}

    def save(self) -> None:
        if self.path is None:
            return
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(json.dumps({"earned": self.earned, "progress": self.progress, "sets": self.sets},
                                            indent=1), encoding="utf-8")
        except OSError as exc:
            logger.warning("Could not save the achievements: %s", exc)

    # ----- earning ----------------------------------------------------------------------------------------------
    def is_earned(self, aid: str) -> bool:
        return aid in self.earned

    def unlock(self, aid: str) -> bool:
        if aid not in BY_ID or aid in self.earned:
            return False
        self.earned[aid] = round(time.time(), 1)
        self.progress[aid] = BY_ID[aid].goal
        self.new.append(BY_ID[aid])
        self.save()
        return True

    def count(self, aid: str, item: str) -> bool:
        """Count one distinct thing toward a counted goal (the same item twice counts once). True if just earned."""
        seen = self.sets.setdefault(aid, [])
        if item not in seen:
            seen.append(item)
        self.progress[aid] = len(seen)
        if len(seen) >= BY_ID[aid].goal:
            return self.unlock(aid)
        self.save()
        return False

    def set_count(self, aid: str, value: int) -> bool:
        if aid in self.earned:
            return False
        self.progress[aid] = max(self.progress.get(aid, 0), value)
        if self.progress[aid] >= BY_ID[aid].goal:
            return self.unlock(aid)
        self.save()
        return False

    def take_new(self) -> list[Achievement]:
        out, self.new = self.new, []
        return out

    # ----- what happened in the game ------------------------------------------------------------------------------
    def puzzle_solved(self, puzzle_id: str, hints_used: int) -> None:
        self.unlock("first_puzzle")
        if hints_used == 0:
            self.unlock("no_hint")
        self.count("puzzles_10", puzzle_id)
        self.count("puzzles_27", puzzle_id)

    def level_cleared(self, code: str, lead: str, wounded: bool) -> None:
        if code == "1.1":
            self.unlock("first_steps")
        if code == "1.3":
            self.unlock("mission_1")
        if code == "2.3":
            self.unlock("mission_2")
        if code == "3.3":
            self.unlock("story_end")
            self.count("both_leads", lead)
        self.unlock("survivor" if wounded else "untouched")
        self.count("levels_9", code)

    def notebook_size(self, n: int) -> None:
        self.set_count("clues_10", n)
        self.set_count("clues_40", n)

    # ----- for the screen ---------------------------------------------------------------------------------------
    def rows(self, category: str = "ALL") -> list[tuple[Achievement, bool, int]]:
        """(achievement, earned, progress) in the order of ALL, for one category or ALL."""
        return [(a, a.id in self.earned, min(a.goal, self.progress.get(a.id, 0))) for a in ALL
                if category in ("ALL", a.category)]

    def totals(self) -> dict[str, tuple[int, int]]:
        out = {"ALL": (len(self.earned), len(ALL))}
        for c in CATEGORIES:
            items = [a for a in ALL if a.category == c]
            out[c] = (sum(1 for a in items if a.id in self.earned), len(items))
        return out
