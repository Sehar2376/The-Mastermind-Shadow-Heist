"""Tests for the story mode: the campaign file, the session, the cutscene screens and a full playthrough
of Mastermind: Shadow Heist (3 missions, 9 levels, the Professor's betrayal)."""

import copy
import json
import shutil

import pytest

import settings
from core.bootstrap import new_state_manager
from core.errors import CampaignDataError, MissionDataError
from core.events import Action
from core.state_manager import StateId
from core.states import DataPaths, MissionBriefingState, PlanConfirmedState, RoutePlanningState
from core.story_states import CutsceneState, LeadSelectionState, _paginate
from mission.loader import load_mission
from persistence.profile import PlayerProfile
from story.campaign import Line, Scene, load_campaign
from story.session import CampaignSession
from tests.mission_helpers import base_data
from ui.text_ui import TextUI, render_state

LEVELS = ["1.1", "1.2", "1.3", "2.1", "2.2", "2.3", "3.1", "3.2", "3.3"]


@pytest.fixture(scope="module")
def campaign():
    return load_campaign()


def story_game(lead_choice: str = "1", profile: PlayerProfile | None = None):
    """A story game at the main menu with a text UI whose output is collected."""
    manager = new_state_manager(profile=profile or PlayerProfile(), campaign=load_campaign(), show_intro=True)
    output: list[str] = []
    ui = TextUI(manager, input_fn=lambda prompt: "", output_fn=output.append)
    return manager, ui, output


def skip_scenes(manager, ui) -> int:
    """Press Enter through every cutscene page until a normal screen appears. Returns the pages passed."""
    pages = 0
    while isinstance(manager.current, CutsceneState):
        ui.handle_command("")
        pages += 1
        assert pages < 200
    return pages


def play_level(manager, ui) -> None:
    """Walk the best route of the current level and confirm it."""
    from mission.route_planner import RouteAlgorithm, RouteRequest, plan_route
    briefing = manager.current
    assert isinstance(briefing, MissionBriefingState)
    ui.handle_command("ok")
    state = manager.current
    assert isinstance(state, RoutePlanningState)
    request = RouteRequest(state.mission.start, state.mission.goal, state.mission.checkpoints,
                           state.mission.checkpoint_order)
    for room in plan_route(state.graph, request, RouteAlgorithm.A_STAR).path[1:]:
        rooms = [r for r, _ in state.options]
        ui.handle_command(str(rooms.index(room) + 1))
    assert state.is_route_complete
    ui.handle_command("finish")
    ui.handle_command("ok")                                    # review -> confirmed
    assert isinstance(manager.current, PlanConfirmedState)
    ui.handle_command("1")                                     # "Continue the story"


# --- The campaign file ---------------------------------------------------------------------------------
def test_the_campaign_has_three_missions_of_three_levels(campaign) -> None:
    assert campaign.title == "Mastermind: Shadow Heist"
    assert [m.title for m in campaign.missions] == ["The Forgotten Facility", "The Hidden Identity", "The Truth Behind Erebos"]
    assert [level.code for m in campaign.missions for level in m.levels] == LEVELS
    assert campaign.level_count == 9 and campaign.leads == ("emma", "ryan")


def test_the_crew_grows_as_the_story_says(campaign) -> None:
    assert [m.team for m in campaign.missions] == [("emma", "ryan"), ("emma", "ryan", "sophia"),
                                                   ("emma", "ryan", "sophia", "daniel")]


def test_the_professor_is_a_character_but_never_on_the_team(campaign) -> None:
    assert campaign.character("voss").name == "The Professor"   # the name Voss is revealed only at the end
    assert all("voss" not in m.team for m in campaign.missions) and "voss" not in campaign.leads
    assert [c.name for c in campaign.roster.specialists] == ["Emma Carter", "Ryan Mitchell", "Sophia Reed", "Daniel Hayes"]


@pytest.mark.parametrize("code", LEVELS)
def test_every_story_level_is_a_valid_solvable_mission(campaign, code) -> None:
    from mission.mission_graph import MissionGraph
    from mission.route_planner import RouteAlgorithm, RouteRequest, plan_route
    level = next(l for m in campaign.missions for l in m.levels if l.code == code)
    mission = load_mission(level.path)
    plan = plan_route(MissionGraph(mission), RouteRequest(mission.start, mission.goal, mission.checkpoints,
                                                          mission.checkpoint_order), RouteAlgorithm.A_STAR)
    assert plan.found and plan.total_minutes > 0 and mission.checkpoints
    assert mission.difficulty == {"1": "Easy", "2": "Medium", "3": "Hard"}[code[0]]


def test_the_levels_use_the_stories_objectives(campaign) -> None:
    names = {code: {l.id: l.name for l in load_mission(level.path).locations}
             for m in campaign.missions for level in m.levels for code in [level.code]}
    assert "Guard Post" in names["1.1"].values() and "Generator Room" in names["1.1"].values()
    assert "Glass Chambers" in names["2.2"].values() and "Lab Access Terminal" in names["2.2"].values()
    assert "Chemical Bay" in names["3.3"].values() and "Vault Chamber" in names["3.3"].values()


def test_the_story_levels_show_off_the_route_rules(campaign) -> None:
    """Fixed-order levels and a one-way path make the route planner matter (the DSA part of the game)."""
    orders = {level.code: load_mission(level.path).checkpoint_order for m in campaign.missions for level in m.levels}
    assert orders["1.2"] == "fixed" and orders["2.2"] == "fixed" and orders["3.3"] == "fixed" and orders["1.1"] == "any"
    from mission.mission_graph import MissionGraph
    level = next(l for m in campaign.missions for l in m.levels if l.code == "3.2")
    graph = MissionGraph(load_mission(level.path))
    assert graph.is_step_open("chute", "cells") and not graph.is_step_open("cells", "chute")


def test_the_professor_is_warm_and_practical_and_never_slips_before_the_reveal(campaign) -> None:
    def radio(code):
        level = next(l for m in campaign.missions for l in m.levels if l.code == code)
        return " ".join(line for _, lines in load_mission(level.path).on_arrive for line in lines)
    assert "Your lives are worth more" in radio("1.1") and "Read me the first page" in radio("1.3")
    assert "Yellow to the fourth terminal" in radio("1.2") and "oddly specific" not in radio("1.2")   # no author's wink
    assert "He baited it" not in radio("2.3")                                              # told only when the recordings are played
    for code in LEVELS:                                                                    # the name Voss never appears in a level's radio or notes
        assert "Voss" not in radio(code), code


# --- Campaign file errors ----------------------------------------------------------------------------------
@pytest.fixture()
def story_copy(tmp_path):
    target = tmp_path / "story"
    shutil.copytree(settings.STORY_DIR, target)
    return target


def edit(folder, mutate) -> None:
    path = folder / "campaign.json"
    data = json.loads(path.read_text())
    mutate(data)
    path.write_text(json.dumps(data))


def test_a_copy_of_the_story_loads(story_copy) -> None:
    assert load_campaign(story_copy / "campaign.json").level_count == 9


def test_missing_and_broken_files_are_explained(tmp_path) -> None:
    with pytest.raises(CampaignDataError, match="not found"):
        load_campaign(tmp_path / "nope.json")
    (tmp_path / "bad.json").write_text("{not json")
    with pytest.raises(CampaignDataError, match="Cannot read"):
        load_campaign(tmp_path / "bad.json")


@pytest.mark.parametrize("mutate, message", [
    (lambda d: d["missions"][0].__setitem__("team", ["emma", "nobody"]), "unknown character 'nobody'"),
    (lambda d: d["missions"][0].__setitem__("team", ["emma", "voss"]), "the Professor is not part of the team"),
    (lambda d: d["missions"][0].__setitem__("team", ["emma", "sophia"]), "must include every playable character"),
    (lambda d: d.__setitem__("leads", ["voss"]), "cannot play 'voss'"),
    (lambda d: d.__setitem__("leads", []), "at least 1"),
    (lambda d: d.__setitem__("missions", []), "non-empty list"),
    (lambda d: d["missions"][0]["levels"].append(d["missions"][0]["levels"][0]), "level codes must be unique"),
    (lambda d: d["missions"][0]["levels"][0].__setitem__("file", "missing_level.json"), "levels\\[0\\]"),
    (lambda d: d["opening"].__setitem__("lines", []), "lines: must be 1 to"),
    (lambda d: d["opening"]["lines"].append({"who": "X", "text": ""}), "text must be"),
    (lambda d: d["opening"]["lines"].append(5), "must be text or"),
    (lambda d: d.__setitem__("title", ""), "title"),
])
def test_a_bad_campaign_is_refused_with_a_reason(story_copy, mutate, message) -> None:
    edit(story_copy, mutate)
    with pytest.raises(CampaignDataError, match=message):
        load_campaign(story_copy / "campaign.json")


def test_a_level_the_crew_cannot_do_is_refused(story_copy) -> None:
    level = story_copy / "level_1_1.json"
    data = json.loads(level.read_text())
    data["required_skills"] = {"observation": 10}                                         # nobody on the first crew has that
    level.write_text(json.dumps(data))
    with pytest.raises(CampaignDataError, match="best observation is 5 but the level needs 10"):
        load_campaign(story_copy / "campaign.json")


# --- on_arrive story lines in a level file --------------------------------------------------------------------------
def test_arrival_lines_are_loaded_per_room() -> None:
    mission = load_mission(settings.STORY_DIR / "level_1_1.json")
    assert "security card" in mission.arrival_lines("guard_post")[0]
    assert mission.arrival_lines("gate") == ()


@pytest.mark.parametrize("bad, message", [
    ("text", "must be an object"), ({"nowhere": ["x"]}, "unknown location"), ({"b": []}, "1 to 6 text lines"),
    ({"b": ["x"] * 7}, "1 to 6 text lines"), ({"b": [""]}, "text lines"), ({"b": [5]}, "text lines"),
    ({"b": ["x" * 301]}, "text lines")])
def test_bad_arrival_lines_are_explained(bad, message) -> None:
    from mission.loader import parse_mission
    data = base_data()
    data["on_arrive"] = bad
    with pytest.raises(MissionDataError, match=message):
        parse_mission(data, "x.json")


# --- The session ---------------------------------------------------------------------------------------------------------
def test_the_session_puts_the_players_character_first(campaign) -> None:
    session = CampaignSession(campaign, "ryan")
    assert [c.name for c in session.team] == ["Ryan Mitchell", "Emma Carter"]
    assert session.roster().professor.id == "ryan" and [c.id for c in session.roster().specialists] == ["emma"]


def test_only_playable_characters_can_be_chosen(campaign) -> None:
    for bad in ("voss", "sophia", "nobody"):
        with pytest.raises(ValueError):
            CampaignSession(campaign, bad)


def test_the_opening_introduces_the_world_the_mission_and_the_players_name(campaign) -> None:
    scenes = CampaignSession(campaign, "emma").opening_scenes()
    assert [s.title for s in scenes] == ["2049 - The Hollow Syndrome", "Medical Research File: Hollow Syndrome",
                                         "MISSION 01 - THE FORGOTTEN FACILITY", "At the Gate", "Calder Ridge"]
    text = " ".join(line.text for s in scenes for line in s.lines)
    assert "Hollow Syndrome" in text and "You play as Emma" in text and "{lead}" not in text


def test_finishing_a_level_in_the_middle_of_a_mission_just_continues(campaign) -> None:
    session = CampaignSession(campaign, "emma")
    step = session.finish_level(90, "Mastermind", 18, 0)
    assert not step.finished and session.level_code == "1.2"
    assert [s.title for s in step.scenes] == ["Inside", "The Guard Post", "The Message", "The Next Door"]
    assert session.results[0].code == "1.1" and session.results[0].points == 90


def test_finishing_a_mission_shows_its_outro_result_and_the_next_mission(campaign) -> None:
    session = CampaignSession(campaign, "ryan")
    session.finish_level(90, "Mastermind", 18, 0)
    session.finish_level(80, "Professional", 12, 1)
    step = session.finish_level(70, "Professional", 12, 2)
    assert [s.title for s in step.scenes] == ["The Last Granola Bar", "The Lay-by", "Seventy Minutes", "The Service Lift",
                                              "Going Down", "MISSION 01 COMPLETED",
                                              "MISSION 02 - THE HIDDEN IDENTITY", "A New Teammate", "The Corridor"]
    card = " ".join(line.text for line in step.scenes[5].lines)
    assert "Mission result:" in card and "MISSION 02 UNLOCKED: THE HIDDEN IDENTITY" in card
    assert session.level_code == "2.1" and [c.id for c in session.team] == ["ryan", "emma", "sophia"]
    assert not step.finished


def test_the_last_level_ends_the_story_with_the_betrayal_and_the_ending(campaign) -> None:
    session = CampaignSession(campaign, "emma")
    for _ in range(8):
        session.finish_level(50, "Amateur", 20, 0)
    assert session.level_code == "3.3" and [c.id for c in session.team] == ["emma", "ryan", "sophia", "daniel"]
    step = session.finish_level(50, "Amateur", 20, 0)
    assert step.finished and session.finished
    assert [s.title for s in step.scenes] == ["The Professor Arrives", "The Tablet", "The Release", "Ten Minutes",
                                              "Holding the Door", "The Drawing", "The Wheel", "The Month I Waited", "The Notebook",
                                              "The Kindest Voice", "The Door Gives Way", "If We Get Out", "The Sea", "The File",
                                              "Project Erebos"]
    text = " ".join(line.text for s in step.scenes for line in s.lines)
    assert "HUMANITY HAS FALLEN" in text and "Let the new world begin" in text
    assert len(session.results) == 9


def _scene_text(scene) -> str:
    return " ".join(line.text for line in scene.lines) if scene else ""


def test_the_professors_identity_is_revealed_only_in_the_final_confrontation(campaign) -> None:
    """The name Voss first appears in the Level 3.2 recording; the Professor is Voss only in Level 3.3's outro."""
    before_recording = [campaign.opening]
    for mission in campaign.missions:
        for scene in (mission.intro, mission.outro):
            before_recording.append(scene)
        for level in mission.levels:
            if level.code == "3.2":
                before_recording.append(level.intro)
                break
            before_recording += [level.intro, level.outro]
        if mission.number == 3:
            before_recording = [s for s in before_recording if s is not mission.outro]      # the mission's outro is the finale
    for scene in before_recording:
        assert "voss" not in _scene_text(scene).lower() and "voss" not in (scene.title.lower() if scene else "")
    levels = {level.code: level for m in campaign.missions for level in m.levels}
    recording = _scene_text(levels["3.2"].outro)
    assert "Dr. Alexander Voss" in recording and "Professor" not in recording             # the history, but nobody links the voice to it
    assert "Take your time" not in recording                                              # the phrase she cannot say
    confrontation = _scene_text(levels["3.3"].outro)
    assert "My name is Alexander Voss" in confrontation and "Take your time" in confrontation


def test_the_professors_motives_are_spoken_only_in_the_confrontation(campaign) -> None:
    early = " ".join(_scene_text(s) for m in campaign.missions[:2] for s in (m.intro, m.outro)) + " ".join(
        _scene_text(s) for m in campaign.missions[:2] for level in m.levels for s in (level.intro, level.outro))
    level = next(l for l in campaign.missions[2].levels if l.code == "3.3")
    late = " ".join(_scene_text(s) for s in (level.outro, *level.outro_then))
    for secret in ("a world that obeys", "a world that is spared", "every subject is stable"):
        assert secret not in early.lower(), secret
    assert "a world that obeys you" in late.lower() and "a world that is spared" in late.lower()


def test_the_final_scenes_end_with_the_ending_screen_text(campaign) -> None:
    ending = _scene_text(campaign.ending)
    assert "HUMANITY HAS FALLEN" in ending and "Let the new world begin" in ending and "Do you need anything?" in ending
    finale = campaign.missions[2]
    release = " ".join(_scene_text(s) for s in (finale.outro, *finale.outro_then))
    assert "Is it raining?" in release and "Voss never raised a hand" in release


def test_a_long_recording_fits_in_one_scene() -> None:
    campaign = load_campaign()
    scene = next(l for m in campaign.missions for l in m.levels if l.code == "3.2").outro
    assert len(scene.lines) <= 40 and all(len(line.text) <= 500 for line in scene.lines)
    assert "I cannot say it anymore" in _scene_text(scene) and "I am sorry" in _scene_text(scene)


# --- Cutscene screens -----------------------------------------------------------------------------------------------------------
def test_long_scenes_are_split_into_pages_that_fit_a_screen() -> None:
    lines = tuple(Line("", "word " * 40) for _ in range(10))
    pages = _paginate(lines)
    assert len(pages) > 1 and all(0 < len(page) <= 6 for page in pages)
    assert sum(len(page) for page in pages) == 10
    assert _paginate((Line("", "short"),)) == [(Line("", "short"),)]


def test_a_cutscene_turns_pages_with_enter_and_then_continues() -> None:
    manager, _, _ = story_game()
    done = []
    scene = Scene("Test", tuple(Line("", "x" * 300) for _ in range(5)))
    state = CutsceneState(manager, (scene,), lambda: done.append(True))
    assert state.page_count > 1 and state.page_number == 1
    for action in (Action.NAV_DOWN, Action.BACK, Action.SELECT):
        state.handle_action(action)
    assert not done and state.page_number == 1                                          # only Enter turns the page
    for _ in range(state.page_count):
        state.handle_action(Action.CONFIRM)
    assert done == [True]


def test_the_cutscene_screen_looks_like_a_cutscene() -> None:
    manager, ui, output = story_game()
    ui.handle_command("")                                                                # welcome
    ui.handle_command("")                                                                # the HOW TO PLAY guide
    ui.handle_command("1")                                                               # New Game -> choose character
    ui.handle_command("1")                                                               # Emma
    screen = render_state(manager.current, compact=True)
    assert "2049 - THE HOLLOW SYNDROME" in screen and "Year 2049." in screen
    assert "Press Enter to continue" in screen and "CONTROLS" not in screen and screen.isascii()
    assert max(len(line) for line in screen.splitlines()) <= settings.TEXT_UI_WIDTH


# --- The flow --------------------------------------------------------------------------------------------------------------------
def start_story(choice: str = "1"):
    manager, ui, output = story_game()
    for command in ("", "", "1", choice):                                                # welcome, the guide, New Game, character
        ui.handle_command(command)
    return manager, ui, output


def test_new_game_in_the_story_asks_who_you_play() -> None:
    manager, ui, _ = story_game()
    ui.handle_command(""); ui.handle_command("")                                          # welcome, the guide
    ui.handle_command("1")
    assert isinstance(manager.current, LeadSelectionState)
    screen = render_state(manager.current, compact=True)
    assert "CHOOSE YOUR CHARACTER" in screen and "1. Emma Carter - The Researcher" in screen
    assert "2. Ryan Mitchell - The Engineer" in screen and "structural engineer" in screen
    assert "Noah" not in screen and "Leah" not in screen                                    # their reasons come later, in memories
    assert "Sophia" not in screen.split("ABOUT THEM")[0]                                 # only Emma and Ryan can be played


def test_story_screens_use_the_stories_name_and_words() -> None:
    manager, ui, output = story_game()
    welcome = render_state(manager.current, compact=True)
    assert "MASTERMIND: SHADOW HEIST" in welcome.upper() and "Who really wants to save humanity?" in welcome
    assert "A deadly disease is spreading" in welcome and "The Mastermind" not in welcome
    ui.handle_command("")
    guide = render_state(manager.current, compact=True)                                  # Phase 2: no question, the guide
    assert "HOW TO PLAY" in guide and "PROFESSOR" not in render_state(manager.current)
    ui.handle_command("how")
    assert "You play Emma or Ryan" in ui.last_message and "Pick your specialists" not in ui.last_message


def test_choosing_a_character_runs_the_opening_then_the_first_briefing() -> None:
    manager, ui, _ = start_story("2")                                                    # Ryan
    pages = skip_scenes(manager, ui)
    assert pages >= 3
    briefing = manager.current
    assert isinstance(briefing, MissionBriefingState)
    assert manager.session.lead.id == "ryan"
    assert [c.id for c in briefing.selection.team] == ["ryan", "emma"]
    screen = render_state(briefing, compact=True)
    assert "LEVEL 1.1 - MISSION BRIEFING" in screen and "The Entrance  |  Difficulty: Easy" in screen
    for name in ("SITUATION", "OBJECTIVES", "PEOPLE", "SYNDROME", "CONTROLS", "TO CLEAR"):
        assert name in screen                                                              # the tab bar
    ui.handle_command("3")                                                                  # the PEOPLE tab
    people = " ".join(render_state(briefing, compact=True).split())
    assert "Ryan Mitchell (you)" in people and "Emma Carter" in people
    assert "STEP 2 OF 4" not in screen


def test_the_crew_cannot_be_changed_in_the_story() -> None:
    manager, ui, _ = start_story()
    skip_scenes(manager, ui)
    ui.handle_command("back")
    assert isinstance(manager.current, MissionBriefingState)                              # no team screen to go back to


def test_arrival_lines_appear_once_in_the_level_screen() -> None:
    manager, ui, output = start_story()
    skip_scenes(manager, ui)
    ui.handle_command("ok")
    ui.handle_command("go guard")
    screen = render_state(manager.current, compact=True)
    assert "| Behind the desk you find a dusty security card." in screen
    ui.handle_command("go gate")
    ui.handle_command("go guard")
    assert "dusty security card" not in render_state(manager.current, compact=True)         # told once
    ui.handle_command("undo")
    assert manager.current.story_lines == []


def test_the_professors_radio_call_appears_when_the_generator_starts() -> None:
    manager, ui, _ = start_story()
    skip_scenes(manager, ui)
    for command in ("ok", "go yard", "go generator"):
        ui.handle_command(command)
    screen = " ".join(render_state(manager.current, compact=True).split())
    assert 'Professor (radio): "Good work. Stay together.' in screen


def test_after_a_level_the_confirmed_screen_offers_to_continue_the_story() -> None:
    manager, ui, _ = start_story()
    skip_scenes(manager, ui)
    play_level_until_confirmed(manager, ui)
    screen = render_state(manager.current, compact=True)
    assert "1. Continue the story" in screen and "Back to Headquarters" not in screen
    ui.handle_command("1")
    assert isinstance(manager.current, CutsceneState) and manager.current.title == "Inside"
    skip_scenes(manager, ui)
    assert manager.session.level_code == "1.2" and "LEVEL 1.2" in render_state(manager.current)


def play_level_until_confirmed(manager, ui) -> None:
    from mission.route_planner import RouteAlgorithm, RouteRequest, plan_route
    ui.handle_command("ok")
    state = manager.current
    request = RouteRequest(state.mission.start, state.mission.goal, state.mission.checkpoints,
                           state.mission.checkpoint_order)
    for room in plan_route(state.graph, request, RouteAlgorithm.A_STAR).path[1:]:
        ui.handle_command(str([r for r, _ in state.options].index(room) + 1))
    ui.handle_command("finish")
    ui.handle_command("ok")


def test_the_classic_game_is_unchanged_without_a_campaign() -> None:
    manager = new_state_manager()
    assert manager.campaign is None and manager.session is None
    manager.handle_action(Action.CONFIRM)                                                 # New Game
    assert manager.current.state_id is StateId.TEAM_SELECTION


# --- The whole story -----------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("choice, lead", [("1", "emma"), ("2", "ryan")])
def test_the_whole_story_can_be_played_from_start_to_the_end(choice, lead) -> None:
    manager, ui, output = start_story(choice)
    seen_levels, seen_titles, played_as = [], [], set()
    for _ in range(300):
        state = manager.current
        if isinstance(state, CutsceneState):
            seen_titles.append(state.title)
            ui.handle_command("")
        elif isinstance(state, MissionBriefingState):
            seen_levels.append(manager.session.level_code)
            played_as.add(manager.session.lead.id)
            play_level(manager, ui)
        else:
            break
    assert seen_levels == LEVELS
    assert manager.story_finished and manager.session is None
    assert manager.current.state_id is StateId.HEADQUARTERS
    for title in ("MISSION 01 COMPLETED", "MISSION 02 COMPLETED", "The Professor Arrives", "The Release", "Project Erebos"):
        assert title in seen_titles
    assert "MISSION 03 COMPLETED" not in seen_titles                                      # the last mission ends in the betrayal
    assert seen_titles.index("MISSION 01 COMPLETED") < seen_titles.index("MISSION 02 COMPLETED") < seen_titles.index("Project Erebos")
    assert played_as == {lead}                                                            # the same character all the way through


def test_a_new_story_can_be_started_after_finishing_one() -> None:
    manager, ui, _ = start_story()
    for _ in range(300):
        state = manager.current
        if isinstance(state, CutsceneState):
            ui.handle_command("")
        elif isinstance(state, MissionBriefingState):
            play_level(manager, ui)
        else:
            break
    assert manager.story_finished
    ui.handle_command("1")                                                               # New Game again
    assert isinstance(manager.current, LeadSelectionState)
    ui.handle_command("2")
    assert not manager.story_finished and manager.session is not None and manager.session.lead.id == "ryan" and manager.session.level_code == "1.1"


def test_main_runs_the_whole_story_demo_by_default(capsys) -> None:
    import main
    assert main.main(["--demo", "--no-log"]) == 0
    out = capsys.readouterr().out
    assert out.isascii() and max(len(line) for line in out.splitlines()) <= settings.TEXT_UI_WIDTH
    for code in LEVELS:
        assert f"LEVEL {code} - PLAN YOUR ROUTE" in out
    for expected in ("MASTERMIND: SHADOW HEIST", "CHOOSE YOUR CHARACTER", "MISSION 01 COMPLETED", "MISSION 02 COMPLETED",
                     "PROJECT EREBOS", "MISSION SUCCESSFUL", "HUMANITY HAS FALLEN", "THE END."):
        assert expected in out, expected
    assert out.index("MISSION 01 COMPLETED") < out.index("MISSION 02 COMPLETED") < out.index("HUMANITY HAS FALLEN")


def test_main_classic_still_plays_the_original_mission(capsys) -> None:
    import main
    assert main.main(["--demo", "--no-log", "--classic"]) == 0
    out = capsys.readouterr().out
    assert "MASTERMIND: SHADOW HEIST" in out.upper() and "CHOOSE YOUR TEAM" in out and "CLASSIFIED RECORD" not in out
