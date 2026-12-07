"""Delivery B: the opening and ending cinematics, rendered live in the engine (no video files, no outside images).

OPENING (when the game starts, about 16 s): a slow flight down the main street of a ruined city under a blood-red sky.
Embers rise, smoke columns drift, fires burn in the windows and dark figures stand in the fog. The title and the
story's own tagline fade in.

ENDING (after THE END of the story, about 21 s): the same city as the world falls. Buildings collapse one after another,
explosions flash, a shockwave rolls across the ground, the camera shakes, the sky burns white, and the story's own last
words close it: HUMANITY HAS FALLEN. / THE END. Ending sound update: the collapse is heard too (a deep structural
rumble, falling concrete and rubble with each building, a heavy impact with each blast and one last impact when the
sky burns white), from original sounds made by scripts/make_collapse_audio.py, under the music.

Both are skippable (Enter, Space, Esc or a click) and purely visual: they change no game state. Deterministic city.
"""

from __future__ import annotations

import math
import random
from typing import Any, Callable

from panda3d.core import (AmbientLight, CardMaker, DirectionalLight, Fog, Geom, GeomNode, GeomPoints, GeomVertexData,
                          GeomVertexFormat, GeomVertexWriter, NodePath, PNMImage, PointLight, TextNode, Texture,
                          TransparencyAttrib)

from ui.architecture import Mesh
from ui.horror_fx import figure_texture
from ui.render_pipeline import Pipeline

OPENING_SECONDS = 16.0
ENDING_SECONDS = 21.0


def _sky_texture() -> Texture:
    w, h = 256, 128
    img = PNMImage(w, h, 4)
    rng = random.Random(5)
    blobs = [(rng.uniform(0, w), rng.uniform(10, 70), rng.uniform(20, 60)) for _ in range(28)]
    for y in range(h):
        v = y / (h - 1)  # 0 top .. 1 horizon
        base = (0.03 + 0.62 * v ** 2.6, 0.005 + 0.10 * v ** 3.2, 0.005 + 0.03 * v ** 3)
        for x in range(w):
            cloud = 0.0
            for bx, by, br in blobs:
                dx = min(abs(x - bx), w - abs(x - bx))
                d = math.hypot(dx, (y - by) * 2.2) / br
                cloud = max(cloud, max(0.0, 1 - d))
            c = 1.0 - 0.45 * cloud
            img.setXelA(x, y, base[0] * c, base[1] * c, base[2] * c, 1)
    tex = Texture("cine-sky")
    tex.load(img)
    return tex


def _smoke_texture() -> Texture:
    size = 64
    img = PNMImage(size, size, 4)
    rng = random.Random(9)
    puffs = [(rng.uniform(16, 48), rng.uniform(16, 48), rng.uniform(8, 18)) for _ in range(7)]
    for y in range(size):
        for x in range(size):
            a = 0.0
            for px, py, r in puffs:
                a = max(a, max(0.0, 1 - math.hypot(x - px, y - py) / r))
            edge = max(0.0, 1 - math.hypot(x - 32, y - 32) / 32)
            img.setXelA(x, y, 0.10, 0.07, 0.07, min(1.0, a * 1.3) * edge * 0.8)
    tex = Texture("cine-smoke")
    tex.load(img)
    return tex


def _glow_texture(colour: tuple[float, float, float]) -> Texture:
    size = 64
    img = PNMImage(size, size, 4)
    for y in range(size):
        for x in range(size):
            d = math.hypot(x - 31.5, y - 31.5) / 31.5
            a = max(0.0, 1 - d) ** 1.8
            img.setXelA(x, y, colour[0], colour[1], colour[2], a)
    tex = Texture("cine-glow")
    tex.load(img)
    return tex


def _ring_texture() -> Texture:
    size = 128
    img = PNMImage(size, size, 4)
    for y in range(size):
        for x in range(size):
            d = math.hypot(x - 63.5, y - 63.5) / 63.5
            a = max(0.0, 1 - abs(d - 0.9) / 0.1) if d <= 1 else 0.0
            img.setXelA(x, y, 1.0, 0.75, 0.45, a)
    tex = Texture("cine-ring")
    tex.load(img)
    return tex


class Cinematic:
    """One playing cinematic. update(dt) each frame; finished -> on_done() is called once."""

    def __init__(self, base: Any, kind: str, font: Any, lines: tuple[str, ...] = (),
                 on_done: Callable[[], None] | None = None) -> None:
        assert kind in ("opening", "ending")
        self.base, self.kind, self.font = base, kind, font
        self.lines = lines
        self.on_done = on_done
        self.duration = OPENING_SECONDS if kind == "opening" else ENDING_SECONDS
        self.t = 0.0
        self.finished = False
        self.rng = random.Random(f"city:{kind}")
        self.root = base.render.attachNewNode(f"cinematic-{kind}")
        self.overlay = base.aspect2d.attachNewNode(f"cinematic-text-{kind}")
        self.overlay.setBin("gui-popup", 90)
        self.collapsed = 0
        self.sounds: list[tuple[float, str]] = []  # ending sound update: (time, effect) as played, for the tests
        self._next_debris = 0.0
        self._next_impact = 0.0
        self._snd_rng = random.Random("collapse-sound")  # its own dice: the city's visuals stay exactly as before
        self.explosions = 0
        self._saved_cam = (base.camera.getPos(), base.camera.getHpr(), base.camLens.getFov(), base.camLens.getNear(),
                           base.camLens.getFar())
        base.camLens.setFov(58)
        base.camLens.setNearFar(0.5, 400.0)
        self._build_city()
        self._build_fx()
        self._build_text()

    # ----- the city ----------------------------------------------------------------------------------------------
    def _build_city(self) -> None:
        rng = self.rng
        root = self.root
        sky = NodePath(_sky_cylinder(_sky_texture()))
        sky.reparentTo(root)
        Pipeline.unlit(sky)
        sky.setFogOff(1)
        sky.setBin("background", 0)
        sky.setDepthWrite(False)
        self.sky = sky
        ground = Mesh("cine-ground")
        ground.quad((-200, -200, 0), (200, -200, 0), (200, 200, 0), (-200, 200, 0), (0, 0, 1), (0.05, 0.035, 0.03, 1),
                    ((0, 0), (40, 0), (40, 40), (0, 40)))
        gnode = ground.node()
        gnode.reparentTo(root)
        self.buildings: list[dict] = []
        shell = Mesh("cine-buildings")
        windows = Mesh("cine-windows")
        for gx in range(-7, 8):
            for gy in range(0, 16):
                if gx == 0:  # the main street the camera flies along
                    continue
                if rng.random() < 0.18:
                    continue
                cx, cy = gx * 9.0 + rng.uniform(-1.2, 1.2), gy * 9.0 + rng.uniform(-1.2, 1.2)
                w, d = rng.uniform(4.0, 7.0), rng.uniform(4.0, 7.0)
                h = rng.uniform(5.0, 12.0) + (abs(gy - 9) < 4) * rng.uniform(4, 22)
                ruined = rng.random() < 0.45
                mesh = Mesh(f"tower-{gx}-{gy}")
                grey = rng.uniform(0.04, 0.08)
                col = (grey, grey * 0.92, grey * 0.9, 1)
                mesh.box((-w / 2, -d / 2, 0), (w / 2, d / 2, h), col, uv_scale=0.25, skip=("bottom",))
                if ruined:  # broken stumps on the roof
                    for _ in range(rng.randint(2, 5)):
                        bw, bd = rng.uniform(0.8, w / 2), rng.uniform(0.8, d / 2)
                        bx, by = rng.uniform(-w / 2 + bw / 2, w / 2 - bw / 2), rng.uniform(-d / 2 + bd / 2, d / 2 - bd / 2)
                        mesh.box((bx - bw / 2, by - bd / 2, h), (bx + bw / 2, by + bd / 2, h + rng.uniform(0.6, 3.5)), col)
                win = Mesh(f"windows-{gx}-{gy}")
                floors = int(h / 1.6)
                for f in range(1, floors):
                    for side in (-1, 1):
                        for k in range(int(w / 1.3)):
                            if rng.random() > 0.16:
                                continue
                            x0 = -w / 2 + 0.4 + k * 1.3
                            z0 = f * 1.6
                            fire = rng.random() < 0.55
                            colour = (1.0, 0.38, 0.06, 1) if fire else (0.35, 0.22, 0.12, 1)
                            yy = side * (d / 2 + 0.02)
                            p = [(x0, yy, z0), (x0 + 0.6, yy, z0), (x0 + 0.6, yy, z0 + 0.8), (x0, yy, z0 + 0.8)]
                            if side < 0:
                                win.quad(p[0], p[1], p[2], p[3], (0, -1, 0), colour)
                            else:
                                win.quad(p[1], p[0], p[3], p[2], (0, 1, 0), colour)
                tower = root.attachNewNode(f"building-{gx}-{gy}")
                tower.setPos(cx, cy, 0)
                body = mesh.node()
                body.reparentTo(tower)
                if win.quads:
                    wn = win.node()
                    wn.reparentTo(tower)
                    Pipeline.unlit(wn)
                    wn.setFogOff(1)
                tilt = rng.uniform(-6, 6) if ruined else 0.0
                tower.setR(tilt * 0.3)
                self.buildings.append({"node": tower, "height": h, "x": cx, "y": cy, "tilt": tilt,
                                       "fall_at": None, "fallen": 0.0, "dir": rng.choice((-1, 1))})
        del shell, windows
        rubble = Mesh("cine-rubble")
        for _ in range(260):
            x, y = rng.uniform(-60, 60), rng.uniform(-5, 140)
            s = rng.uniform(0.2, 1.2)
            g = rng.uniform(0.04, 0.08)
            rubble.box((x - s, y - s * 0.7, 0), (x + s, y + s * 0.7, s * rng.uniform(0.3, 0.9)), (g, g * 0.9, g * 0.85, 1))
        rubble.node().reparentTo(root)
        # light: a low red sun behind the city, a dim ambient
        amb = AmbientLight("cine-amb")
        amb.setColor((0.05, 0.015, 0.015, 1))
        root.setLight(root.attachNewNode(amb))
        sun = DirectionalLight("cine-sun")
        sun.setColor((0.9, 0.22, 0.10, 1))
        sun_np = root.attachNewNode(sun)
        sun_np.setHpr(170, -12, 0)
        root.setLight(sun_np)
        fog = Fog("cine-fog")
        fog.setColor(0.16, 0.025, 0.015)
        fog.setExpDensity(0.010)
        root.setFog(fog)
        self.fog = fog
        if self.kind == "ending":  # the order buildings fall in: from the far end toward the camera
            order = sorted(self.buildings, key=lambda b: -b["y"] + self.rng.uniform(-12, 12))
            for k, b in enumerate(order):
                b["fall_at"] = 2.0 + k * (12.0 / max(1, len(order)))

    # ----- fire, smoke, embers, figures ---------------------------------------------------------------------------
    def _build_fx(self) -> None:
        rng = self.rng
        root = self.root
        self.fires: list[tuple[NodePath, float, PointLight | None]] = []
        glow = _glow_texture((1.0, 0.45, 0.1))
        for k in range(16):
            x, y = rng.uniform(-40, 40), rng.uniform(10, 130)
            card = _card(root, glow, rng.uniform(3, 8))
            card.setPos(x, y, rng.uniform(0.5, 3.0))
            card.setBillboardPointEye()
            light = None
            if k < 5:  # a few fires light the street for real
                pl = PointLight(f"cine-fire-{k}")
                pl.setColor((3.0, 1.1, 0.3, 1))
                pl.setAttenuation((1, 0, 0.004))
                lnp = root.attachNewNode(pl)
                lnp.setPos(x, y, 2.0)
                root.setLight(lnp)
                light = pl
            self.fires.append((card, rng.uniform(0, 6.28), light))
        smoke_tex = _smoke_texture()
        self.smoke: list[tuple[NodePath, float, float, float]] = []
        for k in range(26):
            x, y = rng.uniform(-45, 45), rng.uniform(15, 140)
            card = _card(root, smoke_tex, rng.uniform(10, 22), fog=True)
            card.setBillboardPointEye()
            card.setPos(x, y, 0)
            self.smoke.append((card, x, y, rng.uniform(0, 1)))
        self.embers = _Embers(root, 420, rng)
        figure_tex = [figure_texture(k) for k in (1, 2, 3)]
        self.figures: list[tuple[NodePath, float]] = []
        if self.kind == "opening":
            for k in range(14):
                x, y = rng.uniform(-3.2, 3.2), rng.uniform(30, 120)
                card = _card(root, rng.choice(figure_tex), 1.0, fog=True, frame=(-0.45, 0.45, 0, 1.9))
                card.setBillboardAxis()
                card.setPos(x, y, 0)
                self.figures.append((card, rng.uniform(0.2, 0.6)))
        self.flash_tex = _glow_texture((1.0, 0.85, 0.6))
        self.ring_tex = _ring_texture()
        self.blasts: list[dict] = []
        cm = CardMaker("cine-white")
        cm.setFrame(-3, 3, -1, 1)
        self.white = self.overlay.attachNewNode(cm.generate())
        self.white.setColor(1, 0.92, 0.85, 1)
        self.white.setTransparency(TransparencyAttrib.MAlpha)
        self.white.setAlphaScale(0)
        cm2 = CardMaker("cine-black")
        cm2.setFrame(-3, 3, -1, 1)
        self.black = self.overlay.attachNewNode(cm2.generate())
        self.black.setColor(0, 0, 0, 1)
        self.black.setTransparency(TransparencyAttrib.MAlpha)
        self.black.setAlphaScale(1.0)
        for bar_z in (0.86, -1.0):  # letterbox
            bar = CardMaker("cine-bar")
            bar.setFrame(-3, 3, bar_z, bar_z + 0.14)
            self.overlay.attachNewNode(bar.generate()).setColor(0, 0, 0, 1)

    def _build_text(self) -> None:
        self.texts: list[tuple[NodePath, float, float]] = []  # (node, start, end)
        if self.kind == "opening":
            title, tagline = (self.lines + ("MASTERMIND: SHADOW HEIST", ""))[:2]
            self._add_text(title.upper(), 0.12, 0.13, 6.5, 15.0, (1, 0.92, 0.88, 1))
            if tagline:
                self._add_text(tagline, -0.02, 0.05, 9.0, 15.0, (1.0, 0.45, 0.40, 1))
        else:
            first, last = (self.lines + ("HUMANITY HAS FALLEN.", "THE END."))[:2]
            self._add_text(first, 0.05, 0.09, 13.5, 17.5, (1, 0.9, 0.85, 1))
            self._add_text(last, 0.0, 0.12, 18.0, 21.0, (1, 0.25, 0.2, 1))
        self.skip = OnscreenTextLike(self.overlay, self.font, "Enter / Esc / click: skip", 0.032,
                                     (1.6, -0.95), (0.7, 0.6, 0.6, 1), TextNode.ARight)

    def _add_text(self, text: str, z: float, scale: float, start: float, end: float, colour) -> None:  # noqa: ANN001
        node = TextNode("cine-line")
        node.setText(text)
        node.setFont(self.font)
        node.setAlign(TextNode.ACenter)
        node.setTextColor(*colour)
        node.setShadow(0.04, 0.04)
        node.setShadowColor(0, 0, 0, 0.9)
        np_ = self.overlay.attachNewNode(node)
        np_.setScale(scale)
        np_.setZ(z)
        np_.setAlphaScale(0)
        self.texts.append((np_, start, end))

    # ----- playing ----------------------------------------------------------------------------------------------
    def update(self, dt: float) -> None:
        if self.finished:
            return
        self.t += dt
        t = self.t
        self._camera(t)
        for card, phase, light in self.fires:
            f = 0.75 + 0.25 * math.sin(t * 7.0 + phase) * math.sin(t * 3.1 + phase * 2)
            card.setAlphaScale(f)
            if light is not None:
                light.setColor((3.0 * f, 1.1 * f, 0.3 * f, 1))
        for card, x, y, phase in self.smoke:
            rise = ((t * 0.04 + phase) % 1.0)
            card.setPos(x + rise * 6, y, 2 + rise * 30)
            card.setScale(1 + rise * 1.8)
            card.setAlphaScale(math.sin(rise * math.pi) * 0.9)
        self.embers.update(t, self.base.camera.getPos(self.root))
        for card, speed in self.figures:
            card.setY(card.getY() - speed * dt)
        if self.kind == "ending":
            self._ending(t, dt)
        for node, start, end in self.texts:
            a = max(0.0, min(1.0, (t - start) / 1.2)) * max(0.0, min(1.0, (end - t) / 1.0))
            node.setAlphaScale(a)
        intro = max(0.0, 1.0 - t / 1.5)
        outro = max(0.0, min(1.0, (t - (self.duration - 1.2)) / 1.2))
        if self.kind == "ending":
            outro = max(outro, max(0.0, min(1.0, (t - 12.6) / 0.8)))  # the city is gone: black under the last words
        self.black.setAlphaScale(max(intro, outro))
        if t >= self.duration:
            self.finish()

    def _camera(self, t: float) -> None:
        cam = self.base.camera
        if self.kind == "opening":
            k = t / OPENING_SECONDS
            cam.setPos(math.sin(t * 0.15) * 1.2, -12 + 70 * k, 3.0 + 9.0 * k * k)
            cam.lookAt(math.sin(t * 0.1) * 3, 70 + 40 * k, 6.0 + 5 * k)
        else:
            shake = 0.0
            for b in self.blasts:
                shake += max(0.0, 1.0 - (t - b["t"]) / 1.2) * 0.35
            sx, sz = (self.rng.uniform(-shake, shake), self.rng.uniform(-shake, shake)) if shake > 0 else (0, 0)
            cam.setPos(-30 + t * 1.2 + sx, -28 + sz, 16 - t * 0.2 + sz)
            cam.lookAt(0, 70, 8)

    def _sound(self, name: str, volume: float, rate: float = 1.0) -> None:
        """Ending sound update: the collapse effects, mixed under the music at moderate levels (never clipping)."""
        audio = getattr(self.base, "audio", None)
        self.sounds.append((round(self.t, 2), name))
        if audio is not None:
            audio.sfx(name, volume, rate)

    def _ending_sounds(self, t: float) -> None:
        """The structure groans and gives way (a deep rumble that swells, twice), and at the end one last, heavy
        impact when the sky burns white. The falls and blasts play their own sounds as they happen."""
        played = {name for _, name in self.sounds}
        if t >= 0.4 and "collapse_rumble" not in played:
            self._sound("collapse_rumble", 0.55)
        if t >= 6.2 and sum(1 for _, n in self.sounds if n == "collapse_rumble") < 2:
            self._sound("collapse_rumble", 0.5, 0.92)
        if t >= 11.9 and "collapse_final" not in played:
            self._sound("collapse_final", 0.8)

    def _ending(self, t: float, dt: float) -> None:
        self._ending_sounds(t)
        for b in self.buildings:
            if b["fall_at"] is None or t < b["fall_at"]:
                continue
            if b["fallen"] == 0.0:
                self.collapsed += 1
                if t >= self._next_debris and t < 11.9:  # concrete and rubble falling (not a wall of noise)
                    self._next_debris = t + 0.5
                    self._sound("collapse_debris", self._snd_rng.uniform(0.38, 0.5), self._snd_rng.uniform(0.85, 1.1))
                if self.rng.random() < 0.30 or self.collapsed % 7 == 1:
                    self._blast(b["x"], b["y"], t)
            b["fallen"] = min(1.0, b["fallen"] + dt * 0.35)
            f = b["fallen"] ** 1.6
            node = b["node"]
            node.setZ(-b["height"] * 0.85 * f)
            node.setR(b["tilt"] + b["dir"] * 16 * f)
            node.setP(b["dir"] * 7 * f)
        for blast in list(self.blasts):
            age = t - blast["t"]
            blast["flash"].setScale(10 + age * 60)
            blast["flash"].setAlphaScale(max(0.0, 1 - age / 1.4))
            blast["ring"].setScale(1 + age * 55)
            blast["ring"].setAlphaScale(max(0.0, 1 - age / 2.5))
            if blast["light"] is not None:
                blast["light"].node().setColor((8 * max(0.0, 1 - age / 1.0), 4 * max(0.0, 1 - age / 1.0),
                                                1.5 * max(0.0, 1 - age / 1.0), 1))
            if age > 2.6:
                blast["flash"].removeNode()
                blast["ring"].removeNode()
                if blast["light"] is not None:
                    self.root.clearLight(blast["light"])
                    blast["light"].removeNode()
                self.blasts.remove(blast)
        # the sky burns white at the end, then the fog swallows everything
        burn = max(0.0, min(1.0, (t - 9.5) / 3.0))
        self.sky.setColorScale(1 + burn * 1.5, 1 + burn * 2.5, 1 + burn * 3.0, 1)
        self.fog.setExpDensity(0.010 + burn * 0.03)
        self.white.setAlphaScale(max(0.0, 1 - abs(t - 12.4) / 0.6) if t > 11.8 else 0.0)

    def _blast(self, x: float, y: float, t: float) -> None:
        self.explosions += 1
        if t < 11.9 and t >= self._next_impact:  # many blasts: one heavy impact at a time, not a barrage
            self._next_impact = t + 0.8
            self._sound("collapse_impact", self._snd_rng.uniform(0.55, 0.65), self._snd_rng.uniform(0.9, 1.05))
        flash = _card(self.root, self.flash_tex, 1.0)
        flash.setBillboardPointEye()
        flash.setPos(x, y, 4)
        ring = _card(self.root, self.ring_tex, 1.0)
        ring.setP(-90)
        ring.setPos(x, y, 0.2)
        light = None
        if len(self.blasts) < 3:
            pl = PointLight("cine-blast")
            pl.setAttenuation((1, 0, 0.002))
            light = self.root.attachNewNode(pl)
            light.setPos(x, y, 6)
            self.root.setLight(light)
        self.blasts.append({"t": t, "flash": flash, "ring": ring, "light": light})

    def skip_now(self) -> None:
        self.finish()

    def finish(self) -> None:
        if self.finished:
            return
        self.finished = True
        self.embers.node.removeNode()
        self.root.removeNode()
        self.overlay.removeNode()
        pos, hpr, fov, near, far = self._saved_cam
        self.base.camera.setPos(pos)
        self.base.camera.setHpr(hpr)
        self.base.camLens.setFov(fov)
        self.base.camLens.setNearFar(near, far)
        if self.on_done is not None:
            self.on_done()


class OnscreenTextLike:
    """A tiny text helper (keeps this module free of DirectGUI)."""

    def __init__(self, parent: NodePath, font: Any, text: str, scale: float, pos: tuple[float, float], colour,  # noqa: ANN001
                 align: Any) -> None:
        node = TextNode("cine-hint")
        node.setText(text)
        node.setFont(font)
        node.setAlign(align)
        node.setTextColor(*colour)
        self.np = parent.attachNewNode(node)
        self.np.setScale(scale)
        self.np.setPos(pos[0], 0, pos[1])


class _Embers:
    def __init__(self, parent: NodePath, count: int, rng: random.Random) -> None:
        self.base = [(rng.uniform(-30, 30), rng.uniform(-10, 60), rng.uniform(0, 1), rng.uniform(0.5, 1.5))
                     for _ in range(count)]
        vdata = GeomVertexData("embers", GeomVertexFormat.getV3c4(), Geom.UHDynamic)
        vw, cw = GeomVertexWriter(vdata, "vertex"), GeomVertexWriter(vdata, "color")
        prim = GeomPoints(Geom.UHStatic)
        for k, (x, y, _p, _s) in enumerate(self.base):
            vw.addData3(x, y, 0)
            cw.addData4(1.0, 0.45 + rng.uniform(0, 0.3), 0.1, 0.9)
            prim.addVertex(k)
        geom = Geom(vdata)
        geom.addPrimitive(prim)
        gn = GeomNode("embers")
        gn.addGeom(geom)
        self.vdata = vdata
        self.node = parent.attachNewNode(gn)
        self.node.setRenderModeThickness(3)
        Pipeline.unlit(self.node)
        self.node.setFogOff(1)
        self.node.setTransparency(TransparencyAttrib.MAlpha)
        self.node.setDepthWrite(False)

    def update(self, t: float, cam: Any) -> None:
        vw = GeomVertexWriter(self.vdata, "vertex")
        for x, y, phase, speed in self.base:
            h = ((t * 0.08 * speed + phase) % 1.0) * 26
            vw.setData3(cam.x + x + math.sin(t * 0.7 + phase * 9) * 1.5, cam.y + y, h)


def _card(parent: NodePath, tex: Texture, size: float, fog: bool = False,
          frame: tuple[float, float, float, float] | None = None) -> NodePath:
    cm = CardMaker("cine-card")
    cm.setFrame(*(frame or (-size / 2, size / 2, -size / 2, size / 2)))
    card = parent.attachNewNode(cm.generate())
    card.setTexture(tex)
    card.setTransparency(TransparencyAttrib.MAlpha)
    card.setDepthWrite(False)
    Pipeline.unlit(card)
    if not fog:
        card.setFogOff(1)
    card.setBin("fixed", 20)
    return card


def _sky_cylinder(tex: Texture) -> GeomNode:
    """An inward-facing cylinder (radius 300) with the sky gradient, horizon at z = 0."""
    mesh = Mesh("cine-sky")
    segments = 32
    r, top = 300.0, 220.0
    for k in range(segments):
        a0, a1 = 2 * math.pi * k / segments, 2 * math.pi * (k + 1) / segments
        p0 = (math.cos(a0) * r, math.sin(a0) * r)
        p1 = (math.cos(a1) * r, math.sin(a1) * r)
        nx, ny = -(math.cos(a0) + math.cos(a1)) / 2, -(math.sin(a0) + math.sin(a1)) / 2
        u0, u1 = k / segments * 3, (k + 1) / segments * 3
        mesh.quad((p1[0], p1[1], -20), (p0[0], p0[1], -20), (p0[0], p0[1], top), (p1[0], p1[1], top), (nx, ny, 0),
                  (1, 1, 1, 1), ((u1, 0), (u0, 0), (u0, 1), (u1, 1)))
    node = mesh.node()
    node.setTexture(tex)
    return node.node()
