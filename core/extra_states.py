"""Screens added around the story: the Hollow Syndrome file, the Logic and Technology chart, the TESTING level
selection, and continuing a saved game.

LEVEL SELECTION IS A TESTING / DEVELOPER FEATURE. It starts a throw-away CampaignSession (`test_mode=True`) at any level,
so a tester does not have to replay earlier levels. It never marks anything as completed and never touches the
campaign save: the normal campaign still follows the intended order (see story_states.continue_story).

Pure logic: no engine, no screen.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import settings
from core.events import Action
from core.state_manager import State, StateId, StateManager
from core.states import DataPaths, HeadquartersState, MenuOption, OptionsState
from core.field_states import FieldState
from core.story_states import begin_level, play_scenes
from mission.loader import load_mission
from story.rules import load_level_mission, puzzle_book
from story.session import CampaignSession, LevelResult
from story.syndrome import SyndromeFile, load_syndrome


class SyndromeFileState(State):
    """The Hollow Syndrome progression panel. An overlay: BACK or Enter returns to the screen below."""

    state_id = StateId.SYNDROME_FILE
    is_overlay = False

    def __init__(self, manager: StateManager, file: SyndromeFile | None = None) -> None:
        super().__init__(manager)
        self.file = file if file is not None else load_syndrome()

    def handle_action(self, action: Action) -> None:
        if action in (Action.BACK, Action.CONFIRM):
            self.manager.pop()


class TechChartState(State):
    """The Logic and Technology chart: an OPTIONAL technical screen for the project demonstration, apart from the story."""

    state_id = StateId.TECH_CHART

    def __init__(self, manager: StateManager, path: Path | str = settings.TECH_CHART_FILE) -> None:
        super().__init__(manager)
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        self.title: str = data["title"]
        self.note: str = data["note"]
        self.rows: tuple[dict[str, str], ...] = tuple(data["rows"])

    def handle_action(self, action: Action) -> None:
        if action in (Action.BACK, Action.CONFIRM):
            self.manager.pop()


# --- Testing: level selection ------------------------------------------------------------------------------------
@dataclass(frozen=True)
class LevelEntry:
    code: str
    mission_number: int
    mission_title: str
    title: str  # the level's own title, read from its map file


def begin_test_level(manager: StateManager, paths: DataPaths, lead_id: str, code: str, with_story: bool = True) -> None:
    """Start level `code` in TEST MODE: a separate session, the story that leads into it, then the level."""
    assert manager.campaign is not None
    session = CampaignSession.starting_at(manager.campaign, lead_id, code)
    manager.session = session
    scenes = session.test_start_scenes() if with_story else ()
    play_scenes(manager, scenes, lambda: begin_level(manager, paths))


def begin_field_level(manager: StateManager, paths: DataPaths, lead_id: str, code: str, with_story: bool = True) -> None:
    """FIELD MODE (testing): play level `code` by walking on the grid. A throw-away session, nothing is saved."""
    assert manager.campaign is not None
    session = CampaignSession.starting_at(manager.campaign, lead_id, code)
    manager.session = session
    mission_def, level = manager.campaign.find_level(code)
    mission = load_level_mission(level.path, code)
    book = puzzle_book()
    enemies = mission_def.number  # 1 infected in Mission 1, 2 in Mission 2, 3 in Mission 3

    def start() -> None:
        manager.switch(FieldState(manager, mission, lambda: book.board(code), code, enemies,
                                  lambda: test_back_to_selection(manager, paths, field_mode=True)))

    play_scenes(manager, session.test_start_scenes() if with_story else (), start)


def test_restart(manager: StateManager, paths: DataPaths) -> None:
    """TEST MODE: restart the level being played (no cutscenes, fresh puzzles)."""
    begin_level(manager, paths)


def test_back_to_selection(manager: StateManager, paths: DataPaths, field_mode: bool = False) -> None:
    """TEST MODE: leave the level and show the level selection again. The throw-away session is dropped."""
    manager.session = None
    manager.switch(LevelSelectState(manager, paths, field_mode=field_mode))


class LevelSelectState(State):
    """TESTING: every mission and level from the campaign data; pick one and start right there."""

    state_id = StateId.LEVEL_SELECT

    def __init__(self, manager: StateManager, paths: DataPaths, lead_id: str | None = None,
                 field_mode: bool = False) -> None:
        super().__init__(manager)
        self.field_mode = field_mode  # True: start levels as a walk on the map instead of the route-planning game
        assert manager.campaign is not None
        self._paths = paths
        campaign = manager.campaign
        self.entries: tuple[LevelEntry, ...] = tuple(
            LevelEntry(level.code, mission.number, mission.title, load_mission(level.path).title)
            for mission in campaign.missions for level in mission.levels)
        self.leads: tuple[str, ...] = campaign.leads
        self.lead_id = lead_id if lead_id in campaign.leads else campaign.leads[0]
        self.cursor = 0
        self.notice = ""

    @property
    def lead_name(self) -> str:
        assert self.manager.campaign is not None
        return self.manager.campaign.character(self.lead_id).name

    def toggle_lead(self) -> None:
        self.lead_id = self.leads[(self.leads.index(self.lead_id) + 1) % len(self.leads)]
        self.notice = f"You will play as {self.lead_name}."

    def move_cursor_to(self, index: int) -> bool:
        if not 0 <= index < len(self.entries):
            return False
        self.cursor = index
        return True

    def index_of(self, code: str) -> int | None:
        return next((i for i, e in enumerate(self.entries) if e.code == code), None)

    def first_level_of_mission(self, number: int) -> int | None:
        return next((i for i, e in enumerate(self.entries) if e.mission_number == number), None)

    def toggle_field_mode(self) -> None:
        self.field_mode = not self.field_mode
        self.notice = ("Levels now start as a WALK on the map (field mode)." if self.field_mode
                       else "Levels now start as route planning (the normal game).")

    def start_highlighted(self) -> None:
        entry = self.entries[self.cursor]
        begin = begin_field_level if self.field_mode else begin_test_level
        begin(self.manager, self._paths, self.lead_id, entry.code)

    def handle_action(self, action: Action) -> None:
        if action in (Action.NAV_UP, Action.NAV_LEFT):
            self.cursor = (self.cursor - 1) % len(self.entries)
        elif action in (Action.NAV_DOWN, Action.NAV_RIGHT):
            self.cursor = (self.cursor + 1) % len(self.entries)
        elif action is Action.SELECT:
            self.toggle_lead()
        elif action is Action.CONFIRM:
            self.start_highlighted()
        elif action is Action.BACK:
            self.manager.switch(HeadquartersState(self.manager, self._paths))


class TestLevelDoneState(OptionsState):
    """TESTING: a test level was completed. Nothing was saved; choose what to test next."""

    state_id = StateId.TEST_LEVEL_DONE
    __test__ = False  # not a pytest class

    def __init__(self, manager: StateManager, paths: DataPaths, session: CampaignSession) -> None:
        super().__init__(manager, "TEST LEVEL COMPLETE", f"Level {session.level_code} - testing mode, nothing was saved")
        self._paths = paths
        self.lead_id = session.lead.id
        self.code = session.level_code
        nxt = session.next_level_code
        self._options = [MenuOption(f"Replay level {self.code}", self._replay)]
        if nxt is not None:
            self._options.append(MenuOption(f"Test the next level ({nxt})", lambda: self._go(nxt)))
        self._options.append(MenuOption("Back to level selection", lambda: test_back_to_selection(manager, paths)))

    def _replay(self) -> None:
        self._go(self.code)

    def _go(self, code: str) -> None:
        begin_test_level(self.manager, self._paths, self.lead_id, code)


# --- Continue a saved game -------------------------------------------------------------------------------------------
def continue_saved_game(manager: StateManager, paths: DataPaths) -> str:
    """Resume the saved campaign. Returns "" on success, or a plain reason why the save cannot be used."""
    progress = manager.campaign_save.progress
    campaign = manager.campaign
    if campaign is None or progress is None:
        return "There is no saved game."
    if progress.lead_id not in campaign.leads or progress.next_level not in campaign.level_codes():
        return "The saved game does not match this story. Start a New Game."
    results = [LevelResult(code, points, rating, minutes, hints) for code, points, rating, minutes, hints in progress.results]
    session = CampaignSession.resumed(campaign, progress.lead_id, progress.next_level, results)
    manager.session = session
    manager.story_finished = False
    play_scenes(manager, session.resume_scenes(), lambda: begin_level(manager, paths))
    return ""
