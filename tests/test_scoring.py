"""Tests for the route score."""

import pytest

import settings
from mission.scoring import _rating_for, score_route

HINT = settings.SCORE_PER_NEXT_ROOM_HINT
ROUTE = settings.SCORE_PER_ROUTE_HINT


def test_a_perfect_route_without_hints_gets_full_points() -> None:
    score = score_route(9, 9, 0, 0)
    assert score.points == settings.SCORE_MAX and score.rating == "Mastermind"
    assert score.is_best_route and score.extra_minutes == 0 and score.time_penalty == 0 and score.hint_penalty == 0


def test_the_hint_penalty_is_whatever_the_hints_cost() -> None:
    assert score_route(9, 9, 1, HINT).points == settings.SCORE_MAX - HINT
    assert score_route(9, 9, 2, HINT + ROUTE).points == settings.SCORE_MAX - HINT - ROUTE
    assert score_route(9, 9, 3, 3 * HINT).hint_penalty == 3 * HINT


def test_every_extra_minute_costs_points() -> None:
    score = score_route(14, 9, 0, 0)
    assert score.extra_minutes == 5 and score.time_penalty == 5 * settings.SCORE_PER_EXTRA_MINUTE
    assert score.points == settings.SCORE_MAX - 5 * settings.SCORE_PER_EXTRA_MINUTE and not score.is_best_route


def test_time_and_hint_penalties_add_up() -> None:
    score = score_route(14, 9, 2, HINT + ROUTE)
    assert score.points == settings.SCORE_MAX - score.time_penalty - score.hint_penalty


def test_the_score_never_goes_below_zero() -> None:
    score = score_route(500, 9, 40, 40 * HINT)
    assert score.points == 0 and score.rating == "Rookie"


def test_a_route_faster_than_the_best_is_not_a_bonus() -> None:
    score = score_route(8, 9, 0, 0)                      # cannot happen with a correct best route
    assert score.extra_minutes == 0 and score.points == settings.SCORE_MAX


def test_the_whole_route_hint_costs_much_more_than_a_next_room_hint() -> None:
    assert ROUTE > 3 * HINT                               # so asking for the plan is never a cheap shortcut
    assert score_route(9, 9, 1, ROUTE).points <= settings.SCORE_MAX - 20


@pytest.mark.parametrize("hints, points, rating", [(0, 100, "Mastermind"), (1, 95, "Professional"),
                                                     (2, 90, "Professional"), (3, 85, "Professional"),
                                                     (6, 70, "Professional"), (7, 65, "Amateur"),
                                                     (12, 40, "Amateur"), (13, 35, "Rookie"), (20, 0, "Rookie")])
def test_ratings_follow_the_points_and_the_top_rating_needs_zero_hints(hints, points, rating) -> None:
    score = score_route(9, 9, hints, hints * HINT)
    assert score.points == points and score.rating == rating


def test_rating_boundaries_directly() -> None:
    assert _rating_for(100) == "Mastermind" and _rating_for(90) == "Mastermind"
    assert _rating_for(89) == "Professional" and _rating_for(70) == "Professional"
    assert _rating_for(69) == "Amateur" and _rating_for(40) == "Amateur"
    assert _rating_for(39) == "Rookie" and _rating_for(0) == "Rookie"
    assert _rating_for(100, hints_used=1) == "Professional"       # points are high, but help was used


def test_bad_input_is_refused() -> None:
    with pytest.raises(ValueError):
        score_route(-1, 9, 0, 0)
    with pytest.raises(ValueError):
        score_route(9, -1, 0, 0)
    with pytest.raises(ValueError):
        score_route(9, 9, -1, 0)
    with pytest.raises(ValueError):
        score_route(9, 9, 0, -5)


# --- The score must be explainable (bug report: "0/100, hard to understand") ---------------------------
def test_the_score_exposes_the_arithmetic() -> None:
    score = score_route(14, 9, 1, settings.SCORE_PER_NEXT_ROOM_HINT)
    assert score.raw_points == settings.SCORE_MAX - score.time_penalty - score.hint_penalty == 75
    assert score.points == score.raw_points and not score.was_capped


def test_a_score_that_hits_zero_says_it_was_capped_and_by_how_much() -> None:
    score = score_route(40, 9, 2, 2 * settings.SCORE_PER_ROUTE_HINT)      # 31 extra minutes and two big hints
    assert score.points == 0 and score.was_capped
    assert score.raw_points == settings.SCORE_MAX - score.time_penalty - score.hint_penalty < 0
    assert score.rating == "Rookie"


def test_exactly_zero_points_is_not_called_capped() -> None:
    score = score_route(34, 9, 0, 0)                                      # 25 extra minutes x 4 = 100
    assert score.raw_points == 0 and score.points == 0 and not score.was_capped
