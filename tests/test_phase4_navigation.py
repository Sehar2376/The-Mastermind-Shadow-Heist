"""Phase 4 navigation / input fixes in the Panda3D window (offscreen):
* every text screen has a working command box (the "type m1 ..." instructions work), shortcuts never fire while typing;
* developer level select: M1 / M2 / M3 and every level can be selected (highlighted) and launch EXACTLY that level;
* Escape closes the topmost thing only; puzzles: BACK never costs an attempt and keeps the panel, a solved puzzle closes
  by itself with a completion message, an unfinished one never does (all 31 puzzles);
* the pause and caught screens have Resume / Restart / Leave buttons.
"""
import pytest

pytest.importorskip("panda3d")

import settings  # noqa: E402
from core.bootstrap import new_state_manager  # noqa: E402
from core.events import Action  # noqa: E402
from core.extra_states import LevelSelectState, begin_field_level  # noqa: E402
from core.field_states import FieldState  # noqa: E402
from core.states import DataPaths  # noqa: E402
from persistence.campaign_save import CampaignSave  # noqa: E402
from persistence.profile import PlayerProfile  # noqa: E402
from story.campaign import load_campaign  # noqa: E402
from story.rules import puzzle_book  # noqa: E402
from ui.panda_app import make_app  # noqa: E402

PATHS = DataPaths(settings.DEFAULT_MISSION_PATH, settings.CHARACTERS_FILE)
CAMPAIGN = load_campaign()
LEVELS = [(m.number, lv.code) for m in CAMPAIGN.missions for lv in m.levels]


@pytest.fixture(scope="module")
def app():
    manager = new_state_manager(profile=PlayerProfile(), campaign=CAMPAIGN, puzzles_required=True,
                                campaign_save=CampaignSave())
    window = make_app(manager, headless=True, size=(640, 400))
    yield window
    window.destroy()


def to_hq(app):
    from core.states import HeadquartersState
    manager = app.manager
    manager.reset(HeadquartersState(manager, PATHS))
    manager.apply_pending()
    app.refresh()


def open_level_select(app):
    to_hq(app)
    app.submit(app.manager.current and _option(app.manager.current, "level select"))
    assert isinstance(app.manager.current, LevelSelectState)
    return app.manager.current


def _option(state, words):
    for i, opt in enumerate(state.options):
        if words in str(getattr(opt, "label", opt)).lower():
            return str(i + 1)
    raise AssertionError(words)


def _buttons(app):
    return {b["text"]: b for b in app._buttons if hasattr(b, "__getitem__") and isinstance(b["text"], str)}


def _walk_to_launch(app):
    """After START: follow the story pages until the level itself is running; return the launched level code."""
    manager = app.manager
    for _ in range(400):
        manager.apply_pending()
        state = manager.current
        if isinstance(state, FieldState):
            return state.level_code
        name = type(state).__name__
        if name in ("MissionBriefingState", "RoutePlanningState"):
            return manager.session.level_code
        app.submit("")
    raise AssertionError("the level never started")


# ----- typing --------------------------------------------------------------------------------------------------
def test_text_screens_have_a_focused_command_box_and_shortcuts_do_not_fire_while_typing(app):
    state = open_level_select(app)
    assert not app.entry.isHidden() and app.entry["focus"]
    assert "TYPE A COMMAND" in app.entry_label.getText()
    for key in ("p", "b", "r", "m", "j", "e"):
        app.messenger.send(key)
    app.manager.apply_pending()
    assert app.manager.current is state and not app._journal_open


@pytest.mark.parametrize("number", [1, 2, 3])
def test_typing_m1_m2_m3_starts_that_mission(app, number):
    open_level_select(app)
    app.entry.enterText(f"M{number}")
    app.entry.commandFunc(None) if False else app.submit(app.entry.get())
    code = _walk_to_launch(app)
    assert code == next(c for n, c in LEVELS if n == number)
    assert app.manager.session.mission.number == number


def test_typing_nonsense_gives_feedback_and_stays(app):
    state = open_level_select(app)
    app.submit("zzz")
    assert app.manager.current is state and app.ui.last_message


# ----- developer level select ----------------------------------------------------------------------------------
@pytest.mark.parametrize("number", [1, 2, 3])
def test_mission_buttons_highlight_and_launch_that_mission(app, number):
    state = open_level_select(app)
    app._select_mission(number)
    chosen = state.entries[state.cursor]
    assert chosen.mission_number == number
    labels = _buttons(app)
    assert any(t.startswith(f"START LEVEL {chosen.code}") for t in labels)
    assert f"> LEVEL {chosen.code}" in labels
    app.submit("ok")
    assert _walk_to_launch(app) == chosen.code


@pytest.mark.parametrize("index,code", [(i, c) for i, (_n, c) in enumerate(LEVELS)])
def test_every_level_can_be_selected_and_launches_exactly_that_level(app, index, code):
    state = open_level_select(app)
    app._select_level((index + 4) % len(LEVELS))  # change the selection first ...
    app._select_level(index)                       # ... then pick the level under test
    assert state.cursor == index and f"> LEVEL {code}" in _buttons(app)
    app.submit("ok")
    assert _walk_to_launch(app) == code


def test_level_select_field_mode_launches_the_selected_level_in_3d_and_back_works(app):
    for index in (8, 3, 0):
        state = open_level_select(app)
        app._toggle_level_mode()
        assert state.field_mode
        app._select_level(index)
        app.submit("ok")
        launched = _walk_to_launch(app)
        assert isinstance(app.manager.current, FieldState) and launched == LEVELS[index][1]
    state = open_level_select(app)
    app.escape()
    assert type(app.manager.current).__name__ == "HeadquartersState"


# ----- escape order --------------------------------------------------------------------------------------------
def to_field(app, code="1.1"):
    manager = app.manager
    begin_field_level(manager, PATHS, "emma", code)
    manager.apply_pending()
    while not isinstance(manager.current, FieldState):
        app.submit("")
        manager.apply_pending()
    app.refresh()
    manager.current.sim.enemies.clear()
    return manager.current


def test_escape_closes_the_topmost_layer_first(app):
    state = to_field(app)
    app._toggle_map()
    app.toggle_journal()
    app.toggle_settings()
    assert app.escape() == "settings" and app._journal_open and app.map.full
    assert app.escape() == "journal" and app.map.full
    assert app.escape() == "map" and not app.map.full
    assert state.sim.state.name == "RUNNING"
    assert app.escape() == "pause" and state.sim.state.name == "PAUSED"
    labels = _buttons(app)
    assert {"RESUME (P / Esc)", "RESTART THIS LEVEL (R)", "LEAVE THE LEVEL (B)"} <= set(labels)
    labels["RESUME (P / Esc)"]["command"](*labels["RESUME (P / Esc)"]["extraArgs"])
    assert state.sim.state.name == "RUNNING"


# ----- all 31 puzzles: back, reopen, complete -------------------------------------------------------------------
PUZZLES = [(code, room) for code in [c for _n, c in LEVELS] for room in puzzle_book().board(code).rooms
           if puzzle_book().board(code).slot(room).puzzle is not None]


@pytest.mark.parametrize("code,room", PUZZLES, ids=[f"{c}-{r}" for c, r in PUZZLES])
def test_puzzle_back_keeps_everything_and_a_solved_puzzle_closes_itself(app, code, room):
    state = to_field(app, code)
    state.board.missing_clues = lambda _room: ()  # open the terminal without first solving the ones before it
    tile = next(t for t, r in state.sim.level.terminals if r == room)
    state.sim.player.x, state.sim.player.y = tile[0] + 0.5, tile[1] + 0.5
    app.field_action(Action.INTERACT)
    app.refresh()
    puzzle_state = app.manager.current
    puzzle = puzzle_state.puzzle
    attempts = puzzle.attempts_left
    model = app.puzzle_iface
    plan = model.plan(puzzle.solution())
    for action in plan[:2]:
        app.press_interface(*action)
    if model.kind == "password":
        app.entry.enterText(puzzle.solution()[:2])
        app.refresh()
    partial = model.answer()
    # an unfinished puzzle never closes by itself
    for _ in range(90):
        app.update_frame(1 / 30)
    assert app.manager.current is puzzle_state
    # BACK (Escape): no attempt used, not solved, back in the level
    assert app.escape() == "puzzle"
    app.manager.apply_pending()
    assert app.manager.current is state and puzzle.attempts_left == attempts and not puzzle.solved
    # reopen: the panel is as it was left
    app.field_action(Action.INTERACT)
    app.refresh()
    assert app.puzzle_iface is model and model.answer() == partial
    # complete it: it closes by itself, says so, and the level counts it
    for action in plan:
        app.press_interface(*action)
    if model.kind == "password":
        app.entry.enterText(puzzle.solution())
    app._submit_answer()
    assert puzzle.solved
    for _ in range(95):  # Phase 2: it closes after 2.6 s, so the ACCESS GRANTED stamp can be seen
        app.update_frame(1 / 30)
    assert app.manager.current is state
    assert "PUZZLE COMPLETE" in app.toast.getText()
    assert state.board.slot(room).puzzle.solved


# ----- the infected in the real 3D window (offscreen) ------------------------------------------------------------
def test_in_the_window_an_infected_patrols_sees_chases_and_catches_and_the_caught_screen_has_buttons(app):
    manager = app.manager
    begin_field_level(manager, PATHS, "emma", "1.1")
    manager.apply_pending()
    while not isinstance(manager.current, FieldState):
        app.submit("")
        manager.apply_pending()
    app.refresh()
    state = manager.current
    sim = state.sim
    enemy = sim.enemies[0]
    start = (enemy.x, enemy.y)
    for _ in range(60):
        app.update_frame(1 / 30)
    assert enemy.state.name == "PATROL" and (enemy.x, enemy.y) != start          # it walks its approved route
    # stand right in front of it, in the open: it sees, chases and bites (final update: a bite wounds, never kills
    # at once); staying in its reach, the player bleeds out
    fx, fy = enemy.facing
    sim.player.x, sim.player.y = enemy.x + fx * 2.0, enemy.y + fy * 2.0
    seen = set()
    for _ in range(300):
        app.update_frame(1 / 30)
        seen.add(enemy.state.name)
        if sim.bites:
            break
    assert "CHASE" in seen or "ATTACK" in seen
    assert sim.state.name == "RUNNING" and sim.bites == 1 and sim.bleeding
    for _ in range(30 * 120):
        sim.player.x, sim.player.y = enemy.x + 0.4, enemy.y
        app.update_frame(1 / 30)
        if sim.state.name == "CAUGHT":
            break
    assert sim.state.name == "CAUGHT" and sim.caught_by == "blood loss"
    app.refresh()
    labels = _buttons(app)
    assert {"TRY AGAIN (R)", "LEAVE THE LEVEL (B)"} <= set(labels)
    labels["TRY AGAIN (R)"]["command"](*labels["TRY AGAIN (R)"]["extraArgs"])
    assert manager.current.sim.state.name == "RUNNING"
