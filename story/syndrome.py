"""The Hollow Syndrome file: every stage, in order, from one data file (data/story/syndrome.json).

The opening cutscene, the level briefing and the `syndrome` command all show THIS data, so the stages can never
disagree. Pure logic: no engine, no screen.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import settings
from core.errors import CampaignDataError


@dataclass(frozen=True)
class Stage:
    number: int
    name: str
    symptoms: str
    behaviour: str
    consequences: str


@dataclass(frozen=True)
class SyndromeFile:
    title: str
    source: str
    note: str
    stages: tuple[Stage, ...]


def load_syndrome(path: Path | str = settings.SYNDROME_FILE) -> SyndromeFile:
    """Read the stages. Raises CampaignDataError when the file is missing, broken or the stages are out of order."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        stages = tuple(Stage(int(s["number"]), str(s["name"]), str(s["symptoms"]), str(s["behaviour"]), str(s["consequences"]))
                       for s in data["stages"])
        file = SyndromeFile(str(data["title"]), str(data["source"]), str(data["note"]), stages)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise CampaignDataError(f"Cannot read the syndrome file {path}: {exc}") from None
    if not stages or [s.number for s in stages] != list(range(1, len(stages) + 1)):
        raise CampaignDataError(f"{path}: the stages must be numbered 1, 2, 3 ... in order")
    return file
