"""Third-person camera correction: the camera stays behind and above the player, keeps clear of the body, never
goes through walls, and follows smoothly. (Eagle eye has its own tests in test_camera_howto_update.py.)"""
import collections
import math

import pytest

pytest.importorskip("panda3d")

import settings  # noqa: E402
from core.bootstrap import new_state_manager  # noqa: E402
from core.extra_states import begin_field_level  # noqa: E402
from core.field_states import FieldState  # noqa: E402
from core.states import DataPaths  # noqa: E402
from panda3d.core import Point3  # noqa: E402
from persistence.campaign_save import CampaignSave  # noqa: E402
from persistence.profile import PlayerProfile  # noqa: E402
from story.campaign import load_campaign  # noqa: E402
from ui.field_view import EAGLE_DIST, EAGLE_PITCH, OVERHEAD, THIRD_PERSON, TP_BODY_GAP, TP_MIN  # noqa: E402
from ui.panda_app import make_app  # noqa: E402

PATHS = DataPaths(settings.DEFAULT_MISSION_PATH, settings.CHARACTERS_FILE)


@pytest.fixture(scope="module")
def app():
    manager = new_state_manager(profile=PlayerProfile(), campaign=load_campaign(), puzzles_required=True,
                                campaign_save=CampaignSave())
    window = make_app(manager, headless=True, size=(640, 360))
    window.audio._settings_file = None
    yield window
    window.destroy()


def to_field(app, code="1.1"):
    begin_field_level(app.manager, PATHS, "emma", code)
    app.manager.apply_pending()
    while not isinstance(app.manager.current, FieldState):
        app.submit("")
        app.manager.apply_pending()
    app.refresh()
    app.view.set_camera_mode(THIRD_PERSON)
    return app.manager.current


def gap(view, px, py):
    cx, cy, _ = view._cam_pos
    return math.hypot(cx - px, cy + py)


def sealed(world, x, y):
    """A one-tile airlock between two closed doors: no camera has room there."""
    around = [world.tile_at(x + dx, y + dy) if world.in_bounds(x + dx, y + dy) else "#"
              for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))]
    return sum(t not in ("#", "D") for t in around) == 0


@pytest.mark.parametrize("code", ["1.1", "2.2", "3.3"])
def test_the_camera_keeps_clear_of_the_body_everywhere_and_in_every_direction(app, code):
    state = to_field(app, code)
    view, world = app.view, state.sim.world
    tiles = [(x, y) for y in range(world.height) for x in range(world.width) if world.walkable(x, y)]
    worst = []
    for x, y in tiles[::4]:
        if sealed(world, x, y):
            continue
        for yaw in (0.0, 90.0, 180.0, 270.0):
            view.cam_yaw = yaw
            view._cam_pos = None
            view._camera(x + 0.5, y + 0.5, 1 / 30)
            worst.append((gap(view, x + 0.5, y + 0.5), x, y, yaw))
    assert min(worst)[0] >= 0.5, min(worst)                 # never on the player (body radius is about 0.25)
    close = sum(g < TP_BODY_GAP - 0.01 for g, *_ in worst)
    assert close <= len(worst) * 0.01                         # and nearly always the full gap


def test_walking_and_turning_through_the_level_keeps_the_gap_and_never_jumps_into_the_body(app):
    state = to_field(app, "1.1")
    view, world, sim = app.view, state.sim.world, state.sim
    start = (int(sim.player.x), int(sim.player.y))
    prev, queue = {start: None}, collections.deque([start])
    while queue:
        cell = queue.popleft()
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            n = (cell[0] + dx, cell[1] + dy)
            if n not in prev and world.in_bounds(*n) and (world.walkable(*n) or world.tile_at(*n) == "D"):
                prev[n] = cell
                queue.append(n)
    path, far = [], cell
    while far:
        path.append(far)
        far = prev[far]
    path.reverse()
    for x, y in path:
        if world.tile_at(x, y) == "D":
            world.open_door(x, y)                              # in play the doors open as the player arrives
    px, py = start[0] + 0.5, start[1] + 0.5
    view._cam_pos = None
    gaps = []
    for x, y in path[1:]:
        tx, ty = x + 0.5, y + 0.5
        while math.hypot(tx - px, ty - py) > 1e-6:
            d = math.hypot(tx - px, ty - py)
            s = min(0.08, d)
            px, py = px + (tx - px) / d * s, py + (ty - py) / d * s
            facing = math.degrees(math.atan2(tx - px, -(ty - py))) if d > s else view.cam_yaw
            turn = (facing - view.cam_yaw + 540.0) % 360.0 - 180.0
            view.cam_yaw = (view.cam_yaw + turn * min(1.0, 2.5 / 30)) % 360.0  # turning with the walk
            sim.player.x, sim.player.y = px, py
            view._camera(px, py, 1 / 30)
            gaps.append(gap(view, px, py))
    assert len(gaps) > 300
    assert min(gaps) >= TP_BODY_GAP - 0.01
    let_out = [b - a for a, b in zip(gaps, gaps[1:])]
    assert max(let_out) < 0.35                               # moving away from a wall: the arm lets out smoothly


def test_the_camera_never_ends_up_behind_a_wall(app):
    state = to_field(app, "2.2")
    view, world = app.view, state.sim.world
    tiles = [(x, y) for y in range(world.height) for x in range(world.width) if world.walkable(x, y)]
    for x, y in tiles[::7]:
        for yaw in (45.0, 135.0, 225.0, 315.0):
            view.cam_yaw = yaw
            view._cam_pos = None
            view._camera(x + 0.5, y + 0.5, 1 / 30)
            cx, cy, cz = view._cam_pos
            gx, gy = int(math.floor(cx)), int(math.floor(-cy))
            assert world.in_bounds(gx, gy) and (world.walkable(gx, gy) or world.tile_at(gx, gy) == "D")


def test_close_to_a_wall_the_whole_body_stays_on_screen(app):
    state = to_field(app, "1.1")
    view = app.view
    sim = state.sim
    sim.player.x, sim.player.y = 22.5, 3.5                     # the short corridor next to the gate
    view.cam_yaw = 90.0
    view._cam_pos = None
    for _ in range(40):
        app.update_frame(1 / 30)
    assert view.base.camLens.getFov()[0] > 75.5                 # the lens widened a little
    for z in (0.02, 0.6, 1.12):                                 # feet, waist, top of the head
        p = app.cam.getRelativePoint(app.render, Point3(sim.player.x, -sim.player.y, z))
        p2 = Point3()
        assert app.camLens.project(p, p2) and -1 <= p2.x <= 1 and -1 <= p2.y <= 1
    sim.player.x, sim.player.y = 16.5, 3.5                     # the middle of a room: normal lens again
    for _ in range(60):
        app.update_frame(1 / 30)
    assert view.base.camLens.getFov()[0] == pytest.approx(75.0, abs=0.6)


def test_sealed_airlock_fades_the_character_instead_of_showing_the_inside(app):
    state = to_field(app, "1.1")
    view, world = app.view, state.sim.world
    spot = next((x, y) for y in range(world.height) for x in range(world.width)
                if world.walkable(x, y) and sealed(world, x, y))
    view._cam_pos = None
    view._camera(spot[0] + 0.5, spot[1] + 0.5, 1 / 30)
    assert view.player.root.getSa() < 1.0
    view._camera(16.5, 3.5, 1 / 30)
    view._cam_pos = None
    view._camera(16.5, 3.5, 1 / 30)
    assert not view.player.root.hasColorScale() or view.player.root.getSa() == pytest.approx(1.0)


def test_zoom_never_goes_closer_than_the_minimum_and_eagle_eye_sees_whole_rooms(app):
    to_field(app, "1.1")
    view = app.view
    assert TP_MIN >= 1.5
    view.set_camera_mode(OVERHEAD)
    assert (EAGLE_DIST, EAGLE_PITCH) == (8.8, 54.0)  # 20 Dec 2026: a room and its exits in view, the player still large
    assert view.cam_dist >= 6.5
    view.set_camera_mode(THIRD_PERSON)
