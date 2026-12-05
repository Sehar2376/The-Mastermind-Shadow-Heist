"""Characters: the Professor and the specialists, each with skill scores.

Skills are stored in our own HashMap (skill name -> level from 1 to 10).
"""

from __future__ import annotations

from dataclasses import dataclass

import settings
from ds.hash_map import HashMap


@dataclass(frozen=True)
class Character:
    """One member of the crew."""

    id: str
    name: str
    role: str
    bio: str
    skills: HashMap[str, int]

    def skill(self, name: str) -> int:
        """Skill level, or 0 if the character has no such skill. O(1) average."""
        return self.skills.get_or(name, 0)

    def total_skill(self) -> int:
        """Sum of all skill levels (a rough overall strength). O(skills)."""
        return sum(self.skills.values())

    def best_skill(self) -> str:
        """Name of the character's strongest skill. Ties go to the first in SKILL_NAMES order."""
        best_name, best_level = settings.SKILL_NAMES[0], -1
        for name in settings.SKILL_NAMES:
            if self.skill(name) > best_level:
                best_name, best_level = name, self.skill(name)
        return best_name


@dataclass(frozen=True)
class Roster:
    """The Professor (always on the team) and the specialists you choose from."""

    professor: Character
    specialists: tuple[Character, ...]

    def specialist(self, character_id: str) -> Character:
        """Find a specialist by id. Raises KeyError if unknown. O(specialists)."""
        for character in self.specialists:
            if character.id == character_id:
                return character
        raise KeyError(character_id)
