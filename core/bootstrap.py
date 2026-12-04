"""Builds the state manager with the first screen. Used by every front end."""

from __future__ import annotations

import settings
from core.rng import GameRandom
from core.state_manager import StateManager
from core.states import DataPaths, HeadquartersState, WelcomeState
from persistence.campaign_save import CampaignSave
from persistence.profile import PlayerProfile
from story.campaign import Campaign


def new_state_manager(seed: int = settings.DEFAULT_SEED, paths: DataPaths | None = None,
                      profile: PlayerProfile | None = None, show_intro: bool = False,
                      campaign: Campaign | None = None, puzzles_required: bool = False,
                      campaign_save: CampaignSave | None = None, puzzle_assist: bool = False) -> StateManager:
    """Create a state manager.

    It starts at the main menu, or at the welcome screen if `show_intro` is True (what the real
    game uses). `profile` remembers the player between runs; None keeps it in memory only.
    `campaign` switches New Game from the classic mission to the story.
    `puzzles_required` makes the story's puzzles mandatory: a level cannot be finished until they are solved.
    """
    manager = StateManager(GameRandom(seed), profile, campaign, puzzles_required, campaign_save, puzzle_assist)
    manager.paths = paths or DataPaths()  # Delivery A: so a front end can return to the main menu from anywhere
    start = WelcomeState if show_intro else HeadquartersState
    manager.reset(start(manager, manager.paths))
    manager.apply_pending()
    return manager
