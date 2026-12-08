"""Phase 4 in the Panda3D window (offscreen): environment, puzzle panels, group, syndrome cards, Auto-Play controls.
They skip when Panda3D is not installed. The full Auto-Play campaigns run in scripts/autoplay_check.py (long)."""
import json
from pathlib import Path

import pytest

pytest.importorskip("panda3d")

import settings  # noqa: E402
from core.bootstrap import new_state_manager  # noqa: E402
from core.events import Action  # noqa: E402
from core.extra_states import SyndromeFileState, begin_field_level  # noqa: E402
from core.field_states import FieldState  # noqa: E402
from core.puzzle_states import PuzzleState  # noqa: E402
from core.states import DataPaths  # noqa: E402
from persistence.campaign_save import CampaignSave  # noqa: E402
from persistence.profile import PlayerProfile  # noqa: E402
from story.campaign import load_campaign  # noqa: E402
from story.syndrome import load_syndrome  # noqa: E402
from ui.panda_app import make_app  # noqa: E402

PATHS = DataPaths(settings.DEFAULT_MISSION_PATH, settings.CHARACTERS_FILE)


@pytest.fixture(scope="module")
def app():
    manager = new_state_manager(profile=PlayerProfile(), campaign=load_campaign(), puzzles_required=True,
                                campaign_save=CampaignSave())
    window = make_app(manager, headless=True, size=(640, 400))
    yield window
    window.destroy()


def to_field(app, lead="emma", code="1.1"):
    manager = app.manager
    begin_field_level(manager, PATHS, lead, code)
    manager.apply_pending()
    while not isinstance(manager.current, FieldState):
        app.submit("")
        manager.apply_pending()
    app.refresh()
    return manager.current


def test_room_skins_are_carved_and_split_without_changing_the_grid(app):
    state = to_field(app)
    rows_before = list(state.sim.level.rows)
    assert app.view.carve_report, "no room model was carved"
    assert sum(r["doorway_removed"] for r in app.view.carve_report.values()) > 0
    assert app.view._uppers, "no wall parts were split off for the camera cut-away"
    assert list(state.sim.level.rows) == rows_before


def test_server_room_parts_are_textured_and_the_two_rooms_scale_evenly():
    from ui import field_view
    assert field_view.UNTEXTURED_ROOMS == ("server_room", "room_2")  # Phase 2: room_2's grey parts too
    for room, fix in field_view.EVEN_SCALE.items():
        assert 0.3 < fix < 1.0, room


@pytest.mark.parametrize("lead,code,expected", [("emma", "1.1", ["ryan"]), ("emma", "2.1", ["ryan", "sophia"]),
                                                ("ryan", "3.1", ["emma", "sophia", "daniel"])])
def test_the_mission_group_follows_the_lead(app, lead, code, expected):
    state = to_field(app, lead, code)
    assert [cid for cid, _ in app.view.followers] == expected
    sim_enemies = [(e.enemy_id, e.x, e.y) for e in state.sim.enemies]
    state.sim.enemies.clear()
    app.press("d")
    for _ in range(40):
        app.update_frame(1 / 30)
    app.release("d")
    px, py = state.sim.player.x, state.sim.player.y
    for _cid, body in app.view.followers:
        pos = body.root.getPos()
        assert abs(pos.x - px) + abs(-pos.y - py) < 6
    assert sim_enemies is not None


def test_followers_never_change_the_simulation(app):
    """Same keys, same frames: the simulation ends identical with and without the group."""
    results = []
    for with_group in (True, False):
        state = to_field(app, "emma", "2.1")
        if not with_group:
            for _cid, body in app.view.followers:
                body.root.removeNode()
            app.view.followers = []
        else:
            assert len(app.view.followers) == 2
        for key, count in (("d", 30), ("s", 25), ("a", 20)):
            app.press(key)
            for _ in range(count):
                app.update_frame(1 / 30)
            app.release(key)
        sim = state.sim
        results.append((round(sim.player.x, 6), round(sim.player.y, 6), sim.state.name,
                        [(e.enemy_id, round(e.x, 6), round(e.y, 6), e.state.name) for e in sim.enemies]))
    assert results[0] == results[1]


def test_story_pages_play_the_mission_video_behind_them(app):
    """Phase 2: the group picture behind the story was replaced by the story video clips (darkened), with the text
    on a black panel: mission 2 plays the burning city, memories play the ruins."""
    from ui.video_backdrop import clip_for
    manager = app.manager
    begin_field_level(manager, PATHS, "ryan", "2.1")
    manager.apply_pending()
    app.refresh()
    seen = set()
    for _ in range(80):
        if isinstance(manager.current, FieldState):
            break
        state = manager.current
        scene = getattr(state, "scene", None)
        if app._mode == "dialogue" and scene is not None:
            assert app.group_art.isHidden()
            if app.video_bg.card is not None:
                seen.add((app.video_bg.name, scene.is_flashback))
                assert app.video_bg.name == clip_for(2, flashback=scene.is_flashback)
        app.next_line()
        manager.apply_pending()
        app.refresh()
    assert ("fire", False) in seen
    assert app.video_bg.card is None or app.video_bg._want == 0.0  # the level has no video behind it


def test_hollow_syndrome_is_four_cards_with_the_exact_text(app):
    manager = app.manager
    manager.push(SyndromeFileState(manager))
    manager.apply_pending()
    app.refresh()
    file = load_syndrome()
    raw = json.loads(Path(settings.SYNDROME_FILE).read_text(encoding="utf-8"))
    cards = app.syndrome_card_text
    assert len(cards) == 4 == len(file.stages)
    for (number, name, body), stage in zip(cards, file.stages):
        assert (number, name) == (stage.number, stage.name)
        assert body == (f"Symptoms: {stage.symptoms}\n\nBehaviour: {stage.behaviour}\n\n"
                        f"Consequences: {stage.consequences}")
    text = json.dumps(raw)
    for stage in file.stages:
        assert json.dumps(stage.symptoms)[1:-1] in text
    app.submit("back")
    manager.apply_pending()


def test_a_puzzle_is_solved_through_its_panel_in_the_window(app):
    state = to_field(app, "emma", "1.1")
    tile, room = next((t, r) for t, r in state.sim.level.terminals if not state.board.is_locked(r))
    state.sim.enemies.clear()
    state.sim.player.x, state.sim.player.y = tile[0] + 0.5, tile[1] + 0.5
    app.field_action(Action.INTERACT)
    app.refresh()
    puzzle = app.manager.current
    assert isinstance(puzzle, PuzzleState) and app.puzzle_iface is not None
    assert "PUZZLE INTERFACE" in app.console.getText()
    for action in app.puzzle_iface.plan(puzzle.puzzle.solution()):
        app.press_interface(*action)
    assert app.entry.get() == puzzle.puzzle.solution()
    app._submit_answer()
    assert puzzle.puzzle.solved


def test_autoplay_pause_resume_exit_and_the_real_save_is_untouched(app, tmp_path):
    save, profile = tmp_path / "campaign.json", tmp_path / "profile.json"
    manager = new_state_manager(profile=PlayerProfile(profile), campaign=load_campaign(), puzzles_required=True,
                                campaign_save=CampaignSave(save))
    old = (app.manager, app.ui)
    from ui.text_ui import TextUI
    app._switch_manager(manager, TextUI(manager, input_fn=lambda prompt: "", output_fn=lambda text: None))
    app.refresh()
    try:
        before = (save.exists(), profile.read_bytes() if profile.exists() else None)
        app.start_autoplay("ryan", pace=0.02)
        ap = app.autoplay
        assert app.manager is not manager and ap is not None
        for _ in range(4000):
            app.update_frame(1 / 30)
            if isinstance(app.manager.current, FieldState):
                break
        assert isinstance(app.manager.current, FieldState)
        for _ in range(60):
            app.update_frame(1 / 30)
        app.toggle_autoplay_pause()
        sim = app.manager.current.sim
        here = (sim.player.x, sim.player.y)
        for _ in range(60):
            app.update_frame(1 / 30)
        assert (sim.player.x, sim.player.y) == here and sim.state.name == "PAUSED"
        app.toggle_autoplay_pause()
        for _ in range(120):
            app.update_frame(1 / 30)
        assert (sim.player.x, sim.player.y) != here
        app.stop_autoplay()
        assert app.autoplay is None and app.manager is manager
        assert type(manager.current).__name__ == "HeadquartersState"
        assert app.last_autoplay.exited
        after = (save.exists(), profile.read_bytes() if profile.exists() else None)
        assert before == after
    finally:
        app._switch_manager(*old)


@pytest.mark.parametrize("lead", ["emma", "ryan"])
def test_autoplay_plays_the_whole_story(app, lead):
    """Every level and puzzle, by walking (no teleporting), back to the real HQ; the real save/profile untouched."""
    real = app.manager
    save_before = real.campaign_save.progress
    app.start_autoplay(lead, pace=0.02)
    robot = app.autoplay
    for _ in range(400000):
        if app.autoplay is None:
            break
        app.update_frame(1 / 30)
    assert robot.finished and not robot.exited
    assert robot.levels_cleared == ["1.1", "1.2", "1.3", "2.1", "2.2", "2.3", "3.1", "3.2", "3.3"]
    assert robot.puzzles_solved == 31
    # demo update (5 Dec 2026): the infected are real; the robot is hunted and escapes like a player, never restarting
    assert robot.encounters >= 9 and robot.restarts == 0
    assert {"hid", "held breath"} <= set(robot.escapes) and robot.wound_shown and robot.treated >= 1
    biggest, prev = 0.0, None
    for i, (code, x, y) in enumerate(robot.positions):
        if prev is not None and prev[0] == code and i not in robot.restart_frames:
            biggest = max(biggest, abs(x - prev[1]) + abs(y - prev[2]))
        prev = (code, x, y)
    assert 0 < biggest < 0.3
    assert app.manager is real and real.campaign_save.progress == save_before
    assert not real.profile.completed_levels(lead)


def test_a_wrong_panel_answer_shows_its_message_and_costs_one_attempt(app):
    state = to_field(app, "emma", "1.1")
    tile, room = next((t, r) for t, r in state.sim.level.terminals if not state.board.is_locked(r)
                      and not state.board.slot(r).puzzle.solved)
    state.sim.enemies.clear()
    state.sim.player.x, state.sim.player.y = tile[0] + 0.5, tile[1] + 0.5
    app.field_action(Action.INTERACT)
    app.refresh()
    puzzle = app.manager.current
    before = puzzle.puzzle.attempts_left
    model = app.puzzle_iface
    for action in model.plan(puzzle.puzzle.solution()):
        app.press_interface(*action)
    if model.kind == "keypad":
        app.press_interface("back")
        app.press_interface("add", "1" if puzzle.puzzle.solution()[-1] != "1" else "2")
    app._submit_answer()
    app.refresh()
    assert puzzle.puzzle.attempts_left == before - 1
    assert "WRONG" in app.console.getText().upper()
    app.submit("return")
