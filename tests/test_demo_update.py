"""Demo update (5 Dec 2026): in Auto-Play the infected are real and hunt the robot, which escapes like a player; and on
screen a zombie never stands inside Emma, Ryan or a companion (visual only: the simulation is unchanged)."""
import math

import pytest

pytest.importorskip("panda3d")

import settings  # noqa: E402
from core.bootstrap import new_state_manager  # noqa: E402
from core.extra_states import begin_field_level  # noqa: E402
from core.field_states import FieldState  # noqa: E402
from core.states import DataPaths  # noqa: E402
from persistence.campaign_save import CampaignSave  # noqa: E402
from persistence.profile import PlayerProfile  # noqa: E402
from story.campaign import load_campaign  # noqa: E402
from ui.autoplay import AutoPlay  # noqa: E402
from ui.field_view import BODY_GAP, DODGE_GAP, FieldView  # noqa: E402
from ui.panda_app import make_app  # noqa: E402
from world.enemy import EnemyState  # noqa: E402
from world.simulation import FieldSimulation  # noqa: E402

PATHS = DataPaths(settings.DEFAULT_MISSION_PATH, settings.CHARACTERS_FILE)


@pytest.fixture(scope="module")
def app():
    manager = new_state_manager(profile=PlayerProfile(), campaign=load_campaign(), puzzles_required=True,
                                campaign_save=CampaignSave())
    window = make_app(manager, headless=True, size=(640, 400))
    yield window
    window.destroy()


def to_field(app, code):
    manager = app.manager
    begin_field_level(manager, PATHS, "emma", code)
    manager.apply_pending()
    while not isinstance(manager.current, FieldState):
        app.submit("")
        manager.apply_pending()
    app.refresh()
    return manager.current


def test_a_zombie_is_never_drawn_inside_a_person_or_a_wall(app):
    state = to_field(app, "1.1")
    world = state.sim.world
    x, y = 4.5, 3.5  # the middle of the start room
    for ex, ey in ((x + 0.1, y), (x, y + 0.3), (x - 0.2, y - 0.2), (x, y)):
        dx, dy = FieldView._keep_apart(ex, ey, [(x, y)], world)
        assert math.hypot(dx - x, dy - y) >= BODY_GAP - 1e-6
    far = FieldView._keep_apart(x + 2.0, y, [(x, y)], world)
    assert far == (x + 2.0, y)  # far enough: drawn exactly where the simulation has it
    edge = FieldView._keep_apart(1.2, 3.5, [(1.6, 3.5)], world)  # pushing west would enter the wall: it stays put
    assert world.walkable(int(edge[0]), int(edge[1]))


def test_the_view_keeps_zombies_apart_but_the_simulation_is_untouched(app):
    state = to_field(app, "1.1")
    sim = state.sim
    enemy = sim.enemies[0]
    sim.pause()
    sim.player.x, sim.player.y = enemy.x + 0.2, enemy.y
    app.view.update(state, 1 / 30, False, "walk")
    drawn = app.view.enemies[enemy.enemy_id].root.getPos()
    assert math.hypot(drawn.x - sim.player.x, -drawn.y - sim.player.y) >= BODY_GAP - 1e-3
    assert (enemy.x, enemy.y) == (sim.enemies[0].x, sim.enemies[0].y)  # the infected did not move in the simulation
    sim.resume()


def test_companions_step_aside_and_hide_with_the_lead(app):
    state = to_field(app, "1.1")
    sim = state.sim
    if not app.view.followers:
        pytest.skip("no companions in this session")
    cid, body = app.view.followers[0]
    app.view.update(state, 1 / 30, False, "walk")
    fx, fy = app.view.follower_points[cid]
    enemy = sim.enemies[0]
    enemy.x, enemy.y = fx + 0.3, fy
    for _ in range(30):
        app.view.update(state, 1 / 30, False, "walk")
    nx, ny = app.view.follower_points[cid]
    assert math.hypot(nx - enemy.x, ny - enemy.y) > 0.3 + 0.1  # it moved away from the zombie
    assert sim.world.walkable(int(nx), int(ny))
    sim.in_hiding = sim.player.tile
    app.view.update(state, 1 / 30, False, "walk")
    assert body.root.isHidden()  # the whole team ducks out of sight while the lead hides
    sim.in_hiding = None


def test_demo_pacing_is_only_on_the_auto_play_simulation(app):
    state = to_field(app, "1.1")
    real = FieldSimulation(state.sim.level, 1)
    robot = AutoPlay(app, "emma")
    robot._demo_pacing(state)
    for enemy in state.sim.enemies:  # the demo run's objects carry the pacing ...
        assert "sees" in vars(enemy) and "hear" in vars(enemy)
    for enemy in real.enemies:  # ... a normal simulation never does
        assert "sees" not in vars(enemy) and "hear" not in vars(enemy)
    assert "catch_player" not in vars(real)
    # the pacing: a calmed infected leaves the robot alone; an attack never ends the level, bleeding out does
    enemy = state.sim.enemies[0]
    state.sim.player.x, state.sim.player.y = enemy.x + 0.5, enemy.y
    robot._calm_down(state.sim, [enemy])
    assert not enemy.sees(state.sim) and not enemy.breathes_near(state.sim)
    state.sim.catch_player(enemy.enemy_id)
    assert state.sim.state.name == "RUNNING"
    state.sim.catch_player("blood loss")
    assert state.sim.state.name == "CAUGHT"


def test_the_real_game_infected_still_catch_and_wound(app):
    state = to_field(app, "1.1")
    sim = state.sim
    enemy = sim.enemies[0]
    assert "sees" not in vars(enemy) and "catch_player" not in vars(sim)
    sim.player.x, sim.player.y = enemy.x + 0.5, enemy.y
    enemy.state, enemy._attack_time = EnemyState.ATTACK, settings.ENEMY_ATTACK_TIME
    sim.step(settings.FIELD_STEP, (0.0, 0.0))
    # final update (11 Dec 2026): a real attack bites (blood lost, bleeding), never instant death
    assert sim.state.name == "RUNNING" and sim.bites == 1 and sim.bleeding
    assert sim.blood <= settings.BLOOD_MAX - settings.BITE_DAMAGE


def test_the_robot_escapes_real_hunts_in_a_level(app):
    """One level of Auto-Play with REAL infected: it is hunted, escapes, and still clears the level."""
    app.start_autoplay("emma", pace=0.02)
    robot = app.autoplay
    for _ in range(200000):
        if app.autoplay is None or "LEVEL CLEARED 1.2" in robot.log:
            break
        app.update_frame(1 / 30)
    assert "LEVEL CLEARED 1.1" in robot.log and "LEVEL CLEARED 1.2" in robot.log
    assert robot.encounters >= 2 and robot.escapes
    assert set(robot.escapes) <= {"hid", "held breath", "outran", "let go"}
    assert robot.wound_shown and robot.treated >= 1  # the one scripted wound, then T
    assert robot.restarts == 0
    app.stop_autoplay()
