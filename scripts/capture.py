"""Dev/test tool: run the Panda3D window offscreen, feed keys/commands, save screenshots.

Usage: python scripts/capture.py OUT_PREFIX [--field 1.1] [--steps "cmd:1;keys:w:30;shot;..."]
Step syntax (';' separated):  cmd:TEXT  (type a line)   keys:K1+K2:N (hold keys N frames)   frames:N   shot   act:NAME (Action)
"""
from __future__ import annotations
import argparse, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import settings
from core.bootstrap import new_state_manager
from core.states import DataPaths
from core.events import Action
from persistence.campaign_save import CampaignSave
from persistence.profile import PlayerProfile
from story.campaign import load_campaign


def build(field: str | None, size=(1280, 720)):
    from main import _start_at_level
    campaign = load_campaign(settings.CAMPAIGN_FILE)
    paths = DataPaths(settings.DEFAULT_MISSION_PATH, settings.CHARACTERS_FILE)
    manager = new_state_manager(settings.DEFAULT_SEED, paths, PlayerProfile(), show_intro=True, campaign=campaign,
                                puzzles_required=True, campaign_save=CampaignSave(), puzzle_assist=True)
    if field:
        _start_at_level(manager, paths, campaign, field, "field")
    from ui.panda_app import make_app
    return make_app(manager, headless=True, size=size)


def main() -> None:
    ap = argparse.ArgumentParser(); ap.add_argument("out"); ap.add_argument("--field"); ap.add_argument("--steps", default="frames:3;shot")
    a = ap.parse_args()
    app = build(a.field)
    n = 0
    for step in [s for s in a.steps.split(";") if s]:
        kind, _, arg = step.partition(":")
        if kind == "cmd":
            app.submit(arg)
        elif kind == "frames":
            for _ in range(int(arg)): app.taskMgr.step()
        elif kind == "keys":
            keys, _, frames = arg.rpartition(":")
            for k in keys.split("+"): app.press(k)
            for _ in range(int(frames)): app.taskMgr.step()
            for k in keys.split("+"): app.release(k)
        elif kind == "act":
            app.field_action(Action[arg])
        elif kind == "tofield":  # press ok until the field (3D) mode is reached
            from core.field_states import FieldState
            for _ in range(80):
                if isinstance(app.manager.current, FieldState): break
                app.submit("ok"); app.taskMgr.step()
        elif kind == "tp":  # teleport the player (test only): tp:x,y in tiles
            x, y = map(float, arg.split(","))
            app.manager.current.sim.player.x, app.manager.current.sim.player.y = x, y
        elif kind == "yaw":
            app.view.rotate_camera(float(arg))
        elif kind == "shot":
            app.taskMgr.step(); n += 1
            app.screenshot_image().write(f"{a.out}_{n:02d}.png")
            print("shot", f"{a.out}_{n:02d}.png", type(app.manager.current).__name__)
    app.destroy()


if __name__ == "__main__":
    main()
