"""The player's small profile: have they seen the welcome, and which one-time tips have been shown.

It lives in one tiny JSON file so a new player always gets the guided first run, and a returning
player is never told the same thing twice. It is NOT the game save (that is the JSON save of
Phase 7); it holds nothing about missions or scores.

Safety rules, because a profile must never be the reason the game fails:
  * A missing, unreadable, corrupt or wrongly-typed file is treated as a brand-new player.
  * A file that cannot be written (read-only folder, full disk) is logged and ignored: the
    game keeps working and simply remembers nothing after it closes.
  * `PlayerProfile()` with no path keeps everything in memory only (used by tests and --demo).

Pure logic: no game engine, no screen.
"""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

from core.logging_config import get_logger

logger = get_logger("profile")

_VERSION = 1


class PlayerProfile:
    """What the game remembers about the player between runs."""

    def __init__(self, path: Path | str | None = None) -> None:
        self._path = Path(path) if path is not None else None
        self._intro_seen = False
        self._tips_seen: set[str] = set()
        self._completed: dict[str, set[str]] = {}  # lead id -> level codes finished in the real story
        self._revealed: dict[str, int] = {}  # Delivery A: character collection id -> reveal stage (1 met, 2 revealed)
        self._load()

    # --- Reading ----------------------------------------------------------------------------
    @property
    def intro_seen(self) -> bool:
        """True once the player has answered the "first time?" question."""
        return self._intro_seen

    def has_seen(self, tip_id: str) -> bool:
        """True if the one-time tip `tip_id` was already shown."""
        return tip_id in self._tips_seen

    @property
    def tips_seen(self) -> frozenset[str]:
        return frozenset(self._tips_seen)

    def completed_levels(self, lead_id: str) -> frozenset[str]:
        """Levels this lead has finished in the real story (they can be replayed from Chapter Select)."""
        return frozenset(self._completed.get(lead_id, set()))

    @property
    def revealed(self) -> dict[str, int]:
        """Delivery A: characters the story has introduced to this player (collection id -> stage)."""
        return dict(self._revealed)

    # --- Changing ---------------------------------------------------------------------------
    def reveal(self, found: dict[str, int]) -> list[str]:
        """Remember newly introduced characters. Returns the ids that are NEW or went up a stage (for an intro card)."""
        changed = [cid for cid, stage in found.items() if stage > self._revealed.get(cid, 0)]
        for cid in changed:
            self._revealed[cid] = found[cid]
        if changed:
            self._save()
        return changed

    def mark_completed(self, lead_id: str, level_code: str) -> None:
        done = self._completed.setdefault(lead_id, set())
        if level_code not in done:
            done.add(level_code)
            self._save()

    def mark_intro_seen(self) -> None:
        if not self._intro_seen:
            self._intro_seen = True
            self._save()

    def mark_seen(self, tip_id: str) -> None:
        """Remember that a tip was shown, so it is never shown again."""
        if tip_id not in self._tips_seen:
            self._tips_seen.add(tip_id)
            self._save()

    def reset(self) -> None:
        """Forget everything: the next run is a first run again (handy for demonstrations)."""
        self._intro_seen = False
        self._tips_seen.clear()
        self._completed.clear()
        self._revealed.clear()
        self._save()

    # --- The file -----------------------------------------------------------------------------
    def _load(self) -> None:
        if self._path is None or not self._path.is_file():
            return
        try:
            data = json.loads(self._path.read_text(encoding="utf-8"))
            intro, tips = data["intro_seen"], data["tips_seen"]
            if not isinstance(intro, bool) or not isinstance(tips, list) or not all(isinstance(t, str) for t in tips):
                raise ValueError("wrong types")
        except (OSError, ValueError, KeyError, TypeError) as exc:  # corrupt or unreadable: start fresh
            logger.warning("Ignoring the profile file %s: %s", self._path, exc)
            return
        self._intro_seen = intro
        self._tips_seen = set(tips)
        completed = data.get("completed", {})
        if isinstance(completed, dict):
            self._completed = {str(k): {str(c) for c in v} for k, v in completed.items() if isinstance(v, list)}
        revealed = data.get("revealed", {})
        if isinstance(revealed, dict):
            self._revealed = {str(k): int(v) for k, v in revealed.items() if isinstance(v, int) and v in (1, 2)}

    def _save(self) -> None:
        if self._path is None:
            return
        payload = {"version": _VERSION, "intro_seen": self._intro_seen, "tips_seen": sorted(self._tips_seen)}
        if any(self._completed.values()):
            payload["completed"] = {lead: sorted(codes) for lead, codes in self._completed.items() if codes}
        if self._revealed:
            payload["revealed"] = dict(sorted(self._revealed.items()))
        try:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            handle, temp_name = tempfile.mkstemp(dir=self._path.parent, suffix=".tmp")
            with os.fdopen(handle, "w", encoding="utf-8") as stream:
                json.dump(payload, stream, indent=2)
            os.replace(temp_name, self._path)  # replace in one step: never a half-written file
        except OSError as exc:
            logger.warning("Could not save the profile %s: %s", self._path, exc)
