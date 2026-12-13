"""The story screens: choosing a character, and cutscenes between levels.

A level itself is played with the ordinary briefing / route planning / review screens
(core/states.py). These states only add the story around them.

Pure logic: no engine, no screen.
"""

from __future__ import annotations

from collections.abc import Callable

from ai.assistant import HintLog
from core.events import Action
from core.state_manager import State, StateId, StateManager
from core.states import DataPaths, MenuOption, MissionBriefingState, OptionsState
from story.rules import load_level_mission, puzzle_book
from mission.team import TeamSelection
from story.campaign import Line, Scene
from story.session import CampaignSession

_PAGE_MAX_LINES = 6
_PAGE_MAX_CHARACTERS = 650  # about one screen of wrapped text


class LeadSelectionState(OptionsState):
    """"Who will you play?" The story's playable characters are Emma and Ryan."""

    state_id = StateId.LEAD_SELECTION

    def __init__(self, manager: StateManager, paths: DataPaths) -> None:
        super().__init__(manager, "Choose your character", "Who will you play?")
        assert manager.campaign is not None
        self._paths = paths
        self.characters = tuple(manager.campaign.character(cid) for cid in manager.campaign.leads)
        self._options = [MenuOption(f"{c.name} - {c.role}", lambda cid=c.id: self._choose(cid))
                         for c in self.characters]

    def _choose(self, character_id: str) -> None:
        assert self.manager.campaign is not None
        session = CampaignSession(self.manager.campaign, character_id)
        self.manager.session = session
        from core.hint_points import HintPoints
        self.manager.hint_points = HintPoints()  # a new story starts with full hint points
        self.manager.story_finished = False
        play_scenes(self.manager, session.opening_scenes(), lambda: begin_level(self.manager, self._paths))


class CutsceneState(State):
    """A cutscene: pages of narration and dialogue. Confirm turns the page; after the last one, `then` runs."""

    state_id = StateId.CUTSCENE

    def __init__(self, manager: StateManager, scenes: tuple[Scene, ...], then: Callable[[], None]) -> None:
        super().__init__(manager)
        self._pages = [(scene.title, lines) for scene in scenes for lines in _paginate(scene.playable_lines())]
        self._page_scene = [scene for scene in scenes for _ in _paginate(scene.playable_lines())]  # the scene of each page
        self._then = then
        self._index = 0
        # Each ordinary scene is shown as a numbered "classified record" (001, 002, ...), counted over the whole
        # game. A flashback is a memory, not a record, so it takes no number.
        first = getattr(manager, "records_shown", 0)
        self._records = []
        counted = first
        for scene in scenes:
            if not scene.is_flashback:
                counted += 1
            self._records += [0 if scene.is_flashback else counted for _ in _paginate(scene.playable_lines())]
        manager.records_shown = counted
        self.newly_revealed: list[str] = []  # Delivery A: characters this page introduced (a front end shows a card)
        self._reveal_page()

    def _reveal_page(self) -> None:
        """Delivery A: the characters who speak on the page now shown are introduced (character collection). Test-mode
        sessions never change the real profile."""
        session = getattr(self.manager, "session", None)
        if session is not None and getattr(session, "test_mode", False):
            self.newly_revealed = []
            return
        from story.collection import reveals_in_scene
        found = reveals_in_scene(type("Page", (), {"lines": self.lines})())
        profile = getattr(self.manager, "profile", None)
        if profile is not None and not getattr(self.manager, "_reveals_backfilled", False):
            # characters met before this feature existed (older profile or save) are not "new" again
            from core.extra_states import collection_reveals
            if self.manager.campaign is not None:
                profile.reveal(collection_reveals(self.manager))
            self.manager._reveals_backfilled = True
        self.newly_revealed = profile.reveal(found) if profile is not None and found else []

    @property
    def title(self) -> str:
        return self._pages[self._index][0]

    @property
    def lines(self) -> tuple[Line, ...]:
        return self._pages[self._index][1]

    @property
    def scene(self) -> Scene:
        """The scene the current page belongs to (its kind, subtitle and id tell a front end how to present it)."""
        return self._page_scene[self._index]

    @property
    def is_first_page_of_scene(self) -> bool:
        return self._index == 0 or self._page_scene[self._index - 1] is not self.scene

    @property
    def is_last_page_of_scene(self) -> bool:
        return self._index == len(self._pages) - 1 or self._page_scene[self._index + 1] is not self.scene

    @property
    def record_number(self) -> int:
        """The number printed on the record: `LOG 311` shows 311, every other scene is numbered in order."""
        title = self.title
        if title.upper().startswith("LOG ") and title[4:7].isdigit():
            return int(title[4:7])
        return self._records[self._index]

    @property
    def page_number(self) -> int:
        """Which page of the CURRENT scene this is (1-based)."""
        same_scene = [i for i, (title, _) in enumerate(self._pages) if title == self.title]
        return self._index - same_scene[0] + 1 if same_scene else 1

    @property
    def page_count(self) -> int:
        """How many pages the current scene has."""
        return sum(1 for title, _ in self._pages if title == self.title)

    def handle_action(self, action: Action) -> None:
        if action is not Action.CONFIRM:
            return
        self._index += 1
        if self._index >= len(self._pages):
            self._index = len(self._pages) - 1
            self._then()
            return
        self._reveal_page()


def _paginate(lines: tuple[Line, ...]) -> list[tuple[Line, ...]]:
    """Split a scene into pages that each fit on one screen."""
    pages: list[list[Line]] = [[]]
    size = 0
    for line in lines:
        cost = len(line.text) + len(line.who)
        if pages[-1] and (len(pages[-1]) >= _PAGE_MAX_LINES or size + cost > _PAGE_MAX_CHARACTERS):
            pages.append([])
            size = 0
        pages[-1].append(line)
        size += cost
    if len(pages) > 1 and len(pages[-1]) == 1:  # never leave a lone closing line (a memory's way out) on a page of its own
        previous_cost = sum(len(l.text) + len(l.who) for l in pages[-2])
        if len(pages[-2]) < _PAGE_MAX_LINES + 2 and previous_cost + size <= _PAGE_MAX_CHARACTERS * 1.3:
            pages[-2].extend(pages.pop())
    return [tuple(page) for page in pages]


def play_scenes(manager: StateManager, scenes: tuple[Scene, ...], then: Callable[[], None]) -> None:
    """Show the scenes one page at a time, then run `then`. With no scenes, `then` runs straight away."""
    if scenes:
        manager.switch(CutsceneState(manager, scenes, then))
    else:
        then()


def begin_level(manager: StateManager, paths: DataPaths) -> None:
    """Start the session's current level: its briefing, with the story's crew already chosen."""
    session = manager.session
    assert session is not None
    mission = load_level_mission(session.level.path, session.level.code)
    roster = session.roster()
    selection = TeamSelection(roster, len(roster.specialists), min_size=1)
    for member in roster.specialists:
        selection.toggle(member.id)  # the story decides the crew: nobody to choose
    book = puzzle_book()
    board = book.board(session.level.code) if session.level.code in book.level_codes else None  # no puzzles: as before
    manager.switch(MissionBriefingState(manager, paths, mission, roster, selection, HintLog(), board))


def begin_field_campaign(manager: StateManager, paths: DataPaths) -> None:
    """The 3D campaign: play the session's current level by WALKING it (field mode) instead of planning a route.

    Same level, same puzzles, clues, story scenes and progression as the route planner: when the exit is used with
    every puzzle solved and every checkpoint visited, the level is scored and continue_story() runs, which saves the
    progress and plays the next scenes exactly as after a route. BACK returns to the level briefing.
    """
    from core.field_states import FieldState  # local import: field_states builds on the states modules
    from mission.scoring import score_route
    session = manager.session
    assert session is not None and manager.campaign is not None
    code = session.level.code
    mission = load_level_mission(session.level.path, code)
    mission_def, _ = manager.campaign.find_level(code)
    book = puzzle_book()

    def finished(state: FieldState) -> None:
        minutes = round(state.elapsed / 60.0, 1)
        par = max(1.0, 0.75 * len(mission.locations))  # a calm walk: about 45 s per room
        score = score_route(minutes, par, state.hints.count, state.hints.total_cost)
        continue_story(manager, paths, score.points, score.rating, minutes, state.hints.count,
                       lambda: _go_headquarters(manager, paths))

    manager.switch(FieldState(manager, mission, lambda: book.board(code), code, mission_def.number,
                              lambda: begin_level(manager, paths), on_complete=finished))


def _go_headquarters(manager: StateManager, paths: DataPaths) -> None:
    from core.states import HeadquartersState
    manager.switch(HeadquartersState(manager, paths))


def continue_story(manager: StateManager, paths: DataPaths, points: int, rating: str, minutes: float,
                   hints: int, go_home: Callable[[], None]) -> None:
    """A level is finished: show what comes next, then the next level or (at THE END) the main menu."""
    session = manager.session
    assert session is not None
    from core.hint_points import wallet_of
    wallet_of(manager).refill()  # final update: hint points come back only when a level is completed
    if getattr(session, "replay", False):
        # CHAPTER SELECT replay of a level already finished: the story after it, then back to Chapter Select.
        # Nothing is advanced and the campaign save is left exactly as it was.
        from core.extra_states import ChapterSelectState  # local import: extra_states builds on this module
        step = session.finish_level_test(points, rating, minutes, hints)
        play_scenes(manager, step.scenes, lambda: manager.switch(ChapterSelectState(manager, paths, session.lead.id)))
        return
    if session.test_mode:
        # TESTING: show the story after the level, then the test menu. Nothing is advanced, saved or marked completed.
        from core.extra_states import TestLevelDoneState  # local import: extra_states builds on this module
        step = session.finish_level_test(points, rating, minutes, hints)
        play_scenes(manager, step.scenes, lambda: manager.switch(TestLevelDoneState(manager, paths, session)))
        return
    finished_code = session.level_code
    step = session.finish_level(points, rating, minutes, hints)
    manager.profile.mark_completed(session.lead.id, finished_code)
    _save_progress(manager, session)
    if step.finished:
        manager.story_finished = True
        manager.session = None
        play_scenes(manager, step.scenes, go_home)
    else:
        play_scenes(manager, step.scenes, lambda: begin_level(manager, paths))


def can_save_mid_level(manager: StateManager, state) -> bool:  # noqa: ANN001
    """A half-played level can be saved only in the REAL story (not test mode, Chapter Select replays or training)."""
    session = manager.session
    return (session is not None and not session.test_mode and not getattr(session, "replay", False)
            and getattr(state, "level_code", None) == session.level_code and getattr(state, "coach", None) is None
            and manager.campaign is not None)


def save_mid_level(manager: StateManager, state) -> bool:  # noqa: ANN001
    """Delivery A: save the level being played (pause menu: BACK TO MAIN MENU). Returns True when saved."""
    from persistence.campaign_save import SavedProgress
    if not can_save_mid_level(manager, state):
        return False
    session = manager.session
    rows = tuple((r.code, r.points, r.rating, r.minutes, r.hints) for r in session.results)
    manager.campaign_save.write(SavedProgress(session.lead.id, session.level_code, rows, state.snapshot()))
    return True


def continue_half_played_level(manager: StateManager, paths: DataPaths, snapshot: dict) -> None:
    """Continue straight into a level that was saved half-way (its intro scenes were already seen)."""
    begin_field_campaign(manager, paths)
    manager.apply_pending()
    state = manager.current
    try:
        state.apply_snapshot(snapshot)
    except (KeyError, ValueError, TypeError):  # a broken level state never stops the game: the level starts afresh
        state.messages.append("The half-played level could not be restored; it starts from the beginning.")


def _save_progress(manager: StateManager, session: CampaignSession) -> None:
    """After a REAL level: remember where the story goes next (or forget the save when the story is over)."""
    from persistence.campaign_save import SavedProgress  # local import: keeps the module graph simple
    if session.finished:
        manager.campaign_save.clear()
        return
    rows = tuple((r.code, r.points, r.rating, r.minutes, r.hints) for r in session.results)
    manager.campaign_save.write(SavedProgress(session.lead.id, session.level_code, rows))
