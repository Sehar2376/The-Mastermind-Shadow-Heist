"""Zombie update: the protected files and every level's grid, doors and patrol routes are exactly as they were before
the update (baseline recorded from the Phase 4 final build before any change: tests/data/zombie_update_baseline.json)."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASELINE = json.loads((ROOT / "tests" / "data" / "zombie_update_baseline.json").read_text(encoding="utf-8"))


# Files changed later ON PURPOSE, by an update the project owner asked for (the baseline file itself is not edited).
LATER_APPROVED = {
    "ui/autoplay.py": "demo update (5 Dec 2026): real infected chase the Auto-Play robot, which escapes like a player",
}


def test_protected_files_are_byte_identical():
    changed = [p for p, digest in BASELINE["files"].items()
               if hashlib.sha256((ROOT / p).read_bytes()).hexdigest() != digest]
    assert len(BASELINE["files"]) == 789 and sorted(changed) == sorted(LATER_APPROVED)


def test_grid_doors_and_patrol_routes_of_all_nine_levels_are_unchanged():
    import sys
    sys.path.insert(0, str(ROOT / "tools"))
    from level_hash import level_hashes
    assert level_hashes() == BASELINE["levels"]
    assert len(BASELINE["levels"]) == 9
