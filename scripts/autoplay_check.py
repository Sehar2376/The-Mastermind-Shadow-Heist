"""Phase 4 acceptance: run the Auto-Play demo through the whole campaign, offscreen, for Emma or Ryan.

Checks: all 9 levels cleared, real infected hunt the robot and it escapes without a restart,
all 31 puzzles solved with the panels, the story reaches HQ again, no teleporting
(largest move in one frame), the real save/profile objects untouched. Waits are shortened with --pace (movement speed is
the normal game speed). Usage: python scripts/autoplay_check.py emma [--pace 0.02]
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("lead", choices=("emma", "ryan"))
    ap.add_argument("--pace", type=float, default=0.02)
    a = ap.parse_args()
    from panda3d.core import loadPrcFileData
    loadPrcFileData("", "max-texture-dimension 256")
    from core.bootstrap import new_state_manager
    from persistence.campaign_save import CampaignSave
    from persistence.profile import PlayerProfile
    from story.campaign import load_campaign
    from ui.panda_app import make_app
    save, profile = CampaignSave(), PlayerProfile()
    manager = new_state_manager(profile=profile, campaign=load_campaign(), puzzles_required=True, campaign_save=save)
    app = make_app(manager, headless=True, size=(640, 400))
    app.start_autoplay(a.lead, pace=a.pace)
    robot = app.autoplay
    t0, frames = time.time(), 0
    while app.autoplay is not None and frames < 600000:
        app.update_frame(1 / 30)
        frames += 1
    biggest, prev = 0.0, None
    for i, (code, x, y) in enumerate(robot.positions):
        if prev is not None and prev[0] == code and i not in robot.restart_frames:
            biggest = max(biggest, abs(x - prev[1]) + abs(y - prev[2]))
        prev = (code, x, y)
    result = {"lead": a.lead, "frames": frames, "seconds": round(time.time() - t0, 1), "finished": robot.finished,
              "levels": robot.levels_cleared, "puzzles_solved_with_panels": robot.puzzles_solved,
              "restarts": robot.restarts, "max_move_per_frame_tiles": round(biggest, 3),
              "hunts": robot.encounters, "escapes": {k: robot.escapes.count(k) for k in sorted(set(robot.escapes))},
              "wound_shown_and_treated": robot.wound_shown and robot.treated >= 1,
              "back_at_real_hq": app.manager is manager and type(manager.current).__name__ == "HeadquartersState",
              "real_save_untouched": save.progress is None, "real_profile_untouched": not profile.completed_levels(a.lead)}
    app.destroy()
    print(json.dumps(result, indent=1))
    ok = (robot.finished and len(robot.levels_cleared) == 9 and robot.puzzles_solved == 31 and biggest < 0.3
          and robot.encounters > 0 and robot.restarts == 0
          and result["back_at_real_hq"] and result["real_save_untouched"] and result["real_profile_untouched"])
    print("RESULT:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
