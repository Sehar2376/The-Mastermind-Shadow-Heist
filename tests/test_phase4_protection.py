"""Phase 4 protection: protected audio files and audio code are byte-identical to v3, and every level's gameplay
layout (grid, doors, terminals, exit, rooms, patrols) is identical to v3."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = Path(__file__).resolve().parent / "data"


def _entries():
    for line in (DATA / "protected_sha256.txt").read_text(encoding="utf-8").splitlines():
        if line.strip():
            digest, name = line.split(None, 1)
            yield digest, name.strip()


def test_protected_audio_and_code_are_byte_identical():
    bad, count = [], 0
    for digest, name in _entries():
        path = ROOT / name if name.startswith(("scripts/", "ui/")) else ROOT / "assets" / "audio" / name
        count += 1
        if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            bad.append(name)
    assert count == 762 and not bad, bad


def test_every_level_layout_is_identical_to_v3():
    from tools.level_hash import level_hashes
    assert level_hashes() == json.loads((DATA / "v3_level_hashes.json").read_text(encoding="utf-8"))
