"""Grid world: tiles, line of sight, graph views, collision, camera, player movement, noise, generated levels."""

import math

import pytest

import settings
from ai.pathfinding import astar_path, dijkstra_costs
from mission.loader import load_mission
from story.campaign import load_campaign
from story.rules import load_level_mission, puzzle_book
from world import collision
from world.camera import Camera
from world.grid import GridGraph, GridWorld, SoundGraph, line_tiles
from world.levelgen import build_level
from world.simulation import FieldSimulation, Level, SimState

ROOM = ["#######",
        "#.....#",
        "#.###.#",
        "#.#.#.#",
        "#.###.#",
        "#.....#",
        "#######"]


def level(rows, start, patrols=(), terminals=(), exit_tile=None):
    return Level("t", tuple(rows), start, exit_tile, tuple(terminals), (), tuple(patrols))


# ---- tiles and sight -----------------------------------------------------------------------------------------------
def test_bad_layouts_are_refused():
    for rows in ([], ["##", "#"], ["#?#"]):
        with pytest.raises(ValueError):
            GridWorld(rows)


def test_outside_the_map_is_solid_and_tile_maths_is_consistent():
    world = GridWorld(ROOM)
    assert world.solid(-1, 0) and world.solid(0, 99) and not world.solid(1, 1)
    assert GridWorld.tile_of(2.99, 3.0) == (2, 3) and GridWorld.center_of((2, 3)) == (2.5, 3.5)


def test_line_of_sight_is_blocked_by_walls_and_closed_doors():
    world = GridWorld(["#####", "#.D.#", "#####"])
    assert not world.line_of_sight((1, 1), (3, 1))            # closed door blocks sight
    assert world.open_door(2, 1) and world.line_of_sight((1, 1), (3, 1)) and not world.open_door(2, 1)
    assert not GridWorld(ROOM).line_of_sight((1, 3), (5, 3))   # the inner block is in the way


def test_bresenham_includes_both_ends_and_is_connected():
    for a, b in (((0, 0), (5, 2)), ((4, 4), (0, 1)), ((2, 2), (2, 2)), ((0, 5), (0, 0))):
        tiles = line_tiles(a, b)
        assert tiles[0] == a and tiles[-1] == b
        assert all(max(abs(p[0] - q[0]), abs(p[1] - q[1])) == 1 for p, q in zip(tiles, tiles[1:]))


# ---- the graph views the searches use ----------------------------------------------------------------------------
def test_diagonal_moves_never_cut_a_corner():
    graph = GridGraph(GridWorld(["####", "#.##", "##.#", "####"]))
    assert graph.neighbors((1, 1)) == []                        # the only diagonal step would clip two wall corners


def test_a_star_finds_the_shortest_way_round_and_reports_unreachable_targets():
    world = GridWorld(ROOM)
    graph = GridGraph(world)
    found = astar_path(graph, (1, 1), (5, 5))
    assert found.found and found.path[0] == (1, 1) and found.path[-1] == (5, 5) and found.cost == pytest.approx(8.0)
    blocked = astar_path(graph, (1, 1), (3, 3))                  # the inner cell is walled in
    assert not blocked.found and blocked.path == ()


def test_the_octile_heuristic_never_over_estimates():
    world = GridWorld(["#########", "#.......#", "#.......#", "#...#...#", "#.......#", "#########"])
    graph = GridGraph(world)
    tiles = [(x, y) for x in range(1, 8) for y in range(1, 5) if world.walkable(x, y)]
    for a in tiles[::5]:
        for b in tiles[::7]:
            result = astar_path(graph, a, b)
            assert graph.heuristic(a, b) <= result.cost + 1e-9


def test_sound_goes_round_corners_but_not_through_walls_and_doors_muffle_it():
    world = GridWorld(["#######", "#..#..#", "#..#..#", "#.....#", "#######"])
    reach = dijkstra_costs(SoundGraph(world), (1, 1), max_cost=20)
    assert reach[(4, 1)] > 4                                    # round the wall: much further than the straight distance
    door = GridWorld(["#####", "#.D.#", "#####"])
    assert dijkstra_costs(SoundGraph(door), (1, 1), max_cost=20)[(3, 1)] == 4.0   # a closed door costs 3


# ---- collision -------------------------------------------------------------------------------------------------------
def test_a_body_stops_at_a_wall_and_never_leaves_the_map():
    world = GridWorld(ROOM)
    x, y, hit_x, _ = collision.move(world, 1.5, 1.5, 50, 0, 0.3)
    assert hit_x and 5.0 < x < 6.0 and not collision.blocked(world, x, y, 0.3)
    x, y, *_ = collision.move(world, 1.5, 1.5, -50, -50, 0.3)
    assert 1.0 < x < 6.0 and 1.0 < y < 6.0


def test_a_huge_step_cannot_tunnel_through_a_one_tile_wall():
    world = GridWorld(["#########", "#...#...#", "#...#...#", "#########"])
    x, y, hit_x, _ = collision.move(world, 1.5, 1.5, 6.0, 0, 0.3)  # one move longer than the whole room
    assert x < 4.0 and hit_x


def test_a_body_slides_along_a_wall_and_does_not_stick_in_a_corner():
    world = GridWorld(["#####", "#...#", "#...#", "#...#", "#####"])
    x, y, hit_x, hit_y = collision.move(world, 3.0, 2.0, 2.0, 1.0, 0.3)   # into the right wall, moving down too
    assert hit_x and y > 2.0                                              # blocked sideways but still slid down
    x2, y2, *_ = collision.move(world, 3.6, 3.6, 3.0, 3.0, 0.3)           # straight into a corner
    assert not collision.blocked(world, x2, y2, 0.3)
    x3, y3, *_ = collision.move(world, x2, y2, -1.0, 0.0, 0.3)            # and it can walk away again
    assert x3 < x2


def test_a_body_fits_through_a_one_tile_corridor():
    world = GridWorld(["#######", "#.....#", "###.###", "###.###", "#.....#", "#######"])
    x, y, *_ = collision.move(world, 3.5, 1.5, 0, 4.0, settings.FIELD_PLAYER_RADIUS)
    assert y > 4.0


# ---- camera ----------------------------------------------------------------------------------------------------------
def test_the_camera_follows_but_stays_inside_the_map():
    world = GridWorld(["#" * 40] + ["#" + "." * 38 + "#"] * 18 + ["#" * 40])
    camera = Camera(20, 10)
    assert camera.follow(world, 1.5, 1.5) == (0, 0)
    assert camera.follow(world, 38.5, 18.5) == (20, 10)
    left, top = camera.follow(world, 20.5, 10.5)
    assert camera.contains((20, 10)) and (left, top) == (10, 5)
    small = Camera(60, 15).follow(GridWorld(ROOM), 3.5, 3.5)
    assert small == (0, 0)


# ---- the player in the simulation -----------------------------------------------------------------------------------------
def open_sim():
    return FieldSimulation(level(["#" * 12] + ["#" + "." * 10 + "#"] * 6 + ["#" * 12], (2, 2)))


def test_speeds_are_ordered_and_diagonals_are_not_faster():
    distances = {}
    for mode in ("sneak", "walk", "run"):
        sim = open_sim()
        sim.advance(1.0, (1, 0), mode)
        distances[mode] = sim.player.x - 2.5
    assert distances["sneak"] < distances["walk"] < distances["run"]
    assert distances["walk"] == pytest.approx(settings.FIELD_SPEEDS["walk"], rel=0.05)
    a, b = open_sim(), open_sim()
    a.advance(0.5, (1, 0))
    b.advance(0.5, (1, 1))
    assert math.hypot(b.player.x - 2.5, b.player.y - 2.5) == pytest.approx(a.player.x - 2.5, rel=0.05)


def test_pause_resume_and_restart():
    sim = open_sim()
    sim.advance(0.5, (1, 0))
    here = sim.player.x
    sim.pause()
    assert sim.state is SimState.PAUSED and sim.advance(1.0, (1, 0)) == 0 and sim.player.x == here
    sim.resume()
    sim.advance(0.5, (1, 0))
    assert sim.player.x > here
    sim.reset()
    assert sim.player.tile == (2, 2) and sim.time == 0 and sim.state is SimState.RUNNING


def test_invalid_input_is_refused_or_ignored():
    sim = open_sim()
    with pytest.raises(ValueError):
        sim.set_mode("fly")
    assert sim.advance(-5, (1, 0)) == 0 and sim.advance(1.0, (0, 0)) > 0 and sim.player.tile == (2, 2)
    wall = FieldSimulation(level(["####", "#..#", "####"], (1, 1)))
    wall.advance(3.0, (-1, 0))
    assert wall.player.x > 1.0 and wall.player.tile == (1, 1)


def test_running_makes_noise_and_sneaking_does_not():
    loud, quiet = open_sim(), open_sim()
    loud.advance(1.2, (1, 0), "run")
    quiet.advance(1.2, (1, 0), "sneak")
    assert loud.last_noise is not None and loud.last_noise.loudness == settings.FIELD_NOISE["run"]
    assert quiet.last_noise is None


def test_interaction_picks_the_nearest_thing_in_reach():
    sim = FieldSimulation(level(["#######", "#S.T.X#", "#######"], (1, 1), terminals=[((3, 1), "lab")], exit_tile=(5, 1)))
    assert sim.nearby() is None
    sim.player.x = 3.0
    assert sim.nearby() == ("terminal", "lab")
    sim.player.x = 5.0
    assert sim.nearby() == ("exit", None)


# ---- generated levels (the real campaign) ----------------------------------------------------------------------------------
CAMPAIGN = load_campaign()


@pytest.mark.parametrize("code", CAMPAIGN.level_codes())
def test_every_campaign_level_becomes_a_solvable_field_level(code):
    mission_def, level_def = CAMPAIGN.find_level(code)
    mission = load_level_mission(level_def.path, code)
    board = puzzle_book().board(code)
    built = build_level(mission, board.rooms, mission_def.number)
    sim = FieldSimulation(built)
    assert len(built.terminals) == len(board.rooms) and len(built.patrols) == mission_def.number
    assert all(sim.path_exists(built.start, tile) for tile, _ in built.terminals)
    assert built.exit is not None and sim.path_exists(built.start, built.exit)
    for route in built.patrols:
        assert all(sim.world.walkable(*w) and sim.path_exists(route[0], w) for w in route)
        assert sim.room_at(route[0]) != mission.start                     # nobody waits in the start room
    assert build_level(mission, board.rooms, mission_def.number).rows == built.rows   # the same every time
    for room in {r for r, _ in built.rooms}:
        assert room in {loc.id for loc in mission.locations}


def test_connected_rooms_are_connected_on_the_grid():
    mission = load_mission(CAMPAIGN.find_level("2.1")[1].path)
    built = build_level(mission, (), 0)
    sim = FieldSimulation(built)
    centres = {room: (x + 3, y + 2) for room, (x, y, w, h) in built.rooms}
    for c in mission.connections:
        assert sim.path_exists(centres[c.a], centres[c.b])
