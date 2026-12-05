"""Project-specific exception types.

Using our own exceptions lets main.py tell "expected, explainable" failures
(bad data file, no display) apart from genuine bugs.
"""

from __future__ import annotations


class GameError(Exception):
    """Base class for all expected game errors."""


class ConfigError(GameError):
    """A value in settings.py (or a command-line option) is invalid."""


class DisplayError(GameError):
    """The window or the graphics engine could not be started."""


class StateError(GameError):
    """The state manager was asked to do something impossible."""


class MissionDataError(GameError):
    """A mission or character data file is missing, unreadable or invalid."""


class RoutePlanError(GameError):
    """A route request is malformed (for example it names an unknown location)."""


class CampaignDataError(GameError):
    """The story (campaign) file is missing, unreadable or invalid."""


class PuzzleDataError(GameError):
    """A puzzle definition (answer, attempts, kind) is missing or invalid."""
