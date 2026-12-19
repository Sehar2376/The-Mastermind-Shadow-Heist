"""Camera and How-to-Play update (two separate, visual-only changes).

1. EAGLE EYE: an elevated survival-horror view at a whole-room distance, smooth follow, never inside the character,
   walls on the camera's side cut away while walls beside and behind the player stay.
2. HOW TO PLAY (after "First time playing"): the same words, drawn as a styled guide; buttons unchanged.
"""
import math

import pytest

import settings
from ui.howto_screen import parse_guide

pytest.importorskip("panda3d")

from core.bootstrap import new_state_manager  # noqa: E402
from core.extra_states import begin_field_level  # noqa: E402
from core.field_states import FieldState  # noqa: E402
from core.states import DataPaths, InstructionsState  # noqa: E402
from panda3d.core import Point3  # noqa: E402
from persistence.campaign_save import CampaignSave  # noqa: E402
from persistence.profile import PlayerProfile  # noqa: E402
from story.campaign import load_campaign  # noqa: E402
from ui import theme  # noqa: E402
from ui.field_view import (EAGLE_DIST, EAGLE_MAX, EAGLE_MIN, OVERHEAD, THIRD_PERSON, TP_MAX)  # noqa: E402
from ui.panda_app import make_app  # noqa: E402

PATHS = DataPaths(settings.DEFAULT_MISSION_PATH, settings.CHARACTERS_FILE)


@pytest.fixture(scope="module")
def app():
    manager = new_state_manager(profile=PlayerProfile(), campaign=load_campaign(), puzzles_required=True,
                                campaign_save=CampaignSave())
    window = make_app(manager, headless=True, size=(800, 450))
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
    return app.manager.current


def on_screen(app, point) -> bool:
    p = app.cam.getRelativePoint(app.render, Point3(*point))
    p2 = Point3()
    return app.camLens.project(p, p2) and -1 <= p2.x <= 1 and -1 <= p2.y <= 1


# ----- 1. eagle eye --------------------------------------------------------------------------------------------
def test_zooming_out_of_third_person_enters_eagle_eye_at_room_distance(app):
    to_field(app)
    view = app.view
    view.set_camera_mode(THIRD_PERSON)
    view.tp_dist = TP_MAX - 0.1
    app._zoom(1.2)
    assert view.camera_mode == OVERHEAD and view.cam_dist == pytest.approx(EAGLE_DIST)
    for _ in range(30):
        app._zoom(1.2)
    assert view.cam_dist == pytest.approx(EAGLE_MAX)      # zoom out stops at a sensible height
    for _ in range(30):
        app._zoom(0.9)
        if view.camera_mode != OVERHEAD:
            break
        assert view.cam_dist >= EAGLE_MIN                  # never a close-up while in eagle eye
    assert view.camera_mode == THIRD_PERSON               # past the closest room view it goes back down


@pytest.mark.parametrize("code", ["1.1", "2.2", "3.3"])
def test_eagle_eye_keeps_the_whole_character_in_view_and_never_comes_near_it(app, code):
    state = to_field(app, code)
    view = app.view
    view.set_camera_mode(OVERHEAD)
    sim = state.sim
    for yaw in (0.0, 90.0, 180.0, 270.0):
        view.cam_yaw = yaw
        for _ in range(3):
            app.update_frame(1 / 30)
        px, py = sim.player.x, sim.player.y
        cam = app.camera.getPos()
        assert math.dist(cam, (px, -py, 1.0)) >= EAGLE_MIN * 0.9
        for z in (0.0, 0.9, 1.8):                            # feet, waist and head on screen
            assert on_screen(app, (px, -py, z))
    view.set_camera_mode(THIRD_PERSON)


def test_eagle_eye_follows_smoothly_and_snaps_on_a_teleport(app):
    state = to_field(app)
    view = app.view
    view.set_camera_mode(OVERHEAD)
    sim = state.sim
    view._camera(sim.player.x, sim.player.y, 1 / 30)
    x0 = sim.player.x
    steps, prev = [], app.camera.getPos()
    for i in range(1, 60):
        view._camera(x0 + 0.08 * i, sim.player.y, 1 / 30)   # walking pace
        pos = app.camera.getPos()
        steps.append((pos - prev).length())
        prev = pos
        assert abs(view._eagle_focus[0] - (x0 + 0.08 * i)) < 0.5  # never far behind the player
    assert max(steps) < 0.12                               # no jumps
    view._camera(x0 + 20.0, sim.player.y, 1 / 30)          # a teleport (new spot): no long glide
    assert view._eagle_focus[0] == pytest.approx(x0 + 20.0)
    view.set_camera_mode(THIRD_PERSON)


def test_eagle_eye_cutaway_is_one_fixed_height_everywhere(app):
    """19 Dec 2026: the eagle eye cuts every wall at the same height (a fixed doll's-house cut), so rooms never pop in
    and out while the player walks (the old slanted cut followed the player)."""
    from ui.field_view import EAGLE_WALL_CUT
    state = to_field(app)
    view = app.view
    view.set_camera_mode(OVERHEAD)
    px, py = state.sim.player.x, state.sim.player.y
    for yaw in (0.0, 90.0):
        view.cam_yaw = yaw
        app.update_frame(1 / 30)
        plane = view._plane_node.getPlane()
        for dx, dy in ((0, 3.0), (2.0, 0), (0, -1.5), (-4.0, 2.0)):      # every side of the player alike
            assert plane.distToPlane(Point3(px + dx, -py + dy, 1.7)) > 0   # wall tops above the cut: removed
            assert plane.distToPlane(Point3(px + dx, -py + dy, 0.5)) < 0   # the lower walls and furniture: kept
    assert abs(plane.distToPlane(Point3(px, -py, EAGLE_WALL_CUT))) < 1e-4  # the cut is at EAGLE_WALL_CUT
    view.set_camera_mode(THIRD_PERSON)


# ----- 2. how to play --------------------------------------------------------------------------------------------
def guide_lines(app, state):
    return theme.clean_screen(app._render(state, wide=True))


def test_the_guide_keeps_every_word_of_the_instructions():
    for lines in (settings.TEXT_STORY_INSTRUCTIONS, settings.TEXT_INSTRUCTIONS):
        rows = ["HOW TO PLAY", "", *lines]
        guide = parse_guide(rows)
        assert guide is not None
        assert guide.words() == [w for w in " ".join(rows).split() if w != "*"]  # same words and order (a red mark replaces "*")
    story = parse_guide(["HOW TO PLAY", "", *settings.TEXT_STORY_INSTRUCTIONS])
    kinds = [kind for _, items in story.sections for kind, _, _ in items]
    assert kinds.count("step") == 4 and kinds.count("tip") == 6


def test_how_to_play_shows_the_styled_guide_with_the_same_buttons(app):
    manager = app.manager
    manager.switch(InstructionsState(manager, PATHS))      # HOW TO PLAY (the first-time question was replaced in Phase 2)
    manager.apply_pending()
    app.refresh()
    state = manager.current
    assert isinstance(state, InstructionsState)
    assert app._howto is not None and app.console.node().getText() == ""
    shown = " ".join(app._howto.text_nodes[i].node().getText() for i in range(len(app._howto.text_nodes)))
    for line in guide_lines(app, state):
        for word in line.split():
            assert word == "*" or word in shown                            # every word on the old screen is on the new one
    labels = [b["text"] for b in app._buttons]
    assert any("CONTINUE" in str(x).upper() for x in labels) and any("BACK" in str(x).upper() for x in labels)
    for _ in range(90):                                     # 3 seconds: the entrance has finished
        app.update_frame(1 / 30)
    assert app._howto.settled()
    assert all(node.getSa() == pytest.approx(1.0) for node, *_ in app._howto._anim)
    z1 = app._howto.title_np.getZ()
    app.update_frame(0.5)
    assert abs(app._howto.title_np.getZ() - z1) < 0.02      # the float is small
    app.submit("")                                          # continue: same behaviour as before (main menu)
    manager.apply_pending()
    app.refresh()
    assert type(manager.current).__name__ == "HeadquartersState"
    assert app._howto is None                               # the guide is gone with the screen


def test_a_typed_help_message_falls_back_to_the_plain_text(app):
    manager = app.manager
    manager.switch(InstructionsState(manager, PATHS))
    manager.apply_pending()
    app.refresh()
    assert app._howto is not None
    app.ui.last_message = "some other message"
    app.refresh()
    assert app._howto is None and "HOW TO PLAY" in app.console.node().getText()  # plain text is back
    app.ui.last_message = ""
