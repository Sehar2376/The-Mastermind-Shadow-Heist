"""Tests for order rules in the route planner, and for the rules the puzzle chain gives to each story level."""

import pytest

import settings
from core.errors import RoutePlanError
from mission.mission_graph import MissionGraph
from mission.route_builder import PlayerRoute, StepResult
from mission.route_planner import (ALL_ALGORITHMS, RouteAlgorithm, RouteRequest, completed_checkpoints, plan_route,
                                   replan_from, verify_route)
from puzzles.rules import route_rules
from story.campaign import load_campaign
from story.rules import add_puzzle_rules, load_level_mission, puzzle_book
from tests.mission_helpers import base_data
from mission.loader import parse_mission

LEVELS = ["1.1", "1.2", "1.3", "2.1", "2.2", "2.3", "3.1", "3.2", "3.3"]


def simple_mission_and_graph():
    mission = parse_mission(base_data(), "x")
    return mission, MissionGraph(mission)


# ----- completed_checkpoints -------------------------------------------------------------------
def request(order=settings.CHECKPOINT_ORDER_ANY, before=(), checkpoints=("a", "b", "c")) -> RouteRequest:
    return RouteRequest("s", "g", checkpoints, order, before)


def test_no_rules_means_visiting_is_enough() -> None:
    assert completed_checkpoints(("s", "c", "a", "g"), request()) == ("a", "c")


def test_a_checkpoint_reached_too_early_does_not_count() -> None:
    assert completed_checkpoints(("s", "b", "a", "g"), request(before=(("a", "b"),))) == ("a",)


def test_coming_back_after_the_rule_is_met_counts() -> None:
    assert completed_checkpoints(("s", "b", "a", "b", "g"), request(before=(("a", "b"),))) == ("a", "b")


def test_chains_of_rules() -> None:
    rules = (("a", "b"), ("b", "c"))
    assert completed_checkpoints(("s", "c", "b", "a", "g"), request(before=rules)) == ("a",)
    assert completed_checkpoints(("s", "a", "b", "c", "g"), request(before=rules)) == ("a", "b", "c")


def test_fixed_order_ignores_rules_and_uses_the_list_order() -> None:
    fixed = request(settings.CHECKPOINT_ORDER_FIXED, before=(("c", "a"),))
    assert completed_checkpoints(("s", "a", "b", "c", "g"), fixed) == ("a", "b", "c")
    assert completed_checkpoints(("s", "b", "a", "c", "g"), fixed) == ("a",)  # b must come right after a


def test_continue_from_keeps_only_rules_between_remaining_rooms() -> None:
    original = request(before=(("a", "b"), ("b", "c")))
    later = original.continue_from("b", ("b", "c"))
    assert later.start == "b" and later.before == (("b", "c"),) and later.goal == "g" and later.order == original.order


# ----- request validation ------------------------------------------------------------------------
@pytest.mark.parametrize("before", [(("a", "a"),), (("a", "zzz"),), (("zzz", "a"),), (("a", "b"), ("b", "a")),
                                    (("a", "b"), ("b", "c"), ("c", "a"))])
def test_bad_rules_are_rejected(before) -> None:
    mission, graph = simple_mission_and_graph()
    start, goal = mission.start, mission.goal
    checkpoints = tuple(location.id for location in mission.locations if location.id not in (start, goal))[:3]
    mapping = dict(zip(("a", "b", "c"), checkpoints))
    rules = tuple((mapping.get(x, x), mapping.get(y, y)) for x, y in before)
    with pytest.raises(RoutePlanError):
        plan_route(graph, RouteRequest(start, goal, checkpoints, settings.CHECKPOINT_ORDER_ANY, rules), RouteAlgorithm.DIJKSTRA)


# ----- planning with rules on the real story levels -----------------------------------------------
@pytest.fixture(scope="module")
def story_missions():
    campaign = load_campaign()
    return {level.code: load_level_mission(level.path, level.code) for m in campaign.missions for level in m.levels}


def order_ok(stops: tuple[str, ...], before) -> bool:
    return all(stops.index(a) < stops.index(b) for a, b in before)


@pytest.mark.parametrize("code", LEVELS)
@pytest.mark.parametrize("algorithm", ALL_ALGORITHMS)
def test_every_story_level_plans_with_its_puzzle_rules(code, algorithm, story_missions) -> None:
    mission = story_missions[code]
    graph = MissionGraph(mission)
    plan = plan_route(graph, RouteRequest(mission.start, mission.goal, mission.checkpoints, mission.checkpoint_order, mission.before), algorithm)
    assert plan.found, plan.reason
    assert order_ok(plan.stops, mission.before)
    ok, why = verify_route(graph, plan.path, plan.request)
    assert ok, why


@pytest.mark.parametrize("code", LEVELS)
def test_planned_route_really_finishes_the_puzzle_chain(code, story_missions) -> None:
    """Walk the planned route room by room, solving each puzzle when its clues are in hand."""
    mission = story_missions[code]
    graph = MissionGraph(mission)
    plan = plan_route(graph, RouteRequest(mission.start, mission.goal, mission.checkpoints, mission.checkpoint_order, mission.before), RouteAlgorithm.A_STAR)
    board = puzzle_book().board(code)
    for room in plan.path:
        board.visit(room)
        slot = board.slot(room)
        if slot is not None and not board.is_locked(room) and not slot.puzzle.solved:
            assert board.attempt(room, slot.puzzle.solution()).result.correct
    assert board.all_solved and board.goal_open


def test_rules_of_the_any_levels_match_the_design(story_missions) -> None:
    expected = {
        "1.1": {("guard_post", "records"), ("yard", "generator")},
        "2.1": {("ladder", "barracks"), ("storage", "gears"), ("barracks", "gears")},
        "2.3": {("office", "wall"), ("office", "computer"), ("wall", "recordings"), ("computer", "recordings")},
        "3.1": {("cipher", "stacks_a"), ("cipher", "stacks_b"), ("cipher", "stacks_c"), ("stacks_a", "index"), ("stacks_b", "index"), ("stacks_c", "index")},
        "3.2": {("gallery", "docs"), ("cells", "terminals"), ("docs", "terminals")},
    }
    for code, rules in expected.items():
        assert set(story_missions[code].before) == rules, code


def test_extra_stops_are_the_free_clue_side_rooms(story_missions) -> None:
    assert "yard" in story_missions["1.1"].checkpoints and "ladder" in story_missions["2.1"].checkpoints
    assert "gallery" in story_missions["3.2"].checkpoints
    assert len(story_missions["1.1"].checkpoints) == 4


def test_fixed_levels_are_left_unchanged() -> None:
    campaign = load_campaign()
    for mission_def in campaign.missions:
        for level in mission_def.levels:
            raw = load_level_mission(level.path, level.code)
            from mission.loader import load_mission
            plain = load_mission(level.path)
            if plain.checkpoint_order == settings.CHECKPOINT_ORDER_FIXED:
                assert raw == plain and raw.before == ()


def test_levels_with_rules_never_exceed_the_checkpoint_cap(story_missions) -> None:
    assert all(len(m.checkpoints) <= settings.MISSION_MAX_CHECKPOINTS for m in story_missions.values())


def test_rules_do_not_change_plain_missions() -> None:
    mission, graph = simple_mission_and_graph()
    assert mission.before == ()
    plain = RouteRequest(mission.start, mission.goal, mission.checkpoints, mission.checkpoint_order)
    assert plain.before == () and plan_route(graph, plain, RouteAlgorithm.DIJKSTRA).found


def test_an_early_visit_makes_the_route_invalid_with_a_clear_reason(story_missions) -> None:
    mission = story_missions["1.1"]
    graph = MissionGraph(mission)
    req = RouteRequest(mission.start, mission.goal, mission.checkpoints, mission.checkpoint_order, mission.before)
    path = ("gate", "yard", "generator", "yard", "gate", "guard_post", "records", "door")  # yard first: fine
    assert verify_route(graph, path, req)[0]
    bad = ("gate", "guard_post", "records", "door")  # never visits the yard or the generator
    ok, why = verify_route(graph, bad, req)
    assert not ok and "never visited" in why
    early = ("gate", "yard", "generator", "keypad", "door")  # records and guard post missing
    assert not verify_route(graph, early, req)[0]


def test_route_builder_does_not_count_an_early_checkpoint(story_missions) -> None:
    mission = story_missions["1.1"]
    graph = MissionGraph(mission)
    req = RouteRequest(mission.start, mission.goal, mission.checkpoints, mission.checkpoint_order, mission.before)
    route = PlayerRoute(graph, req)
    assert route.step_to("guard_post") is StepResult.MOVED
    assert route.step_to("records") is StepResult.MOVED
    assert set(route.remaining_checkpoints()) == {"yard", "generator"}  # guard post and records count
    assert route.step_to("door") is StepResult.MOVED
    assert not route.is_complete  # the door is reached but the yard and generator are still to do
    # Going to the generator by the keypad hall, WITHOUT the yard first, does not count it:
    route2 = PlayerRoute(graph, req)
    for room in ("guard_post", "records", "door", "keypad", "generator"):
        assert route2.step_to(room) is StepResult.MOVED
    assert "generator" in route2.remaining_checkpoints() and "yard" in route2.remaining_checkpoints()
    for room in ("yard",):
        assert route2.step_to(room) is StepResult.MOVED
    assert route2.step_to("generator") is StepResult.MOVED
    assert route2.remaining_checkpoints() == ()


def test_replan_after_partial_progress_respects_remaining_rules(story_missions) -> None:
    mission = story_missions["2.3"]
    graph = MissionGraph(mission)
    req = RouteRequest(mission.start, mission.goal, mission.checkpoints, mission.checkpoint_order, mission.before)
    plan = replan_from(graph, "office", req, {"office"}, RouteAlgorithm.DIJKSTRA)
    assert plan.found and order_ok(plan.stops, [(a, b) for a, b in mission.before if a != "office"])


def test_route_rules_function_ignores_the_start_room_and_ambiguous_clues() -> None:
    book = puzzle_book()
    extras, rules = route_rules(book.board("1.1"), "gate", ("guard_post", "records", "generator"))
    assert extras == ("yard",) and ("gate", "guard_post") not in rules


def test_add_puzzle_rules_is_a_no_op_for_fixed_levels() -> None:
    campaign = load_campaign()
    level = campaign.missions[0].levels[1]  # 1.2 is fixed
    from mission.loader import load_mission
    plain = load_mission(level.path)
    assert add_puzzle_rules(plain, level.code) is plain
