"""Delivery A: the animated 3D background behind the title and the menus.

A real in-game scene (one of the approved room models, the same one the player meets in 1.1's Guard Post, so nothing
is spoiled) seen by a slow cinematic camera, with red-black fog, a flickering lamp, drifting smoke and a dark vignette.
Everything visual here is made in code (the smoke and vignette textures are generated at start-up), so no new asset
files are needed. Purely visual: it never touches the game state.
"""

from __future__ import annotations

import math
import random
from typing import Any

from panda3d.core import (AmbientLight, CardMaker, Fog, NodePath, PerlinNoise2, PNMImage, PointLight,
                          Spotlight, Texture, TransparencyAttrib)

ROOM_MODEL = "old_abandoned_office"  # approved room (1.1 Guard Post); CC BY, credited in CREDITS.md
SMOKE_COUNT = 14


def _smoke_texture(size: int = 128, seed: int = 7) -> Texture:
    """A soft, cloudy puff (Perlin noise faded to a round edge), white with alpha."""
    noise = PerlinNoise2(size / 3.5, size / 3.5, 256, seed)
    fine = PerlinNoise2(size / 9.0, size / 9.0, 256, seed + 1)
    img = PNMImage(size, size, 4)
    c = (size - 1) / 2.0
    for y in range(size):
        for x in range(size):
            r = math.hypot(x - c, y - c) / c
            edge = max(0.0, 1.0 - r) ** 1.6
            n = 0.5 + 0.35 * noise(x, y) + 0.15 * fine(x, y)
            img.setXelA(x, y, 0.85, 0.82, 0.82, max(0.0, min(1.0, edge * n)))
    tex = Texture("smoke")
    tex.load(img)
    return tex


def _vignette_texture(size: int = 256) -> Texture:
    """Black at the edges, clear in the middle (drawn over the 3D scene, under the menus)."""
    img = PNMImage(size, size, 4)
    c = (size - 1) / 2.0
    for y in range(size):
        for x in range(size):
            r = math.hypot((x - c) / c, (y - c) / c)
            a = max(0.0, min(1.0, (r - 0.45) / 0.75)) ** 1.4
            img.setXelA(x, y, 0.0, 0.0, 0.0, min(0.92, a))
    tex = Texture("vignette")
    tex.load(img)
    return tex


class MenuBackdrop:
    """The 3D title/menu background: build once, show/hide, update every frame."""

    def __init__(self, base: Any, load_model: Any) -> None:
        self.base = base
        self._load_model = load_model  # (asset id, fallback) -> (node, used): the window's asset loader
        self.root: NodePath = base.render.attachNewNode("menu-backdrop")
        self.root.hide()
        self.overlay: NodePath = base.render2d.attachNewNode("menu-vignette")
        self.overlay.hide()
        self.built = False
        self.time = 0.0
        self._puffs: list[tuple[NodePath, float, float, float]] = []
        self._lamp: PointLight | None = None
        self._rand = random.Random(11)
        self._center = (0.0, 0.0, 1.2)
        self._radius = 2.0
        self._band: NodePath | None = None

    # ----- build ------------------------------------------------------------------------------------------------
    def build(self) -> None:
        if self.built:
            return
        self.built = True
        node, used = self._load_model(ROOM_MODEL, "models/box")
        from ui.field_view import _srgb_fix, fix_pbr_materials
        if used:
            _srgb_fix(node)
            fix_pbr_materials(node)
            node.reparentTo(self.root)
            node.setTwoSided(True)
            lo, hi = node.getTightBounds()
            size = max(hi.x - lo.x, hi.y - lo.y, 0.01)
            node.setScale(9.0 / size)  # about 9 m across
            lo, hi = node.getTightBounds(self.root)
            node.setPos(-(lo.x + hi.x) / 2, -(lo.y + hi.y) / 2, -lo.z)
            lo, hi = node.getTightBounds(self.root)
            self._radius = max(1.5, min(hi.x - lo.x, hi.y - lo.y) * 0.42)  # stay near the walls, look across the room
            self._center = (0.0, 0.0, min(1.3, (hi.z - lo.z) * 0.40))
        else:
            node.removeNode()
        # light: dim red ambient, one cold flickering lamp, a red spot from below
        amb = AmbientLight("menu-amb")
        amb.setColor((0.06, 0.03, 0.03, 1))
        self.root.setLight(self.root.attachNewNode(amb))
        lamp = PointLight("menu-lamp")
        lamp.setColor((1.0, 0.86, 0.70, 1))
        lamp.setAttenuation((0.9, 0.10, 0.12))
        lamp_np = self.root.attachNewNode(lamp)
        lamp_np.setPos(0.6, -0.4, 2.4)
        self.root.setLight(lamp_np)
        self._lamp = lamp
        red = Spotlight("menu-red")
        red.setColor((0.9, 0.12, 0.10, 1))
        red.getLens().setFov(70)
        red_np = self.root.attachNewNode(red)
        red_np.setPos(-2.5, 3.0, 0.4)
        red_np.lookAt(0, 0, 1.2)
        self.root.setLight(red_np)
        fog = Fog("menu-fog")
        fog.setColor(0.05, 0.01, 0.01)
        fog.setExpDensity(0.09)
        self.root.setFog(fog)
        # smoke: soft cards that drift, turn and fade
        tex = _smoke_texture()
        cm = CardMaker("puff")
        cm.setFrame(-1, 1, -1, 1)
        for k in range(SMOKE_COUNT):
            puff = self.root.attachNewNode(cm.generate())
            puff.setTexture(tex)
            puff.setTransparency(TransparencyAttrib.MAlpha)
            puff.setBillboardPointEye()
            puff.setDepthWrite(False)
            puff.setLightOff(1)
            puff.setShaderOff(1)  # Delivery B: drawn as it is under the shader pipeline too
            puff.setFogOff(1)
            puff.setBin("fixed", 10)
            puff.setColor(0.62, 0.50, 0.48, 1)
            phase = self._rand.uniform(0, 1)
            speed = self._rand.uniform(0.04, 0.09)
            height = self._rand.uniform(0.2, 1.6)
            self._puffs.append((puff, phase, speed, height))
        # the vignette over the whole screen (2D, under every menu widget)
        vcm = CardMaker("vignette")
        vcm.setFrame(-1, 1, -1, 1)
        v = self.overlay.attachNewNode(vcm.generate())
        v.setTexture(_vignette_texture())
        v.setTransparency(TransparencyAttrib.MAlpha)
        # a soft dark band across the middle so the title and the menu always read well over the room
        band = PNMImage(4, 128, 4)
        for y in range(128):
            v = 1.0 - abs(y - 63.5) / 64.0
            for x in range(4):
                band.setXelA(x, y, 0.0, 0.0, 0.0, 0.78 * v ** 0.6)
        btex = Texture("band")
        btex.load(band)
        bcm = CardMaker("band")
        bcm.setFrame(-1, 1, -0.85, 0.85)
        b = self.overlay.attachNewNode(bcm.generate())
        b.setTexture(btex)
        b.setTransparency(TransparencyAttrib.MAlpha)
        self._band = b
        self.overlay.setBin("background", 5)
        self.overlay.setDepthWrite(False)

    # ----- show / hide / animate ----------------------------------------------------------------------------------
    def show(self) -> None:
        self.build()
        self.root.show()
        self.overlay.show()

    def set_band(self, on: bool) -> None:
        """The dark middle band helps text in the middle of the screen; the main menu (text on the left, the survivors
        on the right) turns it off so the characters are not darkened."""
        if self._band is not None:
            self._band.show() if on else self._band.hide()

    def hide(self) -> None:
        self.root.hide()
        self.overlay.hide()

    @property
    def visible(self) -> bool:
        return self.built and not self.root.isHidden()

    def update(self, dt: float) -> None:
        if not self.visible:
            return
        self.time += dt
        t = self.time
        cx, cy, cz = self._center
        # a slow, breathing camera: drifts round the room and leans in and out (one turn in about 90 s)
        yaw = math.radians(20.0 * math.sin(t * 0.07) + 215.0)
        dist = self._radius * (1.0 + 0.12 * math.sin(t * 0.11))
        cam = self.base.camera
        cam.setPos(cx + math.sin(yaw) * dist, cy + math.cos(yaw) * dist, cz + 0.25 + 0.08 * math.sin(t * 0.17))
        cam.lookAt(cx + 0.4 * math.sin(t * 0.05), cy, cz - 0.15)
        # the lamp flickers now and then
        if self._lamp is not None:
            flick = 1.0
            if math.sin(t * 2.3) > 0.93 or self._rand.random() < 0.015:
                flick = self._rand.uniform(0.15, 0.6)
            self._lamp.setColor((1.0 * flick, 0.86 * flick, 0.70 * flick, 1))
        # smoke: rise slowly, drift sideways, fade in and out
        for puff, phase, speed, height in self._puffs:
            u = (phase + t * speed) % 1.0
            ang = phase * 6.283
            r = self._radius * (0.4 + 0.6 * phase)
            puff.setPos(cx + math.cos(ang + t * 0.03) * r, cy + math.sin(ang + t * 0.03) * r, height + u * 1.2)
            puff.setScale(1.2 + 2.0 * u)
            puff.setAlphaScale(0.45 * math.sin(math.pi * u))
