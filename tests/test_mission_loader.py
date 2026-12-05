"""Tests for reading and validating mission and roster files."""

import copy
import json

import pytest

import settings
from core.errors import MissionDataError
from mission.loader import load_mission, load_roster, parse_mission, parse_roster
from tests.mission_helpers import base_data, base_mission, bundled_mission_paths


@pytest.mark.parametrize("path", bundled_mission_paths(), ids=lambda p: p.name)
def test_bundled_missions_load(path) -> None:
    mission = load_mission(path)
    assert settings.TEAM_SIZE_MIN <= mission.team_size <= settings.TEAM_SIZE_MAX
    assert mission.start != mission.goal and len(mission.locations) >= 2


def test_there_are_three_missions() -> None:
    assert len(bundled_mission_paths()) == 3


def test_valid_base_mission_values() -> None:
    mission = parse_mission(base_data(), "t.json")
    assert mission.title == "Test Mission" and mission.checkpoint_order == "any"
    assert mission.required_skills.get("logic") == 5
    assert mission.get_location("b").position == (2.0, 0.0, 0.0)
    assert mission.name_of("zzz") == "zzz"
    with pytest.raises(KeyError):
        mission.get_location("zzz")


def edit(change):
    data = copy.deepcopy(base_data())
    change(data)
    return data


BAD_MISSIONS = [
    ("not an object", lambda d: None, "mission: must be an object"),
    ("missing id", lambda d: d.pop("id"), "mission.id: is missing"),
    ("empty title", lambda d: d.update(title="  "), "mission.title"),
    ("title not text", lambda d: d.update(title=5), "mission.title"),
    ("briefing too long", lambda d: d.update(briefing="x" * 601), "too long"),
    ("team size too small", lambda d: d.update(team_size=1), "between 2 and 3"),
    ("team size too big", lambda d: d.update(team_size=4), "between 2 and 3"),
    ("team size is a bool", lambda d: d.update(team_size=True), "whole number"),
    ("team size is a float", lambda d: d.update(team_size=2.5), "whole number"),
    ("bad order name", lambda d: d.update(checkpoint_order="random"), "'any' or 'fixed'"),
    ("start unknown", lambda d: d.update(start="zzz"), "unknown location 'zzz'"),
    ("goal unknown", lambda d: d.update(goal="zzz"), "mission.goal"),
    ("start equals goal", lambda d: d.update(goal="a"), "different from the start"),
    ("checkpoint unknown", lambda d: d.update(checkpoints=["zzz"]), "checkpoints[0]"),
    ("checkpoint is start", lambda d: d.update(checkpoints=["a"]), "cannot be the start or the goal"),
    ("checkpoint is goal", lambda d: d.update(checkpoints=["e"]), "cannot be the start or the goal"),
    ("checkpoint twice", lambda d: d.update(checkpoints=["b", "b"]), "listed twice"),
    ("checkpoint not text", lambda d: d.update(checkpoints=[3]), "location id"),
    ("checkpoints not a list", lambda d: d.update(checkpoints="b"), "must be a list"),
    ("too many checkpoints", lambda d: d.update(checkpoints=list("bcd") * 3), "too many entries"),
    ("no required skills", lambda d: d.update(required_skills={}), "at least one skill"),
    ("unknown skill", lambda d: d.update(required_skills={"charm": 5}), "not a known skill"),
    ("skill too high", lambda d: d.update(required_skills={"logic": 11}), "from 1 to 10"),
    ("skill is a bool", lambda d: d.update(required_skills={"logic": True}), "from 1 to 10"),
    ("locations missing", lambda d: d.pop("locations"), "mission.locations: is missing"),
    ("one location", lambda d: d.update(locations=d["locations"][:1]), "at least 2"),
    ("duplicate location id", lambda d: d["locations"][1].update(id="a"), "used twice"),
    ("location without name", lambda d: d["locations"][0].pop("name"), "locations[0].name"),
    ("partial position", lambda d: d["locations"][0].pop("z"), "only some of x, y and z"),
    ("positions on some only", lambda d: [d["locations"][0].pop(k) for k in "xyz"], "every location has x, y, z or none"),
    ("position not a number", lambda d: d["locations"][0].update(x="far"), "locations[0].x"),
    ("position is infinite", lambda d: d["locations"][0].update(x=1e999), "locations[0].x"),
    ("connections missing", lambda d: d.pop("connections"), "mission.connections: is missing"),
    ("connection to unknown", lambda d: d["connections"][0].update(to="zzz"), "connections[0].to"),
    ("connection from unknown", lambda d: d["connections"][0].update({"from": "zzz"}), "connections[0].from"),
    ("self loop", lambda d: d["connections"][0].update(to="a"), "cannot connect to itself"),
    ("minutes missing", lambda d: d["connections"][0].pop("minutes"), "connections[0].minutes: is missing"),
    ("minutes zero", lambda d: d["connections"][0].update(minutes=0), "greater than 0"),
    ("minutes negative", lambda d: d["connections"][0].update(minutes=-3), "greater than 0"),
    ("minutes is a bool", lambda d: d["connections"][0].update(minutes=True), "must be a number"),
    ("minutes is text", lambda d: d["connections"][0].update(minutes="3"), "must be a number"),
    ("bidirectional not bool", lambda d: d["connections"][0].update(bidirectional="yes"), "true or false"),
    ("duplicate connection", lambda d: d["connections"].append({"from": "b", "to": "a", "minutes": 1}), "duplicates"),
    ("goal cut off", lambda d: d["connections"].pop(4), "not solvable"),
    ("checkpoint cut off", lambda d: (d["locations"].append({"id": "f", "name": "F", "x": 9, "y": 9, "z": 0}),
                                      d["checkpoints"].append("f")), "not solvable"),
]


@pytest.mark.parametrize("label, change, message", BAD_MISSIONS, ids=[b[0] for b in BAD_MISSIONS])
def test_bad_missions_are_rejected_with_a_clear_message(label, change, message) -> None:
    data = edit(change)
    if label == "not an object":
        data = ["nope"]
    with pytest.raises(MissionDataError) as error:
        parse_mission(data, "test.json")
    assert message in str(error.value) and "test.json" in str(error.value)


def test_fixed_order_that_the_one_way_roads_make_impossible() -> None:
    data = base_data()
    data["checkpoints"] = ["b"]
    data["checkpoint_order"] = "fixed"
    data["connections"] = [{"from": "a", "to": "e", "minutes": 5},          # reach the goal directly
                           {"from": "b", "to": "a", "minutes": 1, "bidirectional": False},  # b is a dead end behind
                           {"from": "c", "to": "d", "minutes": 1}]
    with pytest.raises(MissionDataError, match="not solvable"):
        parse_mission(data, "t.json")


def test_unknown_keys_are_ignored_not_fatal() -> None:
    data = base_data()
    data["music"] = "loud"
    assert parse_mission(data, "t.json").id == "test"


def test_file_errors(tmp_path) -> None:
    with pytest.raises(MissionDataError, match="not found"):
        load_mission(tmp_path / "missing.json")
    bad = tmp_path / "bad.json"
    bad.write_text('{\n  "id": "x",\n  "title": }\n', encoding="utf-8")
    with pytest.raises(MissionDataError, match=r"bad.json line 3, column 12"):
        load_mission(bad)
    binary = tmp_path / "binary.json"
    binary.write_bytes(b"\xff\xfe\x00\x80")
    with pytest.raises(MissionDataError):
        load_mission(binary)


def test_load_mission_from_a_file(tmp_path) -> None:
    path = tmp_path / "ok.json"
    path.write_text(json.dumps(base_data()), encoding="utf-8")
    assert load_mission(path).title == "Test Mission"


# --- Roster ----------------------------------------------------------------------------------------
def roster_data() -> dict:
    return json.loads(settings.CHARACTERS_FILE.read_text(encoding="utf-8"))


def test_bundled_roster_loads() -> None:
    roster = load_roster(settings.CHARACTERS_FILE)
    assert roster.professor.id == "professor" and len(roster.specialists) == 4
    assert [c.name for c in roster.specialists] == ["Alex", "Sarah", "Daniel", "Nina"]
    for person in (roster.professor, *roster.specialists):
        assert all(settings.SKILL_MIN <= person.skill(s) <= settings.SKILL_MAX for s in settings.SKILL_NAMES)


def test_character_helpers() -> None:
    roster = load_roster(settings.CHARACTERS_FILE)
    alex = roster.specialist("alex")
    assert alex.skill("technology") == 9 and alex.skill("charm") == 0
    assert alex.best_skill() == "technology" and alex.total_skill() == 24
    with pytest.raises(KeyError):
        roster.specialist("nobody")


BAD_ROSTERS = [
    ("professor missing", lambda d: d.pop("professor"), "roster.professor: is missing"),
    ("specialists missing", lambda d: d.pop("specialists"), "roster.specialists: is missing"),
    ("too few specialists", lambda d: d.update(specialists=d["specialists"][:2]), "at least 3"),
    ("duplicate id", lambda d: d["specialists"][1].update(id="alex"), "used twice"),
    ("professor id reused", lambda d: d["specialists"][0].update(id="professor"), "used twice"),
    ("missing skill", lambda d: d["specialists"][0]["skills"].pop("logic"), "skills.logic: is missing"),
    ("unknown skill", lambda d: d["specialists"][0]["skills"].update(charm=5), "not a known skill"),
    ("skill zero", lambda d: d["specialists"][0]["skills"].update(logic=0), "from 1 to 10"),
    ("skill eleven", lambda d: d["specialists"][0]["skills"].update(logic=11), "from 1 to 10"),
    ("skill bool", lambda d: d["specialists"][0]["skills"].update(logic=True), "from 1 to 10"),
    ("skills missing", lambda d: d["specialists"][0].pop("skills"), "skills: is missing"),
    ("no name", lambda d: d["specialists"][0].pop("name"), "specialists[0].name"),
    ("no role", lambda d: d["specialists"][0].pop("role"), "specialists[0].role"),
]


@pytest.mark.parametrize("label, change, message", BAD_ROSTERS, ids=[b[0] for b in BAD_ROSTERS])
def test_bad_rosters_are_rejected(label, change, message) -> None:
    data = roster_data()
    change(data)
    with pytest.raises(MissionDataError) as error:
        parse_roster(data, "characters.json")
    assert message in str(error.value)


def test_roster_root_must_be_an_object() -> None:
    with pytest.raises(MissionDataError):
        parse_roster([], "characters.json")


# --- difficulty and the plain-language objective (added with the UX pass) -----------------------------
def test_the_bundled_missions_have_a_difficulty() -> None:
    levels = {path.name: load_mission(path).difficulty for path in bundled_mission_paths()}
    assert levels == {"mission1.json": "Easy", "mission2.json": "Medium", "mission3.json": "Hard"}


def test_a_mission_without_difficulty_still_loads() -> None:
    assert base_mission().difficulty == settings.MISSION_DEFAULT_DIFFICULTY


@pytest.mark.parametrize("typed, expected", [("easy", "Easy"), ("HARD", "Hard"), ("Medium", "Medium")])
def test_difficulty_is_case_insensitive(typed, expected) -> None:
    assert base_mission(difficulty=typed).difficulty == expected


@pytest.mark.parametrize("bad", ["", "impossible", 3, ["Easy"]])
def test_a_bad_difficulty_is_explained(bad) -> None:
    with pytest.raises(MissionDataError, match="mission.difficulty"):
        base_mission(difficulty=bad)


def test_objective_sentences_read_naturally() -> None:
    sentences = {path.name: load_mission(path).objective_text() for path in bundled_mission_paths()}
    assert sentences["mission1.json"] == "Visit Prototype Lab, then reach The Vault."
    assert sentences["mission2.json"] == "Visit Control Room and Ballroom in that order, then reach Rooftop."
    assert "in any order, then reach Command Centre." in sentences["mission3.json"]
    assert base_mission().objective_text() == "Travel from A to E."
