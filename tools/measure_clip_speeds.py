"""Measure how fast each walk / run / crawl clip moves its body over the floor (tiles per second, at the size the game
draws the model). The game plays a clip at  actual speed / clip speed  so feet do not slide (16 Dec 2026).

A planted foot (or hand, for the crawlers) moves backward under the body exactly as fast as the body walks: for every
joint that touches the floor, take its backward speed while it is down (median), and keep the fastest such joint.
Run inside the game app (needs Panda3D):  python tools/measure_clip_speeds.py  -> data/clip_speeds.json"""
from __future__ import annotations

import json
import os
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

MOVING = ("walk", "run", "crawl", "crawl_fast")


def measure(base, path: Path, scale: float) -> dict[str, float]:
    from direct.actor.Actor import Actor
    from panda3d.core import Filename
    actor = Actor(base.loader.loadModel(Filename.fromOsSpecific(str(path))))
    actor.reparentTo(base.render)
    actor.setScale(scale)
    joints = [j.getName() for j in actor.getJoints()]
    exposed = {n: actor.exposeJoint(None, "modelRoot", n) for n in joints}
    out: dict[str, float] = {}
    for clip in actor.getAnimNames():
        short = clip.split("|")[-1].lower()
        if short not in MOVING:
            continue
        frames = actor.getNumFrames(clip)
        rate = actor.getAnimControl(clip).getFrameRate()
        steps = max(24, min(frames, 120))
        track: dict[str, list] = {n: [] for n in joints}
        for k in range(steps):
            actor.pose(clip, int(k * (frames - 1) / max(1, steps - 1)))
            actor.update(force=True)
            for n, node in exposed.items():
                track[n].append(node.getPos(base.render))
        dt = (frames - 1) / max(1, steps - 1) / rate
        best = 0.0
        for n, pts in track.items():
            zmin = min(p.z for p in pts)
            if zmin > 0.12:  # never near the floor
                continue
            # forward axis: the horizontal axis along which this joint moves most
            xs, ys = [p.x for p in pts], [p.y for p in pts]
            axis = 0 if (max(xs) - min(xs)) > (max(ys) - min(ys)) else 1
            vals = xs if axis == 0 else ys
            down = [i for i in range(1, len(pts)) if pts[i].z < zmin + 0.035 and pts[i - 1].z < zmin + 0.035]
            if len(down) < 3:
                continue
            v = statistics.median(abs(vals[i] - vals[i - 1]) / dt for i in down)
            best = max(best, v)
        out[short] = round(best, 3)
    actor.cleanup(); actor.removeNode()
    return out


def main() -> None:
    from panda3d.core import loadPrcFileData
    loadPrcFileData("", "window-type offscreen\naudio-library-name null")
    from direct.showbase.ShowBase import ShowBase
    import gltf  # noqa: F401  (registers the .glb loader)
    base = ShowBase()
    from ui import field_view as fv
    models = {f"characters/{n}": fv.CHAR_SCALE for n in ("emma", "ryan", "daniel", "sophia")}
    for kind, (mid, how, size) in fv.ZOMBIE_LOOKS.items():
        from panda3d.core import Filename
        node = base.loader.loadModel(Filename.fromOsSpecific(str(ROOT / "assets/models/zombies" / f"{mid}.glb")))
        models[f"zombies/{mid}"] = fv.ZOMBIE_SCALE if kind == "normal" else fv.FieldView._fit_scale(node, how, size)
        node.removeNode()
    result = {}
    for mid, scale in models.items():
        result[mid.split("/")[1]] = measure(base, ROOT / "assets/models" / f"{mid}.glb", scale)
        print(mid, round(scale, 4), result[mid.split("/")[1]], flush=True)
    (ROOT / "data" / "clip_speeds.json").write_text(json.dumps(result, indent=1, sort_keys=True) + "\n")


if __name__ == "__main__":
    os.chdir(ROOT)
    main()
