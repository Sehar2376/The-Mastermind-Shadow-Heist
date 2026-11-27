"""The campaign file: missions, levels, characters and every cutscene, loaded and validated.

A campaign is a list of MISSIONS; a mission is a list of LEVELS; each level is an ordinary
mission file (a map, checkpoints, a goal) plus the story text around it. The story text lives
in data/story/campaign.json so a writer can change it without touching code.

Placeholders in text: {lead} becomes the first name of the character the player chose.

Routes (Story V4): a scene, or a single dialogue line, may carry "lead": "<character id>". It is then shown only
when the player plays that character. No "lead" means the scene or line belongs to every route. Clues must stay in
shared text so both routes can solve the story (checked by story/ledger.py).

Pure logic: no engine, no screen.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, replace
from pathlib import Path

import settings
from core.errors import CampaignDataError, MissionDataError
from core.logging_config import get_logger
from mission.characters import Character, Roster
from mission.loader import load_mission, load_roster
from mission.models import Mission

logger = get_logger("campaign")

_MAX_TITLE = 80
_MAX_TEXT = 500
_MAX_SCENE_LINES = 60


@dataclass(frozen=True)
class Line:
    """One line of a cutscene: who says it ("" for narration) and the text."""

    who: str
    text: str
    lead: str = ""  # "" = every route; otherwise only the route of this playable character


_MAX_THEN_SCENES = 16
SHARED = ""  # the route filter that keeps only what every route sees (see Scene.for_lead)
SCENE_KINDS = ("scene", "flashback", "document", "card")  # how a front end should present a scene
CARD_LABELS = ("MISSION", "FLASHBACK")  # a title card's frame; "A LITTLE EARLIER" is a FLASHBACK card


@dataclass(frozen=True)
class Scene:
    """A short cutscene: a title and its lines.

    `kind` tells a front end HOW to present it (the words stay the same whatever the screen):
      scene      story narration and dialogue in the present
      flashback  a MEMORY: a character remembers something while the story is in the present. It says whose memory
                 it is (`subtitle`), what started it (`trigger`) and how the story goes into and comes out of the
                 memory (`transition_in`, `transition_out`). All of this is data, so a front end (the text screens
                 now, Panda3D later) decides how to show it.
      document   a record, file or recording (classified paper look)
      card       a short title card (mission start, mission result). `label` names its frame: "MISSION" by default,
                 "FLASHBACK" for the card that opens a memory sequence out of order.
    `scene_id` names the scene so the story flow can be checked; `panel` asks a front end to draw a data panel
    (such as the Hollow Syndrome progression) in place of the lines.
    """

    title: str
    lines: tuple[Line, ...]
    kind: str = "scene"
    subtitle: str = ""
    trigger: str = ""
    transition_in: str = ""
    transition_out: str = ""
    scene_id: str = ""
    panel: str = ""
    lead: str = ""  # "" = every route; otherwise only the route of this playable character
    label: str = ""  # a card's frame label ("" = MISSION)

    @property
    def is_flashback(self) -> bool:
        return self.kind == "flashback"

    def for_lead(self, lead: str | None) -> Scene | None:
        """This scene as one route sees it, or None if the route does not see it at all.

        lead=None keeps everything (data checks); lead=SHARED keeps only what every route sees; a character id keeps
        the shared text plus that character's own scenes and lines.
        """
        if lead is None:
            return self
        if self.lead and self.lead != lead:
            return None
        lines = tuple(line for line in self.lines if not line.lead or line.lead == lead)
        if not lines:
            return None
        return self if len(lines) == len(self.lines) else replace(self, lines=lines)

    def playable_lines(self) -> tuple[Line, ...]:
        """The lines in the order they are shown: a flashback gets its way in and its way out around the memory."""
        if not self.is_flashback:
            return self.lines
        return (Line("", self.transition_in), *self.lines, Line("", self.transition_out))


@dataclass(frozen=True)
class LevelDef:
    """One playable level: its code (like "1.1"), its map file and the scenes around it."""

    code: str
    path: Path
    intro: Scene | None = None
    outro: Scene | None = None
    intro_then: tuple[Scene, ...] = ()  # scenes that follow the intro (a memory and the return to the present)
    outro_then: tuple[Scene, ...] = ()  # scenes that follow the outro

    @property
    def intro_scenes(self) -> tuple[Scene, ...]:
        return tuple(s for s in (self.intro, *self.intro_then) if s is not None)

    @property
    def outro_scenes(self) -> tuple[Scene, ...]:
        return tuple(s for s in (self.outro, *self.outro_then) if s is not None)


@dataclass(frozen=True)
class MissionDef:
    """One main mission: who is on the team, its scenes and its levels."""

    number: int
    id: str
    title: str
    summary: str
    team: tuple[str, ...]  # character ids; the player's character is always among them
    intro: Scene | None
    outro: Scene | None
    result: str  # "Mission result: ..." shown when the mission is completed
    levels: tuple[LevelDef, ...]
    intro_then: tuple[Scene, ...] = ()  # scenes that follow the intro (a memory and the return to the present)
    outro_then: tuple[Scene, ...] = ()  # scenes that follow the outro, before the result card

    @property
    def intro_scenes(self) -> tuple[Scene, ...]:
        return tuple(s for s in (self.intro, *self.intro_then) if s is not None)

    @property
    def outro_scenes(self) -> tuple[Scene, ...]:
        return tuple(s for s in (self.outro, *self.outro_then) if s is not None)


@dataclass(frozen=True)
class Campaign:
    """The whole story."""

    title: str
    tagline: str
    roster: Roster  # the "professor" slot holds the non-playable Professor Voss
    leads: tuple[str, ...]  # ids the player may choose to play
    opening: Scene | None
    ending: Scene | None
    missions: tuple[MissionDef, ...]
    opening_then: tuple[Scene, ...] = ()  # scenes that follow the opening (the Hollow Syndrome file)

    @property
    def opening_scenes(self) -> tuple[Scene, ...]:
        return tuple(s for s in (self.opening, *self.opening_then) if s is not None)

    def character(self, character_id: str) -> Character:
        """Find any character (Professor Voss included). Raises KeyError if unknown."""
        if character_id == self.roster.professor.id:
            return self.roster.professor
        return self.roster.specialist(character_id)

    @property
    def level_count(self) -> int:
        return sum(len(mission.levels) for mission in self.missions)

    def level_codes(self) -> tuple[str, ...]:
        """Every level code in story order, taken from the data (never assumed)."""
        return tuple(level.code for mission in self.missions for level in mission.levels)

    def find_level(self, code: str) -> tuple[MissionDef, LevelDef]:
        """The mission and level with this code. Raises KeyError if there is none."""
        for mission in self.missions:
            for level in mission.levels:
                if level.code == code:
                    return mission, level
        raise KeyError(code)

    def play_order(self, lead: str | None = None) -> list[tuple[str, Scene]]:
        """Every scene in the order a normal playthrough shows it, as (where, scene). Used to check the story flow.

        lead=None lists every scene of every route; a character id lists that route only (see Scene.for_lead).
        """
        if lead is not None:
            routed = ((where, scene.for_lead(lead)) for where, scene in self.play_order())
            return [(where, scene) for where, scene in routed if scene is not None]
        order: list[tuple[str, Scene]] = [("opening", s) for s in self.opening_scenes]
        for index, mission in enumerate(self.missions):
            if index:
                order.append((f"m{index}.result", mission_result_card(self.missions[index - 1], mission)))
            order.append((f"m{mission.number}.card", mission_card(mission)))
            order += [(f"m{mission.number}.intro", s) for s in mission.intro_scenes]
            for level in mission.levels:
                order += [(f"{level.code}.intro", s) for s in level.intro_scenes]
                order += [(f"{level.code}.outro", s) for s in level.outro_scenes]
            order += [(f"m{mission.number}.outro", s) for s in mission.outro_scenes]
        if self.ending is not None:
            order.append(("ending", self.ending))
        return order


def mission_card(mission: MissionDef) -> Scene:
    """The title card shown when a mission starts."""
    return Scene(f"MISSION {mission.number:02d} - {mission.title.upper()}", (Line("", mission.summary),), "card")


def mission_result_card(done: MissionDef, following: MissionDef | None) -> Scene:
    """The card shown when a mission is completed (and the next one unlocked, when there is one)."""
    lines = [Line("", f"Mission result: {done.result}")]
    if following is not None:
        lines.append(Line("", f"MISSION {following.number:02d} UNLOCKED: {following.title.upper()}"))
    return Scene(f"MISSION {done.number:02d} COMPLETED", tuple(lines), "card")


# --- Loading ---------------------------------------------------------------------------------------
def load_campaign(path: Path | str = settings.CAMPAIGN_FILE) -> Campaign:
    """Read, validate and return the campaign. Raises CampaignDataError with a clear reason."""
    path = Path(path)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise CampaignDataError(f"Campaign file not found: {path}") from None
    except (OSError, ValueError) as exc:
        raise CampaignDataError(f"Cannot read the campaign file {path.name}: {exc}") from None
    campaign = _parse(data, path)
    logger.info("Loaded campaign %r: %d missions, %d levels", campaign.title, len(campaign.missions),
                campaign.level_count)
    return campaign


def _parse(data: object, path: Path) -> Campaign:
    where = path.name
    root = _obj(data, where)
    try:
        roster = load_roster(path.parent / _text(root, "characters_file", where, _MAX_TITLE))
    except MissionDataError as exc:
        raise CampaignDataError(f"{where}: {exc}") from None
    known = {roster.professor.id, *(c.id for c in roster.specialists)}

    leads = tuple(_id_list(root, "leads", where, known, minimum=1))
    for lead in leads:
        if lead == roster.professor.id:
            raise CampaignDataError(f"{where}: the player cannot play '{lead}'")

    raw_missions = root.get("missions")
    if not isinstance(raw_missions, list) or not raw_missions:
        raise CampaignDataError(f"{where}.missions: must be a non-empty list")
    missions = tuple(_parse_mission(item, number, path, known, leads, roster)
                     for number, item in enumerate(raw_missions, start=1))
    codes = [level.code for mission in missions for level in mission.levels]
    if len(codes) != len(set(codes)):
        raise CampaignDataError(f"{where}: level codes must be unique")
    campaign = Campaign(_text(root, "title", where, _MAX_TITLE), _text(root, "tagline", where, _MAX_TEXT),
                        roster, leads, _scene(root, "opening", where), _scene(root, "ending", where), missions,
                        _scenes(root, "opening_then", where))
    _check_routes(campaign, where)
    return campaign


def _check_routes(campaign: Campaign, where: str) -> None:
    """Every "lead" in the story names a playable character, and every route still has an opening and an ending."""
    for label, scene in campaign.play_order():
        name = scene.scene_id or scene.title
        for value in (scene.lead, *(line.lead for line in scene.lines)):
            if value and value not in campaign.leads:
                raise CampaignDataError(f"{where}: scene '{name}' ({label}) is for '{value}', "
                                        f"who is not a playable character ({', '.join(campaign.leads)})")
    for lead in campaign.leads:
        for part, scene in (("opening", campaign.opening), ("ending", campaign.ending)):
            if scene is not None and scene.for_lead(lead) is None:
                raise CampaignDataError(f"{where}: the {part} has nothing to show when playing '{lead}'")


def _parse_mission(item: object, number: int, path: Path, known: set[str], leads: tuple[str, ...],
                   roster: Roster) -> MissionDef:
    where = f"{path.name}.missions[{number - 1}]"
    entry = _obj(item, where)
    team = tuple(_id_list(entry, "team", where, known, minimum=2))
    if roster.professor.id in team:
        raise CampaignDataError(f"{where}.team: the Professor is not part of the team")
    for lead in leads:
        if lead not in team:
            raise CampaignDataError(f"{where}.team: must include every playable character ('{lead}' is missing)")
    raw_levels = entry.get("levels")
    if not isinstance(raw_levels, list) or not raw_levels:
        raise CampaignDataError(f"{where}.levels: must be a non-empty list")
    levels = tuple(_parse_level(level, f"{where}.levels[{i}]", path, team, roster)
                   for i, level in enumerate(raw_levels))
    return MissionDef(number, _text(entry, "id", where, _MAX_TITLE), _text(entry, "title", where, _MAX_TITLE),
                      _text(entry, "summary", where, _MAX_TEXT), team, _scene(entry, "intro", where),
                      _scene(entry, "outro", where), _text(entry, "result", where, _MAX_TEXT), levels,
                      _scenes(entry, "intro_then", where), _scenes(entry, "outro_then", where))


def _parse_level(item: object, where: str, path: Path, team: tuple[str, ...], roster: Roster) -> LevelDef:
    entry = _obj(item, where)
    level_path = path.parent / _text(entry, "file", where, _MAX_TITLE)
    mission = _load_level_map(level_path, where)
    _check_team_can_do_it(mission, team, roster, where)
    return LevelDef(_text(entry, "code", where, 10), level_path, _scene(entry, "intro", where),
                    _scene(entry, "outro", where), _scenes(entry, "intro_then", where),
                    _scenes(entry, "outro_then", where))


def _load_level_map(level_path: Path, where: str) -> Mission:
    try:
        return load_mission(level_path)
    except MissionDataError as exc:
        raise CampaignDataError(f"{where}: {exc}") from None


def _check_team_can_do_it(mission: Mission, team: tuple[str, ...], roster: Roster, where: str) -> None:
    """A story level must be doable by the story's own team (every required skill covered)."""
    members = {c.id: c for c in roster.specialists}
    for skill in settings.SKILL_NAMES:
        if mission.required_skills.contains(skill):
            need = mission.required_skills.get(skill)
            best = max(members[character_id].skill(skill) for character_id in team)
            if best < need:
                raise CampaignDataError(f"{where}: the team's best {skill} is {best} but the level needs {need}")


# --- Small validation helpers ----------------------------------------------------------------------------
def _obj(value: object, where: str) -> dict[str, object]:
    if not isinstance(value, dict):
        raise CampaignDataError(f"{where}: must be an object")
    return value


def _text(entry: dict[str, object], key: str, where: str, limit: int) -> str:
    value = entry.get(key)
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        raise CampaignDataError(f"{where}.{key}: must be text of 1 to {limit} characters")
    return value.strip()


def _id_list(entry: dict[str, object], key: str, where: str, known: set[str], minimum: int) -> list[str]:
    value = entry.get(key)
    if not isinstance(value, list) or len(value) < minimum or not all(isinstance(v, str) for v in value):
        raise CampaignDataError(f"{where}.{key}: must be a list of at least {minimum} character ids")
    if len(set(value)) != len(value):
        raise CampaignDataError(f"{where}.{key}: has a repeated id")
    for character_id in value:
        if character_id not in known:
            raise CampaignDataError(f"{where}.{key}: unknown character '{character_id}'")
    return list(value)


def _scenes(entry: dict[str, object], key: str, where: str) -> tuple[Scene, ...]:
    """An optional list of scenes (a memory, then the return to the present, ...)."""
    raw = entry.get(key)
    if raw is None:
        return ()
    here = f"{where}.{key}"
    if not isinstance(raw, list) or not 1 <= len(raw) <= _MAX_THEN_SCENES:
        raise CampaignDataError(f"{here}: must be a list of 1 to {_MAX_THEN_SCENES} scenes")
    return tuple(_parse_scene(item, f"{here}[{index}]") for index, item in enumerate(raw))


def _scene(entry: dict[str, object], key: str, where: str) -> Scene | None:
    """An optional single scene (the ending)."""
    raw = entry.get(key)
    return None if raw is None else _parse_scene(raw, f"{where}.{key}")


def _parse_scene(raw: object, here: str) -> Scene:
    """A scene: {"title": "...", "kind": "flashback", "id": "...", "lines": ["narration", {"who": "Name", "text": "..."}]}."""
    scene = _obj(raw, here)
    raw_lines = scene.get("lines")
    if not isinstance(raw_lines, list) or not 1 <= len(raw_lines) <= _MAX_SCENE_LINES:
        raise CampaignDataError(f"{here}.lines: must be 1 to {_MAX_SCENE_LINES} lines")
    lines = []
    for index, raw_line in enumerate(raw_lines):
        if isinstance(raw_line, str):
            who, text = "", raw_line
        elif isinstance(raw_line, dict) and isinstance(raw_line.get("who"), str):
            who, text = raw_line["who"].strip(), raw_line.get("text")
        else:
            raise CampaignDataError(f"{here}.lines[{index}]: must be text or {{\"who\": ..., \"text\": ...}}")
        if not isinstance(text, str) or not text.strip() or len(text) > _MAX_TEXT:
            raise CampaignDataError(f"{here}.lines[{index}]: text must be 1 to {_MAX_TEXT} characters")
        line_lead = _lead(raw_line.get("lead") if isinstance(raw_line, dict) else None, f"{here}.lines[{index}]")
        lines.append(Line(who, text.strip(), line_lead))
    kind = scene.get("kind", "scene")
    if kind not in SCENE_KINDS:
        raise CampaignDataError(f"{here}.kind: must be one of {', '.join(SCENE_KINDS)}")
    keys = ("subtitle", "trigger", "transition_in", "transition_out")
    extras = {key: scene.get(key) for key in keys}
    label = {"id": str(scene.get("id", "")).strip(), "panel": str(scene.get("panel", "")).strip()}
    title = _text(scene, "title", here, _MAX_TITLE)
    scene_lead = _lead(scene.get("lead"), here)
    card_label = scene.get("label")
    if card_label is not None:
        if kind != "card":
            raise CampaignDataError(f"{here}.label: only a card has a frame label")
        if card_label not in CARD_LABELS:
            raise CampaignDataError(f"{here}.label: must be one of {', '.join(CARD_LABELS)}")
    if kind != "flashback":
        if any(value is not None for value in extras.values()):
            raise CampaignDataError(f"{here}: subtitle, trigger and transitions belong to a flashback only")
        return Scene(title, tuple(lines), kind, scene_id=label["id"], panel=label["panel"], lead=scene_lead,
                     label=card_label or "")
    return Scene(title, tuple(lines), "flashback", _text(scene, "subtitle", here, _MAX_TITLE),
                 _text(scene, "trigger", here, _MAX_TITLE), _text(scene, "transition_in", here, _MAX_TEXT),
                 _text(scene, "transition_out", here, _MAX_TEXT), label["id"], label["panel"], scene_lead)


def _lead(value: object, here: str) -> str:
    """An optional "lead": absent means every route. Whether it names a playable character is checked later."""
    if value is None:
        return SHARED
    if not isinstance(value, str) or not value.strip():
        raise CampaignDataError(f"{here}.lead: must be the id of a playable character")
    return value.strip()
