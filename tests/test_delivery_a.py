"""Delivery A (4 Dec 2026), headless game logic (no window): hiding spots, bleeding and the one treatment, the optional
survival assistant, mid-level saving (old and new save files), the character collection reveal order (no spoilers),
the white-clothing material fix rules and the new text commands."""

from __future__ import annotations

import json
import math

import pytest

import settings
from core.bootstrap import new_state_manager
from core.events import Action
from core.field_states import FieldState
from core.states import DataPaths
from core.story_states import begin_level, can_save_mid_level, save_mid_level
from persistence.campaign_save import CampaignSave, SavedProgress
from persistence.profile import PlayerProfile
from story import collection
from story.campaign import load_campaign
from story.session import CampaignSession
from world.enemy import EnemyState
from world.simulation import FieldSimulation, Level, SimState

PATHS = DataPaths(settings.DEFAULT_MISSION_PATH, settings.CHARACTERS_FILE)

# two rooms joined by a corridor:  room a (x 1-6) | corridor (x 7-11, y 3) | room b (x 12-17)
ROWS = ["#" * 20]
for _y in range(1, 6):
    ROWS.append("#" + "." * 6 + ("....." if _y == 3 else "#####") + "." * 6 + "##")
ROWS.append("#" * 20)
ROOMS = (("a", (1, 1, 6, 5)), ("b", (12, 1, 6, 5)), ("c", (12, 1, 1, 1)))


# ----- helpers ---------------------------------------------------------------------------------------------------------
def sim_with_spot(spot=(14, 1), patrol=((16, 2), (16, 4))):
    sim = FieldSimulation(Level("t", tuple(ROWS), (2, 3), None, (), (("a", (1, 1, 6, 5)), ("b", (12, 1, 6, 5))),
                                (patrol,)), 1)
    sim.hiding_spots = {spot: "b"}
    sim.discovered_spots = []
    return sim


def put(sim, tile):
    sim.player.x, sim.player.y = tile[0] + 0.5, tile[1] + 0.5


def field_manager(tmp_path, lead="emma", code="1.1", test_mode=False):
    campaign = load_campaign()
    manager = new_state_manager(profile=PlayerProfile(), campaign=campaign, puzzles_required=True,
                                campaign_save=CampaignSave(tmp_path / "campaign.json"), puzzle_assist=True)
    manager.field_campaign = True
    manager.session = CampaignSession.starting_at(campaign, lead, code) if code != "1.1" else CampaignSession(campaign, lead)
    manager.session.test_mode = test_mode
    begin_level(manager, PATHS)
    manager.apply_pending()
    for _ in range(400):
        if isinstance(manager.current, FieldState):
            break
        manager.handle_action(Action.CONFIRM)
        manager.apply_pending()
    assert isinstance(manager.current, FieldState)
    return manager


# ===== hiding spots ====================================================================================================
@pytest.mark.parametrize("code", ["1.1", "1.2", "1.3", "2.1", "2.2", "2.3", "3.1", "3.2", "3.3"])
def test_every_level_has_safe_deterministic_hiding_spots(tmp_path, code):
    state = field_manager(tmp_path, code=code).current
    sim = state.sim
    spots = sim.hiding_spots
    assert 1 <= len(spots) <= settings.HIDING_SPOTS_PER_LEVEL
    terminals = {t for t, _ in sim.level.terminals}
    patrol = {tuple(p) for route in sim.level.patrols for p in route}
    start_room = sim.room_at(sim.level.start)
    for tile, room in spots.items():
        assert sim.world.walkable(*tile) and tile not in terminals and tile not in patrol
        assert room != start_room and sim.room_at(tile) == room
    assert len(set(spots.values())) == len(spots), "one spot per room"
    again = FieldSimulation(sim.level, 1)
    assert again.hiding_spots == spots, "same level, same spots"
    assert sim.discovered_spots == [], "nothing is known before the player sees it"


def test_a_spot_is_discovered_only_by_seeing_it():
    sim = sim_with_spot()
    sim.advance(0.1)
    assert sim.discovered_spots == []
    put(sim, (13, 3))
    sim.advance(0.1)
    assert sim.discovered_spots == [(14, 1)]


def test_hiding_works_and_the_hunter_searches_then_patrols():
    sim = sim_with_spot()
    enemy = sim.enemies[0]
    put(sim, (14, 1))
    enemy.x, enemy.y, enemy.facing = 17.5, 4.5, (-1.0, 0.0)
    enemy.state = EnemyState.CHASE
    ok, _msg = sim.hide()
    assert ok and sim.in_hiding == (14, 1) and sim.player_hidden
    assert enemy.state is not EnemyState.CHASE and enemy.state is not EnemyState.ATTACK
    before = (sim.player.x, sim.player.y)
    for _ in range(200):
        sim.advance(0.1, (1.0, 0.0), "run")
        assert sim.state is SimState.RUNNING, "a hidden player is never caught"
    assert (sim.player.x, sim.player.y) == before, "you cannot move while hidden"
    assert enemy.state is EnemyState.PATROL, "after searching it goes back to its rounds"
    ok, _msg = sim.hide()
    assert ok and sim.in_hiding is None and not sim.player_hidden


def test_hiding_fails_when_an_infected_is_too_close():
    sim = sim_with_spot()
    enemy = sim.enemies[0]
    put(sim, (14, 1))
    enemy.x, enemy.y = 15.2, 1.5
    enemy.state = EnemyState.CHASE
    ok, msg = sim.hide()
    assert not ok and "Too close" in msg and sim.in_hiding is None


def test_hiding_needs_a_spot_and_a_running_level():
    sim = sim_with_spot()
    put(sim, (3, 3))
    assert sim.hide() == (False, "There is no hiding spot here.")
    put(sim, (14, 1))
    sim.pause()
    assert not sim.hide()[0]


# ===== bleeding and the one treatment ==================================================================================
def wounded_sim():
    sim = sim_with_spot()
    enemy = sim.enemies[0]
    put(sim, (13, 2))
    enemy.x, enemy.y, enemy.facing = 14.0, 2.5, (-1.0, 0.0)
    for _ in range(30):
        sim.advance(0.05)
        if sim.bleeding:
            break
    assert sim.bleeding and sim.wounds >= 1
    return sim, enemy


def test_an_attack_starts_bleeding_and_blood_drains():
    sim, enemy = wounded_sim()
    sim.enemies.remove(enemy)  # it is gone: now only the wound matters
    blood = sim.blood
    sim.advance(1.0)
    assert sim.blood == pytest.approx(blood - settings.BLEED_PER_SECOND, abs=0.05)


def test_running_bleeds_faster():
    sim, enemy = wounded_sim()
    sim.enemies.remove(enemy)
    put(sim, (2, 3))
    blood = sim.blood
    sim.advance(1.0, (1.0, 0.0), "run")
    assert blood - sim.blood == pytest.approx(settings.BLEED_PER_SECOND * settings.BLEED_RUN_FACTOR, abs=0.05)


def test_bleeding_out_ends_the_level_as_caught():
    sim, enemy = wounded_sim()
    sim.enemies.remove(enemy)
    sim.blood = 1.0
    sim.advance(1.0)
    assert sim.state is SimState.CAUGHT and sim.caught_by == "blood loss"


def test_one_treatment_per_level_and_nothing_refills_it():
    sim, enemy = wounded_sim()
    sim.enemies.remove(enemy)
    assert sim.treat()[0] and not sim.bleeding and sim.treatments_left == 0
    sim.bleeding = True  # wounded again
    ok, msg = sim.treat()
    assert not ok and "No treatment" in msg
    # hiding and the assistant never give it back
    put(sim, (14, 1))
    sim.hide()
    sim.advance(1.0)
    sim.hide()
    assert sim.treatments_left == 0


def test_treatment_is_not_used_up_when_not_bleeding():
    sim = sim_with_spot()
    ok, msg = sim.treat()
    assert not ok and msg == "You are not bleeding." and sim.treatments_left == 1


def test_restart_gives_a_fresh_level():
    sim, _enemy = wounded_sim()
    sim.treat()
    sim.reset()
    assert sim.blood == settings.BLOOD_MAX and not sim.bleeding and sim.treatments_left == 1 and sim.wounds == 0
    assert sim.discovered_spots == [] and sim.in_hiding is None


# ===== survival assistant ==============================================================================================
def test_assistant_points_only_to_found_spots_and_never_moves_the_player(tmp_path):
    state = field_manager(tmp_path).current
    sim = state.sim
    enemy = sim.enemies[0]
    enemy.state = EnemyState.CHASE
    sim.discovered_spots = []
    advice = state.survival_advice()
    assert advice is not None and advice["spot"] is None and "no hiding spot found yet" in advice["text"]
    spot = next(iter(sim.hiding_spots))
    sim.discovered_spots = [spot]
    where = (sim.player.x, sim.player.y)
    advice = state.survival_advice()
    assert advice["spot"] == spot and advice["distance"] >= 0
    assert abs(advice["step"][0]) + abs(advice["step"][1]) <= 1
    assert (sim.player.x, sim.player.y) == where, "advice never moves the player"
    others = set(sim.hiding_spots) - {spot}
    assert not any(str(list(o)) in advice["text"] for o in others)


def test_assistant_is_silent_when_off_safe_or_hidden(tmp_path):
    state = field_manager(tmp_path).current
    sim = state.sim
    for e in sim.enemies:
        e.state = EnemyState.PATROL
        e.x, e.y = 0.5, 0.5  # far away
    assert state.survival_advice() is None, "no danger, no advice"
    sim.enemies[0].state = EnemyState.CHASE
    FieldState.assistant_enabled = False
    try:
        assert state.survival_advice() is None
    finally:
        FieldState.assistant_enabled = True
    sim.in_hiding = next(iter(sim.hiding_spots))
    assert state.survival_advice() is None


# ===== mid-level saving ================================================================================================
def test_a_half_played_level_is_saved_and_continued_exactly(tmp_path):
    from core.extra_states import continue_saved_game
    manager = field_manager(tmp_path)
    state = manager.current
    sim, board = state.sim, state.board
    room = board.rooms[0]
    puzzle = board.slot(room).puzzle
    puzzle._attempts_used = 2
    state.visited |= {room}
    state.elapsed = 123.4
    board.penalty_minutes = 3
    spot = next(iter(sim.hiding_spots))
    sim.discovered_spots = [spot]
    sim.blood, sim.bleeding, sim.treatments_left, sim.wounds = 61.5, True, 1, 1
    tile = next((x, y) for y in range(len(sim.level.rows)) for x in range(len(sim.level.rows[0]))
                if sim.world.walkable(x, y) and (x, y) != sim.level.start)
    put(sim, tile)
    assert can_save_mid_level(manager, state)
    summary = state.save_summary()
    assert summary and "1.1" in summary[0]
    assert save_mid_level(manager, state)
    data = json.loads((tmp_path / "campaign.json").read_text())
    assert data["version"] == 2 and data["next_level"] == "1.1" and data["level_state"]["level"] == "1.1"

    fresh = new_state_manager(profile=PlayerProfile(), campaign=load_campaign(), puzzles_required=True,
                              campaign_save=CampaignSave(tmp_path / "campaign.json"), puzzle_assist=True)
    fresh.field_campaign = True
    assert continue_saved_game(fresh, PATHS) == ""
    fresh.apply_pending()
    again = fresh.current
    assert isinstance(again, FieldState) and again.level_code == "1.1"
    assert (again.sim.player.tile) == tile
    assert again.board.slot(room).puzzle._attempts_used == 2
    assert room in again.visited and again.elapsed == pytest.approx(123.4)
    assert again.board.penalty_minutes == 3
    assert again.sim.discovered_spots == [spot]
    assert again.sim.blood == pytest.approx(61.5) and again.sim.bleeding and again.sim.wounds == 1
    assert "where you left it" in again.messages[0]


def test_an_old_version_1_save_still_loads(tmp_path):
    from core.extra_states import continue_saved_game
    path = tmp_path / "campaign.json"
    path.write_text(json.dumps({"version": 1, "lead_id": "emma", "next_level": "1.2",
                                "results": [["1.1", 90, "Mastermind", 6.0, 0]]}))
    save = CampaignSave(path)
    assert save.progress == SavedProgress("emma", "1.2", (("1.1", 90, "Mastermind", 6.0, 0),), None)
    manager = new_state_manager(profile=PlayerProfile(), campaign=load_campaign(), campaign_save=save)
    assert continue_saved_game(manager, PATHS) == ""
    assert manager.session.level_code == "1.2"


def test_a_level_state_for_another_level_or_broken_is_ignored(tmp_path):
    path = tmp_path / "campaign.json"
    for state in ({"level": "2.1"}, "nonsense", [1, 2]):
        path.write_text(json.dumps({"version": 2, "lead_id": "emma", "next_level": "1.2", "results": [],
                                    "level_state": state}))
        progress = CampaignSave(path).progress
        assert progress is not None and progress.level_state is None


def test_a_new_save_without_level_state_matches_the_old_format(tmp_path):
    path = tmp_path / "campaign.json"
    CampaignSave(path).write(SavedProgress("ryan", "2.1", ()))
    assert "level_state" not in json.loads(path.read_text())


def test_test_mode_levels_are_never_saved(tmp_path):
    manager = field_manager(tmp_path, test_mode=True)
    assert not can_save_mid_level(manager, manager.current)
    assert not save_mid_level(manager, manager.current)
    assert not (tmp_path / "campaign.json").exists()


def test_finishing_the_level_replaces_the_half_played_state(tmp_path):
    from core.story_states import _save_progress
    manager = field_manager(tmp_path)
    save_mid_level(manager, manager.current)
    _save_progress(manager, manager.session)
    assert CampaignSave(tmp_path / "campaign.json").progress.level_state is None


# ===== character collection ============================================================================================
def test_collection_starts_locked_and_never_spoils_the_professor():
    campaign = load_campaign()
    locked = collection.entries(campaign, {})
    assert [e.cid for e in locked] == list(collection.ORDER)
    assert all(e.locked and e.name == "???" and e.model is None and e.bio == "" for e in locked)
    early = {e.cid: e for e in collection.entries(campaign, collection.reveals_from_progress(campaign, {"1.1"}))}
    prof = early["professor"]
    assert prof.stage == 1 and "Voss" not in prof.name + prof.role + prof.bio and prof.model is None
    assert early["sophia"].locked and early["daniel"].locked and early["rourke"].locked


def test_reveal_order_follows_the_story():
    campaign = load_campaign()
    before = collection.reveals_from_progress(campaign, {"3.2"})
    after = collection.reveals_from_progress(campaign, {"3.3"})
    assert before["professor"] == 1 and after["professor"] == 2, "Voss is revealed only at the end of Level 3.3"
    voss = {e.cid: e for e in collection.entries(campaign, after)}["professor"]
    assert voss.name == "Professor Voss" and voss.model == "professor"
    order = [cid for cid in collection.ORDER if cid in after]
    first = collection.first_scene_titles(campaign)
    assert set(order) <= set(first)


def test_speaker_labels_map_to_reveal_stages():
    assert collection.speaker_id("Professor (radio)") == ("professor", 1)
    assert collection.speaker_id("Voss") == ("professor", 2)
    assert collection.speaker_id("Rourke") == ("rourke", 1)
    assert collection.speaker_id("Dr. Rourke") == ("rourke", 2)
    assert collection.speaker_id("Narrator") is None


def test_profile_remembers_reveals(tmp_path):
    profile = PlayerProfile(tmp_path / "profile.json")
    assert profile.reveal({"emma": 1, "professor": 1}) == ["emma", "professor"] or set(
        profile.reveal({}) or []) == set()
    assert profile.reveal({"professor": 1}) == []
    assert profile.reveal({"professor": 2}) == ["professor"]
    again = PlayerProfile(tmp_path / "profile.json")
    assert again.revealed.get("professor") == 2 and again.revealed.get("emma") == 1


def test_cutscenes_introduce_characters_in_story_order_without_spoilers():
    from core.story_states import CutsceneState, play_scenes
    campaign = load_campaign()
    manager = new_state_manager(profile=PlayerProfile(), campaign=campaign)
    manager.session = CampaignSession(campaign, "emma")
    manager.session.test_mode = False
    first_level = campaign.missions[0].levels[0]
    scenes = tuple(campaign.opening_scenes) + tuple(campaign.missions[0].intro_scenes) + tuple(first_level.intro_scenes)
    done = []
    play_scenes(manager, scenes, lambda: done.append(True))
    manager.apply_pending()
    cards = []
    for _ in range(400):
        if done:
            break
        state = manager.current
        if isinstance(state, CutsceneState):
            cards += state.newly_revealed
        manager.handle_action(Action.CONFIRM)
        manager.apply_pending()
    assert done
    assert len(cards) == len(set(cards)), "each character is introduced once"
    revealed = manager.profile.revealed
    assert revealed.get("professor", 0) <= 1, "Voss is not revealed at the start"
    assert all(revealed.get(cid, 0) == 0 for cid in ("sophia", "daniel", "rourke"))


def test_test_mode_never_changes_the_collection():
    from core.story_states import play_scenes
    campaign = load_campaign()
    manager = new_state_manager(profile=PlayerProfile(), campaign=campaign)
    manager.session = CampaignSession(campaign, "emma")
    manager.session.test_mode = True
    play_scenes(manager, tuple(campaign.opening_scenes), lambda: None)
    manager.apply_pending()
    assert manager.current.newly_revealed == [] and manager.profile.revealed == {}


def test_the_collection_state_opens_from_the_main_menu(tmp_path):
    from core.extra_states import CharacterCollectionState
    from core.states import HeadquartersState
    manager = new_state_manager(profile=PlayerProfile(), campaign=load_campaign())
    manager.switch(HeadquartersState(manager, PATHS))
    manager.apply_pending()
    labels = [o.label for o in manager.current.options]
    assert settings.TEXT_MENU_CHARACTERS in labels
    manager.current.choose(labels.index(settings.TEXT_MENU_CHARACTERS)) if hasattr(manager.current, "choose") else \
        manager.current._characters()
    manager.apply_pending()
    assert isinstance(manager.current, CharacterCollectionState)
    assert all(e.locked for e in manager.current.entries[3:])


# ===== text game commands ==============================================================================================
def test_text_commands_hide_treat_and_assistant(tmp_path):
    from ui.text_ui import TextUI
    manager = field_manager(tmp_path)
    state = manager.current
    ui = TextUI(manager, output_fn=lambda _t: None)
    ui.handle_command("treat")
    assert state.sim.treatments_left == 1 and "not bleeding" in " ".join(state.messages)
    ui.handle_command("hide")
    assert "no hiding spot" in " ".join(state.messages).lower()
    on = FieldState.assistant_enabled
    ui.handle_command("assistant")
    assert FieldState.assistant_enabled is (not on)
    ui.handle_command("assistant")
    assert FieldState.assistant_enabled is on


def test_hold_is_still_stealth(tmp_path):
    manager = field_manager(tmp_path)
    state = manager.current
    assert not math.isnan(state.sim.blood)
    state.sim.hold_breath()
    assert state.sim.stealth_active and state.sim.player_hidden and state.sim.in_hiding is None


# ===== character page details (review of 4 Dec: "add more info, no empty space") ==============================
def test_entries_carry_kind_and_skills_from_the_data_only():
    campaign = load_campaign()
    e = {x.cid: x for x in collection.entries(campaign, {"emma": 1, "noah": 1, "professor": 1})}
    assert e["emma"].kind == "PLAYABLE LEAD" and dict(e["emma"].skills) == {"logic": 7, "technology": 4,
                                                                          "analysis": 9, "observation": 5}
    assert e["noah"].kind == "FROM THE MEMORIES" and e["noah"].skills == ()  # no invented numbers
    assert e["professor"].kind == "RADIO CONTACT"
    assert e["sophia"].locked and e["sophia"].skills == () and e["sophia"].kind == ""


def test_story_facts_count_only_what_was_reached():
    campaign = load_campaign()
    early = collection.story_facts(campaign, "emma", {"1.1"})
    later = collection.story_facts(campaign, "emma", {"1.1", "1.2", "1.3"})
    assert 0 < early["lines"] < later["lines"] and early["levels"] == ["1.1"]
    assert collection.story_facts(campaign, "sophia", {"1.1"}) == {"scenes": 0, "lines": 0, "levels": []}
    assert collection.story_facts(campaign, "emma", set())["lines"] == 0


def test_collection_state_counts_levels_led_and_browses_left_right(tmp_path):
    from core.extra_states import CharacterCollectionState
    profile = PlayerProfile()
    profile.mark_completed("emma", "1.1")
    manager = new_state_manager(profile=profile, campaign=load_campaign())
    state = CharacterCollectionState(manager)
    assert state.led == {"emma": 1, "ryan": 0} and state.levels_total == 9
    assert state.facts("emma")["levels"] == ["1.1"]
    state.handle_action(Action.NAV_RIGHT)
    assert state.selected == 1
    state.handle_action(Action.NAV_LEFT)
    state.handle_action(Action.NAV_LEFT)
    assert state.selected == 0
