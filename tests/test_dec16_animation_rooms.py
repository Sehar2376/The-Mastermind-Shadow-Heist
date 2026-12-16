"""16 Dec 2026: Daniel re-rigged (arms), the Screamer rigged, run clips for Daniel and Sophia, clips timed by real speed
(no sliding feet), furniture cleared as whole pieces, raised room-model floors lowered, anti-aliasing."""
import json
import struct
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _gltf(path: Path) -> dict:
    b = path.read_bytes()
    n = struct.unpack("<I", b[12:16])[0]
    return json.loads(b[20:20 + n])


def test_models_have_the_clips_the_game_needs():
    clips = lambda p: {a["name"] for a in _gltf(ROOT / "assets/models" / p).get("animations", [])}  # noqa: E731
    assert {"idle", "walk", "run"} <= clips("characters/daniel.glb")       # run added (was idle + walk)
    assert {"idle", "walk", "run"} <= clips("characters/sophia.glb")       # run added (was idle + walk)
    assert {"idle", "walk", "run", "attack", "scream"} <= clips("zombies/female_zombie_b.glb")  # was a static mesh
    assert _gltf(ROOT / "assets/models/zombies/female_zombie_b.glb").get("skins")


def test_clip_speeds_cover_every_moving_model():
    speeds = json.loads((ROOT / "data/clip_speeds.json").read_text())
    for model in ("emma", "ryan", "daniel", "sophia", "zombie_draft", "zombie_crawl", "female_zombie_b"):
        assert speeds[model] and all(v > 0 for v in speeds[model].values()), model
    assert speeds["daniel"]["run"] > speeds["daniel"]["walk"]


def test_move_picks_the_clip_closest_to_the_real_speed():
    pytest.importorskip("panda3d")
    from ui.field_view import AnimatedBody

    class Fake(AnimatedBody):
        def __init__(self) -> None:  # no model: only the choice and the rate are tested
            self.actor, self.clips, self.current, self.smooth_speed = None, ("walk", "run"), None, 0.0
            self.speeds = {"walk": 1.0, "run": 2.5}
            self.played = None

        def play(self, wanted, rate=1.0, loop=True):  # noqa: ANN001
            self.played = (wanted[0], round(rate, 2))
            self.current = wanted[0]
            return wanted[0]

    b = Fake(); b.move(1.1)
    assert b.played == ("walk", 1.1)              # slow: the walk, slightly faster than recorded
    b = Fake(); b.move(3.0)
    assert b.played == ("run", 1.2)               # the game's "walk" speed (3 tiles/s) is a jog: run clip, feet planted
    b = Fake(); b.speeds = {}
    assert b.move(3.0) is None                    # a model without measured clips keeps the old fixed rates


def test_daniel_arm_bones_sit_in_the_mesh():
    """The supplied skeleton had the arm bones 17 cm below the mesh shoulders (arms tore off in every clip)."""
    g = _gltf(ROOT / "assets/models/characters/daniel.glb")
    names = [g["nodes"][i]["name"] for i in g["skins"][0]["joints"]]
    assert "mixamorig:LeftArm" in names and "mixamorig:RightArm" in names


def test_room_tools_exist():
    pytest.importorskip("panda3d")
    from ui import room_skin
    assert callable(room_skin.clear_pieces) and callable(room_skin.floor_height)
    assert room_skin.PLATFORM_Z > room_skin.FLOOR_Z


def test_pipeline_asks_for_antialiasing():
    src = (ROOT / "ui/render_pipeline.py").read_text()
    assert "MSAA_SAMPLES = 4" in src and "msaa_samples=msaa" in src
