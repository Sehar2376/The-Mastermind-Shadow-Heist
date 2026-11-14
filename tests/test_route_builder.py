"""Tests for the route the player builds."""

import random

import pytest

import settings
from mission.loader import load_mission
from mission.mission_graph import MissionGraph
from mission.route_builder import PlayerRoute, StepResult
from mission.route_planner import RouteRequest


def route_for(number: int) -> PlayerRoute:
    mission = load_mission(settings.MISSIONS_DIR / f"mission{number}.json")
    request = RouteRequest(mission.start, mission.goal, mission.checkpoints, mission.checkpoint_order)
    return PlayerRoute(MissionGraph(mission), request)


def walk(route: PlayerRoute, *rooms: str) -> None:
    for room in rooms:
        assert route.step_to(room) is StepResult.MOVED, room


def test_a_new_route_is_just_the_start() -> None:
    route = route_for(1)
    assert route.path == ("atrium",) and route.current == "atrium"
    assert route.step_count == 0 and route.total_minutes == 0
    assert route.options() == [("gallery", 2), ("corridor", 2)]


def test_steps_extend_the_route_and_add_up_the_minutes() -> None:
    route = route_for(1)
    walk(route, "corridor", "lab", "archive")
    assert route.path == ("atrium", "corridor", "lab", "archive") and route.current == "archive"
    assert route.step_count == 3 and route.total_minutes == 7


def test_you_cannot_jump_to_a_room_that_is_not_connected() -> None:
    route = route_for(1)
    assert route.step_to("vault") is StepResult.NOT_CONNECTED
    assert route.step_to("nowhere") is StepResult.NOT_CONNECTED
    assert route.path == ("atrium",)                      # nothing changed


def test_one_way_paths_work_in_one_direction_only() -> None:
    route = route_for(2)
    walk(route, "loading_bay", "kitchen", "ballroom", "balcony", "rooftop")
    assert route.options() == [("stairwell", 8)]           # no way back to the balcony
    assert route.step_to("balcony") is StepResult.NOT_CONNECTED


def test_undo_takes_back_one_step_at_a_time() -> None:
    route = route_for(1)
    walk(route, "gallery", "library")
    assert route.undo() and route.path == ("atrium", "gallery")
    assert route.undo() and route.path == ("atrium",)
    assert not route.undo() and route.path == ("atrium",)  # the start can never be removed


def test_the_route_has_a_step_limit(monkeypatch) -> None:
    monkeypatch.setattr("settings.PLAYER_ROUTE_MAX_STEPS", 3)
    route = route_for(1)
    walk(route, "gallery", "atrium", "gallery")
    assert route.step_to("atrium") is StepResult.TOO_LONG and route.step_count == 3
    assert route.undo()                                       # now back in the atrium, with room for one step
    assert route.step_to("gallery") is StepResult.MOVED


def test_remaining_checkpoints_in_any_order() -> None:
    route = route_for(3)
    assert set(route.remaining_checkpoints()) == {"records", "shaft", "workshop"}
    walk(route, "tunnel", "shaft")
    assert set(route.remaining_checkpoints()) == {"records", "workshop"}


def test_remaining_checkpoints_with_a_fixed_order_must_be_visited_in_order() -> None:
    route = route_for(2)
    assert route.remaining_checkpoints() == ("control_room", "ballroom")
    walk(route, "loading_bay", "kitchen", "ballroom")
    assert route.remaining_checkpoints() == ("control_room", "ballroom")   # ballroom came too early
    walk(route, "control_room")
    assert route.remaining_checkpoints() == ("ballroom",)
    walk(route, "ballroom")
    assert route.remaining_checkpoints() == ()


def test_check_explains_why_a_route_cannot_be_submitted() -> None:
    route = route_for(1)
    ok, reason = route.check()
    assert not ok and "must end at The Vault" in reason
    walk(route, "gallery", "tower", "vault")
    ok, reason = route.check()
    assert not ok and "Prototype Lab" in reason                         # the checkpoint was skipped
    route.undo(); route.undo(); route.undo()
    walk(route, "corridor", "lab", "vault")
    assert route.check() == (True, "") and route.is_complete


@pytest.mark.parametrize("number", [1, 2, 3])
def test_a_random_walk_is_complete_exactly_when_the_rules_say_so(number) -> None:
    rng = random.Random(number)
    route = route_for(number)
    goal = route.request.goal
    completed = 0
    for _ in range(600):
        options = route.options()
        if rng.random() < 0.15 and route.step_count:
            route.undo()
        elif options:
            route.step_to(rng.choice(options)[0])
        rules_say_done = route.current == goal and not route.remaining_checkpoints()
        assert route.is_complete == rules_say_done
        completed += route.is_complete
    assert completed > 0                                   # the walk really did finish routes now and then


# --- The goal locks a finished route (bug fix: the team used to wander on past the goal) -------------
BEST = {1: ("corridor", "lab", "archive", "vault")}


def test_a_complete_route_accepts_no_more_steps() -> None:
    route = route_for(1)
    walk(route, *BEST[1])
    assert route.is_complete and route.current == "vault"
    before = (route.path, route.total_minutes)
    for room in ("archive", "tower", "lab", "vault"):
        assert route.step_to(room) is StepResult.ROUTE_COMPLETE
    assert (route.path, route.total_minutes) == before          # nothing was added, no minutes were wasted
    assert route.options() == []                                # nowhere to go: submit instead


def test_undo_unlocks_a_complete_route_so_the_player_can_still_change_it() -> None:
    route = route_for(1)
    walk(route, *BEST[1])
    assert route.undo() and not route.is_complete
    assert [room for room, _ in route.options()] == ["lab", "library", "vault"]
    walk(route, "library")                                      # a different way: the route is not complete yet
    assert not route.is_complete


def test_passing_through_the_goal_too_early_is_allowed_and_does_not_lock() -> None:
    route = route_for(1)
    walk(route, "gallery", "tower", "vault")                    # the goal, but the lab was never visited
    assert route.current == "vault" and not route.is_complete
    assert route.remaining_checkpoints() == ("lab",)
    walk(route, "lab")                                          # still walking: that is the point of the rule
    assert route.current == "lab"
    walk(route, "vault")                                        # now the lab counts and the vault completes it
    assert route.is_complete and route.step_to("lab") is StepResult.ROUTE_COMPLETE


@pytest.mark.parametrize("number", [1, 2, 3])
def test_random_walks_never_continue_after_the_route_is_complete(number) -> None:
    rng = random.Random(number)
    completed = 0
    for _ in range(60):
        route = route_for(number)
        for _ in range(settings.PLAYER_ROUTE_MAX_STEPS - 5):
            options = route.options()
            if not options:
                break
            was_complete = route.is_complete
            result = route.step_to(rng.choice(options)[0])
            assert result is StepResult.MOVED and not was_complete
        if route.is_complete:
            completed += 1
            snapshot = route.path
            assert all(route.step_to(room) is StepResult.ROUTE_COMPLETE for room in route.graph.locations())
            assert route.path == snapshot
    assert completed > 5                                        # the walks really did reach complete routes


def test_visited_checkpoints_follow_the_rules_for_both_orders() -> None:
    free = route_for(3)                                         # any order
    walk(free, "tunnel", "cold_storage", "office", "records")
    assert free.visited_checkpoints() == ("records",)
    fixed = route_for(2)                                        # control room THEN ballroom
    walk(fixed, "loading_bay", "kitchen", "ballroom")
    assert fixed.visited_checkpoints() == ()                    # the ballroom came too early: it does not count
    walk(fixed, "control_room")
    assert fixed.visited_checkpoints() == ("control_room",)
