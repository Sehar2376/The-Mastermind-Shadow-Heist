"""The campaign save: which character the player chose and which level comes next.

Written after every level a player really completes, so "Continue" can pick the story up again. It holds the progress
(the lead, the next level, the results so far) and, since Delivery A, OPTIONALLY the state of the next level when the
player saved in the middle of it (pause menu: BACK TO MAIN MENU). Files written before Delivery A (version 1, no
`level_state`) load exactly as before; older game versions simply ignore the extra key.

Safety rules (a save must never be the reason the game fails), the same as the profile:
  * a missing, unreadable, corrupt or wrongly-typed file means "no saved game";
  * a file that cannot be written is logged and ignored;
  * `CampaignSave()` with no path keeps everything in memory only (tests, --demo).

TEST MODE (the level-select feature) never calls `write`: direct access to a level must not change real progress.

Pure logic: no engine, no screen.
"""

from __future__ import annotations

import json
import os
import tempfile
from dataclasses import dataclass
from pathlib import Path

from core.logging_config import get_logger

logger = get_logger("campaign_save")

_VERSION = 2  # 2: may carry `level_state` (a level saved half-way). Version 1 files are read as before.


@dataclass(frozen=True)
class SavedProgress:
    """What a save holds."""

    lead_id: str
    next_level: str
    results: tuple[tuple[str, int, str, float, int], ...]  # (code, points, rating, minutes, hints) per finished level
    level_state: dict | None = None  # Delivery A: the NEXT level saved half-way (FieldState.snapshot), or None


class CampaignSave:
    """Reads and writes the campaign progress file."""

    def __init__(self, path: Path | str | None = None) -> None:
        self._path = Path(path) if path is not None else None
        self._memory: SavedProgress | None = None
        if self._path is not None:
            self._memory = self._read()

    @property
    def progress(self) -> SavedProgress | None:
        """The saved progress, or None when there is no (valid) saved game."""
        return self._memory

    @property
    def exists(self) -> bool:
        return self._memory is not None

    def write(self, progress: SavedProgress) -> None:
        self._memory = progress
        if self._path is None:
            return
        payload = {"version": _VERSION, "lead_id": progress.lead_id, "next_level": progress.next_level,
                   "results": [list(row) for row in progress.results]}
        if progress.level_state is not None:
            payload["level_state"] = progress.level_state
        try:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            handle, temp_name = tempfile.mkstemp(dir=self._path.parent, suffix=".tmp")
            with os.fdopen(handle, "w", encoding="utf-8") as stream:
                json.dump(payload, stream, indent=2)
            os.replace(temp_name, self._path)  # replace in one step: never a half-written save
        except OSError as exc:
            logger.warning("Could not write the save %s: %s", self._path, exc)

    def clear(self) -> None:
        """Forget the saved game (the story was finished, or the player started over on purpose)."""
        self._memory = None
        if self._path is not None:
            try:
                self._path.unlink(missing_ok=True)
            except OSError as exc:
                logger.warning("Could not delete the save %s: %s", self._path, exc)

    def _read(self) -> SavedProgress | None:
        assert self._path is not None
        if not self._path.is_file():
            return None
        try:
            data = json.loads(self._path.read_text(encoding="utf-8"))
            lead, nxt, rows = data["lead_id"], data["next_level"], data["results"]
            if not isinstance(lead, str) or not isinstance(nxt, str) or not isinstance(rows, list):
                raise ValueError("wrong types")
            results = []
            for row in rows:
                code, points, rating, minutes, hints = row
                if not (isinstance(code, str) and isinstance(points, int) and isinstance(rating, str)
                        and isinstance(minutes, (int, float)) and isinstance(hints, int)):
                    raise ValueError("bad result row")
                results.append((code, points, rating, float(minutes), hints))
        except (OSError, ValueError, KeyError, TypeError) as exc:
            logger.warning("Ignoring the save file %s: %s", self._path, exc)
            return None
        level_state = data.get("level_state")
        if not (isinstance(level_state, dict) and level_state.get("level") == nxt):
            level_state = None  # missing, broken or for another level: the level simply starts from its beginning
        return SavedProgress(lead, nxt, tuple(results), level_state)
