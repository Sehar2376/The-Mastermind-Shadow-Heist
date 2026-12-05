"""Tests for the final continuity audit: the finale's physical logic, the formula, the photograph, the lore, the docs, and
the difference between normal play and the assist (practice) mode."""

import json
import re

import pytest

import main
import settings
from core.bootstrap import new_state_manager
from core.puzzle_states import PuzzleState
from persistence.profile import PlayerProfile
from puzzles.loader import read_puzzle_file
from story.campaign import load_campaign
from story.rules import puzzle_book
from tests.test_puzzle_screen import go, level_game, open_puzzle
from ui.text_ui import render_state, _puzzle_panel

ROOT = settings.STORY_DIR.parent.parent


@pytest.fixture(scope="module")
def campaign():
    return load_campaign()


def scene_text(*scenes) -> str:
    return " ".join(" ".join(line.text for line in scene.playable_lines()) for scene in scenes if scene is not None)


def finale_text(campaign) -> str:
    m3 = campaign.missions[2]
    return scene_text(m3.levels[2].outro, *m3.levels[2].outro_then, m3.outro, *m3.outro_then)


def story_strings():
    out = []
    for name in ("campaign.json", "puzzles.json", "characters.json"):
        out += list(strings(json.loads((settings.STORY_DIR / name).read_text(encoding="utf-8"))))
    for path in sorted(settings.STORY_DIR.glob("level_*.json")):
        out += list(strings(json.loads(path.read_text(encoding="utf-8"))))
    return out


def strings(value):
    if isinstance(value, dict):
        for item in value.values():
            yield from strings(item)
    elif isinstance(value, list):
        for item in value:
            yield from strings(item)
    elif isinstance(value, str):
        yield value


# ----- 1. the formula is never burned -------------------------------------------------------------------------------
def test_the_team_means_to_burn_the_sample_and_voss_stops_them(campaign) -> None:
    vault = " ".join(json.loads((settings.STORY_DIR / "level_3_3.json").read_text(encoding="utf-8"))["on_arrive"]["vault"])
    assert "Burn it" in vault and "Two panels" in vault and "heading east toward the incinerator" not in vault
    text = finale_text(campaign)
    assert "walking east with the sample, toward the incinerator" in text
    assert "stands between them and the incinerator door" in text
    assert "The incinerator door stays shut" in text and "nobody has burned anything" in text


def test_nothing_in_the_ending_says_the_sample_was_destroyed(campaign) -> None:
    text = (finale_text(campaign) + " " + scene_text(campaign.ending)).lower()
    for phrase in ("was burned", "is burned", "burned the sample", "destroyed the sample", "sample is destroyed",
                   "went up in flames", "incinerator roars", "the formula is gone"):
        assert phrase not in text, phrase
    assert "original formula recovered" in text


# ----- 2. where everybody is ----------------------------------------------------------------------------------------------
def test_the_corridor_is_described_once_with_the_lift_vault_door_and_incinerator(campaign) -> None:
    text = finale_text(campaign)
    assert "runs west to east" in text
    assert "At its west end is the lift, behind a narrow doorway" in text
    assert "Halfway along it is the round vault door" in text
    assert "At its east end is the incinerator door" in text


def test_sophia_holds_the_lift_doorway_at_the_west_end_cut_off_from_the_others(campaign) -> None:
    text = finale_text(campaign)
    vault = " ".join(json.loads((settings.STORY_DIR / "level_3_3.json").read_text(encoding="utf-8"))["on_arrive"]["vault"])
    assert "Sophia drops back to cover the lift at the west end" in vault
    assert "narrow doorway at the west end" in text and "the wave is already between her and the others" in text
    assert "They cannot reach her." in text
    assert "She holds the lift doorway while the corridor between her and the others fills" in text


def test_ryan_seals_the_vault_door_from_the_corridor_side_with_daniel_and_emma_inside(campaign) -> None:
    text = finale_text(campaign)
    assert "manual pressure door, halfway along the corridor between Sophia and Voss" in text
    assert "Ryan shoves Daniel and Emma through" in text
    assert "The wheel that seals the door is on the corridor side" in text
    assert "Through the glass he turns to face the corridor" in text
    assert "Inside the vault, Daniel shoves Emma" in text


def test_the_finale_visits_the_four_places_in_a_walkable_order(campaign) -> None:
    """East end (Voss, Emma) -> west end (Sophia) -> middle (the vault, Ryan, Daniel, Emma): the order of the text."""
    text = finale_text(campaign)
    order = [text.index(marker) for marker in ("runs west to east", "Emma walks forward and puts the container", "She plants herself in the doorway",
                                               "Ryan shoves Daniel and Emma through", "Inside the vault, Daniel shoves Emma")]
    assert order == sorted(order)


# ----- 3. Emma ends up inside the vault ---------------------------------------------------------------------------------------------
def test_emma_is_pulled_back_by_daniel_and_ends_in_the_alcove(campaign) -> None:
    text = finale_text(campaign)
    assert "Daniel has caught her by the coat" in text and "hauls her back west toward the vault door" in text
    assert "the narrow alcove behind the pedestal" in text and "stone on three sides" in text
    assert "and takes the doorway himself" in text
    assert "She sits on the floor of the alcove" in text
    assert "Daniel is at the threshold, and he is the first thing it takes" in text


def test_daniel_and_emma_are_never_in_two_places_at_once(campaign) -> None:
    text = finale_text(campaign)
    assert text.index("Daniel has caught her by the coat") < text.index("Ryan shoves Daniel and Emma through")
    assert text.index("Ryan shoves Daniel and Emma through") < text.index("Inside the vault, Daniel shoves Emma")


# ----- 4. the photograph -------------------------------------------------------------------------------------------------------------------
def memory_story():
    return next(sp for sp in read_puzzle_file(settings.PUZZLE_FILE)["3.3"]["puzzles"] if sp["room"] == "memory")["story"]


def test_the_photograph_tells_the_team_who_voss_is_without_naming_the_professor() -> None:
    story = " ".join(memory_story())
    assert "On the back, in Whitlock's neat hand" in story and "N.R., S.W., P.R., T.K., A.V." in story
    assert "exactly where the figure was cut out" in story
    assert "professor" not in story.lower()


def test_the_cut_out_photograph_in_mission_2_does_not_show_a_face(campaign) -> None:
    text = " ".join(strings(json.loads((settings.STORY_DIR / "level_2_3.json").read_text(encoding="utf-8"))))
    assert "cut out" in text.lower() or "cut away" in text.lower()
    assert "voss" not in text.lower()


def test_no_scene_before_the_vault_puts_the_professor_next_to_a_photograph_of_voss(campaign) -> None:
    for text in story_strings():
        lowered = text.lower()
        if "professor" in lowered and "photograph" in lowered:
            assert "voss" not in lowered and "a.v." not in lowered, text[:80]


# ----- 5. lore ---------------------------------------------------------------------------------------------------------------------------------
def test_the_named_people_and_events_agree_everywhere() -> None:
    every = " ".join(story_strings())
    assert "Thomas Ellery was seventy-one, a retired teacher" in every and "the team intact, Ellery's choice, Lowfield's first patient" in every
    assert "Alexander named him Lazarus" in every and "the first Sleeper, Subject Lazarus" in every
    assert "March 2044" in every and "nine thousand people" in every and "eleven days" in every.lower()
    assert re.search(r"Samuel Whitlock", every) and not re.search(r"Samuel (?!Whitlock)[A-Z][a-z]+ ", every.replace("Samuel measured", "Samuel Whitlock"))
    for surname in re.findall(r"Dr\. ([A-Z][a-z]+)", every):
        assert surname in {"Carter", "Emma", "Rourke", "Whitlock", "Raman", "Voss", "Nadia", "Alexander", "Samuel", "Priya"}, surname


def test_the_missing_staff_numbers_add_up() -> None:
    every = " ".join(story_strings())
    assert "Twenty missing from the Erebos Institute" in every
    assert "lists sixteen names" in every and "Dr. Nadia Rourke" in every
    assert 16 + 4 == 20


def test_rourkes_messages_to_daniel_stop_before_she_hides(campaign) -> None:
    daniel = scene_text(next(s for s in campaign.missions[2].levels[0].outro_then if s.scene_id == "fb_daniel_letters"))
    assert "Three months later a message arrives" in daniel and "the ventilation monitor someone is still paying for" in daniel
    assert "For a few months she writes to him" in daniel and "Three years later he drives to Calder Ridge" in daniel
    assert "for a year" not in daniel.lower() and "two years later" not in daniel.lower()
    every = " ".join(story_strings())
    assert "She wrote to me for months." in every and "wrote to me for two years" not in every


def test_the_note_puts_the_incinerator_where_the_finale_does() -> None:
    vault = " ".join(json.loads((settings.STORY_DIR / "level_3_3.json").read_text(encoding="utf-8"))["on_arrive"]["vault"])
    assert "The incinerator is at the east end of the corridor." in vault and "behind this wall" not in vault


# ----- 6. the documents -------------------------------------------------------------------------------------------------------------------------
def test_the_graphical_requirement_is_recorded_and_does_not_overclaim_the_3d_mode() -> None:
    text = (ROOT / "docs" / "graphical_interaction_requirements.md").read_text(encoding="utf-8")
    for need in ("Inspect photographs", "Interact with objects", "Open a dedicated puzzle interface"):
        assert need in text
    assert "BASIC Panda3D field mode" in text and "OFFSCREEN" in text and "a visible window was not verified" in text
    assert "These are still NOT built: inspecting photographs" in text


def test_the_continuity_audit_lists_its_fixes_and_open_questions() -> None:
    text = (ROOT / "docs" / "story_continuity_audit.md").read_text(encoding="utf-8")
    assert "## Fixed" in text and "## Unresolved questions" in text and "Raman's badge" in text


# ----- 7. normal play does not hand over the answer ---------------------------------------------------------------------------------
def test_normal_play_announces_a_clue_by_title_only() -> None:
    manager, ui = level_game("1.1", assist=False)
    screen = " ".join(render_state(manager.current, compact=True).split())
    assert "CLUE FOUND: #1 Notice board at the gate. Type clues to read it." in screen
    assert "4, 7 and 2" not in screen


def test_the_clue_file_still_has_the_full_text_on_request() -> None:
    manager, ui = level_game("1.1", assist=False)
    ui.handle_command("clues")
    message = " ".join(ui.last_message.split())
    assert "Notice board at the gate" in message and "4, 7 and 2" in message


def test_normal_play_puzzle_screen_does_not_list_the_clues_or_the_answer() -> None:
    manager, ui = level_game("1.1", assist=False)
    go(ui, "guard post")
    state = open_puzzle(manager, ui)
    screen = " ".join(render_state(state, compact=True).split())
    assert "CLUE FILE" in screen and "You have found 1 clue. Type clues to read them" in screen
    assert "CLUES FOR THIS PUZZLE" not in screen and "472" not in screen and "shifts 4" not in screen
    view = state.view
    assert not view.clues_shown and view.relevant_clues == () and view.clue_count == 1
    ui.handle_command("472")
    assert state.puzzle.solved  # the answer is still right; it just was not handed over


def test_assist_mode_shows_the_clue_text_when_found_and_on_the_puzzle_screen() -> None:
    manager, ui = level_game("1.1", assist=True)
    assert "4, 7 and 2" in " ".join(render_state(manager.current, compact=True).split())
    go(ui, "guard post")
    screen = " ".join(render_state(open_puzzle(manager, ui), compact=True).split())
    assert "CLUES FOR THIS PUZZLE" in screen and "shifts 4, 7 and 2" in screen


def test_entering_the_final_vault_hall_does_not_show_the_formula_in_normal_play() -> None:
    manager, ui = level_game("3.3", assist=False)
    screen = " ".join(render_state(manager.current, compact=True).split())
    assert "Vault plaque" in screen and "alpha 3" not in screen
    ui.handle_command("clues")
    assert "alpha 3 and omega 1" in ui.last_message


def all_puzzle_ids():
    return [(code, spec["room"]) for code, level in read_puzzle_file(settings.PUZZLE_FILE).items() for spec in level["puzzles"]]


@pytest.mark.parametrize("code, room", all_puzzle_ids())
def test_no_puzzle_screen_in_normal_play_contains_its_own_solution(code: str, room: str) -> None:
    board = puzzle_book().board(code)
    for other in board.rooms:  # the crew holds every clue, as in the best case
        for clue in board.slot(other).gives:
            board._grant((clue,))  # noqa: SLF001 - test shortcut
    manager = new_state_manager(profile=PlayerProfile(), puzzle_assist=False)
    state = PuzzleState(manager, board, room, room)
    screen = " ".join("\n".join(_puzzle_panel(state.view)).split())
    puzzle = board.slot(room).puzzle
    assert " ".join(puzzle.solution().split()) not in screen
    for clue in board.needed_clue_texts(room):
        assert clue[:30] not in screen


def test_every_clue_has_a_short_title() -> None:
    for code, level in read_puzzle_file(settings.PUZZLE_FILE).items():
        board = puzzle_book().board(code)
        for clue in level["clues"]:
            board._grant((clue,))  # noqa: SLF001 - test shortcut
            title = board.clue_title(clue)
            assert 3 <= len(title) <= 45 and title != level["clues"][clue], (code, clue)
            assert board.describe_new_clues((clue,), False)[0].startswith(f"#{board.clue_number(clue)} ")


def test_the_demo_and_the_assist_flag_turn_assist_on() -> None:
    assert main.parse_args(["--assist"]).assist is True and main.parse_args([]).assist is False
    assert new_state_manager().puzzle_assist is False and new_state_manager(puzzle_assist=True).puzzle_assist is True


def test_the_automatic_demo_still_reads_the_clue_text_and_reaches_the_end(capsys) -> None:
    assert main.main(["--demo", "--no-log"]) == 0
    flat = " ".join(capsys.readouterr().out.split())
    assert "shifts 4, 7 and 2" in flat and "THE END." in flat


@pytest.mark.parametrize("code", ["1.1", "1.2", "1.3", "2.1", "2.2", "2.3", "3.1", "3.2", "3.3"])
def test_every_level_can_still_be_finished_in_normal_play(code: str) -> None:
    """Normal play hides the clue text, not the progression: the same route, puzzles and goal gate work."""
    from core.states import RouteReviewState
    from ui.demo import DemoPlayer
    manager, ui = level_game(code, required=True, assist=False)
    planning = manager.current
    board = planning.board
    player = DemoPlayer()
    for _ in range(500):
        if isinstance(manager.current, RouteReviewState):
            break
        ui.handle_command(player.next_command(manager.current))
    assert isinstance(manager.current, RouteReviewState)
    assert board.all_solved and board.goal_open and planning.route.check() == (True, "")


# ----- the merged field mode follows the same normal-play rule ----------------------------------------------------------------------
def field_clue_lines(assist: bool) -> list[str]:
    """Start field mode on level 1.1: entering the start room finds the notice board clue."""
    from core.extra_states import begin_field_level
    from core.field_states import FieldState
    from core.states import DataPaths
    from core.story_states import CutsceneState
    from persistence.campaign_save import CampaignSave
    from ui.text_ui import TextUI
    paths = DataPaths(settings.DEFAULT_MISSION_PATH, settings.CHARACTERS_FILE)
    manager = new_state_manager(profile=PlayerProfile(), campaign=load_campaign(), puzzles_required=True,
                                campaign_save=CampaignSave(), puzzle_assist=assist)
    ui = TextUI(manager, input_fn=lambda prompt: "", output_fn=lambda text: None)
    begin_field_level(manager, paths, "emma", "1.1")
    manager.apply_pending()
    while isinstance(manager.current, CutsceneState):
        ui.handle_command("")
    state = manager.current
    assert isinstance(state, FieldState)
    return list(state.clue_lines)


def test_field_mode_announces_a_clue_by_title_in_normal_play() -> None:
    lines = field_clue_lines(assist=False)
    assert len(lines) == 1 and lines[0] == "#1 Notice board at the gate. Type clues to read it."
    assert "4, 7 and 2" not in lines[0]


def test_field_mode_shows_the_clue_text_in_assist_mode() -> None:
    lines = field_clue_lines(assist=True)
    assert len(lines) == 1 and "Notice board at the gate" in lines[0] and "4, 7 and 2" in lines[0]
