"""The automatic demos must stay exactly as they were in the original game (5 Dec 2026 request).

The SHA-256 values below are of the screen output (stdout) of the ORIGINAL project (before Phase 4, Delivery A and
Delivery B), recorded on 5 Dec 2026. Every later change must keep both demos byte-for-byte the same.
"""
import hashlib
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
ORIGINAL = {
    ("--demo",): "ebb22a6aa6a0bb650044131c22d120fed9663cf135e6bd0c9023740f870f5730",
    ("--classic", "--demo"): "1a4e45ead179e05e9087d0da75ccfd461e8b92c4191dcf6b3694ca656c541fd9",
}


@pytest.mark.parametrize("args", list(ORIGINAL))
def test_demo_output_is_identical_to_the_original(args, tmp_path):
    run = subprocess.run([sys.executable, str(ROOT / "main.py"), *args], cwd=tmp_path, capture_output=True,
                         timeout=600)
    assert run.returncode == 0, run.stderr.decode(errors="replace")[-2000:]
    out = run.stdout.replace(b"\r\n", b"\n")
    assert hashlib.sha256(out).hexdigest() == ORIGINAL[args]


def test_the_real_text_menu_still_offers_characters():
    import settings
    from core.bootstrap import new_state_manager
    from core.states import DataPaths, HeadquartersState
    from persistence.profile import PlayerProfile
    from story.campaign import load_campaign
    manager = new_state_manager(profile=PlayerProfile(), campaign=load_campaign())
    hq = HeadquartersState(manager, DataPaths(settings.DEFAULT_MISSION_PATH, settings.CHARACTERS_FILE))
    assert settings.TEXT_MENU_CHARACTERS in [o.label for o in hq.options]
    manager.demo_mode = True
    hq = HeadquartersState(manager, DataPaths(settings.DEFAULT_MISSION_PATH, settings.CHARACTERS_FILE))
    assert settings.TEXT_MENU_CHARACTERS not in [o.label for o in hq.options]
