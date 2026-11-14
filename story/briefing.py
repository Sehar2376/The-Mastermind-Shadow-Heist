"""The level briefing as TABS: situation, objectives, people, syndrome, controls, how to clear the level.

All text is data (data/story/briefings.json for the story parts; the rest is built from the level and the puzzle board),
so a front end only decides how to DRAW a tab. A Section has a `style` so the screen can show objectives, warnings,
documents and control hints in their own look.

Pure logic: no engine, no screen.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import settings
from mission.characters import Character
from mission.models import Mission
from puzzles.chain import PuzzleBoard

STYLES = ("info", "objective", "warning", "controls", "document")


@dataclass(frozen=True)
class Section:
    heading: str
    lines: tuple[str, ...]
    style: str = "info"


@dataclass(frozen=True)
class Tab:
    key: str
    title: str
    sections: tuple[Section, ...]


def _load(path: Path | str = settings.BRIEFINGS_FILE) -> dict[str, Any]:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _first_sentence(text: str) -> str:
    head = text.split(". ")[0].strip()
    return head if head.endswith(".") else head + "."


def build_tabs(mission: Mission, level_code: str, crew: tuple[Character, ...], lead_id: str | None,
               board: PuzzleBoard | None, path: Path | str = settings.BRIEFINGS_FILE) -> tuple[Tab, ...]:
    """The briefing tabs for one story level. Tabs with nothing to say are left out."""
    data = _load(path)
    pack = data.get("levels", {}).get(level_code, {})
    default = data.get("default", {})
    tabs: list[Tab] = []

    story = tuple(pack.get("situation") or (mission.briefing,))
    sections = [Section("SITUATION", story)]
    if pack.get("background"):
        sections.append(Section("MISSION BACKGROUND", tuple(pack["background"])))
    if pack.get("important"):
        sections.append(Section("IMPORTANT", tuple(pack["important"]), "warning"))
    tabs.append(Tab("situation", "SITUATION", tuple(sections)))

    fixed = mission.checkpoint_order == settings.CHECKPOINT_ORDER_FIXED
    places = [f"START       {mission.name_of(mission.start)}"]
    for number, checkpoint in enumerate(mission.checkpoints, start=1):
        places.append(f"{'CHECKPOINT ' + str(number) if fixed else 'CHECKPOINT':<12}{mission.name_of(checkpoint)}")
    places.append(f"GOAL        {mission.name_of(mission.goal)}")
    secondary = tuple(pack.get("secondary") or default.get("secondary") or ())
    sections = [Section("MAIN OBJECTIVE", (mission.objective_text(),), "objective"),
                Section("PLACES", tuple(places), "objective")]
    if secondary:
        sections.append(Section("SECONDARY OBJECTIVES", secondary, "objective"))
    tabs.append(Tab("objectives", "OBJECTIVES", tuple(sections)))

    roles = pack.get("roles", {})
    people = []
    for person in crew:
        mark = " (you)" if person.id == lead_id else ""
        top = sorted(((person.skill(name), name) for name in settings.SKILL_NAMES), reverse=True)[:2]
        skills = ", ".join(f"{name} {value}" for value, name in top)
        people.append(f"{person.name}{mark} - {person.role}. {roles.get(person.id) or _first_sentence(person.bio)} Best skills: {skills}.")
    tabs.append(Tab("people", "PEOPLE", (Section("YOUR TEAM", tuple(people)),)))

    if pack.get("syndrome"):
        tabs.append(Tab("syndrome", "SYNDROME", (Section("HOLLOW SYNDROME", (), "document"),)))

    controls = ("Type the NUMBER of a room to travel there.  undo takes a step back (free).",
                "inspect / start: look at a puzzle in the room, then work on it.",
                "hint: asks for help and costs points. Puzzle hints come in 3 levels.",
                "map, info, clues, syndrome: show the building, objectives, your clues, the syndrome file.",
                "help: the commands for the screen you are on.")
    tabs.append(Tab("controls", "CONTROLS", (Section("ESSENTIAL CONTROLS", controls, "controls"),)))

    clear = ["Visit every CHECKPOINT" + (" in the order shown." if fixed else " (any order).")]
    if board is not None:
        clear.append(f"Solve all {board.total} puzzles. The goal stays sealed until you have.")
    clear += [f"Reach the GOAL: {mission.name_of(mission.goal)}.", "Then submit your route (finish) and read your score."]
    tabs.append(Tab("clear", "TO CLEAR", (Section("TO CLEAR THIS LEVEL", tuple(clear), "objective"),)))
    return tuple(tabs)
