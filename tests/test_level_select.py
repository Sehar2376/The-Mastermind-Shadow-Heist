"""Tests for the TESTING / developer Level Selection and for the campaign save it must never disturb."""

import json
import re

import pytest

import settings
from core.bootstrap import new_state_manager
from core.events import Action
from core.extra_states import LevelSelectState, TestLevelDoneState, begin_test_level
from core.state_manager import StateId
from core.states import DataPaths, HeadquartersState, MissionBriefingState, RoutePlanningState
from core.story_states import CutsceneState
from persistence.campaign_save import CampaignSave, SavedProgress
from persistence.profile import PlayerProfile
from story.campaign import load_campaign
from story.session import CampaignSession
from ui.demo import DemoPlayer
from ui.text_ui import TextUI, render_state

PATHS = DataPaths(settings.DEFAULT_MISSION_PATH, settings.CHARACTERS_FILE)
CODES = ["1.1", "1.2", "1.3", "2.1", "2.2", "2.3", "3.1", "3.2", "3.3"]


def game(save=None):
    manager = new_state_manager(profile=PlayerProfile(), campaign=load_campaign(), puzzles_required=True,
                                campaign_save=save or CampaignSave())
    out: list[str] = []
    return manager, TextUI(manager, input_fn=lambda p: "", output_fn=out.append)


def skip(manager, ui):
    while isinstance(manager.current, CutsceneState):
        ui.handle_command("")


def play_level(manager, ui, limit=600):
    """Let the demo player finish the level in front of it, stopping when the story would continue."""
    player = DemoPlayer()
    for _ in range(limit):
        state = manager.current
        if isinstance(state, (TestLevelDoneState, LevelSelectState, HeadquartersState)):
            return state
        ui.handle_command(player.next_command(state) or "quit")
    raise AssertionError("the level did not finish")


def open_level_select(manager, ui):
    ui_entries = [o.label for o in manager.current.options]
    index = next(i for i, label in enumerate(ui_entries, 1) if label.startswith("Level Select"))
    ui.handle_command(str(index))
    assert isinstance(manager.current, LevelSelectState)
    return manager.current


def at_menu():
    manager, ui = game()
    skip(manager, ui)
    return manager, ui


# ---- the screen -------------------------------------------------------------------------------------------------------
def test_the_menu_labels_level_select_as_a_testing_feature():
    manager2, ui2 = game()
    while not isinstance(manager2.current, HeadquartersState):
        ui2.handle_command("")
    assert any("TESTING" in o.label and o.label.startswith("Level Select") for o in manager2.current.options)
    assert manager2.current.options[-1].label == settings.TEXT_MENU_EXIT                # Exit stays last


def test_the_screen_lists_every_mission_and_level_from_the_data():
    manager, ui = game()
    while not isinstance(manager.current, HeadquartersState):
        ui.handle_command("")
    select = open_level_select(manager, ui)
    assert [e.code for e in select.entries] == list(load_campaign().level_codes()) == CODES
    screen = render_state(select, compact=True)
    for number, title in ((1, "The Forgotten Facility"), (2, "The Hidden Identity"), (3, "The Truth Behind Erebos")):
        assert f"MISSION {number} - {title}" in screen
    for code in CODES:
        assert f"Level {code}" in screen
    assert "TESTING MODE" in screen and "NOT changed" in screen
    assert max(len(line) for line in screen.splitlines()) <= settings.TEXT_UI_WIDTH


def test_the_story_less_classic_game_has_no_level_select():
    manager = new_state_manager(profile=PlayerProfile())
    labels = [o.label for o in manager.current.options] if hasattr(manager.current, "options") else []
    assert not any("Level Select" in l for l in labels)


# ---- direct access ------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("code", CODES)
def test_every_level_can_be_started_directly_with_its_own_scene_team_objectives_and_puzzles(code):
    manager, ui = game()
    begin_test_level(manager, PATHS, "emma", code)
    manager.apply_pending()
    seen = []
    while isinstance(manager.current, CutsceneState):
        seen.append(manager.current.scene)
        ui.handle_command("")
    briefing = manager.current
    assert isinstance(briefing, MissionBriefingState)
    assert manager.session.test_mode and manager.session.level_code == code
    mission = manager.campaign.find_level(code)[0]
    assert {c.id for c in briefing.selection.team} == set(mission.team) and "emma" in {c.id for c in briefing.selection.team}
    assert briefing.board is not None and briefing.board.total >= 3                      # its puzzles are loaded
    assert briefing.tab_index == 0 and any(t.key == "objectives" for t in briefing.tabs)
    level = manager.campaign.find_level(code)[1]
    expected = [s.scene_id or s.title for s in level.intro_scenes]
    if expected:
        names = [s.scene_id or s.title for s in seen]                                      # one entry per scene, not per page
        names = [n for i, n in enumerate(names) if i == 0 or n != names[i - 1]]
        assert names[-len(expected):] == expected                                          # the level's own intro played


def test_starting_a_mission_first_level_plays_its_mission_card_and_intro_with_flashbacks():
    manager, ui = game()
    begin_test_level(manager, PATHS, "ryan", "2.1")
    manager.apply_pending()
    kinds = []
    while isinstance(manager.current, CutsceneState):
        kinds.append((manager.current.scene.kind, manager.current.scene.scene_id))
        ui.handle_command("")
    assert ("scene", "m2_arrival") in kinds and kinds[0][0] == "card"           # Sophia arrives; her memory waits for 3.1
    manager, ui = game()
    begin_test_level(manager, PATHS, "emma", "3.1")
    manager.apply_pending()
    ids = []
    while isinstance(manager.current, CutsceneState):
        ids.append(manager.current.scene.scene_id)
        ui.handle_command("")
    assert "fb_daniel" in ids and "fb_sophia" not in ids                 # Unit 9 is remembered at the END of 3.1
    assert manager.session.lead.id == "emma" and "daniel" in {c.id for c in manager.current.selection.team}


def test_a_mid_mission_level_does_not_replay_the_mission_intro():
    manager, ui = game()
    begin_test_level(manager, PATHS, "emma", "2.2")
    manager.apply_pending()
    ids = []
    while isinstance(manager.current, CutsceneState):
        ids.append(manager.current.scene.scene_id)
        ui.handle_command("")
    assert "m2_arrival" not in ids and "fb_ryan_wall" in ids and isinstance(manager.current, MissionBriefingState)


def test_typing_a_level_code_a_number_or_a_mission_starts_it():
    for command, expected in (("2.3", "2.3"), ("5", "2.2"), ("m3", "3.1"), ("1.1", "1.1")):
        manager, ui = game()
        while not isinstance(manager.current, HeadquartersState):
            ui.handle_command("")
        open_level_select(manager, ui)
        ui.handle_command(command)
        manager.apply_pending()
        assert manager.session.level_code == expected and manager.session.test_mode, command
    manager, ui = game()
    while not isinstance(manager.current, HeadquartersState):
        ui.handle_command("")
    select = open_level_select(manager, ui)
    ui.handle_command("9.9")
    assert "no such" in ui.last_message and manager.current is select
    ui.handle_command("lead")
    assert select.lead_name == "Ryan Mitchell"


# ---- testing options --------------------------------------------------------------------------------------------------
def test_restart_and_levels_work_only_in_test_mode():
    manager, ui = game()
    begin_test_level(manager, PATHS, "emma", "1.2")
    manager.apply_pending()
    skip(manager, ui)
    ui.handle_command("ok")
    planning = manager.current
    assert isinstance(planning, RoutePlanningState) and "TESTING MODE" in render_state(planning)
    first_board = planning.board
    ui.handle_command("restart")
    assert isinstance(manager.current, MissionBriefingState) and manager.current.board is not first_board
    ui.handle_command("levels")
    assert isinstance(manager.current, LevelSelectState) and manager.session is None
    # in a real campaign the same words are refused
    manager, ui = game()
    while not isinstance(manager.current, HeadquartersState):
        ui.handle_command("")
    ui.handle_command("1")
    skip(manager, ui)
    ui.handle_command("1")                                      # lead
    skip(manager, ui)
    ui.handle_command("ok")
    ui.handle_command("levels")
    assert isinstance(manager.current, RoutePlanningState) and not manager.session.test_mode
    assert "not used on this screen" in ui.last_message                                   # refused outside testing
    ui.handle_command("restart")
    assert isinstance(manager.current, RoutePlanningState)


def test_finishing_a_test_level_plays_its_story_then_offers_replay_next_and_back():
    manager, ui = game()
    begin_test_level(manager, PATHS, "emma", "1.3")
    manager.apply_pending()
    done = play_level(manager, ui)
    assert isinstance(done, TestLevelDoneState)
    labels = [o.label for o in done.options]
    assert labels == ["Replay level 1.3", "Test the next level (2.1)", "Back to level selection"]
    assert manager.session.results[-1].code == "1.3"
    ui.handle_command("2")                                      # next level, still in test mode
    manager.apply_pending()
    assert manager.session.test_mode and manager.session.level_code == "2.1"


def test_the_last_level_in_test_mode_shows_the_ending_without_finishing_the_story():
    manager, ui = game()
    begin_test_level(manager, PATHS, "emma", "3.3")
    manager.apply_pending()
    skip(manager, ui)
    session = manager.session
    step = session.finish_level_test(100, "Good", 5.0, 0)
    texts = " ".join(line.text for s in step.scenes for line in s.lines)
    assert "HUMANITY HAS FALLEN" in texts and not step.finished
    assert session.next_level_code is None and not manager.story_finished


# ---- the real campaign is never touched ------------------------------------------------------------------------------------
def test_test_mode_never_writes_the_save_or_marks_levels_complete(tmp_path):
    path = tmp_path / "campaign.json"
    save = CampaignSave(path)
    save.write(SavedProgress("emma", "1.3", (("1.1", 900, "Mastermind", 5.0, 0), ("1.2", 850, "Good", 6.0, 1))))
    before = path.read_bytes()
    manager, ui = game(CampaignSave(path))
    begin_test_level(manager, PATHS, "ryan", "2.2")
    manager.apply_pending()
    done = play_level(manager, ui)
    assert isinstance(done, TestLevelDoneState)
    ui.handle_command("3")                                      # back to level selection
    assert isinstance(manager.current, LevelSelectState) and manager.session is None
    assert path.read_bytes() == before                          # byte for byte the same file
    reloaded = CampaignSave(path).progress
    assert reloaded.next_level == "1.3" and [r[0] for r in reloaded.results] == ["1.1", "1.2"]


def test_a_new_game_after_testing_still_starts_at_level_one_one():
    manager, ui = game()
    begin_test_level(manager, PATHS, "emma", "3.3")
    manager.apply_pending()
    skip(manager, ui)
    manager.session = None
    manager.switch(HeadquartersState(manager, PATHS))
    manager.apply_pending()
    ui.handle_command("1")                                      # New Game
    skip(manager, ui)
    ui.handle_command("1")                                      # choose Emma
    skip(manager, ui)
    assert manager.session.level_code == "1.1" and not manager.session.test_mode and manager.session.results == []


def test_a_started_test_session_is_a_copy_and_the_campaign_object_is_untouched():
    campaign = load_campaign()
    session = CampaignSession.starting_at(campaign, "emma", "3.2")
    assert session.test_mode and session.level_code == "3.2" and session.results == [] and not session.finished
    with pytest.raises(KeyError):
        CampaignSession.starting_at(campaign, "emma", "9.9")
    fresh = CampaignSession(campaign, "emma")
    assert fresh.level_code == "1.1" and not fresh.test_mode


# ---- the campaign save (Continue) ---------------------------------------------------------------------------------------------
def test_a_real_level_writes_the_save_and_continue_resumes_at_the_next_level(tmp_path):
    path = tmp_path / "save" / "campaign.json"
    manager, ui = game(CampaignSave(path))
    while not isinstance(manager.current, HeadquartersState):
        ui.handle_command("")
    ui.handle_command("1")
    skip(manager, ui)
    ui.handle_command("2")                                      # Ryan
    skip(manager, ui)
    player = DemoPlayer()
    for _ in range(600):
        if path.exists():
            break
        ui.handle_command(player.next_command(manager.current))
    data = json.loads(path.read_text())
    assert data["lead_id"] == "ryan" and data["next_level"] == "1.2" and data["results"][0][0] == "1.1"
    # a fresh game with the same save offers Continue and resumes at 1.2 as Ryan
    manager2, ui2 = game(CampaignSave(path))
    while not isinstance(manager2.current, HeadquartersState):
        ui2.handle_command("")
    assert manager2.current.options[1].label == "Continue"
    ui2.handle_command("2")
    manager2.apply_pending()
    skip(manager2, ui2)
    assert manager2.session.level_code == "1.2" and manager2.session.lead.id == "ryan" and not manager2.session.test_mode
    assert [r.code for r in manager2.session.results] == ["1.1"]


def test_a_bad_save_is_ignored_and_a_missing_one_means_no_continue(tmp_path):
    path = tmp_path / "campaign.json"
    assert not CampaignSave(path).exists
    for junk in ("not json", "[]", '{"lead_id": 3}', '{"lead_id": "emma", "next_level": "1.2", "results": [[1]]}'):
        path.write_text(junk)
        assert CampaignSave(path).progress is None
    manager, ui = game(CampaignSave(path))
    while not isinstance(manager.current, HeadquartersState):
        ui.handle_command("")
    assert [o.label for o in manager.current.options][1] != "Continue"
    save = CampaignSave(tmp_path / "ok.json")
    save.write(SavedProgress("emma", "9.9", ()))
    manager, ui = game(save)
    while not isinstance(manager.current, HeadquartersState):
        ui.handle_command("")
    ui.handle_command("2")                                      # Continue with a save that does not match the story
    assert "does not match" in manager.current.notice and isinstance(manager.current, HeadquartersState)


def test_finishing_the_story_clears_the_save(tmp_path):
    save = CampaignSave(tmp_path / "c.json")
    save.write(SavedProgress("emma", "3.3", ()))
    from core.story_states import _save_progress
    manager, _ = game(save)
    session = CampaignSession(manager.campaign, "emma")
    session.finished = True
    _save_progress(manager, session)
    assert not save.exists and not (tmp_path / "c.json").exists()


def test_the_demo_never_writes_a_save(tmp_path):
    import main
    assert main.main(["--demo", "--no-log", "--save", str(tmp_path / "never.json")]) == 0
    assert not (tmp_path / "never.json").exists()
