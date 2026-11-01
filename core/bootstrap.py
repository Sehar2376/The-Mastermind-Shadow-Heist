"""Builds the state manager with the first screen. Used by every front end."""

from __future__ import annotations

import settings
from core.rng import GameRandom
from core.state_manager import StateManager
from core.states import DataPaths, HeadquartersState


def new_state_manager(seed: int = settings.DEFAULT_SEED, paths: DataPaths | None = None) -> StateManager:
    """Create a state manager showing the Headquarters menu."""
    manager = StateManager(GameRandom(seed))
    manager.reset(HeadquartersState(manager, paths or DataPaths()))
    manager.apply_pending()
    return manager
