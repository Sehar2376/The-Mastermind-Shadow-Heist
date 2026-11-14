"""Team selection: choose the specialists for a mission and check skill coverage.

The Professor always leads. The player picks `team_size` specialists out of the
roster. A coverage report then shows, for each skill the mission calls for,
whether the best person on the team (Professor included) is good enough.

Complexity: toggle O(team size), coverage O(skills * team size). Space O(team size).
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum, auto

import settings
from ds.hash_map import HashMap
from mission.characters import Character, Roster


class ToggleResult(Enum):
    """What happened when the player toggled a specialist."""

    ADDED = auto()
    REMOVED = auto()
    TEAM_FULL = auto()  # tried to add someone but every slot is taken


@dataclass(frozen=True)
class SkillCoverage:
    """How well the team handles one skill."""

    skill: str
    required: int
    best_level: int
    best_member: str  # name of the strongest person for this skill

    @property
    def is_met(self) -> bool:
        """True if the strongest team member reaches the required level."""
        return self.best_level >= self.required + settings.SKILL_REQUIREMENT_MET_AT


@dataclass(frozen=True)
class CoverageReport:
    """Coverage of every skill a mission requires."""

    entries: tuple[SkillCoverage, ...]

    @property
    def all_met(self) -> bool:
        """True if every required skill is covered."""
        return all(entry.is_met for entry in self.entries)

    @property
    def missing(self) -> tuple[SkillCoverage, ...]:
        """The skills the team is too weak for."""
        return tuple(entry for entry in self.entries if not entry.is_met)


class TeamSelection:
    """The player's current choice of specialists."""

    def __init__(self, roster: Roster, team_size: int, min_size: int = settings.TEAM_SIZE_MIN) -> None:
        # `min_size` lets story levels use a smaller crew (Mission 1 has just two people in all).
        if not min_size <= team_size <= settings.TEAM_SIZE_MAX:
            raise ValueError(f"Team size must be {min_size} to {settings.TEAM_SIZE_MAX}, got {team_size}.")
        if team_size > len(roster.specialists):
            raise ValueError(f"The roster has only {len(roster.specialists)} specialists, need {team_size}.")
        self.roster = roster
        self.team_size = team_size
        self._chosen: list[str] = []  # ids, in the order they were picked

    @property
    def candidates(self) -> tuple[Character, ...]:
        """Everyone the player can choose from."""
        return self.roster.specialists

    @property
    def chosen_ids(self) -> tuple[str, ...]:
        """Ids of the picked specialists, in pick order."""
        return tuple(self._chosen)

    @property
    def members(self) -> tuple[Character, ...]:
        """The picked specialists, in pick order."""
        return tuple(self.roster.specialist(character_id) for character_id in self._chosen)

    @property
    def team(self) -> tuple[Character, ...]:
        """The whole crew: the Professor first, then the picked specialists."""
        return (self.roster.professor, *self.members)

    @property
    def slots_left(self) -> int:
        """How many more specialists can be added."""
        return self.team_size - len(self._chosen)

    @property
    def is_complete(self) -> bool:
        """True when exactly team_size specialists are chosen."""
        return self.slots_left == 0

    def is_chosen(self, character_id: str) -> bool:
        """True if this specialist is on the team. O(team size)."""
        return character_id in self._chosen

    def toggle(self, character_id: str) -> ToggleResult:
        """Add the specialist, or remove them if already chosen.

        Raises KeyError for an unknown id. Returns TEAM_FULL (and changes nothing)
        if adding would exceed the team size.
        """
        self.roster.specialist(character_id)  # raises KeyError if unknown
        if character_id in self._chosen:
            self._chosen.remove(character_id)
            return ToggleResult.REMOVED
        if self.slots_left == 0:
            return ToggleResult.TEAM_FULL
        self._chosen.append(character_id)
        return ToggleResult.ADDED

    def coverage(self, required_skills: HashMap[str, int]) -> CoverageReport:
        """Compare the team's best skill levels with what the mission calls for."""
        entries: list[SkillCoverage] = []
        for skill in settings.SKILL_NAMES:
            if not required_skills.contains(skill):
                continue
            best_member, best_level = "", 0
            for person in self.team:
                level = person.skill(skill)
                if level > best_level:
                    best_member, best_level = person.name, level
            entries.append(SkillCoverage(skill, required_skills.get(skill), best_level, best_member))
        return CoverageReport(tuple(entries))
