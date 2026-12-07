"""Dev tool (camera/demo/portrait update): render the two story portraits that had no picture, with the same
lighting, framing and size as scripts/make_portraits.py (512 x 512 head-and-shoulders, dark red backdrop).

    Dr. Nadia Rourke (the female scientist)  <- the uploaded model "shen_mei_from_resident_evil_infinite_darkness.glb"
    Noah (Emma's brother)                     <- the uploaded model "joyful_steps.glb" (unassigned until now)

Only the portraits are added to the game (assets/ui/portraits/rourke.png, noah.png). The models are not copied
into the game: these characters do not walk or animate, so a face is all the story needs.
Run: python scripts/make_story_portraits.py <rourke.glb> <noah.glb>
"""
import sys
from pathlib import Path

from panda3d.core import AmbientLight, DirectionalLight, Filename, Point3, Texture, Vec3, loadPrcFileData

loadPrcFileData('', 'window-type offscreen\nwin-size 512 512\naudio-library-name null\nframebuffer-alpha 0')
from direct.showbase.ShowBase import ShowBase  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
# id -> (turn so the face looks at the camera, how far down the head sits, framing scale)
SETTINGS = {'rourke': (0.0, 0.905, 0.70), 'noah': (0.0, 0.89, 0.66)}
BRIGHTEN = {'rourke': 1.35}  # her model's textures are very dark: lift the picture to match the other portraits
b = ShowBase()
import gltf  # noqa: E402,F401
b.setBackgroundColor(0.06, 0.012, 0.015, 1)


def render(cid: str, path: str) -> None:
    turn, eye_at, scale = SETTINGS[cid]
    root = b.render.attachNewNode(cid)
    model = b.loader.loadModel(Filename.fromOsSpecific(path), noCache=True)
    model.reparentTo(root)
    model.setH(turn)
    for t in model.findAllTextures():
        if t.getFormat() == Texture.F_srgb:
            t.setFormat(Texture.F_rgb)
        elif t.getFormat() == Texture.F_srgb_alpha:
            t.setFormat(Texture.F_rgba)
    lo, hi = model.getTightBounds(root)
    h = hi.z - lo.z
    cx, cy = (lo.x + hi.x) / 2, (lo.y + hi.y) / 2
    amb = AmbientLight('fill'); amb.setColor((0.40, 0.37, 0.37, 1)); root.setLight(root.attachNewNode(amb))
    key = DirectionalLight('key'); key.setColor((0.92, 0.88, 0.84, 1)); kn = root.attachNewNode(key); kn.setHpr(-25, -18, 0)
    root.setLight(kn)
    rim = DirectionalLight('rim'); rim.setColor((0.55, 0.06, 0.05, 1)); rn = root.attachNewNode(rim); rn.setHpr(160, -5, 0)
    root.setLight(rn)
    b.camLens.setNearFar(0.05, 50)
    b.camLens.setAspectRatio(1.0)
    b.camLens.setFov(24)
    eye = Point3(cx, cy, lo.z + h * eye_at)
    b.camera.setPos(eye + Vec3(h * 0.10, -h * scale, h * 0.01))
    b.camera.lookAt(eye + Vec3(0, 0, -h * 0.03))
    for _ in range(3):
        b.graphicsEngine.renderFrame()
    out = ROOT / 'assets' / 'ui' / 'portraits' / f'{cid}.png'
    b.win.saveScreenshot(Filename.fromOsSpecific(str(out)))
    from PIL import Image
    from PIL import ImageEnhance
    img = Image.open(out).convert('RGB')
    if cid in BRIGHTEN:
        img = ImageEnhance.Brightness(img).enhance(BRIGHTEN[cid])
    img.save(out)
    print('portrait', out.name)
    root.removeNode()


render('rourke', sys.argv[1])
render('noah', sys.argv[2])
sys.exit(0)
