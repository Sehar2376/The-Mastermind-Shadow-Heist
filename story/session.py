"""The player's progress through the campaign: who they play, which level is next, what scenes to show.

Pure logic: no engine, no screen. The screens (core/story_states.py) ask this object what happens next.

Order of events:
  start            -> opening cutscene, MISSION 1 title card, level 1.1 intro, then level 1.1 is played
  level finished   -> that level's outro; and, if it was the last level of its mission,
                      the mission's outro and its "MISSION COMPLETED" result card, then the next
                      mission's title card and intro; then the next level's intro
  last level done  -> the final confrontation (mission 3's outro) and the ending: the story is finished
"""

from __future__ import annotations

from dataclasses import dataclass, replace

from mission.characters import Character, Roster
from story.campaign import (Campaign, LevelDef, Line, MissionDef, Scene, mission_card, mission_result_card)


@dataclass(frozen=True)
class LevelResult:
    """How one level went (kept for the end of the story)."""

    code: str
    points: int
    rating: str
    minutes: float
    hints: int


@dataclass(frozen=True)
class StoryStep:
    """What to show after a level: some cutscenes, and whether the whole story is over."""

    scenes: tuple[Scene, ...]
    finished: bool


class CampaignSession:
    """One playthrough of the campaign."""

    def __init__(self, campaign: Campaign, lead_id: str, *, test_mode: bool = False) -> None:
        if lead_id not in campaign.leads:
            raise ValueError(f"'{lead_id}' is not a character the player can play.")
        self.campaign = campaign
        self.lead: Character = campaign.character(lead_id)
        self._mission_index = 0
        self._level_index = 0
        self.results: list[LevelResult] = []
        self.finished = False
        # TEST MODE (developer feature): the session was started at an arbitrary level. It is a throw-away copy:
        # the real campaign progress and save file are never touched by it (see story_states.continue_story).
        self.test_mode = test_mode
        self.replay = False  # Chapter Select replay of a finished level: nothing is advanced or saved
        self.seen_scene_ids: list[str] = []  # ids of the scenes handed out so far (flashbacks included), in order

    @classmethod
    def starting_at(cls, campaign: Campaign, lead_id: str, level_code: str) -> CampaignSession:
        """A TEST session positioned at `level_code`. Earlier levels are NOT marked completed anywhere."""
        session = cls(campaign, lead_id, test_mode=True)
        mission, level = campaign.find_level(level_code)  # KeyError for an unknown code
        session._mission_index = mission.number - 1
        session._level_index = mission.levels.index(level)
        return session

    @classmethod
    def resumed(cls, campaign: Campaign, lead_id: str, next_level_code: str,
                results: list[LevelResult]) -> CampaignSession:
        """A real session continued from a save: positioned at the next level, with the results so far."""
        session = cls.starting_at(campaign, lead_id, next_level_code)
        session.test_mode = False
        session.results = list(results)
        return session

    # --- Where we are ----------------------------------------------------------------------------
    @property
    def mission(self) -> MissionDef:
        return self.campaign.missions[self._mission_index]

    @property
    def level(self) -> LevelDef:
        return self.mission.levels[self._level_index]

    @property
    def level_code(self) -> str:
        return self.level.code

    @property
    def team(self) -> tuple[Character, ...]:
        """The crew for the current mission, the player's character first."""
        others = [self.campaign.character(cid) for cid in self.mission.team if cid != self.lead.id]
        return (self.lead, *others)

    def roster(self) -> Roster:
        """The crew in the shape the team screens use: the player's character leads, the rest follow."""
        return Roster(self.team[0], self.team[1:])

    # --- Scenes -----------------------------------------------------------------------------------
    def opening_scenes(self) -> tuple[Scene, ...]:
        """Everything shown before the first level."""
        first = self.campaign.missions[0]
        return self._fill(*self.campaign.opening_scenes, *self._mission_start_scenes(first), *first.levels[0].intro_scenes)

    def resume_scenes(self) -> tuple[Scene, ...]:
        """Shown when a saved game continues: the start of the next level (and of its mission, if it begins one)."""
        scenes: list[Scene | None] = []
        if self._level_index == 0:
            scenes += self._mission_start_scenes(self.mission)
        scenes += self.level.intro_scenes
        return self._fill(*scenes)

    def test_start_scenes(self) -> tuple[Scene, ...]:
        """TEST MODE: the story that normally leads into the selected level (from the start of its mission)."""
        scenes: list[Scene | None] = []
        if self._level_index == 0:
            if self._mission_index == 0:
                scenes += self.campaign.opening_scenes
            scenes += self._mission_start_scenes(self.mission)
        scenes += self.level.intro_scenes
        return self._fill(*scenes)

    def finish_level_test(self, points: int, rating: str, minutes: float, hints: int) -> StoryStep:
        """TEST MODE: the level is done. Show what the story shows after it, but do not move on or save anything."""
        self.results.append(LevelResult(self.level.code, points, rating, minutes, hints))
        mission = self.mission
        scenes: list[Scene | None] = [*self.level.outro_scenes]
        if self._level_index == len(mission.levels) - 1:
            last_mission = self._mission_index == len(self.campaign.missions) - 1
            scenes += [*mission.outro_scenes,
                       mission_result_card(mission, None if last_mission else self.campaign.missions[mission.number])]
            if last_mission:
                scenes.append(self.campaign.ending)
        return StoryStep(self._fill(*scenes), False)

    @property
    def next_level_code(self) -> str | None:
        """The code of the level after the current one, or None after the very last."""
        codes = self.campaign.level_codes()
        index = codes.index(self.level.code)
        return codes[index + 1] if index + 1 < len(codes) else None

    def finish_level(self, points: int, rating: str, minutes: float, hints: int) -> StoryStep:
        """Record the level and move on. Returns the scenes to show and whether the story is over."""
        self.results.append(LevelResult(self.level.code, points, rating, minutes, hints))
        mission, level = self.mission, self.level
        scenes: list[Scene | None] = [*level.outro_scenes]
        last_in_mission = self._level_index == len(mission.levels) - 1
        last_mission = self._mission_index == len(self.campaign.missions) - 1
        if not last_in_mission:
            self._level_index += 1
            scenes += self.level.intro_scenes
        elif not last_mission:
            scenes += [*mission.outro_scenes, self._result_card(mission)]
            self._mission_index += 1
            self._level_index = 0
            scenes += self._mission_start_scenes(self.mission)
            scenes += self.level.intro_scenes
        else:
            scenes += [*mission.outro_scenes, self.campaign.ending]
            self.finished = True
        return StoryStep(self._fill(*scenes), self.finished)

    # --- Helpers --------------------------------------------------------------------------------------
    def _mission_start_scenes(self, mission: MissionDef) -> list[Scene | None]:
        return [mission_card(mission), *mission.intro_scenes]

    def _result_card(self, mission: MissionDef) -> Scene:
        return mission_result_card(mission, self.campaign.missions[mission.number])  # numbers start at 1: the next one

    def _fill(self, *scenes: Scene | None) -> tuple[Scene, ...]:
        """Keep this route's scenes and lines only, drop empty scenes, and put the player's first name for {lead}."""
        first_name = self.lead.name.split()[0]
        routed = (scene.for_lead(self.lead.id) for scene in scenes if scene is not None)  # this route only
        filled = tuple(replace(scene, lines=tuple(replace(line, text=line.text.replace("{lead}", first_name))
                                                  for line in scene.lines),
                               transition_in=scene.transition_in.replace("{lead}", first_name),
                               transition_out=scene.transition_out.replace("{lead}", first_name))
                       for scene in routed if scene is not None)
        self.seen_scene_ids += [scene.scene_id for scene in filled if scene.scene_id]
        return filled
