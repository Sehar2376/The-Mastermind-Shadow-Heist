"""The clue ledger: every planted clue, where the player first meets it and where it is resolved (or left open on purpose).

The ledger is DATA (data/story/clue_ledger.json). This module only reads it and checks it against the real story text, so a
rewrite that removes a clue, or a payoff that comes before its clue, is caught by a test (tests/test_clue_ledger.py).

A "where" is one of:
    scene:<id>            a campaign scene (flashbacks, recordings, finale ...) by its id
    arrive:<level>:<room> the notes shown when the team first enters a room
    puzzle:<puzzle id>    the story lines of a puzzle
    clue:<level>:<id>     the text of a clue
    ending                the ending card
    syndrome              the Hollow Syndrome file

Routes (Story V4): Emma and Ryan see the same clues. Every plant and payoff must be in SHARED text (not in a scene or
line that only one route sees), and must come before its payoff in every route. problems() checks both.

Pure logic: no engine, no screen.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import settings
from story.campaign import SHARED, Campaign, load_campaign

LEDGER_FILE = settings.STORY_DIR / "clue_ledger.json"


@dataclass(frozen=True)
class Mention:
    where: str
    text: str  # a short phrase that must appear in the text at `where`


@dataclass(frozen=True)
class Clue:
    clue_id: str
    clue: str
    misread_as: str  # what a player is likely to think it means the first time
    meaning: str  # what it really means once the truth is known
    plants: tuple[Mention, ...]
    payoff: Mention
    open_on_purpose: bool = False  # True: the payoff raises the question instead of answering it (Noah)


def load_ledger(path: Path = LEDGER_FILE) -> tuple[Clue, ...]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    return tuple(
        Clue(item["id"], item["clue"], item["misread_as"], item["meaning"],
             tuple(Mention(m["where"], m["text"]) for m in item["plants"]),
             Mention(item["payoff"]["where"], item["payoff"]["text"]), bool(item.get("open_on_purpose", False)))
        for item in raw["clues"])


def _level_json(code: str) -> dict:
    return json.loads((settings.STORY_DIR / f"level_{code.replace('.', '_')}.json").read_text(encoding="utf-8"))


def _puzzle_data() -> dict:
    return json.loads((settings.STORY_DIR / "puzzles.json").read_text(encoding="utf-8"))["levels"]


def resolve(where: str, campaign: Campaign | None = None, lead: str | None = None) -> str:
    """The text at a ledger location. Raises KeyError if the location does not exist.

    lead=None reads every route's text; SHARED reads only what every route sees; a character id reads that route.
    """
    campaign = campaign or load_campaign()
    kind, _, rest = where.partition(":")
    if kind == "scene":
        for _, scene in campaign.play_order(lead):
            if scene.scene_id == rest:
                return " ".join(line.text for line in scene.lines)
        raise KeyError(where)
    if kind == "ending":
        ending = campaign.ending.for_lead(lead) if campaign.ending is not None else None
        if ending is None:
            raise KeyError(where)
        return " ".join(line.text for line in ending.lines)
    if kind == "syndrome":
        return (settings.STORY_DIR / "syndrome.json").read_text(encoding="utf-8")
    if kind == "arrive":
        code, room = rest.split(":")
        return " ".join(_level_json(code)["on_arrive"][room])
    if kind == "clue":
        code, cid = rest.split(":")
        return _puzzle_data()[code]["clues"][cid]
    if kind == "puzzle":
        for level in _puzzle_data().values():
            for puzzle in level["puzzles"]:
                if puzzle["id"] == rest:
                    return " ".join(puzzle.get("story", []) + [puzzle.get("success", "")])
        raise KeyError(where)
    raise KeyError(where)


def ordinal(where: str, campaign: Campaign | None = None, lead: str | None = None) -> float:
    """When the player meets this location: a number that grows through the game.

    Level N (1 for 1.1 ... 9 for 3.3): its intro scenes are N, its rooms and puzzles N + 0.5, its outro scenes N + 0.9,
    the mission outro N + 0.95 (N is the mission's last level). The opening is 0, the ending is 10.
    """
    campaign = campaign or load_campaign()
    codes = campaign.level_codes()
    number = {code: i + 1 for i, code in enumerate(codes)}
    kind, _, rest = where.partition(":")
    if kind == "syndrome":
        return 0.0
    if kind == "ending":
        return len(codes) + 1.0
    if kind in ("arrive", "clue"):
        return number[rest.split(":")[0]] + 0.5
    if kind == "puzzle":
        for code, level in _puzzle_data().items():
            if any(p["id"] == rest for p in level["puzzles"]):
                return number[code] + 0.5
        raise KeyError(where)
    for label, scene in campaign.play_order(lead):
        if scene.scene_id != rest:
            continue
        parts = label.split(".")
        if label == "opening":
            return 0.0
        if label.startswith("m") and parts[0][1:].isdigit():  # m1.card, m1.intro, m1.outro, m1.result
            mission = [m for m in campaign.missions if m.number == int(parts[0][1:])][0]
            first, last = number[mission.levels[0].code], number[mission.levels[-1].code]
            return {"card": first - 0.1, "intro": first - 0.05, "outro": last + 0.95, "result": last + 0.96}[parts[1]]
        if label == "ending":
            return len(codes) + 1.0
        return number[label.rsplit(".", 1)[0]] + (0.0 if label.endswith(".intro") else 0.9)
    raise KeyError(where)


def problems(campaign: Campaign | None = None, path: Path = LEDGER_FILE) -> list[str]:
    """Every way the ledger disagrees with the story. An empty list means the ledger is correct.

    Each quote must be in SHARED text (so every route has the clue), and every plant must come before its payoff in
    every route.
    """
    campaign = campaign or load_campaign()
    found: list[str] = []
    for clue in load_ledger(path):
        for mention in (*clue.plants, clue.payoff):
            try:
                everywhere = resolve(mention.where, campaign)
            except KeyError:
                found.append(f"{clue.clue_id}: no such place {mention.where}")
                continue
            if mention.text.lower() not in everywhere.lower():
                found.append(f"{clue.clue_id}: {mention.where} does not contain {mention.text!r}")
                continue
            try:
                shared = resolve(mention.where, campaign, SHARED)
            except KeyError:
                shared = ""
            if mention.text.lower() not in shared.lower():
                found.append(f"{clue.clue_id}: {mention.text!r} at {mention.where} is only in one route's text")
        for lead in campaign.leads:
            try:
                payoff_at = ordinal(clue.payoff.where, campaign, lead)
                if clue.plants and not all(ordinal(m.where, campaign, lead) <= payoff_at for m in clue.plants):
                    found.append(f"{clue.clue_id}: a plant comes AFTER its payoff ({lead}'s route)")
            except KeyError as exc:
                found.append(f"{clue.clue_id}: cannot order {exc} ({lead}'s route)")
    return found
