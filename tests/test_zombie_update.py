"""Zombie update (30 Nov 2026): stealth (hold breath), breathing detection, the four infected types, the Screamer, the
mission distribution and the text-game `hold` command. Headless: the real simulation code, no window."""

import math

import pytest

import settings
from ui.autoplay import grid_path
from world.enemy import EnemyState
from world.simulation import FieldSimulation, Level, NoiseEvent, SimState

# Phase 1 upgrade: these tests check the perception mechanics with the earlier (pre sound-first) ranges
pytestmark = pytest.mark.usefixtures("classic_senses")

# two rooms joined by a corridor:  room a (x 1-6) | corridor (x 7-11, y 3) | room b (x 12-17)
ROWS = ["#" * 20]
for _y in range(1, 6):
    ROWS.append("#" + "." * 6 + ("....." if _y == 3 else "#####") + "." * 6 + "##")
ROWS.append("#" * 20)
ROOMS = (("a", (1, 1, 6, 5)), ("b", (12, 1, 6, 5)))
HALL = ["#" * 22] + ["#" + "." * 20 + "#"] * 5 + ["#" * 22]
WALLED = ["#" * 22, "#" + "." * 9 + "#" + "." * 10 + "#", "#" + "." * 9 + "#" + "." * 10 + "#",
          "#" + "." * 9 + "#" + "." * 10 + "#", "#" * 22]


def sim_of(rows, start, patrols, rooms=(), kinds=()):
    sim = FieldSimulation(Level("t", tuple(rows), start, None, (), tuple(rooms), tuple(patrols)), 1)
    if kinds:
        sim.apply_enemy_kinds(tuple(kinds))
    return sim


def put(sim, tile, mode="walk"):
    sim.player.x, sim.player.y = tile[0] + 0.5, tile[1] + 0.5
    sim.player.mode = mode


def walk_to(sim, goal, mode="walk", limit=60.0):
    """Walk with real movement steps, tile by tile (no teleport). Returns seconds used."""
    t = 0.0
    for tile in grid_path(sim.world, sim.player.tile, goal)[1:]:
        tx, ty = tile[0] + 0.5, tile[1] + 0.5
        while abs(sim.player.x - tx) > 0.1 or abs(sim.player.y - ty) > 0.1:
            dx, dy = tx - sim.player.x, ty - sim.player.y
            n = math.hypot(dx, dy)
            sim.advance(settings.FIELD_STEP, (dx / n, dy / n), mode)
            t += settings.FIELD_STEP
            assert t < limit
    return t


def chasing_sim():
    """A normal infected in room b chasing the player who stands right in front of it."""
    sim = sim_of(ROWS, (2, 3), [((15, 2), (15, 4))], ROOMS)
    enemy = sim.enemies[0]
    put(sim, (13, 2))
    enemy.facing = (-1.0, 0.0)
    sim.advance(0.5)
    assert enemy.state in (EnemyState.CHASE, EnemyState.ATTACK)
    return sim, enemy


# ----- 1. stealth during a chase, complete suppression ---------------------------------------------------------------
def test_holding_breath_during_a_chase_drops_the_target_at_once_and_sends_it_back_to_patrol():
    sim, enemy = chasing_sim()
    started, message = sim.hold_breath()
    assert started and "leave this room" in message
    assert enemy.state is EnemyState.PATROL and enemy.target is None and enemy.last_known is None
    assert enemy.path == [] and enemy.search_points == []
    assert enemy.transitions[-1][3] == "lost the player: holding breath"
    assert sim.stealth_active and sim.stealth_room == "b"


def test_while_hidden_no_sense_works_sight_close_range_breathing_or_noise():
    sim, enemy = chasing_sim()
    sim.hold_breath()
    seen_states = set()
    for _ in range(int(8 / settings.FIELD_STEP)):  # 8 s, standing almost on top of it, running in place
        put(sim, (int(enemy.x) - 1, int(enemy.y)), "run")
        sim.step(settings.FIELD_STEP, (0.0, 1.0))
        seen_states.add(enemy.state)
        assert not enemy.sees(sim) and not enemy.breathes_near(sim)
        assert sim.noise.is_empty()  # running made no noise
    assert seen_states <= {EnemyState.PATROL}
    assert sim.state is SimState.RUNNING  # never caught


def test_the_infected_do_not_search_or_track_the_hidden_position():
    sim, enemy = chasing_sim()
    sim.hold_breath()
    sim.advance(6.0)
    assert all(t[2] in ("PATROL",) for t in enemy.transitions[-1:])
    assert enemy.last_known is None and not any("SEARCH" == t[2] for t in enemy.transitions if t[0] > 0.5)


# ----- 2. rooms and corridors ----------------------------------------------------------------------------------------
def test_room_protection_lasts_beyond_30_seconds_while_still_inside_and_ends_on_leaving_the_room():
    sim = sim_of(ROWS, (2, 3), [((15, 2), (15, 4))], ROOMS)
    put(sim, (3, 3))
    assert sim.hold_breath()[0] and sim.stealth_room == "a"
    for tile in ((5, 1), (1, 5), (6, 5), (2, 2)):  # 45+ s inside room a, walking around in it
        walk_to(sim, tile)
    sim.advance(40.0)
    assert sim.stealth_time > 30 and sim.stealth_active
    walk_to(sim, (6, 3))  # still in a (the doorway side of the room)
    assert sim.stealth_active
    walk_to(sim, (7, 3))  # first corridor tile: the room was left
    assert not sim.stealth_active
    assert sim.stealth_log[-1][1] == "ended: left a"
    assert settings.STEALTH_COOLDOWN_SECONDS - 0.5 < sim.stealth_cooldown <= settings.STEALTH_COOLDOWN_SECONDS


def test_escaping_the_room_within_30_seconds_keeps_protection_until_out():
    sim, enemy = chasing_sim()
    sim.hold_breath()
    t = walk_to(sim, (11, 3), "run")  # out of room b, along the corridor, right past the infected's route
    assert t < 30 and not sim.stealth_active and sim.stealth_log[-1][1] == "ended: left b"
    assert sim.state is SimState.RUNNING


def test_corridor_protection_lasts_30_seconds():
    sim = sim_of(ROWS, (2, 3), [((15, 2), (15, 4))], ROOMS)
    put(sim, (9, 3))
    started, message = sim.hold_breath()
    assert started and sim.stealth_room is None and "30 seconds" in message
    sim.advance(29.5)
    assert sim.stealth_active
    sim.advance(1.0)
    assert not sim.stealth_active and sim.stealth_log[-1][1] == "ended: corridor time over"


def test_corridor_protection_ends_early_on_entering_a_room():
    sim = sim_of(ROWS, (2, 3), [((15, 2), (15, 4))], ROOMS)
    put(sim, (9, 3))
    sim.hold_breath()
    walk_to(sim, (6, 3))
    assert not sim.stealth_active and sim.stealth_log[-1][1] == "ended: entered a" and sim.stealth_time < 30


# ----- 3. restoring detection, cooldown -----------------------------------------------------------------------------
def test_ending_stealth_reveals_nothing_and_detection_returns_only_under_normal_conditions():
    sim = sim_of(ROWS, (2, 3), [((15, 2), (15, 4))], ROOMS)
    enemy = sim.enemies[0]
    put(sim, (4, 3))
    sim.hold_breath()
    walk_to(sim, (9, 3), "sneak")  # leaves room a into the corridor: protection ends here
    assert not sim.stealth_active
    states_before = len(enemy.transitions)
    sim.advance(5.0, (0, 0), "sneak")  # far away, behind walls, silent: nobody comes
    assert all(t[2] == "PATROL" for t in enemy.transitions[states_before:]) and enemy.last_known is None
    # now stand in the open in front of it: the normal senses work again
    walk_to(sim, (13, 3), "walk")
    enemy.facing = (-1.0, 0.0)
    sim.advance(1.0)
    assert enemy.state in (EnemyState.CHASE, EnemyState.ATTACK, EnemyState.INVESTIGATE)


def test_sixty_second_cooldown_then_it_can_be_used_again():
    sim = sim_of(ROWS, (2, 3), [((15, 2), (15, 4))], ROOMS)
    put(sim, (9, 3))
    sim.hold_breath()
    sim.advance(31.0)
    assert not sim.stealth_active
    again, message = sim.hold_breath()
    assert not again and "catch your breath" in message
    sim.advance(58.0)
    assert not sim.hold_breath()[0]
    sim.advance(2.5)
    assert sim.stealth_cooldown == 0 and sim.hold_breath()[0]  # unlimited uses
    assert len([e for e in sim.stealth_log if e[1].startswith("started")]) == 2


def test_hold_breath_only_while_running_and_not_twice():
    sim = sim_of(ROWS, (2, 3), [((15, 2), (15, 4))], ROOMS)
    sim.pause()
    assert not sim.hold_breath()[0]
    sim.resume()
    assert sim.hold_breath()[0] and not sim.hold_breath()[0]


def test_a_restart_resets_stealth_and_cooldown():
    sim = sim_of(ROWS, (2, 3), [((15, 2), (15, 4))], ROOMS)
    sim.hold_breath()
    sim.reset()
    assert not sim.stealth_active and sim.stealth_cooldown == 0


# ----- 4. breathing detection ---------------------------------------------------------------------------------------
def test_breathing_is_heard_within_2_5_tiles_even_through_a_wall():
    sim = sim_of(WALLED, (2, 2), [((11, 2),)])
    enemy = sim.enemies[0]
    enemy.facing = (1.0, 0.0)  # looking away, and a wall between: no sight
    put(sim, (9, 2), "sneak")  # silent, 2 tiles away behind the wall
    sim.advance(0.2, (0, 0), "sneak")
    assert enemy.transitions[0][2] == "INVESTIGATE" and enemy.transitions[0][3] == "heard breathing"


def test_breathing_is_not_heard_from_3_tiles_or_while_holding_breath():
    far = sim_of(WALLED, (2, 2), [((12, 2),)])
    far.enemies[0].facing = (1.0, 0.0)
    put(far, (9, 2), "sneak")
    far.advance(1.0, (0, 0), "sneak")
    assert far.enemies[0].transitions == []
    near = sim_of(WALLED, (2, 2), [((11, 2),)])
    near.enemies[0].facing = (1.0, 0.0)
    put(near, (9, 2), "sneak")
    near.hold_breath()
    near.advance(3.0, (0, 0), "sneak")
    assert near.enemies[0].transitions == []


# ----- 5. the four types --------------------------------------------------------------------------------------------
def patrol_distance(kind):
    sim = sim_of(HALL, (1, 5), [((2, 1), (19, 1))], kinds=(kind,))
    put(sim, (1, 5), "sneak")
    e = sim.enemies[0]
    x0 = e.x
    sim.advance(2.0, (0, 0), "sneak")
    return e.x - x0


def test_fast_is_25_percent_faster_and_strong_15_percent_slower():
    normal, fast, strong = patrol_distance("normal"), patrol_distance("fast"), patrol_distance("strong")
    assert fast / normal == pytest.approx(1.25, rel=0.05)
    assert strong / normal == pytest.approx(0.85, rel=0.05)


def test_fast_sees_only_5_tiles_normal_sees_7():
    for kind, seen in (("normal", True), ("fast", False)):
        sim = sim_of(HALL, (1, 3), [((2, 3),)], kinds=(kind,))
        e = sim.enemies[0]
        e.facing = (1.0, 0.0)
        put(sim, (8, 3))  # 6 tiles straight ahead
        assert e.sees(sim) is seen
        put(sim, (6, 3))  # 4 tiles: both see
        assert e.sees(sim)


def test_strong_searches_14_seconds_and_hears_one_and_a_half_times_as_far():
    sim = sim_of(HALL, (1, 3), [((2, 3),)], kinds=("strong",))
    assert sim.enemies[0].search_time == 14.0
    # a noise of loudness 4 (walking) reaches cost 2 for a normal ear, 3 for a strong one
    for kind, heard in (("normal", False), ("strong", True)):
        s = sim_of(HALL, (1, 1), [((14, 3),)], kinds=(kind,))
        s.enemies[0].facing = (1.0, 0.0)
        put(s, (1, 1), "sneak")
        s.noise.enqueue(NoiseEvent((11, 3), settings.FIELD_NOISE["walk"]))  # 3 tiles from the infected
        s.step(settings.FIELD_STEP, (0, 0))
        assert (s.enemies[0].state is EnemyState.INVESTIGATE) is heard


def test_strong_gives_up_the_search_later_than_normal():
    times = {}
    for kind in ("normal", "strong"):
        sim = sim_of(HALL, (1, 1), [((19, 5),)], kinds=(kind,))
        e = sim.enemies[0]
        put(sim, (1, 1), "sneak")
        e._begin_search(sim, "test")
        t = 0.0
        while e.state is EnemyState.SEARCH and t < 30:
            e.search_points = [(10, 3), (12, 3)] if not e.search_points else e.search_points
            sim.step(settings.FIELD_STEP, (0, 0))
            t += settings.FIELD_STEP
        times[kind] = t
    assert times["normal"] == pytest.approx(8.0, abs=0.1) and times["strong"] == pytest.approx(14.0, abs=0.1)


def test_the_screamer_never_moves_screams_on_detection_and_alerts_the_infected_nearby():
    sim = sim_of(HALL, (1, 1), [((10, 3), (18, 3)), ((15, 1), (15, 5))], kinds=("screamer", "normal"))
    screamer, other = sim.enemies
    where = (screamer.x, screamer.y)
    put(sim, (1, 1), "sneak")
    sim.advance(10.0, (0, 0), "sneak")  # it only looks around
    assert (screamer.x, screamer.y) == where and screamer.transitions == []
    screamer.facing = (-1.0, 0.0)
    put(sim, (7, 3), "sneak")  # 3 tiles in front of it
    sim.advance(0.2, (0, 0), "sneak")
    assert sim.screams == [screamer.enemy_id] and screamer.screaming > 0
    sim.advance(0.2, (0, 0), "sneak")
    assert other.state is EnemyState.INVESTIGATE and other.target == screamer.tile  # alerted by the scream
    sim.hold_breath()  # (so the alerted infected does not catch the test player)
    sim.advance(10.0, (0, 0), "sneak")
    assert (screamer.x, screamer.y) == where and sim.state is SimState.RUNNING  # never moves, never catches


def test_the_screamer_cannot_scream_at_a_player_holding_breath():
    sim = sim_of(HALL, (1, 1), [((10, 3),)], kinds=("screamer",))
    s = sim.enemies[0]
    s.facing = (-1.0, 0.0)
    put(sim, (7, 3), "sneak")
    sim.hold_breath()
    sim.advance(3.0, (0, 0), "sneak")
    assert sim.screams == []


# ----- 6. the campaign: types per patrol slot, routes unchanged --------------------------------------------------------
def test_each_mission_gets_its_types_on_the_existing_patrol_slots():
    from story.campaign import load_campaign
    from story.rules import load_level_mission, puzzle_book
    from world.levelgen import build_level
    expected = {1: ["normal"], 2: ["normal", "fast"], 3: ["normal", "strong", "screamer"]}
    book = puzzle_book()
    for mission in load_campaign().missions:
        for level in mission.levels:
            lv = build_level(load_level_mission(level.path, level.code), book.board(level.code).rooms, mission.number)
            sim = FieldSimulation(lv, 1)
            sim.apply_enemy_kinds(settings.ZOMBIE_TYPES_BY_COUNT[len(lv.patrols)])
            assert [e.kind for e in sim.enemies] == expected[mission.number]
            assert [list(e.route) for e in sim.enemies] == [list(r) for r in lv.patrols]
            sim.reset()  # a restart keeps the types
            assert [e.kind for e in sim.enemies] == expected[mission.number]


# ----- 7. the text game ----------------------------------------------------------------------------------------------
def test_the_text_game_hold_command_and_status():
    from core.bootstrap import new_state_manager
    from core.extra_states import begin_field_level
    from core.field_states import FieldState
    from core.states import DataPaths
    from story.campaign import load_campaign
    from ui.text_ui import TextUI, render_state
    manager = new_state_manager(campaign=load_campaign(), puzzles_required=True)
    begin_field_level(manager, DataPaths(settings.DEFAULT_MISSION_PATH, settings.CHARACTERS_FILE), "emma", "3.1")
    manager.apply_pending()
    ui = TextUI(manager, input_fn=lambda prompt: "", output_fn=lambda text: None)
    while not isinstance(manager.current, FieldState):
        ui.handle_command("ok")
        manager.apply_pending()
    state = manager.current
    assert [e.kind for e in state.sim.enemies] == ["normal", "strong", "screamer"]
    screen = render_state(state, compact=True)
    assert "STEALTH READY" in screen and "(normal, strong, screamer)" in screen
    ui.handle_command("hold")
    assert state.sim.stealth_active
    assert "STEALTH ON" in render_state(state, compact=True)
    ui.handle_command("hold")
    assert "already holding your breath" in " ".join(state.messages)
    ui.handle_command("help")
    assert "hold" in (ui.last_message or "") or "hold" in render_state(state, compact=False)
