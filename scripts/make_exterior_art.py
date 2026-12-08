"""Dev tool: build the Erebos arrival exterior in code and render it to assets/ui/exterior_erebos.jpg (Phase 2).

No airport scene exists in the story; the project owner asked for an airport exterior where it fits, so this is the
approach to the facility gate under Calder Ridge: a small mountain airstrip (runway with edge lights, a control
tower and a hangar), the perimeter fence with floodlights, and the gate building at the foot of the ridge, at night,
in the game's red and black look. Only simple shapes and lights, made here (no outside model or texture). The
picture is used behind the EREBOS slide of the story introduction.

Usage:  MASTERMIND_RENDERER=gl python scripts/make_exterior_art.py
"""
from __future__ import annotations

import math
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "assets" / "ui" / "exterior_erebos.jpg"


def main() -> int:
    from panda3d.core import (AmbientLight, CardMaker, DirectionalLight, Fog, GeomVertexFormat, NodePath, PointLight,
                              Spotlight, PerspectiveLens, loadPrcFileData)
    loadPrcFileData("", "window-type offscreen\nwin-size 1920 1080\naudio-library-name null\nframebuffer-multisample 1\n"
                        "multisamples 4")
    from direct.showbase.ShowBase import ShowBase
    base = ShowBase()
    base.setBackgroundColor(0.03, 0.01, 0.02, 1)
    rnd = random.Random(7)
    scene = base.render.attachNewNode("exterior")

    def box(parent, x, y, z, sx, sy, sz, colour):  # noqa: ANN001, ANN202
        node = parent.attachNewNode("box")
        for (hpr, pos, w, h) in (((0, 0, 0), (0, -sy / 2, 0), sx, sz), ((180, 0, 0), (0, sy / 2, 0), sx, sz),
                                 ((90, 0, 0), (sx / 2, 0, 0), sy, sz), ((-90, 0, 0), (-sx / 2, 0, 0), sy, sz),
                                 ((0, -90, 0), (0, 0, sz / 2), sx, sy), ((0, 90, 0), (0, 0, -sz / 2), sx, sy)):
            cm = CardMaker("face")
            cm.setFrame(-w / 2, w / 2, -h / 2, h / 2)
            f = node.attachNewNode(cm.generate())
            f.setHpr(*hpr)
            f.setPos(*pos)
        node.setPos(x, y, z + sz / 2)
        node.setColor(*colour)
        return node

    from panda3d.core import ColorBlendAttrib, PNMImage, Texture
    img = PNMImage(64, 64, 4)
    for yy in range(64):
        for xx in range(64):
            d = math.hypot(xx - 31.5, yy - 31.5) / 31.5
            a = max(0.0, 1.0 - d) ** 2.2
            img.setXelA(xx, yy, 1, 1, 1, a)
    soft = Texture("soft")
    soft.load(img)

    def glow(parent, x, y, z, size, colour, flat: bool = False):  # noqa: ANN001, ANN202
        cm = CardMaker("glow")
        cm.setFrame(-size * 2.2, size * 2.2, -size * 2.2, size * 2.2)
        g = parent.attachNewNode(cm.generate())
        g.setPos(x, y, z)
        if flat:
            g.setP(-90)
        else:
            g.setBillboardPointEye()
        g.setTexture(soft)
        g.setColor(*colour)
        g.setLightOff(1)
        g.setTransparency(True)
        g.setAttrib(ColorBlendAttrib.make(ColorBlendAttrib.MAdd, ColorBlendAttrib.OIncomingAlpha, ColorBlendAttrib.OOne))
        g.setDepthWrite(False)
        g.setBin("fixed", 10)
        return g

    # ground and runway
    ground = CardMaker("ground")
    ground.setFrame(-400, 400, -50, 900)
    g = scene.attachNewNode(ground.generate())
    g.setP(-90)
    g.setColor(0.07, 0.06, 0.06, 1)
    run = CardMaker("runway")
    run.setFrame(-9, 9, 0, 520)
    r = scene.attachNewNode(run.generate())
    r.setP(-90)
    r.setZ(0.02)
    r.setX(-14)
    r.setColor(0.12, 0.11, 0.11, 1)
    for k in range(0, 520, 18):  # centre line
        cm = CardMaker("dash")
        cm.setFrame(-0.4, 0.4, k, k + 8)
        d = scene.attachNewNode(cm.generate())
        d.setP(-90)
        d.setPos(-14, 0, 0.03)
        d.setColor(0.75, 0.72, 0.68, 1)
        d.setLightOff(1)
    for k in range(0, 520, 14):  # edge lights
        for side in (-9.6, 9.6):
            glow(scene, -14 + side, k, 0.25, 0.45, (1.0, 0.55, 0.15, 1) if k % 28 else (1.0, 0.15, 0.1, 1))
    # night sky: a dark red haze near the ridge, stars above
    sky = CardMaker("sky")
    sky.setFrame(-900, 900, 0, 700)
    skyn = scene.attachNewNode(sky.generate())
    skyn.setPos(0, 800, -20)
    skyn.setColor(0.05, 0.015, 0.025, 1)
    skyn.setLightOff(1)
    glow(scene, 30, 790, 60, 140, (0.35, 0.05, 0.05, 1))
    for _ in range(260):
        glow(scene, rnd.uniform(-700, 700), 795, rnd.uniform(200, 650), rnd.uniform(0.6, 1.6),
             (0.8, 0.75, 0.7, rnd.uniform(0.3, 0.9)))
    # the mountain ridge (Calder Ridge) as layered silhouettes
    for layer, (dist, height, colour) in enumerate(((620, 160, (0.10, 0.03, 0.04, 1)), (520, 120, (0.06, 0.02, 0.03, 1)),
                                                    (430, 80, (0.04, 0.015, 0.02, 1)))):
        prev = None
        for i in range(-40, 41):
            x = i * 12
            h = height * (0.55 + 0.45 * math.sin(i * 0.21 + layer) * math.sin(i * 0.07 + 1.3)) + rnd.uniform(-6, 6)
            if prev is not None:
                cm = CardMaker("ridge")
                cm.setFrame(0, 12, 0, max(h, prev))
                p = scene.attachNewNode(cm.generate())
                p.setPos(x - 12, dist, 0)
                p.setColor(*colour)
                p.setLightOff(1)
            prev = h
    # the gate building at the foot of the ridge, the hangar, the control tower
    gate = box(scene, 30, 330, 0, 70, 22, 18, (0.16, 0.13, 0.13, 1))
    box(scene, 30, 318, 0, 16, 2, 11, (0.05, 0.03, 0.03, 1))  # the gate itself
    for k in range(-30, 31, 6):
        glow(scene, 30 + k, 318.6, 16.5, 0.55, (1.0, 0.2, 0.15, 1))
    hangar = box(scene, -70, 200, 0, 46, 34, 16, (0.13, 0.12, 0.12, 1))
    box(scene, -70, 182.8, 0, 30, 0.5, 11, (0.25, 0.22, 0.2, 1))
    tower = box(scene, 20, 160, 0, 6, 6, 26, (0.15, 0.13, 0.13, 1))
    box(scene, 20, 160, 26, 11, 11, 5, (0.10, 0.09, 0.10, 1))
    for dx in (-5.6, 5.6):
        glow(scene, 20 + dx, 160, 28.5, 1.4, (1.0, 0.7, 0.35, 1))
    glow(scene, 20, 160, 33, 1.2, (1.0, 0.05, 0.05, 1))
    glow(scene, 30, 300, 0.1, 40, (0.6, 0.08, 0.06, 1), flat=True)  # red light spilling from the gate
    # perimeter fence with floodlight masts
    for k in range(-200, 201, 4):
        box(scene, k, 120, 0, 0.25, 0.25, 4.2, (0.2, 0.18, 0.18, 1))
    cm = CardMaker("fence")
    cm.setFrame(-200, 200, 0.4, 4.0)
    fence = scene.attachNewNode(cm.generate())
    fence.setPos(0, 120, 0)
    fence.setColor(0.25, 0.2, 0.2, 0.35)
    fence.setTransparency(True)
    for k in (-120, -40, 60, 140):
        box(scene, k, 121, 0, 0.6, 0.6, 14, (0.2, 0.18, 0.18, 1))
        glow(scene, k, 120.5, 14.2, 2.4, (1.0, 0.85, 0.6, 1))
        glow(scene, k, 100, 0.08, 16, (0.55, 0.40, 0.28, 1), flat=True)  # the pool of light on the ground
        spot = Spotlight("flood")
        lens = PerspectiveLens()
        lens.setFov(55)
        spot.setLens(lens)
        spot.setColor((2.2, 1.7, 1.3, 1))
        s = scene.attachNewNode(spot)
        s.setPos(k, 120.5, 14)
        s.lookAt(k, 60, 0)
        scene.setLight(s)
    # mood light: dim red ambience, cold moon, red glow from the gate
    amb = AmbientLight("amb")
    amb.setColor((0.18, 0.08, 0.08, 1))
    scene.setLight(scene.attachNewNode(amb))
    moon = DirectionalLight("moon")
    moon.setColor((0.35, 0.33, 0.42, 1))
    mn = scene.attachNewNode(moon)
    mn.setHpr(-30, -35, 0)
    scene.setLight(mn)
    gl = PointLight("gate-glow")
    gl.setColor((3.0, 0.4, 0.3, 1))
    gl.setAttenuation((1, 0.0, 0.0015))
    gn = scene.attachNewNode(gl)
    gn.setPos(30, 305, 12)
    scene.setLight(gn)
    fog = Fog("haze")
    fog.setColor(0.12, 0.03, 0.04)
    fog.setExpDensity(0.0028)
    scene.setFog(fog)
    base.camLens.setFov(58)
    base.camera.setPos(-4, -30, 9)
    base.camera.lookAt(5, 260, 24)
    for _ in range(3):
        base.graphicsEngine.renderFrame()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    tex = base.win.getScreenshot()
    from PIL import Image, ImageFilter
    img = Image.frombytes("RGB", (tex.getXSize(), tex.getYSize()), bytes(tex.getRamImageAs("RGB")))
    img = img.transpose(Image.Transpose.FLIP_TOP_BOTTOM).filter(ImageFilter.GaussianBlur(0.6))
    img.save(OUT, quality=86)
    print("written", OUT, img.size)
    return 0


if __name__ == "__main__":
    sys.exit(main())
