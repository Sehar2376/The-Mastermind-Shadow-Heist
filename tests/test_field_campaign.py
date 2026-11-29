"""The 3D campaign: with manager.field_campaign on, New Game plays every story level in field mode (walking),
keeps every puzzle, clue and scene, saves progress after each level, and Continue resumes there.
The route planner stays available from the briefing. Runs without Panda3D (pure game logic)."""

from __future__ import annotations

import pytest

import settings
from core.bootstrap import new_state_manager
from core.events import Action
from core.field_states import FieldState
from core.puzzle_states import PuzzleState
from core.states import DataPaths, MissionBriefingState, RoutePlanningState
from core.story_states import begin_level
from persistence.campaign_save import CampaignSave
from persistence.profile import PlayerProfile
from story.campaign import load_campaign
from story.session import CampaignSession

PATHS = DataPaths(settings.DEFAULT_MISSION_PATH, settings.CHARACTERS_FILE)


def new_manager(tmp_path, lead="emma", code=None):
    campaign = load_campaign()
    manager = new_state_manager(profile=PlayerProfile(), campaign=campaign, puzzles_required=True,
                                campaign_save=CampaignSave(tmp_path / "campaign.json"), puzzle_assist=True)
    manager.field_campaign = True
    manager.session = CampaignSession(campaign, lead) if code is None else CampaignSession.starting_at(campaign, lead, code)
    manager.session.test_mode = False
    begin_level(manager, PATHS)
    manager.apply_pending()
    return manager


def skip_scenes(manager, limit=400):
    for _ in range(limit):
        if isinstance(manager.current, (FieldState, MissionBriefingState)):
            return
        manager.handle_action(Action.CONFIRM)
        manager.apply_pending()


def clear_level(manager):
    """Walk the level the way a player would: visit every room, solve every terminal, use the exit."""
    state = manager.current
    assert isinstance(state, FieldState)
    sim = state.sim
    for _round in range(8):
        for room, (x, y, w, h) in sim.level.rooms:
            sim.player.x, sim.player.y = x + w / 2, y + h / 2
            state.tick(0.05, (0.0, 0.0))
        for tile, room in sim.level.terminals:
            slot = state.board.slot(room)
            if slot.puzzle.solved or state.board.is_locked(room):
                continue
            sim.player.x, sim.player.y = tile[0] + 0.5, tile[1] + 0.5
            state.interact()
            manager.apply_pending()
            puzzle = manager.current
            assert isinstance(puzzle, PuzzleState)
            puzzle.submit_answer(puzzle.puzzle.solution())
            assert puzzle.puzzle.solved
            puzzle.handle_action(Action.BACK)
            manager.apply_pending()
            assert manager.current is state
    assert state.solved == state.total_puzzles and state.can_exit
    ex, ey = sim.level.exit
    sim.player.x, sim.player.y = ex + 0.5, ey + 0.5
    state.interact()
    manager.apply_pending()


def test_the_briefing_starts_the_3d_level_and_the_route_planner_stays_available(tmp_path):
    manager = new_manager(tmp_path)
    skip_scenes(manager)
    briefing = manager.current
    assert isinstance(briefing, MissionBriefingState)
    briefing.handle_action(Action.CONFIRM)
    manager.apply_pending()
    assert isinstance(manager.current, FieldState) and manager.current.level_code == "1.1"
    manager.current.handle_action(Action.BACK)          # back to the briefing, nothing lost
    manager.apply_pending()
    skip_scenes(manager)
    assert isinstance(manager.current, MissionBriefingState)
    manager.current.start_route_planner()               # the classic planner on demand
    manager.apply_pending()
    assert isinstance(manager.current, RoutePlanningState)


@pytest.mark.parametrize("lead", ["emma", "ryan"])
def test_a_whole_mission_is_played_in_3d_and_saved_after_each_level(tmp_path, lead):
    manager = new_manager(tmp_path, lead)
    for expected in ("1.1", "1.2", "1.3"):
        skip_scenes(manager)
        if isinstance(manager.current, MissionBriefingState):
            manager.current.handle_action(Action.CONFIRM)
            manager.apply_pending()
        assert isinstance(manager.current, FieldState) and manager.current.level_code == expected
        clear_level(manager)
        saved = CampaignSave(tmp_path / "campaign.json").progress
        assert saved is not None and saved.lead_id == lead and saved.next_level != expected
        assert manager.session.results[-1].code == expected


def test_every_level_of_all_three_missions_can_be_cleared_in_3d(tmp_path):
    campaign = load_campaign()
    for code in campaign.level_codes():
        manager = new_manager(tmp_path, "emma", code)
        skip_scenes(manager)
        manager.current.handle_action(Action.CONFIRM)
        manager.apply_pending()
        assert isinstance(manager.current, FieldState) and manager.current.level_code == code
        session = manager.session
        clear_level(manager)
        assert session.results[-1].code == code


def test_continue_resumes_the_3d_campaign_at_the_saved_level(tmp_path):
    manager = new_manager(tmp_path)
    skip_scenes(manager)
    manager.current.handle_action(Action.CONFIRM)
    manager.apply_pending()
    clear_level(manager)
    saved = CampaignSave(tmp_path / "campaign.json").progress
    assert saved.next_level == "1.2"
    fresh = new_state_manager(profile=PlayerProfile(), campaign=load_campaign(), puzzles_required=True,
                              campaign_save=CampaignSave(tmp_path / "campaign.json"))
    assert fresh.campaign_save.exists and fresh.campaign_save.progress.next_level == "1.2"
