"""Phase 2: the clue notebook is kept between levels and between sessions, one notebook per lead character.

Stored in journal.json next to the player profile (save/journal.json). A game with an in-memory profile (tests,
Auto-Play, the tutorial) keeps its notebook in memory only. A broken or missing file simply starts an empty notebook.
"""
from __future__ import annotations

import json
import logging
from pathlib import Path

TABS = ("CLUES", "DOCUMENTS", "PHOTOGRAPHS", "NOTES")
logger = logging.getLogger(__name__)


def empty() -> dict[str, list[tuple[str, str]]]:
    return {tab: [] for tab in TABS}


def path_for(profile) -> Path | None:  # noqa: ANN001
    base = getattr(profile, "_path", None)
    return None if base is None else Path(base).with_name("journal.json")


def load(profile, lead: str) -> dict[str, list[tuple[str, str]]]:  # noqa: ANN001
    path = path_for(profile)
    book = empty()
    if path is None or not path.is_file():
        return book
    try:
        data = json.loads(path.read_text(encoding="utf-8")).get(lead, {})
        for tab in TABS:
            book[tab] = [(str(w), str(t)) for w, t in data.get(tab, [])]
    except (OSError, ValueError, TypeError, AttributeError) as exc:
        logger.warning("Ignoring the notebook file %s: %s", path, exc)
    return book


def save(profile, lead: str, book: dict) -> None:  # noqa: ANN001
    path = path_for(profile)
    if path is None:
        return
    try:
        data = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
        if not isinstance(data, dict):
            data = {}
    except (OSError, ValueError):
        data = {}
    data[lead] = {tab: [list(x) for x in book.get(tab, [])] for tab in TABS}
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, indent=1), encoding="utf-8")
    except OSError as exc:
        logger.warning("Could not save the notebook: %s", exc)
