"""Infected enemy AI: patrol, sight (range, cone, walls), hearing, chase, attack, search, failures and safety."""

import math

import pytest

import settings
from world.enemy import EnemyState
from world.simulation import FieldSimulation, Level, SimState

# Phase 1 upgrade: these tests check the perception mechanics with the earlier (pre sound-first) ranges
pytestmark = pytest.mark.usefixtures("classic_senses")

HALL = ["#" * 22] + ["#" + "." * 20 + "#"] * 5 + ["#" * 22]
WALLED = ["#" * 22, "#" + "." * 9 + "#" + "." * 10 + "#", "#" + "." * 9 + "#" + "." * 10 + "#", "#" + "." * 9 + "#" + "." * 10 + "#", "#" * 22]
LOOP = ["#" * 14, "#" + "." * 12 + "#", "#.##########.#", "#.##########.#", "#" + "." * 12 + "#", "#" * 14]


def sim_of(rows, start, patrols, seed=1):
    return FieldSimulation(Level("t", tuple(rows), start, None, (), (), tuple(patrols)), seed)


def put_player(sim, tile, mode="walk"):
    sim.player.x, sim.player.y = tile[0] + 0.5, tile[1] + 0.5
    sim.player.mode = mode


def face(enemy, dx, dy):
    enemy.facing = (dx, dy)


def run(sim, seconds, move=(0, 0), mode=None):
    sim.advance(seconds, move, mode)


def states(enemy):
    return [t[2] for t in enemy.transitions]


# ---- patrol ---------------------------------------------------------------------------------------------------------
def test_an_enemy_patrols_a_looping_route_forever():
    sim = sim_of(HALL, (19, 5), [((2, 2), (12, 2), (12, 4))])
    enemy, seen = sim.enemies[0], set()
    for _ in range(80):
        run(sim, 1.0)
        seen.add(enemy.tile)
    assert {(2, 2), (12, 2), (12, 4)} <= seen and enemy.state is EnemyState.PATROL
    assert len(enemy.route) == 3 and enemy.route.head.next.next.next is enemy.route.head   # a real circular list


def test_a_waypoint_that_cannot_be_reached_is_skipped_not_waited_on_forever():
    sim = sim_of(WALLED, (15, 2), [((2, 2), (15, 2), (3, 3))])       # the second waypoint is in the other room
    enemy = sim.enemies[0]
    run(sim, 20)
    assert enemy.state is EnemyState.PATROL and enemy.tile[0] <= 9      # it stayed on its own side and kept patrolling
    assert enemy.path_failures >= 1


# ---- sight: range, cone, walls, sneaking --------------------------------------------------------------------------------
def test_an_enemy_sees_a_player_in_range_in_front_with_a_clear_line():
    sim = sim_of(HALL, (10, 3), [((2, 3),)])
    enemy = sim.enemies[0]
    put_player(sim, (6, 3))
    face(enemy, 1, 0)
    assert enemy.sees(sim)


def test_no_sight_beyond_range_behind_the_back_or_through_a_wall():
    sim = sim_of(HALL, (19, 3), [((2, 3),)])
    enemy = sim.enemies[0]
    face(enemy, 1, 0)
    put_player(sim, (19, 3))
    assert not enemy.sees(sim)                                         # too far
    put_player(sim, (2 - 1 + 1, 1))
    enemy.x, enemy.y = 12.5, 3.5
    put_player(sim, (6, 3))
    assert not enemy.sees(sim)                                         # behind its back (it faces +x, player is at -x)
    wall = sim_of(WALLED, (2, 2), [((8, 2),)])
    e = wall.enemies[0]
    face(e, 1, 0)
    put_player(wall, (12, 2))
    assert math.hypot(wall.player.x - e.x, wall.player.y - e.y) < settings.ENEMY_SIGHT_RANGE
    assert not e.sees(wall)                                            # close, in front, but a wall is between


def test_sneaking_halves_how_far_you_can_be_seen_and_close_range_ignores_the_cone():
    sim = sim_of(HALL, (10, 3), [((2, 3),)])
    enemy = sim.enemies[0]
    face(enemy, 1, 0)
    put_player(sim, (2 + 5, 3), "walk")
    assert enemy.sees(sim)
    sim.player.mode = "sneak"
    assert not enemy.sees(sim)                                         # 5 tiles is beyond 7 / 2
    put_player(sim, (1, 3), "walk")                                    # right behind it, but very close
    enemy.x, enemy.y = 2.5, 3.5
    assert enemy.sees(sim)


# ---- the state machine ---------------------------------------------------------------------------------------------------
def test_seeing_the_player_starts_a_chase_and_contact_catches_them():
    # final update (11 Dec 2026): contact bites (blood lost, bleeding) instead of killing at once; the infected staggers
    # after each bite; the player only collapses when the blood runs out
    sim = sim_of(HALL, (10, 3), [((2, 3),)])
    enemy = sim.enemies[0]
    face(enemy, 1, 0)
    put_player(sim, (7, 3))
    run(sim, 8)
    assert states(enemy)[:2] == ["CHASE", "ATTACK"]
    assert sim.state is SimState.RUNNING and sim.bites >= 1 and sim.bleeding
    assert sim.blood < settings.BLOOD_MAX
    run(sim, 120)                                                       # stays in reach: bites + bleeding wear it down
    assert sim.state is SimState.CAUGHT and sim.caught_by == "blood loss" and sim.blood == 0.0
    here = sim.player.x
    assert sim.advance(1.0, (1, 0)) == 0 and sim.player.x == here        # the world stops once you are caught


def test_a_chase_goes_round_walls_with_a_star():
    rows = ["#" * 12, "#" + "." * 10 + "#", "#.########.#", "#.#......#.#", "#.#......#.#", "#" + "." * 10 + "#", "#" * 12]
    sim = sim_of(rows, (10, 1), [((2, 1),)])
    enemy = sim.enemies[0]
    face(enemy, 1, 0)
    put_player(sim, (6, 1))                                               # seen along the top corridor
    run(sim, 0.5)
    assert enemy.state is EnemyState.CHASE
    put_player(sim, (1, 5))                                               # player slips away round the corner
    run(sim, 30)
    assert "CHASE" in states(enemy) and sim.state in (SimState.CAUGHT, SimState.RUNNING)
    assert enemy.path_failures == 0


def test_losing_the_player_turns_a_chase_into_a_search_and_then_a_patrol():
    sim = sim_of(WALLED, (2, 2), [((8, 2),)])
    enemy = sim.enemies[0]
    face(enemy, -1, 0)
    put_player(sim, (3, 2))
    run(sim, 0.2)
    assert enemy.state is EnemyState.CHASE
    put_player(sim, (15, 2))                                              # the other side of the wall
    run(sim, 40)
    seq = states(enemy)
    assert seq.index("CHASE") < seq.index("SEARCH") < len(seq) - 1 and seq[-1] == "PATROL"


def test_a_loud_noise_sends_an_enemy_to_investigate_and_a_quiet_one_does_not():
    hall = sim_of(HALL, (2, 3), [((16, 3),)])
    enemy = hall.enemies[0]
    enemy.x, enemy.y = 16.5, 3.5
    face(enemy, 1, 0)
    put_player(hall, (13, 3))
    run(hall, 1.2, (0, 0))
    hall.player.mode = "run"
    run(hall, 0.6, (1, 0), "run")
    assert "INVESTIGATE" in states(enemy) or "CHASE" in states(enemy)
    quiet = sim_of(WALLED, (2, 2), [((12, 2),)])
    run(quiet, 3, (1, 0), "sneak")
    assert quiet.enemies[0].transitions == []


def test_a_noise_behind_a_wall_is_quieter_than_the_same_noise_in_the_room():
    walled = sim_of(WALLED, (2, 2), [((11, 2),)])                         # enemy in the room on the far side of the wall
    open_room = sim_of(HALL, (2, 2), [((11, 2),)])
    for sim in (walled, open_room):
        # zombie update: the player stays at the start, out of breathing range (2.5 tiles, through walls), so this
        # test still measures only the noise at (9, 1)
        put_player(sim, (2, 2))
        sim.player.mode = "run"
        sim.noise.enqueue(__import__("world.simulation", fromlist=["NoiseEvent"]).NoiseEvent((9, 1), settings.FIELD_NOISE["run"]))
        sim.step(settings.FIELD_STEP, (0, 0))
    assert open_room.enemies[0].state in (EnemyState.INVESTIGATE, EnemyState.CHASE)
    assert walled.enemies[0].state is EnemyState.PATROL                   # the wall muffled it below the hearing threshold


def test_an_enemy_busy_chasing_ignores_new_noise():
    sim = sim_of(HALL, (10, 3), [((2, 3),)])
    enemy = sim.enemies[0]
    face(enemy, 1, 0)
    put_player(sim, (6, 3))
    run(sim, 0.1)
    before = len(enemy.transitions)
    enemy.hear(sim, (1, 1), 9.0)
    assert enemy.state in (EnemyState.CHASE, EnemyState.ATTACK) and len(enemy.transitions) == before


# ---- failure and safety -----------------------------------------------------------------------------------------------------
def test_an_unreachable_player_never_hangs_the_enemy():
    rows = ["#" * 12, "#.....#....#", "#.....#.##.#", "#.....#....#", "#" * 12]
    sim = sim_of(rows, (1, 1), [((2, 2),)])
    enemy = sim.enemies[0]
    enemy.x, enemy.y = 2.5, 2.5
    face(enemy, 1, 0)
    put_player(sim, (5, 2))
    enemy.last_known = (5, 2)
    sim.player.x, sim.player.y = 8.5, 1.5
    enemy.last_known, enemy.target, enemy.state = (8, 1), (8, 1), EnemyState.CHASE
    run(sim, 30)                                                          # sealed from each other by a wall
    assert enemy.path_failures >= 1 and enemy.state is not EnemyState.ATTACK and sim.state is SimState.RUNNING
    assert enemy.state in (EnemyState.SEARCH, EnemyState.PATROL, EnemyState.CHASE)


def test_two_enemies_both_notice_and_share_the_path_budget():
    sim = sim_of(HALL, (10, 3), [((2, 2),), ((2, 4),)])
    for enemy in sim.enemies:
        face(enemy, 1, 0)
    put_player(sim, (8, 3))
    sim.step(settings.FIELD_STEP, (0, 0))
    assert all(e.state is EnemyState.CHASE for e in sim.enemies)
    assert sim._path_calls <= settings.ENEMY_PATH_BUDGET_PER_STEP


def test_long_runs_with_many_enemies_never_crash_loop_or_freeze():
    for seed in (1, 2, 3):
        sim = sim_of(LOOP, (1, 1), [((1, 1), (12, 1), (12, 4), (1, 4)), ((12, 4), (1, 4)), ((6, 1), (6, 4))], seed)
        steps = 0
        for second in range(120):
            sim.advance(1.0, ((second % 3) - 1, (second % 2) * 2 - 1), ("walk", "run", "sneak")[second % 3])
            steps += 1
            if sim.state is SimState.CAUGHT:
                sim.reset()
        for enemy in sim.enemies:
            assert len(enemy.transitions) < 400                           # no endless flip-flopping
            assert sim.world.walkable(*enemy.tile)                        # never inside a wall


def test_the_same_seed_gives_the_same_decisions():
    logs = []
    for _ in range(2):
        sim = sim_of(LOOP, (1, 1), [((12, 1), (12, 4))], seed=7)
        for second in range(60):
            sim.advance(1.0, (1, 0) if second % 2 else (0, 1), "run")
        logs.append([e.transitions for e in sim.enemies])
    assert logs[0] == logs[1]


def test_enemies_freeze_while_paused():
    sim = sim_of(HALL, (10, 3), [((2, 2), (12, 2))])
    run(sim, 2)
    here = (sim.enemies[0].x, sim.enemies[0].y)
    sim.pause()
    run(sim, 5)
    assert (sim.enemies[0].x, sim.enemies[0].y) == here


def test_the_decision_log_records_time_states_and_the_reason():
    sim = sim_of(HALL, (10, 3), [((2, 3),)])
    face(sim.enemies[0], 1, 0)
    put_player(sim, (7, 3))
    run(sim, 1)
    when, old, new, why = sim.enemies[0].transitions[0]
    assert old == "PATROL" and new == "CHASE" and why == "saw the player" and when > 0


def test_a_bite_is_never_instant_death_and_the_player_can_get_away():
    """Final update: one bite costs BITE_DAMAGE blood, the infected staggers BITE_RECOVER_SECONDS, the player escapes."""
    sim = sim_of(HALL, (10, 3), [((2, 3),)])
    enemy = sim.enemies[0]
    face(enemy, 1, 0)
    put_player(sim, (3, 3))
    for _ in range(400):
        sim.step(0.05, (0.0, 0.0))
        if sim.bites:
            break
    assert sim.bites == 1 and sim.state is SimState.RUNNING and sim.bleeding
    assert abs(sim.blood - (settings.BLOOD_MAX - settings.BITE_DAMAGE)) < 1.0
    assert enemy.recover > 0                                            # staggering: the escape window
    assert sim.speed_factor() < 1.0                                     # bleeding slows the player a little
    assert 0 < sim.bleed_seconds_left() < 120
