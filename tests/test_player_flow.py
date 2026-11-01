"""Tests for the player-built route, the on-request hints and the score, through the screen flow.

The rule these tests protect: the assistant never acts on its own, and every hint is counted
and costs points.
"""

import pytest

import settings
from core.bootstrap import new_state_manager
from core.events import Action
from core.state_manager import StateId
from core.states import DataPaths, PlanConfirmedState, RoutePlanningState, RouteReviewState
from mission.route_planner import ALL_ALGORITHMS, RouteAlgorithm


def press(manager, *actions: Action) -> None:
    for action in actions:
        manager.handle_action(action)


def at_planning(number: int = 1):
    manager = new_state_manager(paths=DataPaths(mission=settings.MISSIONS_DIR / f"mission{number}.json"))
    press(manager, Action.CONFIRM)                                           # New Game
    if number == 1:
        press(manager, Action.SELECT, Action.NAV_DOWN, Action.SELECT)        # Alex + Sarah
    else:
        press(manager, Action.SELECT, Action.NAV_DOWN, Action.SELECT, Action.NAV_DOWN, Action.SELECT)
    press(manager, Action.CONFIRM, Action.CONFIRM)                           # briefing, planning
    assert isinstance(manager.current, RoutePlanningState)
    return manager


def go(manager, *rooms: str) -> None:
    """Walk the highlighted cursor to each room and step there."""
    for room in rooms:
        state = manager.current
        for _ in range(len(state.options)):
            if state.highlighted == room:
                break
            press(manager, Action.NAV_DOWN)
        assert state.highlighted == room, f"{room} is not reachable from {state.route.current}"
        press(manager, Action.CONFIRM)


def submit(manager):
    press(manager, Action.FINISH_ROUTE)
    assert isinstance(manager.current, RouteReviewState), manager.current.notice
    return manager.current


# --- The assistant is silent unless asked -----------------------------------------------------
def test_entering_route_planning_gives_no_advice_and_no_hints() -> None:
    state = at_planning().current
    assert state.hints.count == 0 and state.last_hint is None


def test_walking_and_undoing_never_creates_hints() -> None:
    manager = at_planning()
    go(manager, "corridor", "lab")
    press(manager, Action.UNDO_STEP, Action.NAV_DOWN, Action.NAV_UP)
    assert manager.current.hints.count == 0 and manager.current.last_hint is None


def test_asking_for_the_next_room_shows_a_counted_hint() -> None:
    manager = at_planning()
    press(manager, Action.ASK_HINT)
    state = manager.current
    assert state.hints.count == 1 and state.last_hint.number == 1
    assert state.last_hint.next_location == "corridor" and "Service Corridor" in state.last_hint.text
    assert state.route.path == ("atrium",)                  # the assistant advises; it never moves the team


def test_asking_for_the_whole_route_is_counted_too() -> None:
    manager = at_planning()
    press(manager, Action.ASK_ROUTE)
    state = manager.current
    assert state.hints.count == 1 and "Atrium -> Service Corridor -> Prototype Lab" in state.last_hint.text


def test_the_hint_text_goes_away_when_the_route_changes_but_the_count_stays() -> None:
    manager = at_planning()
    press(manager, Action.ASK_HINT, Action.ASK_HINT)
    assert manager.current.hints.count == 2 and manager.current.last_hint.number == 2
    go(manager, "corridor")
    assert manager.current.last_hint is None and manager.current.hints.count == 2
    press(manager, Action.ASK_HINT)
    press(manager, Action.UNDO_STEP)
    assert manager.current.last_hint is None and manager.current.hints.count == 3


def test_backing_out_and_returning_does_not_reset_the_hint_count() -> None:
    manager = at_planning()
    press(manager, Action.ASK_HINT)
    press(manager, Action.BACK)                              # at the start, BACK leaves to the briefing
    assert manager.current.state_id is StateId.MISSION_BRIEFING
    press(manager, Action.CONFIRM)                           # plan the route again
    assert isinstance(manager.current, RoutePlanningState)
    assert manager.current.hints.count == 1                  # no free peek at the advice
    assert manager.current.route.path == ("atrium",) and manager.current.last_hint is None


# --- Building the route ------------------------------------------------------------------------
def test_ok_walks_to_the_highlighted_room() -> None:
    manager = at_planning()
    go(manager, "corridor")
    state = manager.current
    assert state.route.path == ("atrium", "corridor") and state.cursor == 0
    assert [room for room, _ in state.options] == ["atrium", "lab"]


def test_back_takes_back_a_step_and_only_leaves_at_the_start() -> None:
    manager = at_planning()
    go(manager, "corridor", "lab")
    press(manager, Action.BACK)
    assert manager.current.route.path == ("atrium", "corridor")
    press(manager, Action.UNDO_STEP)
    assert manager.current.route.path == ("atrium",)
    press(manager, Action.UNDO_STEP)
    assert manager.current.state_id is StateId.ROUTE_PLANNING and manager.current.notice == "Nothing to undo."
    press(manager, Action.BACK)
    assert manager.current.state_id is StateId.MISSION_BRIEFING


def test_a_route_that_hits_the_step_limit_is_refused(monkeypatch) -> None:
    monkeypatch.setattr("settings.PLAYER_ROUTE_MAX_STEPS", 2)
    manager = at_planning()
    go(manager, "gallery", "atrium")
    go_blocked = manager.current
    press(manager, Action.CONFIRM)
    assert "too long" in go_blocked.notice and go_blocked.route.step_count == 2


def test_finishing_is_refused_until_the_route_is_valid() -> None:
    manager = at_planning()
    press(manager, Action.FINISH_ROUTE)
    assert manager.current.state_id is StateId.ROUTE_PLANNING and "must end at The Vault" in manager.current.notice
    go(manager, "gallery", "tower", "vault")                # reaches the goal but skips the Prototype Lab
    press(manager, Action.FINISH_ROUTE)
    assert manager.current.state_id is StateId.ROUTE_PLANNING and "Prototype Lab" in manager.current.notice


# --- Review and score -----------------------------------------------------------------------------
def test_the_best_route_without_hints_scores_full_points() -> None:
    manager = at_planning()
    go(manager, "corridor", "lab", "archive", "vault")
    review = submit(manager)
    assert review.best_minutes == 9 and review.score.points == settings.SCORE_MAX
    assert review.score.is_best_route and review.score.rating == "Mastermind" and review.score.hints_used == 0


def test_every_hint_lowers_the_score_by_its_price() -> None:
    manager = at_planning()
    press(manager, Action.ASK_HINT, Action.ASK_ROUTE)
    go(manager, "corridor", "lab", "archive", "vault")
    score = submit(manager).score
    price = settings.SCORE_PER_NEXT_ROOM_HINT + settings.SCORE_PER_ROUTE_HINT
    assert score.hints_used == 2 and score.hint_penalty == price and score.points == settings.SCORE_MAX - price


def test_the_top_rating_needs_zero_hints() -> None:
    manager = at_planning()
    press(manager, Action.ASK_HINT)
    go(manager, "corridor", "lab", "archive", "vault")
    score = submit(manager).score
    assert score.is_best_route and score.points == 95 and score.rating == "Professional"


@pytest.mark.parametrize("number", [1, 2, 3])
def test_asking_for_the_whole_route_and_walking_it_is_no_shortcut_to_a_high_score(number) -> None:
    manager = at_planning(number)
    press(manager, Action.ASK_ROUTE)
    go(manager, *manager.current.last_hint.plan.path[1:])
    score = submit(manager).score
    assert score.is_best_route and score.hint_penalty == settings.SCORE_PER_ROUTE_HINT
    assert score.points == settings.SCORE_MAX - settings.SCORE_PER_ROUTE_HINT == 75
    assert score.rating == "Professional"                  # never "Mastermind" after handing over the plan


def test_a_slower_route_lowers_the_score() -> None:
    manager = at_planning()
    go(manager, "corridor", "lab", "vault")                  # the 10-minute door: 14 minutes instead of 9
    review = submit(manager)
    assert review.score.extra_minutes == 5 and review.score.points == settings.SCORE_MAX - 5 * settings.SCORE_PER_EXTRA_MINUTE
    assert review.route.total_minutes == 14


def test_hints_and_a_slow_route_both_count() -> None:
    manager = at_planning()
    press(manager, Action.ASK_HINT)
    go(manager, "corridor", "lab", "vault")
    score = submit(manager).score
    assert score.points == settings.SCORE_MAX - score.time_penalty - settings.SCORE_PER_NEXT_ROOM_HINT == 75


def test_fixed_order_mission_scores_a_detour() -> None:
    manager = at_planning(2)
    go(manager, "loading_bay", "kitchen", "ballroom", "control_room", "ballroom", "balcony", "rooftop")
    review = submit(manager)                                 # valid: control room, then ballroom, in order
    assert review.best_minutes == 18 and review.route.total_minutes == 24
    assert review.score.extra_minutes == 6 and review.score.points == settings.SCORE_MAX - 24


def test_a_fixed_order_route_in_the_wrong_order_cannot_be_submitted() -> None:
    manager = at_planning(2)
    go(manager, "loading_bay", "kitchen", "ballroom", "balcony", "rooftop")
    press(manager, Action.FINISH_ROUTE)
    assert manager.current.state_id is StateId.ROUTE_PLANNING and "Control Room" in manager.current.notice


def test_the_review_compares_with_all_three_algorithms_and_starts_with_the_best() -> None:
    manager = at_planning()
    go(manager, "corridor", "lab", "archive", "vault")
    review = submit(manager)
    assert [plan.algorithm.value for plan in review.plans] == ["BFS", "Dijkstra", "A*"]
    assert review.algorithm is RouteAlgorithm.A_STAR and review.selected_plan.total_minutes == 9
    seen = []
    for _ in range(4):
        seen.append(review.algorithm.value)
        press(manager, Action.CYCLE_ALGORITHM)
    assert seen == ["A*", "BFS", "Dijkstra", "A*"]
    assert review.algorithm is ALL_ALGORITHMS[0] and review.selected_plan is review.plans[0]   # 4 presses: A* -> BFS


def test_review_compare_toggle() -> None:
    manager = at_planning()
    go(manager, "corridor", "lab", "archive", "vault")
    review = submit(manager)
    assert not review.show_comparison
    press(manager, Action.TOGGLE_COMPARE)
    assert review.show_comparison
    press(manager, Action.TOGGLE_COMPARE)
    assert not review.show_comparison


def test_the_review_is_final_so_there_is_no_free_peek_and_fix() -> None:
    manager = at_planning()
    go(manager, "corridor", "lab", "vault")
    review = submit(manager)
    press(manager, Action.BACK, Action.UNDO_STEP, Action.ASK_HINT, Action.FINISH_ROUTE)
    assert manager.current is review and "cannot be changed" in review.notice
    assert review.hints.count == 0 and review.route.path[-1] == "vault"


def test_confirming_the_review_ends_in_plan_confirmed_with_the_score() -> None:
    manager = at_planning()
    go(manager, "corridor", "lab", "archive", "vault")
    score = submit(manager).score
    press(manager, Action.CONFIRM)
    state = manager.current
    assert isinstance(state, PlanConfirmedState) and state.score is score
    assert state.route.path == ("atrium", "corridor", "lab", "archive", "vault")
    press(manager, Action.CONFIRM)                           # Back to Headquarters
    assert manager.current.state_id is StateId.HEADQUARTERS


def test_a_new_game_starts_with_no_hints() -> None:
    manager = at_planning()
    press(manager, Action.ASK_HINT, Action.ASK_HINT)
    press(manager, Action.BACK, Action.BACK, Action.BACK, Action.BACK)      # briefing, team, headquarters
    assert manager.current.state_id is StateId.HEADQUARTERS
    press(manager, Action.CONFIRM, Action.SELECT, Action.NAV_DOWN, Action.SELECT, Action.CONFIRM, Action.CONFIRM)
    assert manager.current.hints.count == 0


@pytest.mark.parametrize("number", [1, 2, 3])
def test_following_every_next_room_hint_gives_the_best_route(number) -> None:
    """Asking for the next room again and again must lead to a best-time route (plus the hint cost)."""
    manager = at_planning(number)
    for _ in range(40):
        state = manager.current
        if state.route.is_complete:
            break
        press(manager, Action.ASK_HINT)
        go(manager, state.last_hint.next_location)
    review = submit(manager)
    assert review.score.is_best_route and review.score.time_penalty == 0
    assert review.score.hints_used == review.hints.count > 0
    assert review.score.hint_penalty == review.hints.total_cost == review.hints.count * settings.SCORE_PER_NEXT_ROOM_HINT
    assert review.score.points == settings.SCORE_MAX - review.hints.total_cost


FORBIDDEN_WHILE_PLANNING = ("ai.assistant.plan_route", "mission.route_planner.plan_route",
                            "core.states.compare_algorithms", "core.states.score_route",
                            "mission.route_planner.compare_algorithms")


def forbidden(*args, **kwargs):
    raise AssertionError("Something worked out a route or a score without being asked.")


def test_the_assistant_never_computes_anything_unless_asked(monkeypatch) -> None:
    """While the player plans, no planner, comparison or score code may run, unless a hint is asked for."""
    manager = at_planning()
    for name in FORBIDDEN_WHILE_PLANNING:
        monkeypatch.setattr(name, forbidden)
    go(manager, "gallery", "atrium", "corridor", "lab")
    press(manager, Action.UNDO_STEP, Action.NAV_DOWN, Action.NAV_UP, Action.NAV_RIGHT)
    go(manager, "lab", "archive", "vault")                  # the undo left the team in the corridor
    assert manager.current.hints.count == 0 and manager.current.last_hint is None
    monkeypatch.undo()
    press(manager, Action.FINISH_ROUTE)                    # the review compares routes AFTER submitting
    assert isinstance(manager.current, RouteReviewState)


def test_the_guard_above_really_covers_what_a_hint_uses(monkeypatch) -> None:
    """If this did not fail, the 'never computes' test above would prove nothing."""
    manager = at_planning()
    for name in FORBIDDEN_WHILE_PLANNING:
        monkeypatch.setattr(name, forbidden)
    with pytest.raises(AssertionError, match="without being asked"):
        press(manager, Action.ASK_HINT)
