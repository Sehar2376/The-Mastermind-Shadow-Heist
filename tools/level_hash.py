"""Hash of every campaign level's gameplay layout: grid rows (walls, floors, doors), start, exit, terminals, rooms and
infected patrol routes, built exactly as the 3D campaign builds them. Used to prove visual work never changes gameplay."""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def level_hashes() -> dict[str, str]:
    from story.campaign import load_campaign
    from story.rules import load_level_mission, puzzle_book
    from world.levelgen import build_level
    campaign = load_campaign()
    book = puzzle_book()
    out = {}
    for mission in campaign.missions:
        for level in mission.levels:
            m = load_level_mission(level.path, level.code)
            lv = build_level(m, book.board(level.code).rooms, mission.number)
            data = {"rows": lv.rows, "start": lv.start, "exit": lv.exit, "terminals": lv.terminals,
                    "rooms": lv.rooms, "patrols": lv.patrols}
            out[level.code] = hashlib.sha256(json.dumps(data, sort_keys=True, default=list).encode()).hexdigest()
    return out


if __name__ == "__main__":
    print(json.dumps(level_hashes(), indent=1))
