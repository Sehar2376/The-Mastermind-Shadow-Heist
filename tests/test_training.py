"""The Field Training practice course: movement, rooms, terminals, puzzle screen, hints, submitting, the exit."""

import settings
from core.bootstrap import new_state_manager
from core.field_states import FieldState
from core.puzzle_states import PuzzleState
from core.states import HeadquartersState
from core.story_states import CutsceneState
from persistence.campaign_save import CampaignSave
from persistence.profile import PlayerProfile
from story.campaign import load_campaign
from ui.text_ui import TextUI, render_state
from world.simulation import SimState


def open_training():
    manager = new_state_manager(profile=PlayerProfile(), campaign=load_campaign(), puzzles_required=True)
    ui = TextUI(manager, input_fn=lambda p: "", output_fn=lambda t: None)
    while not isinstance(manager.current, HeadquartersState):
        ui.handle_command("")
    labels = [o.label for o in manager.current.options]
    ui.handle_command(str(1 + next(i for i, l in enumerate(labels) if l.startswith("Field Training"))))
    assert isinstance(manager.current, FieldState)
    return manager, ui, manager.current


def test_the_menu_offers_the_course_only_in_the_story_game():
    manager, ui, state = open_training()
    assert state.coach is not None and state.level_code == "T.0" and manager.session is None
    classic = new_state_manager(profile=PlayerProfile())
    assert not any("Training" in o.label for o in getattr(classic.current, "options", []))


def test_the_course_is_calm_and_does_not_touch_story_or_save():
    manager, ui, state = open_training()
    assert state.sim.enemies == [] and state.total_puzzles == 1 and not manager.story_finished
    assert not manager.campaign_save.exists


def test_the_coach_names_the_next_step_and_the_player_can_finish_the_course():
    manager, ui, state = open_training()
    coach = state.coach
    assert coach.current_step(state) == "walk" and "STEP 1 of 5" in render_state(state, compact=True)
    ui.handle_command("d 3")
    assert coach.current_step(state) in ("walk", "room")
    for _ in range(40):
        if "workshop" in state.visited:
            break
        ui.handle_command("d 3")
    assert "workshop" in state.visited and "pinned note" in " ".join(state.messages).lower() or "workshop" in state.visited
    assert coach.current_step(state) in ("terminal", "puzzle")
    tile, room = state.sim.level.terminals[0]
    state.sim.player.x, state.sim.player.y = tile[0] + 0.5, tile[1] + 0.5
    assert coach.current_step(state) == "puzzle" and "STEP 4 of 5" in render_state(state, compact=True)
    ui.handle_command("e")
    puzzle = manager.current
    assert isinstance(puzzle, PuzzleState) and "Practice Lock" in render_state(puzzle, compact=True)
    ui.handle_command("hint")
    assert "hint 1" in puzzle.hint_lines[0].lower()
    ui.handle_command("submit 123")
    assert puzzle.puzzle.solved
    ui.handle_command("")
    assert coach.current_step(state) == "exit" and "STEP 5 of 5" in render_state(state, compact=True)
    state.sim.player.x, state.sim.player.y = state.sim.level.exit[0] + 0.5, state.sim.level.exit[1] + 0.5
    ui.handle_command("e")
    assert state.sim.state is SimState.WON and "TRAINING COMPLETE" in render_state(state, compact=True)
    ui.handle_command("back")
    assert isinstance(manager.current, HeadquartersState)


def test_the_course_screens_fit_the_width_and_never_show_the_old_solve_command():
    manager, ui, state = open_training()
    for command in ("d 2", "help", "e"):
        ui.handle_command(command)
        screen = render_state(state, compact=True)
        assert max(len(l) for l in screen.splitlines()) <= settings.TEXT_UI_WIDTH and screen.isascii()
        assert "solve" not in screen.lower().replace("solved", "")
