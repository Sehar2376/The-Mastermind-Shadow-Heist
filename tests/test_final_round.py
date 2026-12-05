"""Final implementation round (29 Nov 2026): automatic doors, Chapter Select (unlocked / replayable levels kept apart
from developer testing and from the save), voice assignments, and the approved room-to-level mapping.
Runs without Panda3D."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

import settings
from core.bootstrap import new_state_manager
from core.events import Action
from core.extra_states import ChapterSelectState
from core.field_states import FieldState
from core.puzzle_states import PuzzleState
from core.states import DataPaths, HeadquartersState, MissionBriefingState
from core.story_states import begin_level
from mission.loader import load_mission
from persistence.campaign_save import CampaignSave
from persistence.profile import PlayerProfile
from story import voice_map
from story.campaign import load_campaign
from story.session import CampaignSession
from world.levelgen import build_level
from world.simulation import FieldSimulation

ROOT = Path(__file__).resolve().parents[1]
PATHS = DataPaths(settings.DEFAULT_MISSION_PATH, settings.CHARACTERS_FILE)


# ----- doors ------------------------------------------------------------------------------------------------------
def _level(code="1.1", enemies=1):
    campaign = load_campaign()
    _, lv = campaign.find_level(code)
    mission = load_mission(lv.path)
    return build_level(mission, tuple(loc.id for loc in mission.locations[:3]), enemies)


@pytest.mark.parametrize("code", ["1.1", "1.2", "1.3", "2.1", "2.2", "2.3", "3.1", "3.2", "3.3"])
def test_every_level_has_doors_and_stays_solvable(code):
    level = _level(code, 3)
    sim = FieldSimulation(level)
    doors = sim.world.find("D")
    assert doors, "every room entrance has a door"
    for x, y in doors:
        assert sim.world.solid(x, y), "doors start closed"
    for tile, _room in level.terminals:
        assert sim.path_exists(level.start, tile)
    assert sim.path_exists(level.start, level.exit)


def test_a_door_opens_when_the_player_comes_up_and_closes_behind():
    level = _level()
    sim = FieldSimulation(level)
    door = sim.world.find("D")[0]
    sim.player.x, sim.player.y = door[0] + 0.5, door[1] + 1.5
    sim.step(0.05, (0.0, 0.0))
    assert sim.world.door_open(*door) and door in sim.doors_opened
    sim.player.x, sim.player.y = level.start[0] + 0.5, level.start[1] + 0.5
    if min(abs(door[0] - level.start[0]), abs(door[1] - level.start[1])) > 3:
        for enemy in sim.enemies:
            enemy.x, enemy.y = level.start[0] + 0.5, level.start[1] + 0.5
        sim.step(0.05, (0.0, 0.0))
        assert not sim.world.door_open(*door)


def test_closed_doors_block_walking_and_sight():
    level = _level()
    sim = FieldSimulation(level)
    x, y = sim.world.find("D")[0]
    assert not sim.world.walkable(x, y) and sim.world.blocks_sight(x, y)
    sim.world.open_door(x, y)
    assert sim.world.walkable(x, y) and not sim.world.blocks_sight(x, y)
    assert sim.world.close_door(x, y) and sim.world.solid(x, y)


def test_the_infected_still_patrol_through_doors():
    level = _level("3.3", 3)
    sim = FieldSimulation(level)
    start = [(e.x, e.y) for e in sim.enemies]
    for _ in range(1200):
        sim.step(0.05, (0.0, 0.0))
    assert any(abs(e.x - s[0]) + abs(e.y - s[1]) > 0.5 for e, s in zip(sim.enemies, start))
    assert len(sim.doors_opened) > 0


# ----- Chapter Select ---------------------------------------------------------------------------------------------
def _manager(tmp_path):
    return new_state_manager(profile=PlayerProfile(tmp_path / "profile.json"), campaign=load_campaign(),
                             puzzles_required=True, campaign_save=CampaignSave(tmp_path / "campaign.json"),
                             puzzle_assist=True)


def _clear_field_level(manager):
    state = manager.current
    sim = state.sim
    for _ in range(4):
        for room, (x, y, w, h) in sim.level.rooms:
            sim.player.x, sim.player.y = x + w / 2, y + h / 2
            state.tick(0.05, (0.0, 0.0))
        for tile, room in sim.level.terminals:
            if state.board.slot(room).puzzle.solved or state.board.is_locked(room):
                continue
            sim.player.x, sim.player.y = tile[0] + 0.5, tile[1] + 0.5
            state.interact()
            manager.apply_pending()
            puzzle = manager.current
            assert isinstance(puzzle, PuzzleState)
            puzzle.submit_answer(puzzle.puzzle.solution())
            puzzle.handle_action(Action.BACK)
            manager.apply_pending()
    ex, ey = sim.level.exit
    sim.player.x, sim.player.y = ex + 0.5, ey + 0.5
    state.interact()
    manager.apply_pending()


def _to(manager, kind, limit=400):
    for _ in range(limit):
        if isinstance(manager.current, kind):
            return manager.current
        manager.handle_action(Action.CONFIRM)
        manager.apply_pending()
    raise AssertionError(type(manager.current).__name__)


def test_chapter_select_lists_only_unlocked_levels_and_replay_never_touches_the_save(tmp_path):
    manager = _manager(tmp_path)
    manager.field_campaign = True
    manager.session = CampaignSession(manager.campaign, "ryan")
    begin_level(manager, PATHS)
    manager.apply_pending()
    _to(manager, MissionBriefingState).start_exploration()
    manager.apply_pending()
    _clear_field_level(manager)
    saved = manager.campaign_save.progress
    assert saved.lead_id == "ryan" and saved.next_level == "1.2"
    assert manager.profile.completed_levels("ryan") == {"1.1"}
    assert PlayerProfile(tmp_path / "profile.json").completed_levels("ryan") == {"1.1"}  # kept between runs
    chapters = ChapterSelectState(manager, PATHS, "ryan")
    assert chapters.unlocked == [("1.1", "replay"), ("1.2", "continue")]
    assert ChapterSelectState(manager, PATHS, "emma").unlocked == []  # Emma has not played: nothing unlocked
    # replay 1.1: the level plays, the story around it plays, the save stays at 1.2
    manager.switch(chapters)
    manager.apply_pending()
    chapters._start("1.1", "replay")
    manager.apply_pending()
    assert manager.session.replay and not manager.session.test_mode
    _to(manager, MissionBriefingState).start_exploration()
    manager.apply_pending()
    assert isinstance(manager.current, FieldState) and manager.current.level_code == "1.1"
    _clear_field_level(manager)
    _to(manager, ChapterSelectState)
    after = manager.campaign_save.progress
    assert (after.lead_id, after.next_level, after.results) == (saved.lead_id, saved.next_level, saved.results)


def test_headquarters_offers_chapter_select_only_when_something_is_unlocked(tmp_path):
    manager = _manager(tmp_path)
    labels = [o.label for o in HeadquartersState(manager, PATHS).options]
    assert settings.TEXT_MENU_CHAPTERS not in labels
    manager.profile.mark_completed("emma", "1.1")
    labels = [o.label for o in HeadquartersState(manager, PATHS).options]
    assert settings.TEXT_MENU_CHAPTERS in labels and settings.TEXT_MENU_LEVEL_SELECT in labels  # testing stays apart


# ----- voices -----------------------------------------------------------------------------------------------------
def test_voice_assignments():
    v = voice_map.voice_for
    assert [v(w) for w in ("Emma", "Ryan", "Sophia", "Daniel", "Daniel (to Sophia)", "Dr. Rourke", "Rourke")] == \
        ["emma", "ryan", "sophia", "daniel", "daniel", "rourke", "rourke"]
    assert v("Professor (radio)") == v("Professor") == "professor_radio"   # before the reveal: radio filter
    assert v("Voss") == "professor"                                         # after the reveal: clean
    assert v("") == v("Narrator") == "narrator"
    for minor in ("Leah", "Hale", "Ines", "Noah"):
        assert v(minor) is None                                             # subtitles only (not approved)


def test_every_spoken_line_has_its_recording():
    from tools.voice_lines import spoken_lines
    rows = spoken_lines(load_campaign())
    assert len(rows) > 700
    voice_dir = ROOT / "assets" / "audio" / "voice"
    missing = [key for key, *_ in rows if not (voice_dir / f"{key}.ogg").is_file()]
    if len(missing) == len(rows):
        pytest.skip("voice files not generated in this copy")
    assert not missing, f"{len(missing)} lines have no recording"


# ----- rooms ------------------------------------------------------------------------------------------------------
def test_room_mapping_uses_real_rooms_and_installed_approved_models():
    data = json.loads((ROOT / "data" / "room_models.json").read_text(encoding="utf-8"))
    manifest = json.loads((ROOT / "assets" / "manifest.json").read_text(encoding="utf-8"))
    by_id = {e["id"]: e for e in manifest["assets"]}
    names = set()
    campaign = load_campaign()
    for mission in campaign.missions:
        for level in mission.levels:
            names |= {loc.name for loc in load_mission(level.path).locations}
    for room, model in data["rooms"].items():
        assert room in names, room
        entry = by_id[model]
        assert entry["category"] == "room" and entry["in_project"], model
        assert (ROOT / "assets" / entry["file"]).is_file(), model
    unmapped = names - set(data["rooms"])
    assert unmapped == {"Service Yard", "Gear Chamber", "Maintenance Duct", "Sealed Chute"}
    assert data["rooms"]["Locked Cabinet"] == "silent_hill_2_examination_room" and data["rooms"]["Symbol Wall"] == "room_2"
