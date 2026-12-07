"""Dev tool (Phase 1 upgrade): render the background picture of each level's briefing screen from the real level.

For each of the nine story levels the game builds the level exactly as it is played, puts the Eagle-Eye camera over
the room where the first infected patrols (so a zombie is in the picture), and saves a 1280 x 720 JPEG to
assets/ui/briefing/level_<code>.jpg. These are frames the game itself rendered (no outside images).

    MASTERMIND_RENDERER=gl python scripts/make_briefing_art.py
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("MASTERMIND_RENDERER", "gl")

import settings  # noqa: E402
from core.bootstrap import new_state_manager  # noqa: E402
from core.extra_states import begin_field_level  # noqa: E402
from core.field_states import FieldState  # noqa: E402
from core.states import DataPaths  # noqa: E402
from persistence.campaign_save import CampaignSave  # noqa: E402
from persistence.profile import PlayerProfile  # noqa: E402
from story.campaign import load_campaign  # noqa: E402
from ui.panda_app import make_app  # noqa: E402

OUT = Path(__file__).resolve().parents[1] / "assets" / "ui" / "briefing"


def main() -> None:
    from PIL import Image
    manager = new_state_manager(profile=PlayerProfile(), campaign=load_campaign(), puzzles_required=True,
                                campaign_save=CampaignSave())
    app = make_app(manager, headless=True, size=(1280, 720))
    app.audio._settings_file = None
    paths = DataPaths(settings.DEFAULT_MISSION_PATH, settings.CHARACTERS_FILE)
    OUT.mkdir(parents=True, exist_ok=True)
    for code in manager.campaign.level_codes():
        begin_field_level(manager, paths, "emma", code)
        manager.apply_pending()
        while not isinstance(manager.current, FieldState):
            app.submit("")
            manager.apply_pending()
        app.refresh()
        state = manager.current
        sim = state.sim
        enemy = sim.enemies[0] if sim.enemies else None
        app.view.set_camera_mode("overhead")
        app.view.cam_dist = 6.5
        app.view.cam_yaw = 20.0
        app.view.set_brightness(1)
        if enemy is not None:  # stand where the camera frames the first infected's room
            sim.player.x, sim.player.y = enemy.x - 2.6, enemy.y + 0.6
        for _ in range(45):
            app.update_frame(1 / 30)
        hidden = [n for n in app.render2d.getChildren() if not n.isHidden()]
        for node in hidden:  # only the 3D picture: no HUD, no warning overlay
            node.hide()
        for _ in range(3):
            app.taskMgr.step()
        tex = app.win.getScreenshot()
        img = Image.frombytes("RGB", (tex.getXSize(), tex.getYSize()), bytes(tex.getRamImageAs("RGB")))
        img = img.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
        from PIL import ImageEnhance
        img = ImageEnhance.Brightness(img).enhance(0.78)  # darker, for white text on top
        img = ImageEnhance.Color(img).enhance(0.8)
        out = OUT / f"level_{code.replace('.', '_')}.jpg"
        img.save(out, quality=78)
        for node in hidden:
            node.show()
        print("saved", out.name)
    app.destroy()


if __name__ == "__main__":
    main()
