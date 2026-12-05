"""Dev tool: render character portraits with Panda3D, offscreen, from the approved models in a natural pose.

assets/ui/portraits/<id>.png       head-and-shoulders bust (512 x 512) for dialogue
assets/ui/portraits/<id>_full.png  full body (560 x 900) for the Emma / Ryan character introduction
Characters that carry an 'idle' clip are posed from it (arms down), not in the T-pose the files are saved in.
Silhouettes for hidden or model-less speakers (the voice on the radio, Dr. Nadia Rourke) come from
scripts/make_ui_art.py. Run: python scripts/make_portraits.py   and   python scripts/make_portraits.py full
"""
import sys
from pathlib import Path

from panda3d.core import (AmbientLight, DirectionalLight, Filename, Point3, Texture, Vec3, loadPrcFileData)

FULL_MODE = 'full' in sys.argv[1:]  # run twice: busts, then 'full' (needs a portrait-shaped buffer)
loadPrcFileData('', 'window-type offscreen\nload-display p3tinydisplay\n' + ('win-size 560 900' if FULL_MODE else 'win-size 512 512') + '\naudio-library-name null\n'
                    'framebuffer-alpha 0')
from direct.actor.Actor import Actor  # noqa: E402
from direct.showbase.ShowBase import ShowBase  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
CHARS = {'emma': 'models/characters/emma.glb', 'ryan': 'models/characters/ryan.glb', 'sophia': 'models/characters/sophia.glb',
         'daniel': 'models/characters/daniel.glb', 'professor': 'models/characters/professor.glb', 'anna': 'models/characters/anna.glb',
         'hale': 'models/npcs/male_guard_hale.glb', 'mercer': 'models/npcs/mercer_lab_staff.glb',
         'female_guard': 'models/npcs/female_guard.glb', 'unit_9': 'models/npcs/unit_9.glb'}
FULL = ('emma', 'ryan')
TURN = {'sophia': 255}
b = ShowBase()
import gltf  # noqa: E402,F401
b.setBackgroundColor(0.06, 0.012, 0.015, 1)


def render(cid: str, rel: str, full: bool) -> None:
    root = b.render.attachNewNode(cid)
    model = b.loader.loadModel(Filename.fromOsSpecific(str(ROOT / 'assets' / rel)), noCache=True)
    lo, hi = model.getTightBounds()  # rest bounds (pose below keeps the height)
    actor = Actor(model)
    clips = actor.getAnimNames()
    idle = next((c for c in clips if c.split('|')[-1].lower() == 'idle'), None)
    node = actor if idle else model
    if not idle:
        actor.cleanup()
    node.reparentTo(root)
    if cid in TURN:
        node.setH(TURN[cid])  # this file's model does not face -Y
    if idle:
        actor.pose(idle, 1)
        actor.update(force=True)
    for t in node.findAllTextures():
        if t.getFormat() == Texture.F_srgb:
            t.setFormat(Texture.F_rgb)
        elif t.getFormat() == Texture.F_srgb_alpha:
            t.setFormat(Texture.F_rgba)
    h = hi.z - lo.z
    cx, cy = (lo.x + hi.x) / 2, (lo.y + hi.y) / 2
    amb = AmbientLight('fill'); amb.setColor((0.40, 0.37, 0.37, 1)); root.setLight(root.attachNewNode(amb))
    key = DirectionalLight('key'); key.setColor((0.92, 0.88, 0.84, 1)); kn = root.attachNewNode(key); kn.setHpr(-25, -18, 0)
    root.setLight(kn)
    rim = DirectionalLight('rim'); rim.setColor((0.55, 0.06, 0.05, 1)); rn = root.attachNewNode(rim); rn.setHpr(160, -5, 0)
    root.setLight(rn)
    b.camLens.setNearFar(0.05, 50)
    if full:
        b.camLens.setAspectRatio(560 / 900)
        b.camLens.setFov(20)
        mid = Point3(cx, cy, lo.z + h * 0.5)
        b.camera.setPos(mid + Vec3(h * 0.25, -h * 2.25, h * 0.04))
        b.camera.lookAt(mid)
    else:
        b.camLens.setAspectRatio(1.0)
        b.camLens.setFov(24)
        eye = Point3(cx, cy, lo.z + h * 0.88)
        b.camera.setPos(eye + Vec3(h * 0.10, -h * 0.80, h * 0.01))
        b.camera.lookAt(eye + Vec3(0, 0, -h * 0.03))
    for _ in range(3):
        b.graphicsEngine.renderFrame()
    out = ROOT / 'assets' / 'ui' / 'portraits' / (f'{cid}_full.png' if full else f'{cid}.png')
    b.win.saveScreenshot(Filename.fromOsSpecific(str(out)))
    try:  # store RGB: the GUI must never show the render's empty alpha as holes
        from PIL import Image
        Image.open(out).convert('RGB').save(out)
    except ImportError:
        pass
    print('portrait', out.name, 'posed' if idle else 'rest pose')
    root.removeNode()


if FULL_MODE:
    for cid in FULL:
        render(cid, CHARS[cid], True)
else:
    for cid, rel in CHARS.items():
        render(cid, rel, False)
sys.exit(0)
