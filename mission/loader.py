"""Reads and validates the JSON data files: missions and the character roster.

Every problem raises MissionDataError with the file name and the exact place,
for example:
    mission1.json: connections[3].minutes: must be a number greater than 0.
A bad file never crashes the game: the menu shows the message instead.

After the shape of the file is checked, the loader proves the mission is
SOLVABLE: a route exists that visits every checkpoint and reaches the goal.

Time: O(size of the file) for reading, plus one route plan for the solvability check.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import settings
from core.errors import MissionDataError, RoutePlanError
from core.logging_config import get_logger
from ds.hash_map import HashMap
from mission.characters import Character, Roster
from mission.mission_graph import MissionGraph
from mission.models import Connection, Location, Mission
from mission.route_planner import RouteAlgorithm, RouteRequest, plan_route

logger = get_logger("loader")

_MAX_ID_LENGTH = 40
_MAX_NAME_LENGTH = 60


# --- Public API ---------------------------------------------------------------------------------
def load_mission(path: Path | str) -> Mission:
    """Read, validate and return a mission file."""
    path = Path(path)
    data = _read_json(path)
    mission = parse_mission(data, path)
    logger.info("Loaded mission %r (%d locations, %d connections) from %s", mission.title,
                len(mission.locations), len(mission.connections), path.name)
    return mission


def load_roster(path: Path | str) -> Roster:
    """Read, validate and return the character roster file."""
    path = Path(path)
    roster = parse_roster(_read_json(path), path)
    logger.info("Loaded roster: Professor + %d specialists from %s", len(roster.specialists), path.name)
    return roster


# --- Reading -----------------------------------------------------------------------------------------
def _read_json(path: Path) -> object:
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError as exc:
        raise MissionDataError(f"File not found: {path}") from exc
    except (OSError, UnicodeDecodeError) as exc:
        raise MissionDataError(f"Cannot read {path.name}: {exc}") from exc
    try:
        return json.loads(text)
    except json.JSONDecodeError as exc:
        raise MissionDataError(f"{path.name} line {exc.lineno}, column {exc.colno}: {exc.msg}.") from exc


class _Checker:
    """Small helper that reads typed values out of JSON and reports exact locations."""

    def __init__(self, source: Path | str) -> None:
        self.name = source.name if isinstance(source, Path) else str(source)

    def fail(self, where: str, message: str) -> MissionDataError:
        return MissionDataError(f"{self.name}: {where}: {message}.")

    def obj(self, value: object, where: str) -> dict[str, object]:
        if not isinstance(value, dict):
            raise self.fail(where, "must be an object { ... }")
        return value

    def array(self, value: object, where: str) -> list[object]:
        if not isinstance(value, list):
            raise self.fail(where, "must be a list [ ... ]")
        return value

    def text(self, container: dict[str, object], key: str, where: str, *, max_length: int,
             required: bool = True, default: str = "", allow_empty: bool = False) -> str:
        if key not in container:
            if required:
                raise self.fail(f"{where}.{key}", "is missing")
            return default
        value = container[key]
        if not isinstance(value, str) or (not allow_empty and not value.strip()):
            raise self.fail(f"{where}.{key}", "must be non-empty text" if not allow_empty else "must be text")
        if len(value) > max_length:
            raise self.fail(f"{where}.{key}", f"is too long (maximum {max_length} characters)")
        return value

    def integer(self, container: dict[str, object], key: str, where: str, low: int, high: int) -> int:
        if key not in container:
            raise self.fail(f"{where}.{key}", "is missing")
        value = container[key]
        if isinstance(value, bool) or not isinstance(value, int):
            raise self.fail(f"{where}.{key}", "must be a whole number")
        if not low <= value <= high:
            raise self.fail(f"{where}.{key}", f"must be between {low} and {high}")
        return value

    def number(self, value: object, where: str, *, positive: bool = False) -> float:
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
            raise self.fail(where, "must be a number")
        if positive and value <= 0:
            raise self.fail(where, "must be a number greater than 0")
        return float(value)

    def identifier(self, container: dict[str, object], key: str, where: str) -> str:
        return self.text(container, key, where, max_length=_MAX_ID_LENGTH)


# --- Mission -------------------------------------------------------------------------------------------
def parse_mission(data: object, source: Path | str = "<memory>") -> Mission:
    """Turn already-parsed JSON into a validated Mission. Raises MissionDataError."""
    check = _Checker(source)
    root = check.obj(data, "mission")
    _warn_unknown_keys(check, root, "mission", {
        "id", "title", "briefing", "team_size", "start", "goal", "checkpoints",
        "checkpoint_order", "required_skills", "locations", "connections", "difficulty", "on_arrive"})

    mission_id = check.identifier(root, "id", "mission")
    title = check.text(root, "title", "mission", max_length=_MAX_NAME_LENGTH)
    briefing = check.text(root, "briefing", "mission", max_length=settings.MISSION_MAX_TEXT_LENGTH)
    team_size = check.integer(root, "team_size", "mission", settings.TEAM_SIZE_MIN, settings.TEAM_SIZE_MAX)
    order = check.text(root, "checkpoint_order", "mission", max_length=10, required=False,
                       default=settings.CHECKPOINT_ORDER_ANY)
    if order not in (settings.CHECKPOINT_ORDER_ANY, settings.CHECKPOINT_ORDER_FIXED):
        raise check.fail("mission.checkpoint_order",
                         f"must be '{settings.CHECKPOINT_ORDER_ANY}' or '{settings.CHECKPOINT_ORDER_FIXED}'")

    difficulty = _parse_difficulty(check, root)

    locations = _parse_locations(check, root)
    ids = [location.id for location in locations]
    id_set = set(ids)

    start = check.identifier(root, "start", "mission")
    goal = check.identifier(root, "goal", "mission")
    for key, value in (("start", start), ("goal", goal)):
        if value not in id_set:
            raise check.fail(f"mission.{key}", f"names an unknown location '{value}'")
    if start == goal:
        raise check.fail("mission.goal", "must be different from the start")

    checkpoints = _parse_checkpoints(check, root, id_set, start, goal)
    required = _parse_required_skills(check, root)
    connections = _parse_connections(check, root, id_set)
    on_arrive = _parse_on_arrive(check, root, id_set)

    mission = Mission(mission_id, title, briefing, team_size, start, goal, tuple(checkpoints), order,
                      required, tuple(locations), tuple(connections), source, difficulty, on_arrive)
    _check_solvable(check, mission)
    return mission


_MAX_ARRIVAL_LINES = 6
_MAX_ARRIVAL_LINE_LENGTH = 300


def _parse_on_arrive(check: _Checker, root: dict[str, object],
                     ids: set[str]) -> tuple[tuple[str, tuple[str, ...]], ...]:
    """The optional "on_arrive": {room id: [story lines]}. Story lines are plain text shown once per room."""
    raw = root.get("on_arrive")
    if raw is None:
        return ()
    if not isinstance(raw, dict):
        raise check.fail("mission.on_arrive", "must be an object of room id -> list of text lines")
    parsed = []
    for room, lines in raw.items():
        if room not in ids:
            raise check.fail("mission.on_arrive", f"names an unknown location '{room}'")
        if (not isinstance(lines, list) or not 1 <= len(lines) <= _MAX_ARRIVAL_LINES
                or not all(isinstance(line, str) and 0 < len(line.strip()) <= _MAX_ARRIVAL_LINE_LENGTH for line in lines)):
            raise check.fail(f"mission.on_arrive.{room}",
                             f"must be 1 to {_MAX_ARRIVAL_LINES} text lines of at most {_MAX_ARRIVAL_LINE_LENGTH} characters")
        parsed.append((room, tuple(line.strip() for line in lines)))
    return tuple(parsed)


def _parse_difficulty(check: _Checker, root: dict[str, object]) -> str:
    """The optional "difficulty" (Easy, Medium or Hard; case does not matter)."""
    text = check.text(root, "difficulty", "mission", max_length=20, required=False,
                      default=settings.MISSION_DEFAULT_DIFFICULTY)
    for allowed in settings.MISSION_DIFFICULTIES:
        if text.strip().lower() == allowed.lower():
            return allowed
    if text == settings.MISSION_DEFAULT_DIFFICULTY:
        return text
    raise check.fail("mission.difficulty", "must be " + ", ".join(f"'{d}'" for d in settings.MISSION_DIFFICULTIES))


def _warn_unknown_keys(check: _Checker, container: dict[str, object], where: str, known: set[str]) -> None:
    for key in container:
        if key not in known:
            logger.warning("%s: %s.%s is not a known setting and is ignored.", check.name, where, key)


def _parse_locations(check: _Checker, root: dict[str, object]) -> list[Location]:
    if "locations" not in root:
        raise check.fail("mission.locations", "is missing")
    raw = check.array(root["locations"], "mission.locations")
    if len(raw) < 2:
        raise check.fail("mission.locations", "needs at least 2 locations")
    if len(raw) > settings.MISSION_MAX_LOCATIONS:
        raise check.fail("mission.locations", f"has too many entries (maximum {settings.MISSION_MAX_LOCATIONS})")

    locations: list[Location] = []
    seen: set[str] = set()
    with_positions = 0
    for index, item in enumerate(raw):
        where = f"locations[{index}]"
        entry = check.obj(item, where)
        location_id = check.identifier(entry, "id", where)
        if location_id in seen:
            raise check.fail(f"{where}.id", f"'{location_id}' is used twice")
        seen.add(location_id)
        name = check.text(entry, "name", where, max_length=_MAX_NAME_LENGTH)
        description = check.text(entry, "description", where, max_length=settings.MISSION_MAX_TEXT_LENGTH,
                                 required=False, allow_empty=True)
        has_axes = [axis in entry for axis in ("x", "y", "z")]
        position = None
        if any(has_axes):
            if not all(has_axes):
                raise check.fail(where, "gives only some of x, y and z")
            position = tuple(check.number(entry[axis], f"{where}.{axis}") for axis in ("x", "y", "z"))
            with_positions += 1
        locations.append(Location(location_id, name, description, position))
    if with_positions not in (0, len(locations)):
        raise check.fail("mission.locations", "either every location has x, y, z or none does")
    return locations


def _parse_checkpoints(check: _Checker, root: dict[str, object], id_set: set[str],
                       start: str, goal: str) -> list[str]:
    raw = check.array(root.get("checkpoints", []), "mission.checkpoints")
    if len(raw) > settings.MISSION_MAX_CHECKPOINTS:
        raise check.fail("mission.checkpoints", f"has too many entries (maximum {settings.MISSION_MAX_CHECKPOINTS})")
    checkpoints: list[str] = []
    for index, item in enumerate(raw):
        where = f"mission.checkpoints[{index}]"
        if not isinstance(item, str):
            raise check.fail(where, "must be a location id (text)")
        if item not in id_set:
            raise check.fail(where, f"names an unknown location '{item}'")
        if item in (start, goal):
            raise check.fail(where, "cannot be the start or the goal")
        if item in checkpoints:
            raise check.fail(where, f"'{item}' is listed twice")
        checkpoints.append(item)
    return checkpoints


def _parse_required_skills(check: _Checker, root: dict[str, object]) -> HashMap[str, int]:
    if "required_skills" not in root:
        raise check.fail("mission.required_skills", "is missing")
    raw = check.obj(root["required_skills"], "mission.required_skills")
    skills: HashMap[str, int] = HashMap()
    for name, value in raw.items():
        where = f"mission.required_skills.{name}"
        if name not in settings.SKILL_NAMES:
            raise check.fail(where, f"is not a known skill (use {', '.join(settings.SKILL_NAMES)})")
        if isinstance(value, bool) or not isinstance(value, int) or not settings.SKILL_MIN <= value <= settings.SKILL_MAX:
            raise check.fail(where, f"must be a whole number from {settings.SKILL_MIN} to {settings.SKILL_MAX}")
        skills.put(name, value)
    if len(skills) == 0:
        raise check.fail("mission.required_skills", "must list at least one skill")
    return skills


def _parse_connections(check: _Checker, root: dict[str, object], id_set: set[str]) -> list[Connection]:
    if "connections" not in root:
        raise check.fail("mission.connections", "is missing")
    raw = check.array(root["connections"], "mission.connections")
    connections: list[Connection] = []
    taken: HashMap[str, bool] = HashMap()  # "a>b" for every directed step already defined
    for index, item in enumerate(raw):
        where = f"connections[{index}]"
        entry = check.obj(item, where)
        a = check.identifier(entry, "from", where)
        b = check.identifier(entry, "to", where)
        for key, value in (("from", a), ("to", b)):
            if value not in id_set:
                raise check.fail(f"{where}.{key}", f"names an unknown location '{value}'")
        if a == b:
            raise check.fail(where, "a location cannot connect to itself")
        if "minutes" not in entry:
            raise check.fail(f"{where}.minutes", "is missing")
        minutes = check.number(entry["minutes"], f"{where}.minutes", positive=True)
        two_way = entry.get("bidirectional", True)
        if not isinstance(two_way, bool):
            raise check.fail(f"{where}.bidirectional", "must be true or false")
        steps = [f"{a}>{b}"] + ([f"{b}>{a}"] if two_way else [])
        for step in steps:
            if taken.contains(step):
                raise check.fail(where, f"duplicates an earlier connection between '{a}' and '{b}'")
            taken.put(step, True)
        connections.append(Connection(a, b, minutes, two_way))
    return connections


def _check_solvable(check: _Checker, mission: Mission) -> None:
    """Prove a route exists that visits every checkpoint and reaches the goal."""
    graph = MissionGraph(mission)
    request = RouteRequest(mission.start, mission.goal, mission.checkpoints, mission.checkpoint_order, mission.before)
    try:
        plan = plan_route(graph, request, RouteAlgorithm.DIJKSTRA)
    except RoutePlanError as exc:  # pragma: no cover - the checks above already catch these
        raise check.fail("mission", str(exc).rstrip(".")) from exc
    if not plan.found:
        raise check.fail("mission", f"is not solvable. {plan.reason.rstrip('.')}")


# --- Roster ---------------------------------------------------------------------------------------------
def parse_roster(data: object, source: Path | str = "<memory>") -> Roster:
    """Turn already-parsed JSON into a validated Roster. Raises MissionDataError."""
    check = _Checker(source)
    root = check.obj(data, "roster")
    if "professor" not in root:
        raise check.fail("roster.professor", "is missing")
    if "specialists" not in root:
        raise check.fail("roster.specialists", "is missing")

    seen: set[str] = set()
    professor = _parse_character(check, root["professor"], "professor", seen)
    raw = check.array(root["specialists"], "specialists")
    if len(raw) < settings.TEAM_SIZE_MAX:
        raise check.fail("specialists", f"needs at least {settings.TEAM_SIZE_MAX} specialists to choose from")
    specialists = tuple(_parse_character(check, item, f"specialists[{i}]", seen) for i, item in enumerate(raw))
    return Roster(professor, specialists)


def _parse_character(check: _Checker, item: object, where: str, seen: set[str]) -> Character:
    entry = check.obj(item, where)
    character_id = check.identifier(entry, "id", where)
    if character_id in seen:
        raise check.fail(f"{where}.id", f"'{character_id}' is used twice")
    seen.add(character_id)
    name = check.text(entry, "name", where, max_length=_MAX_NAME_LENGTH)
    role = check.text(entry, "role", where, max_length=_MAX_NAME_LENGTH)
    bio = check.text(entry, "bio", where, max_length=settings.MISSION_MAX_TEXT_LENGTH, required=False,
                     allow_empty=True)

    if "skills" not in entry:
        raise check.fail(f"{where}.skills", "is missing")
    raw_skills = check.obj(entry["skills"], f"{where}.skills")
    skills: HashMap[str, int] = HashMap()
    for skill_name, value in raw_skills.items():
        here = f"{where}.skills.{skill_name}"
        if skill_name not in settings.SKILL_NAMES:
            raise check.fail(here, f"is not a known skill (use {', '.join(settings.SKILL_NAMES)})")
        if isinstance(value, bool) or not isinstance(value, int) or not settings.SKILL_MIN <= value <= settings.SKILL_MAX:
            raise check.fail(here, f"must be a whole number from {settings.SKILL_MIN} to {settings.SKILL_MAX}")
        skills.put(skill_name, value)
    for required_name in settings.SKILL_NAMES:
        if not skills.contains(required_name):
            raise check.fail(f"{where}.skills.{required_name}", "is missing")
    return Character(character_id, name, role, bio, skills)
