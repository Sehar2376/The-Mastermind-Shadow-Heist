"""Tests for team selection and skill coverage."""

import pytest

import settings
from ds.hash_map import HashMap
from mission.loader import load_mission, load_roster
from mission.team import TeamSelection, ToggleResult


@pytest.fixture
def roster():
    return load_roster(settings.CHARACTERS_FILE)


def mission(number: int):
    return load_mission(settings.MISSIONS_DIR / f"mission{number}.json")


def test_toggle_adds_removes_and_stops_when_full(roster) -> None:
    team = TeamSelection(roster, 2)
    assert team.toggle("alex") is ToggleResult.ADDED and team.slots_left == 1
    assert team.toggle("sarah") is ToggleResult.ADDED and team.is_complete
    assert team.toggle("daniel") is ToggleResult.TEAM_FULL and team.chosen_ids == ("alex", "sarah")
    assert team.toggle("alex") is ToggleResult.REMOVED and not team.is_complete
    assert team.toggle("daniel") is ToggleResult.ADDED and team.chosen_ids == ("sarah", "daniel")


def test_members_and_team_put_the_professor_first(roster) -> None:
    team = TeamSelection(roster, 2)
    team.toggle("nina"); team.toggle("alex")
    assert [m.name for m in team.members] == ["Nina", "Alex"]
    assert [m.name for m in team.team] == ["The Professor", "Nina", "Alex"]
    assert team.is_chosen("nina") and not team.is_chosen("sarah")


def test_unknown_id_raises(roster) -> None:
    with pytest.raises(KeyError):
        TeamSelection(roster, 2).toggle("nobody")


@pytest.mark.parametrize("size", [0, 1, 4, 99])
def test_invalid_team_size(roster, size) -> None:
    with pytest.raises(ValueError):
        TeamSelection(roster, size)


def test_team_size_cannot_exceed_roster(roster) -> None:
    small = type(roster)(roster.professor, roster.specialists[:2])
    with pytest.raises(ValueError):
        TeamSelection(small, 3)


def test_coverage_for_mission_one(roster) -> None:
    m = mission(1)
    team = TeamSelection(roster, m.team_size)
    empty = team.coverage(m.required_skills)
    assert [e.skill for e in empty.entries] == ["logic", "technology"]      # in SKILL_NAMES order
    assert not empty.all_met and [e.skill for e in empty.missing] == ["technology"]
    team.toggle("alex")
    report = team.coverage(m.required_skills)
    assert report.all_met and report.entries[1].best_member == "Alex" and report.entries[1].best_level == 9


def test_coverage_names_the_strongest_person_and_ties_go_to_the_first(roster) -> None:
    m = mission(2)                                  # needs observation 7, analysis 6, technology 5
    team = TeamSelection(roster, 3)
    for person in ("sarah", "alex", "daniel"):
        team.toggle(person)
    report = team.coverage(m.required_skills)
    observation = [e for e in report.entries if e.skill == "observation"][0]
    assert not observation.is_met and observation.best_level == 5 and observation.best_member == "The Professor"
    team.toggle("daniel"); team.toggle("nina")      # swap Daniel for Nina
    assert team.coverage(m.required_skills).all_met


def test_requirement_not_in_mission_is_skipped_and_met_means_at_least(roster) -> None:
    team = TeamSelection(roster, 2)
    report = team.coverage(HashMap.from_pairs([("logic", 8)]))     # the Professor has exactly 8
    assert len(report.entries) == 1 and report.entries[0].is_met
