"""Tests for the route assistant: it helps only when asked, and every request is counted."""

import settings
from ai.assistant import HintKind, HintLog, RouteAssistant
from mission.loader import load_mission
from mission.mission_graph import MissionGraph
from mission.route_builder import PlayerRoute
from mission.route_planner import RouteRequest
from tests.mission_helpers import make_mission


def setup(number: int = 1, log: HintLog | None = None):
    mission = load_mission(settings.MISSIONS_DIR / f"mission{number}.json")
    graph = MissionGraph(mission)
    request = RouteRequest(mission.start, mission.goal, mission.checkpoints, mission.checkpoint_order)
    log = log if log is not None else HintLog()
    return PlayerRoute(graph, request), RouteAssistant(graph, request, log), log


def test_nothing_is_counted_until_the_player_asks() -> None:
    route, assistant, log = setup()
    assert log.count == 0 and log.hints == () and log.next_number == 1
    route.step_to("corridor")                      # the player moves; the assistant stays silent
    assert log.count == 0


def test_the_next_room_hint_follows_the_best_route_and_is_counted() -> None:
    route, assistant, log = setup()
    hint = assistant.ask_next_room(route)
    assert hint.kind is HintKind.NEXT_ROOM and hint.number == 1 and hint.next_location == "corridor"
    assert "Service Corridor" in hint.text and "9 more minutes" in hint.text
    assert log.count == 1 and log.hints == (hint,)


def test_each_kind_of_hint_has_its_price_and_the_log_adds_them_up() -> None:
    route, assistant, log = setup()
    assert log.total_cost == 0
    assistant.ask_next_room(route)
    assert log.total_cost == settings.SCORE_PER_NEXT_ROOM_HINT
    assistant.ask_remaining_route(route)
    assert log.total_cost == settings.SCORE_PER_NEXT_ROOM_HINT + settings.SCORE_PER_ROUTE_HINT
    assert settings.SCORE_PER_ROUTE_HINT > settings.SCORE_PER_NEXT_ROOM_HINT       # the whole plan costs more


def test_every_request_gets_the_next_number() -> None:
    route, assistant, log = setup()
    first = assistant.ask_next_room(route)
    second = assistant.ask_remaining_route(route)
    third = assistant.ask_next_room(route)
    assert (first.number, second.number, third.number) == (1, 2, 3) and log.count == 3


def test_the_whole_route_hint_lists_every_room() -> None:
    route, assistant, _ = setup()
    hint = assistant.ask_remaining_route(route)
    assert hint.kind is HintKind.REMAINING_ROUTE and hint.plan is not None and hint.plan.found
    assert "Atrium -> Service Corridor -> Prototype Lab -> Record Archive -> The Vault" in hint.text
    assert "9 more minutes" in hint.text


def test_advice_starts_from_where_the_team_stands_and_keeps_the_checkpoints() -> None:
    route, assistant, _ = setup()
    route.step_to("gallery")                       # a poor first step: the lab is still to visit
    hint = assistant.ask_remaining_route(route)
    assert hint.plan.path == ("gallery", "atrium", "corridor", "lab", "archive", "vault")
    assert "11 more minutes" in hint.text


def test_fixed_order_advice_respects_the_order() -> None:
    route, assistant, _ = setup(2)
    route.step_to("loading_bay"); route.step_to("kitchen"); route.step_to("ballroom")   # ballroom too early
    hint = assistant.ask_remaining_route(route)
    path = hint.plan.path
    assert path.index("control_room") < len(path) - 1 - path[::-1].index("ballroom")    # control room, then ballroom
    assert path[0] == "ballroom" and path[-1] == "rooftop"


def test_when_the_route_is_already_complete_the_hint_says_so_and_is_free() -> None:
    """Bug fix: the assistant used to say "already complete" and still charge 5 points."""
    route, assistant, log = setup()
    for room in ("corridor", "lab", "archive", "vault"):
        route.step_to(room)
    hint = assistant.ask_next_room(route)
    assert "already complete" in hint.text and "No points were charged" in hint.text
    assert hint.next_location is None and hint.plan is None
    assert hint.charged is False and hint.cost == 0 and hint.number == 0
    assert log.count == 0 and log.total_cost == 0 and log.hints == ()          # nothing counted, nothing charged


def test_the_whole_route_request_is_also_free_when_the_route_is_complete() -> None:
    route, assistant, log = setup()
    for room in ("corridor", "lab", "archive", "vault"):
        route.step_to(room)
    hint = assistant.ask_remaining_route(route)
    assert hint.charged is False and log.count == 0 and log.total_cost == 0


def test_a_free_answer_does_not_change_what_earlier_hints_cost() -> None:
    route, assistant, log = setup()
    assistant.ask_next_room(route)                         # a real hint at the start: counted and charged
    for room in ("corridor", "lab", "archive", "vault"):
        route.step_to(room)
    for _ in range(3):
        assistant.ask_next_room(route)                     # three free answers
    assert log.count == 1 and log.total_cost == settings.SCORE_PER_NEXT_ROOM_HINT
    assert log.hints[0].charged and log.hints[0].number == 1


def test_the_free_answer_does_not_run_a_search() -> None:
    """Nothing is worked out for a free answer, so it cannot leak advice either."""
    route, assistant, _ = setup()
    for room in ("corridor", "lab", "archive", "vault"):
        route.step_to(room)

    def forbidden(*args, **kwargs):
        raise AssertionError("a search ran")

    import ai.assistant as module
    original = module.plan_route
    module.plan_route = forbidden
    try:
        assert assistant.ask_next_room(route).charged is False
    finally:
        module.plan_route = original


def test_the_log_counts_hints_by_kind() -> None:
    route, assistant, log = setup()
    assistant.ask_next_room(route)
    assistant.ask_next_room(route)
    assistant.ask_remaining_route(route)
    assert log.count_of(HintKind.NEXT_ROOM) == 2 and log.count_of(HintKind.REMAINING_ROUTE) == 1
    assert log.total_cost == 2 * settings.SCORE_PER_NEXT_ROOM_HINT + settings.SCORE_PER_ROUTE_HINT


def test_a_dead_end_is_explained_and_still_counted() -> None:
    mission = make_mission(["a", "b", "c", "d"], [("a", "b", 1, False), ("b", "c", 1, True), ("a", "d", 1, True)],
                           start="a", goal="c", checkpoints=("d",))
    graph = MissionGraph(mission)
    request = RouteRequest("a", "c", ("d",), "any")
    log = HintLog()
    route, assistant = PlayerRoute(graph, request), RouteAssistant(graph, request, log)
    route.step_to("b")                             # one-way: the checkpoint d can no longer be reached
    hint = assistant.ask_next_room(route)
    assert "No route from here" in hint.text and hint.next_location is None
    assert hint.plan is not None and not hint.plan.found and log.count == 1


def test_the_hint_log_is_shared_so_the_count_survives_a_new_route() -> None:
    log = HintLog()
    route, assistant, _ = setup(1, log)
    assistant.ask_next_room(route)
    new_route, new_assistant, _ = setup(1, log)    # the player backs out and starts the route again
    new_assistant.ask_next_room(new_route)
    assert log.count == 2
