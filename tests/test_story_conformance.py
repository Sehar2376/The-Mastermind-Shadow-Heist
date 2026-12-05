"""The story document is the reference: these tests check that the data of the game follows its reveal rules,
its names, its recording and its ending, so a later edit cannot quietly break the mystery."""

import json
import re

import pytest

import settings
from core.errors import PuzzleDataError
from puzzles import build_puzzle

STORY = settings.STORY_DIR
LEVEL_CODES = ["1.1", "1.2", "1.3", "2.1", "2.2", "2.3", "3.1", "3.2", "3.3"]


def load(name: str):
    return json.loads((STORY / name).read_text(encoding="utf-8"))


def strings(value):
    """Every text in a JSON value."""
    if isinstance(value, dict):
        for item in value.values():
            yield from strings(item)
    elif isinstance(value, list):
        for item in value:
            yield from strings(item)
    elif isinstance(value, str):
        yield value


def level_file(code: str) -> str:
    return f"level_{code.replace('.', '_')}.json"


def campaign_parts():
    campaign = load("campaign.json")
    missions = campaign["missions"]
    return campaign, missions


def texts_before_the_recording() -> list[str]:
    """Everything the player can read before the Level 3.2 recording plays."""
    campaign, missions = campaign_parts()
    out = list(strings(campaign["opening"])) + list(strings(missions[0])) + list(strings(missions[1]))
    out += list(strings(missions[2]["intro"])) + list(strings(missions[2]["intro_then"]))
    out += list(strings(missions[2]["levels"][0]))  # level 3.1 cutscenes
    for code in LEVEL_CODES[:7]:  # 1.1 to 3.1
        out += list(strings(load(level_file(code))))
        out += list(strings(load("puzzles.json")["levels"][code]))
    out += [bio for bio in strings({k: v for k, v in load("characters.json").items() if k != "professor"})]
    out += [load("characters.json")["professor"]["bio"], load("characters.json")["professor"]["role"]]
    return out


def test_the_name_voss_is_not_shown_before_the_recording() -> None:
    for text in texts_before_the_recording():
        assert "voss" not in text.lower() and "alexander" not in text.lower(), text[:80]


def test_the_professor_is_never_labelled_with_a_name() -> None:
    every = [t for name in ("campaign.json", "characters.json", "puzzles.json") for t in strings(load(name))]
    every += [t for code in LEVEL_CODES for t in strings(load(level_file(code)))]
    assert not [t for t in every if "Professor Voss" in t or "Professor Alexander" in t]


def test_sophia_and_daniel_do_not_appear_before_their_missions() -> None:
    _, missions = campaign_parts()
    before_sophia = list(strings(missions[0])) + [t for c in ("1.1", "1.2", "1.3") for t in strings(load(level_file(c)))]
    before_sophia += [t for c in ("1.1", "1.2", "1.3") for t in strings(load("puzzles.json")["levels"][c])]
    assert not [t for t in before_sophia if "sophia" in t.lower() or "daniel" in t.lower()]
    before_daniel = list(strings(missions[1])) + [t for c in ("2.1", "2.2", "2.3") for t in strings(load(level_file(c)))]
    before_daniel += [t for c in ("2.1", "2.2", "2.3") for t in strings(load("puzzles.json")["levels"][c])]
    assert not [t for t in before_daniel if "daniel" in t.lower()]
    assert missions[0]["team"] == ["emma", "ryan"] and missions[1]["team"] == ["emma", "ryan", "sophia"]
    assert missions[2]["team"] == ["emma", "ryan", "sophia", "daniel"]


def test_the_signature_phrase_is_the_professors_and_never_in_the_recording_or_the_files() -> None:
    _, missions = campaign_parts()
    recording = " ".join(strings(missions[2]["levels"][1]["outro"])).lower()
    assert "take your time" not in recording and "little phrase" in recording
    files = " ".join(strings(load(level_file("3.2")))).lower() + " ".join(strings(load("puzzles.json")["levels"]["3.2"])).lower()
    assert "take your time" not in files
    assert "take your time" in " ".join(strings(missions[0]["levels"][0]["outro_then"])).lower()  # first heard in the memories
    assert "take your time" in " ".join(strings(missions[2]["levels"][2]["outro"])).lower()


RECORDING_POINTS = {
    "1 Voss's full name": "dr. alexander voss",
    "2 who he was before": "kindest man",
    "3 why the serum was developed": "memories back",
    "4 what the experiments intended": "aerosol",
    "5 effect on memory and behaviour": "written to",
    "6 stable and unstable": "hollowing",
    "7 how it led to Hollow Syndrome": "lowfield",
    "8 how he became obsessed": "eleven days",
    "9 how the team tried to stop him": "voted",
    "10 why the sample had to be hidden": "incinerator",
    "11 how it was hidden": "vault zero",
    "12 why she meant to destroy it": "burn it",
    "13 why she died first": "footsteps",
    "14 how Voss killed the others": "killed them",
    "15 why Voss never found it": "four locks",
    "16 why it is still in Erebos": "somewhere inside erebos",
    "his appearance": "silver",
    "his habit": "two fingers",
}


@pytest.mark.parametrize("point", list(RECORDING_POINTS))
def test_the_recording_covers_every_required_point(point: str) -> None:
    _, missions = campaign_parts()
    recording = " ".join(strings(missions[2]["levels"][1]["outro"])).lower()
    assert RECORDING_POINTS[point] in recording


def test_the_recording_never_says_the_professor_is_voss() -> None:
    _, missions = campaign_parts()
    recording = " ".join(strings(missions[2]["levels"][1]["outro"])).lower()
    quoted = " ".join(line["text"].lower() for line in missions[2]["levels"][1]["outro"]["lines"]
                      if isinstance(line, dict) and line.get("who") == "Dr. Rourke")
    assert "professor" not in quoted and "the radio" not in quoted


def test_passwords_are_hollow_lazarus_remember_and_not_professor() -> None:
    puzzles = load("puzzles.json")["levels"]
    answers = {}
    for code, level in puzzles.items():
        for spec in level["puzzles"]:
            if spec["kind"] == "password":
                answers[spec["id"]] = build_puzzle(spec).solution()
    assert answers["p22_terminal"] == "remember" and answers["p33_password"] == "hollow lazarus remember"
    assert answers["p11_records"] == "hollow" and answers["p13_archive"] == "lazarus"
    assert not any("professor" in value for value in answers.values())


def test_no_second_hale() -> None:
    """Captain Marcus Hale is Sophia's partner; nobody else is called Hale."""
    every = [t for name in ("campaign.json", "puzzles.json") for t in strings(load(name))]
    every += [t for code in LEVEL_CODES for t in strings(load(level_file(code)))]
    assert not [t for t in every if "Dr. Hale" in t or "Mara Hale" in t]


def test_the_ending_screen_lines_are_exactly_the_ones_in_the_story() -> None:
    campaign, _ = campaign_parts()
    lines = campaign["ending"]["lines"]
    assert lines[:6] == ["PROJECT EREBOS", "MISSION SUCCESSFUL", "Original Formula Recovered", "Four Subjects Eliminated",
                         "Global Deployment Authorized", "HUMANITY HAS FALLEN."]
    assert lines[6] == {"who": "Voss", "text": "Let the new world begin."}


def test_the_confrontation_names_the_professor_only_at_the_end() -> None:
    _, missions = campaign_parts()
    arrival = missions[2]["levels"][2]["outro"]["lines"]
    spoken = [line for line in arrival if isinstance(line, dict)]
    first_voss = next(i for i, line in enumerate(spoken) if line["who"] == "Voss")
    assert any("Professor?" == line["text"] for line in spoken[:first_voss + 3])
    assert any("Alexander Voss" in line["text"] and "I answer to that" in line["text"] for line in spoken)


# ----- lockout consequences ------------------------------------------------------------------------------------
def test_a_bad_lockout_list_is_rejected() -> None:
    for bad in ("text", [], ["x"] * 7, [""], [5]):
        with pytest.raises(PuzzleDataError, match="lockout"):
            build_puzzle({"kind": "keypad", "id": "k", "title": "K", "code": "123", "lockout": bad})


def test_the_security_room_puzzles_release_the_containment_ring_on_a_lockout() -> None:
    for spec in load("puzzles.json")["levels"]["1.2"]["puzzles"]:
        assert "RELEASE CONTAINMENT RING" in " ".join(spec["lockout"]), spec["id"]


def test_every_lockout_text_is_a_short_scene() -> None:
    count = 0
    for level in load("puzzles.json")["levels"].values():
        for spec in level["puzzles"]:
            for line in spec.get("lockout", []):
                count += 1
                assert 20 < len(line) <= 400 and line.isascii()
    assert count >= 8


def test_a_lockout_shows_the_building_reacting_on_the_puzzle_screen() -> None:
    from tests.test_puzzle_screen import go, level_game, open_puzzle
    from ui.text_ui import render_state
    manager, ui = level_game("1.2", required=True)
    go(ui, "junction box")
    state = open_puzzle(manager, ui)
    for _ in range(3):
        ui.handle_command("red:b blue:a green:c yellow:d")
    screen = " ".join(render_state(state, compact=True).split())
    assert "TAMPER DETECTED - RELEASE CONTAINMENT RING" in screen and "LOCKED OUT" in screen
    ui.handle_command("reset")
    assert state.story_lines == []  # the consequence is told once, not on every screen
