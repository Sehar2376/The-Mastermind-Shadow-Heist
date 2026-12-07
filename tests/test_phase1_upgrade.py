"""Phase 1 upgrade (7 Dec 2026): Player / Developer Mode, sound-first infected, survival, Mission 3 balance, the
navigation pointer, and the new window screens (settings, in-game menu, Field Guide, mission briefing)."""
import pytest

import settings
from world.enemy import EnemyState
from world.simulation import FieldSimulation, Level

HALL = ["#" * 22] + ["#" + "." * 20 + "#"] * 5 + ["#" * 22]


def sim_of(rows, start, patrols, seed=1):
    return FieldSimulation(Level("t", tuple(rows), start, None, (), (), tuple(patrols)), seed)


def put(sim, tile, mode="walk"):
    sim.player.x, sim.player.y = tile[0] + 0.5, tile[1] + 0.5
    sim.player.mode = mode


# ----- sound first ------------------------------------------------------------------------------------------------
def test_standing_still_in_plain_view_is_safe_unless_right_next_to_the_infected():
    sim = sim_of(HALL, (10, 3), [((2, 3),)])
    enemy = sim.enemies[0]
    put(sim, (6, 3))
    enemy.facing = (1, 0)
    assert not enemy.sees(sim)                      # 4 tiles away, in front, clear line: not seen any more
    sim.advance(3.0, (0, 0))
    assert enemy.state is EnemyState.PATROL         # standing still and silent: nothing happens
    put(sim, (3, 3))
    enemy.x, enemy.y = 2.5, 3.5
    assert enemy.sees(sim)                          # right next to it: seen


def test_running_is_heard_far_away_walking_only_close_and_sneaking_not_at_all():
    assert settings.FIELD_NOISE["sneak"] == 0.0
    assert settings.FIELD_NOISE["run"] > settings.FIELD_NOISE["walk"] > settings.FIELD_HEARING_THRESHOLD
    for mode, heard in (("run", True), ("sneak", False)):
        sim = sim_of(HALL, (18, 3), [((2, 3),)])
        enemy = sim.enemies[0]
        put(sim, (6, 3), mode)
        sim.advance(0.6, (1, 0), mode)              # moving away from it, about 6 tiles off
        assert (enemy.state is EnemyState.INVESTIGATE) is heard, mode


def test_a_chasing_infected_follows_your_footsteps_but_loses_you_when_you_go_quiet():
    sim = sim_of(HALL, (18, 3), [((2, 3),)])
    enemy = sim.enemies[0]
    enemy.x, enemy.y = 8.1, 3.5
    put(sim, (9, 3))                                # 1.4 tiles: close enough to be seen
    enemy.facing = (1, 0)
    sim.advance(0.05, (0, 0))
    assert enemy.state is EnemyState.CHASE
    sim.advance(4.0, (1, 0), "run")                 # out of sight, but running: it keeps on your trail
    assert enemy.state in (EnemyState.CHASE, EnemyState.ATTACK)
    if enemy.state is EnemyState.CHASE:
        enemy.x, enemy.y = 2.5, 1.5                 # far behind now; you stop and stay quiet
        sim.advance(settings.ENEMY_LOSE_SIGHT_TIME + 0.5, (0, 0))
        assert enemy.state is not EnemyState.CHASE


def test_mission_3_is_easier_than_before():
    assert settings.SCREAMER_LOUDNESS < 16.0 and settings.SCREAMER_COOLDOWN > 8.0
    strong = settings.ZOMBIE_TYPES["strong"]
    assert strong["hearing"] < 1.5 and strong["search"] < 14.0
    assert settings.ZOMBIE_TYPES_BY_COUNT[3] == ("normal", "strong", "screamer")   # the same three types


# ----- the real levels: lockers, treatment, the next goal ----------------------------------------------------------
pytest.importorskip("panda3d")  # the rest builds the story levels through the game's own states

from core.bootstrap import new_state_manager  # noqa: E402
from core.extra_states import (ChapterSelectState, CharacterCollectionState, begin_field_level,  # noqa: E402
                               collection_reveals)
from core.field_states import FieldState  # noqa: E402
from core.states import DataPaths, HeadquartersState  # noqa: E402
from persistence.campaign_save import CampaignSave  # noqa: E402
from puzzles.base import PuzzleStatus  # noqa: E402
from persistence.profile import PlayerProfile  # noqa: E402
from story.campaign import load_campaign  # noqa: E402
from story.collection import ORDER  # noqa: E402

PATHS = DataPaths(settings.DEFAULT_MISSION_PATH, settings.CHARACTERS_FILE)


def manager():
    return new_state_manager(profile=PlayerProfile(), campaign=load_campaign(), puzzles_required=True,
                             campaign_save=CampaignSave())


@pytest.fixture(scope="module")
def app():
    from ui.panda_app import make_app
    window = make_app(manager(), headless=True, size=(800, 450))
    window.audio._settings_file = None
    yield window
    window.destroy()


def to_field(app, code):
    begin_field_level(app.manager, PATHS, "emma", code)
    app.manager.apply_pending()
    while not isinstance(app.manager.current, FieldState):
        app.submit("")
        app.manager.apply_pending()
    app.refresh()
    return app.manager.current


@pytest.mark.parametrize("code", ["1.1", "1.2", "1.3", "2.1", "2.2", "2.3", "3.1", "3.2", "3.3"])
def test_every_room_but_the_start_room_has_a_hiding_locker(app, code):
    sim = to_field(app, code).sim
    start = sim.room_at(sim.level.start)
    rooms_with = set(sim.hiding_spots.values())
    for room, _rect in sim.level.rooms:
        if room != start:
            assert room in rooms_with, (code, room)
    assert start not in rooms_with


def test_solving_a_puzzle_gives_a_treatment_and_t_uses_it(app):
    state = to_field(app, "1.1")
    sim = state.sim
    assert sim.treatments_left == settings.TREATMENTS_PER_LEVEL == 1
    rooms = [room for _tile, room in sim.level.terminals]
    # solve through the puzzles' own state, as the game does
    for room in rooms:
        puzzle = state.board.slot(room).puzzle
        if not puzzle.solved:
            puzzle._status = PuzzleStatus.SOLVED
        state.puzzle_closed(room)
        state.puzzle_closed(room)                     # closing it again gives nothing more
    assert sim.treatments_left == min(settings.TREATMENTS_MAX, 1 + len(rooms))
    sim.bleeding = True
    assert state.treat() and not sim.bleeding
    assert sim.treatments_left == min(settings.TREATMENTS_MAX, 1 + len(rooms)) - 1


def test_the_next_goal_is_the_next_checkpoint_then_terminals_then_the_exit(app):
    state = to_field(app, "1.1")
    goal = state.next_goal()
    assert goal["kind"] == "checkpoint" and "checkpoint 1" in goal["label"]
    state.visited |= set(state.mission.checkpoints)
    goal = state.next_goal()
    assert goal["kind"] in ("terminal", "exit")


# ----- Player / Developer Mode ---------------------------------------------------------------------------------
def test_the_game_starts_in_player_mode_and_developer_mode_reveals_everything():
    m = manager()
    assert m.dev_mode is False
    assert collection_reveals(m) == {}
    m.dev_mode = True
    assert collection_reveals(m) == {cid: 2 for cid in ORDER}
    chapters = ChapterSelectState(m, PATHS, "emma")
    assert len(chapters.unlocked) == 9 and {k for _c, k in chapters.unlocked} == {"dev"}
    m.dev_mode = False
    assert ChapterSelectState(m, PATHS, "emma").unlocked == []


def test_a_developer_level_from_chapters_is_a_replay_that_saves_nothing():
    m = manager()
    m.dev_mode = True
    chapters = ChapterSelectState(m, PATHS, "emma")
    m.switch(chapters)
    m.apply_pending()
    chapters._start("2.3", "dev")
    assert m.session.replay is True and m.session.level_code == "2.3"
    assert m.campaign_save.progress is None


def test_main_menu_player_mode_is_simple_and_the_corner_switch_opens_developer_mode(app):
    app.manager.dev_mode = False
    app.manager.switch(HeadquartersState(app.manager, PATHS))
    app.manager.apply_pending()
    app._screen_key = None
    app.refresh()
    labels = [str(b["text"]) for b in app._buttons]
    assert "WATCH THE STORY" not in labels and not any("[TEST]" in x for x in labels)
    chip = [str(n["text"]) for n in app._mode_chip_nodes]
    assert chip == ["PLAYER MODE", "SWITCH TO DEVELOPER"]
    app.toggle_dev_mode()
    assert app.popup_title == "SWITCH TO DEVELOPER MODE?"
    app.close_popup()
    app.set_dev_mode(True)
    labels = [str(b["text"]) for b in app._buttons]
    assert "WATCH THE STORY" in labels and any("[TEST]" in x for x in labels)
    assert [str(n["text"]) for n in app._mode_chip_nodes] == ["DEVELOPER MODE", "SWITCH TO PLAYER"]
    app.manager.switch(CharacterCollectionState(app.manager))
    app.manager.apply_pending()
    app.refresh()
    assert all(not e.locked for e in app.manager.current.entries)
    app.set_dev_mode(False)


# ----- settings, in-game menu, Field Guide, briefing ---------------------------------------------------------------
def test_settings_page_has_every_control_in_five_groups(app):
    app.manager.switch(HeadquartersState(app.manager, PATHS))
    app.manager.apply_pending()
    app.refresh()
    app.toggle_settings()
    texts = []
    for node in app._settings_nodes[0].findAllMatches("**/+TextNode"):
        texts.append(node.node().getText())
    joined = " ".join(texts)
    for group in ("SOUND", "VOICE", "DISPLAY", "SURVIVAL MODE", "ADVANCED"):
        assert group in joined
    assert set(app.settings_sliders) == {"music", "sfx", "dialogue", "narration"}
    for b in (app.brightness_button, app.camera_button, app.assistant_button, app.scare_button, app.graphics_button):
        assert b["text"]
    before = app.view.scare_effects
    app.scare_button.commandFunc(None)
    assert app.view.scare_effects is not before
    app.scare_button.commandFunc(None)
    app.toggle_settings()


def test_in_game_menu_and_the_field_guide(app):
    to_field(app, "1.1")
    app.toggle_game_menu()
    assert app.popup_title == "MENU"
    app.close_popup()
    app.show_controls_help()
    guide = app._guide
    assert guide is not None and guide.page == 0
    state = app.manager.current
    t0 = state.sim.time
    for _ in range(10):
        app.update_frame(1 / 30)
    assert state.sim.time == t0                           # the level waits while the guide is open
    for _ in range(4):
        guide.next()
    assert guide.page == 4 and guide.shown_pages == {0, 1, 2, 3, 4}
    guide.prev()
    assert guide.page == 3
    assert app.escape() == "guide" and app._guide is None
    for _ in range(3):
        app.update_frame(1 / 30)
    assert state.sim.time > t0


def test_the_briefing_is_a_picture_page_and_enter_starts_the_level(app):
    from core.story_states import begin_level
    from story.session import CampaignSession
    session = CampaignSession.starting_at(app.manager.campaign, "emma", "2.2")
    session.test_mode = True
    app.manager.session = session
    begin_level(app.manager, PATHS)
    app.manager.apply_pending()
    app._screen_key = None
    app.refresh()
    assert app._mode == "briefing"
    labels = [str(b["text"]) for b in app._buttons]
    assert any("ENTER THE LEVEL" in x for x in labels)
    shown = " ".join(n.getText() for n in app._cards if hasattr(n, "getText"))
    assert "LEVEL 2.2" in shown and "THE CONTAINMENT ZONE" in shown and "LEVEL 5 OF 9" in shown
    assert "Airlock" in shown and "Safe Room" in shown           # the route, from the briefing itself
    app._advance_key()                                          # Enter
    assert isinstance(app.manager.current, FieldState)
