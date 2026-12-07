"""Shared test helpers.

Phase 1 upgrade (7 Dec 2026): the infected became SOUND FIRST (sight only very close, see settings.py). The older
perception tests check the sight/breathing/type mechanics themselves (field of view, line of sight, sneaking halves
the range, type differences ...), which are all still in the code; they now run with the earlier ranges through the
`classic_senses` fixture. The new sound-first rules are tested in tests/test_phase1_upgrade.py.
"""
import pytest

import settings

CLASSIC = {"ENEMY_DETECT_SIGHT": 99.0, "ENEMY_CHASE_SIGHT": 99.0, "ENEMY_BREATH_RANGE": 2.5,
           "SCREAMER_LOUDNESS": 16.0, "SCREAMER_COOLDOWN": 8.0}


@pytest.fixture
def classic_senses(monkeypatch):
    """The senses as they were before the sound-first change (sight 7 tiles, breathing 2.5, old Mission 3 types)."""
    for name, value in CLASSIC.items():
        monkeypatch.setattr(settings, name, value)
    types = {k: dict(v) for k, v in settings.ZOMBIE_TYPES.items()}
    types["strong"].update(search=14.0, hearing=1.5)
    monkeypatch.setattr(settings, "ZOMBIE_TYPES", types)
    yield
