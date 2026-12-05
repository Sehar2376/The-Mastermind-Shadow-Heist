"""Delivery B: horror atmosphere. All of it is presentation only: nothing here changes the simulation, the AI, the
score or the save. Every picture is generated in code at start-up (no outside images are used).

3D (in the level):
  * DustMotes   - dust floating in the light around the player
  * Apparitions - now and then a dark figure with glowing red eyes stands far down a corridor in the fog and fades away
                  when the player comes closer or looks too long. Not an enemy: it never moves, attacks, shows on the
                  map or blocks anything. Settings -> SCARE EFFECTS switches them (and the screen effects) off.
2D (over the screen, ui/panda_app.py drives them):
  * WarningBanner - a glitching red "WARNING" between red bars when an infected starts to chase you
  * DangerVignette - red edges that pulse like a heartbeat while you are hunted or bleeding
  * hands_texture - smeared hands pressed against glass, for the CAUGHT / YOU BLED OUT screen
"""

from __future__ import annotations

import math
import random
from typing import Any

from panda3d.core import (CardMaker, Geom, GeomNode, GeomPoints, GeomVertexData, GeomVertexFormat, GeomVertexWriter,
                          NodePath, PNMImage, Texture, TextNode, TransparencyAttrib)

from ui.render_pipeline import Pipeline


def _texture(img: PNMImage, name: str) -> Texture:
    tex = Texture(name)
    tex.load(img)
    return tex


# ----- generated pictures -------------------------------------------------------------------------------------------
def figure_texture(seed: int = 1) -> Texture:
    """A dark humanoid silhouette (head, shoulders, long arms) with two glowing red eyes, soft edges."""
    w, h = 64, 128
    img = PNMImage(w, h, 4)
    rng = random.Random(seed)
    lean = rng.uniform(-0.06, 0.06)

    def inside(u: float, v: float) -> float:
        # u: -1..1 across, v: 0 top .. 1 bottom
        u -= lean * (1 - v)
        head = ((u / 0.17) ** 2 + ((v - 0.12) / 0.09) ** 2)
        if head < 1:
            return 1.0
        if 0.19 < v < 0.62:  # torso, wider at the shoulders
            half = 0.42 - (v - 0.22) * 0.25 if v > 0.22 else 0.20 + (v - 0.19) * 7
            if abs(u) < half:
                return 1.0
        if 0.22 < v < 0.80 and 0.30 < abs(u) < 0.42 + (v - 0.22) * 0.05:  # arms hanging low
            return 1.0
        if 0.60 < v < 1.0 and (0.05 < u < 0.28 or -0.28 < u < -0.05):  # legs
            return 1.0
        return 0.0

    for y in range(h):
        for x in range(w):
            u, v = x / (w - 1) * 2 - 1, y / (h - 1)
            a = 0.0
            for ox, oy in ((0, 0), (0.03, 0), (-0.03, 0), (0, 0.015), (0, -0.015)):  # soft edge
                a += inside(u + ox, v + oy)
            a /= 5.0
            fade = 1.0 if v < 0.75 else max(0.0, 1 - (v - 0.75) / 0.25)  # feet dissolve into the fog
            img.setXelA(x, y, 0.02, 0.0, 0.0, a * 0.92 * fade)
    for ex in (-0.07, 0.07):  # eyes
        cx, cy = int((ex + 1) / 2 * (w - 1)), int(0.115 * (h - 1))
        for y in range(cy - 3, cy + 4):
            for x in range(cx - 3, cx + 4):
                d = math.hypot(x - cx, (y - cy) * 1.4)
                if d < 3.5:
                    k = max(0.0, 1 - d / 3.5)
                    img.setXelA(x, y, 1.0, 0.1 + 0.5 * k * k, 0.05, 1.0)
    return _texture(img, f"figure-{seed}")


def vignette_texture() -> Texture:
    size = 128
    img = PNMImage(size, size, 4)
    for y in range(size):
        for x in range(size):
            d = math.hypot(x / (size - 1) - 0.5, (y / (size - 1) - 0.5) * 1.1) * 2
            a = max(0.0, min(1.0, (d - 0.55) / 0.55)) ** 1.6
            img.setXelA(x, y, 0.55, 0.0, 0.0, a)
    return _texture(img, "danger-vignette")


def scanline_texture() -> Texture:
    img = PNMImage(4, 64, 4)
    for y in range(64):
        for x in range(4):
            img.setXelA(x, y, 0, 0, 0, 0.35 if y % 2 else 0.0)
    return _texture(img, "scanlines")


def hands_texture(seed: int = 3) -> Texture:
    """Grey fog on glass with dark smeared hands pressed against it (the game-over picture)."""
    w, h = 256, 144
    img = PNMImage(w, h, 4)
    rng = random.Random(seed)
    for y in range(h):
        for x in range(w):
            n = 0.5 + 0.5 * math.sin(x * 0.05 + math.sin(y * 0.07) * 2) * math.sin(y * 0.04 + x * 0.01)
            img.setXelA(x, y, 0.20 + 0.06 * n, 0.04, 0.04, 0.0)
    hands = [(rng.uniform(0.08, 0.92), rng.uniform(0.2, 0.85), rng.uniform(0.6, 1.1), rng.uniform(-0.5, 0.5))
             for _ in range(9)]
    for hx, hy, scale, tilt in hands:
        cx, cy = hx * w, hy * h
        palm_r = 11 * scale
        parts = [(0.0, 0.0, palm_r, palm_r * 1.15)]
        for k, off in enumerate((-0.55, -0.2, 0.15, 0.5)):  # fingers
            ang = tilt + off * 0.6
            length = palm_r * (1.6 if k in (1, 2) else 1.35)
            parts.append((math.sin(ang) * (palm_r + length / 2), -math.cos(ang) * (palm_r + length / 2),
                          palm_r * 0.22, length / 2))
        thumb = tilt + 1.4
        parts.append((math.sin(thumb) * palm_r * 1.2, -math.cos(thumb) * palm_r * 0.5, palm_r * 0.25, palm_r * 0.7))
        for x in range(int(cx - 45 * scale), int(cx + 45 * scale)):
            for y in range(int(cy - 55 * scale), int(cy + 40 * scale)):
                if not (0 <= x < w and 0 <= y < h):
                    continue
                best = 0.0
                for ox, oy, rx, ry in parts:
                    d = math.hypot((x - cx - ox) / max(rx, 1), (y - cy - oy) / max(ry, 1))
                    best = max(best, max(0.0, 1 - d))
                if best > 0:
                    a = min(1.0, best * 2.2) * 0.85
                    old = img.getAlpha(x, y)
                    img.setXelA(x, y, 0.08, 0.02, 0.02, max(old, a))
                    # smear below the hand
                    for s in range(1, int(10 * scale)):
                        if y + s < h:
                            img.setAlpha(x, y + s, max(img.getAlpha(x, y + s), a * 0.35 * (1 - s / (10 * scale))))
    return _texture(img, "hands-on-glass")


# ----- 3D ----------------------------------------------------------------------------------------------------------
class DustMotes:
    """About 160 dust particles drifting in a box around the player (one point cloud, very cheap)."""

    def __init__(self, parent: NodePath, count: int = 160, seed: int = 7) -> None:
        rng = random.Random(seed)
        self.points = [(rng.uniform(-3, 3), rng.uniform(-3, 3), rng.uniform(0.05, 1.7), rng.uniform(0, 6.28))
                       for _ in range(count)]
        vdata = GeomVertexData("dust", GeomVertexFormat.getV3c4(), Geom.UHDynamic)
        vw, cw = GeomVertexWriter(vdata, "vertex"), GeomVertexWriter(vdata, "color")
        prim = GeomPoints(Geom.UHStatic)
        for k, (x, y, z, _p) in enumerate(self.points):
            vw.addData3(x, y, z)
            cw.addData4(0.95, 0.85, 0.75, 0.35)
            prim.addVertex(k)
        geom = Geom(vdata)
        geom.addPrimitive(prim)
        node = GeomNode("dust")
        node.addGeom(geom)
        self.vdata = vdata
        self.node = parent.attachNewNode(node)
        self.node.setRenderModeThickness(2)
        self.node.setTransparency(TransparencyAttrib.MAlpha)
        self.node.setDepthWrite(False)
        self.node.setBin("fixed", 5)
        Pipeline.unlit(self.node)
        self.t = 0.0

    def update(self, x: float, y: float, dt: float) -> None:
        self.t += dt
        self.node.setPos(x, y, 0)
        vw = GeomVertexWriter(self.vdata, "vertex")
        for (px, py, pz, ph) in self.points:
            vw.setData3(px + 0.25 * math.sin(self.t * 0.21 + ph), py + 0.25 * math.cos(self.t * 0.17 + ph * 1.3),
                        (pz + self.t * 0.03 * (0.5 + ph / 6.28)) % 1.75 + 0.03)

    def destroy(self) -> None:
        self.node.removeNode()


class Apparitions:
    """Rare, harmless figures far down a corridor. They appear only in front of the player (in sight, 5 to 9 tiles
    away, in the fog), never inside a room or near an infected, and fade when the player comes within 4.5 tiles or
    after a few seconds. A level gets at most a handful, and none in the first 20 seconds."""

    def __init__(self, parent: NodePath, world: Any, corridor_tiles: set, seed: str) -> None:
        self.world = world
        self.tiles = sorted(corridor_tiles)
        self.rng = random.Random(f"apparitions:{seed}")
        self.parent = parent
        self.tex = [figure_texture(k) for k in (1, 2)]
        self.card: NodePath | None = None
        self.life = 0.0
        self.alpha = 0.0
        self.cooldown = 20.0
        self.shown = 0
        self.log: list[tuple[float, tuple[int, int]]] = []
        self.clock = 0.0
        self.max_per_level = 4

    def update(self, sim: Any, dt: float, enabled: bool = True) -> None:
        self.clock += dt
        if self.card is not None:
            self._fade(sim, dt, enabled)
            return
        if not enabled or self.shown >= self.max_per_level or sim.state.name != "RUNNING":
            return
        self.cooldown -= dt
        if self.cooldown > 0 or not self.tiles:
            return
        self.cooldown = self.rng.uniform(35.0, 70.0)
        spot = self._pick(sim)
        if spot is not None:
            self._show(spot)

    def _pick(self, sim: Any) -> tuple[int, int] | None:
        px, py = sim.player.x, sim.player.y
        fx, fy = getattr(sim.player, "facing", (0.0, -1.0))
        here = sim.player.tile
        options = []
        for tile in self.tiles:
            d = math.hypot(tile[0] + 0.5 - px, tile[1] + 0.5 - py)
            if not 5.0 <= d <= 9.0:
                continue
            if any(math.hypot(e.x - tile[0] - 0.5, e.y - tile[1] - 0.5) < 4.0 for e in sim.enemies):
                continue
            ahead = ((tile[0] + 0.5 - px) * fx + (tile[1] + 0.5 - py) * fy) / d
            if ahead < 0.6 or not self.world.line_of_sight(here, tile):
                continue
            options.append(tile)
        return self.rng.choice(options) if options else None

    def _show(self, tile: tuple[int, int]) -> None:
        cm = CardMaker("apparition")
        cm.setFrame(-0.28, 0.28, 0, 1.15)
        card = self.parent.attachNewNode(cm.generate())
        card.setTexture(self.rng.choice(self.tex))
        card.setTransparency(TransparencyAttrib.MAlpha)
        card.setBillboardAxis()
        card.setPos(tile[0] + 0.5, -tile[1] - 0.5, 0)
        card.setDepthWrite(False)
        Pipeline.unlit(card)
        card.setFogOff(1)  # it stays a black shape inside the fog
        self.card, self.life, self.alpha = card, 0.0, 0.0
        self.shown += 1
        self.tile = tile
        self.log.append((round(self.clock, 2), tile))

    def _fade(self, sim: Any, dt: float, enabled: bool) -> None:
        self.life += dt
        d = math.hypot(self.tile[0] + 0.5 - sim.player.x, self.tile[1] + 0.5 - sim.player.y)
        leaving = (not enabled) or d < 4.5 or self.life > 4.0 or sim.state.name != "RUNNING"
        self.alpha = max(0.0, self.alpha - dt * 2.5) if leaving else min(0.85, self.alpha + dt * 1.2)
        flick = 1.0 if math.sin(self.life * 37.0) > -0.85 else 0.3
        self.card.setAlphaScale(self.alpha * flick)
        if leaving and self.alpha <= 0.0:
            self.card.removeNode()
            self.card = None

    @property
    def visible(self) -> bool:
        return self.card is not None


# ----- 2D overlays ---------------------------------------------------------------------------------------------------
class WarningBanner:
    """A red WARNING with glitch jitter and scan lines between two red bars, for about 1.6 seconds."""

    def __init__(self, aspect2d: NodePath, font: Any) -> None:
        self.root = aspect2d.attachNewNode("warning-banner")
        self.root.setBin("gui-popup", 20)
        cm = CardMaker("warning-back")
        cm.setFrame(-3, 3, -0.16, 0.16)
        back = self.root.attachNewNode(cm.generate())
        back.setColor(0.10, 0.0, 0.0, 0.70)
        back.setTransparency(TransparencyAttrib.MAlpha)
        for z in (0.16, -0.19):
            bar = CardMaker("warning-bar")
            bar.setFrame(-3, 3, z, z + 0.03)
            node = self.root.attachNewNode(bar.generate())
            node.setColor(0.90, 0.06, 0.04, 1)
        lines = CardMaker("warning-scan")
        lines.setFrame(-3, 3, -0.16, 0.16)
        scan = self.root.attachNewNode(lines.generate())
        scan.setTexture(scanline_texture())
        scan.setTexScale(__import__("panda3d.core", fromlist=["TextureStage"]).TextureStage.getDefault(), 60, 1)
        scan.setTransparency(TransparencyAttrib.MAlpha)
        self.texts = []
        for k, colour in enumerate(((0.3, 0.0, 0.0, 0.8), (1.0, 0.12, 0.08, 1))):
            node = TextNode(f"warning-{k}")
            node.setText("WARNING")
            node.setFont(font)
            node.setAlign(TextNode.ACenter)
            node.setTextColor(*colour)
            np_ = self.root.attachNewNode(node)
            np_.setScale(0.20)
            np_.setZ(-0.07)
            self.texts.append(np_)
        self.sub = TextNode("warning-sub")
        self.sub.setFont(font)
        self.sub.setAlign(TextNode.ACenter)
        self.sub.setTextColor(1.0, 0.75, 0.7, 1)
        sub = self.root.attachNewNode(self.sub)
        sub.setScale(0.04)
        sub.setZ(-0.25)
        self.root.setZ(0.05)
        self.root.hide()
        self.time = 0.0
        self.shown_count = 0

    def show(self, text: str = "YOU HAVE BEEN SEEN") -> None:
        self.sub.setText(text)
        self.time = 1.3
        self.shown_count += 1
        self.root.show()

    def update(self, dt: float) -> None:
        if self.time <= 0:
            return
        self.time -= dt
        t = self.time
        jitter = 0.02 if math.sin(t * 53.0) > 0.4 else 0.0
        self.texts[0].setPos(-0.012 + jitter, 0, -0.07)
        self.texts[1].setPos(jitter * -0.5, 0, -0.07 + (0.006 if math.sin(t * 31.0) > 0.7 else 0.0))
        self.root.setAlphaScale(min(1.0, t * 3.0) * (0.55 if math.sin(t * 41.0) > 0.85 else 1.0))
        if self.time <= 0:
            self.root.hide()

    @property
    def visible(self) -> bool:
        return self.time > 0


class DangerVignette:
    """Red screen edges: pulse like a heartbeat while hunted (faster when close), steady red while bleeding."""

    def __init__(self, render2d: NodePath) -> None:
        cm = CardMaker("danger-vignette")
        cm.setFrame(-1, 1, -1, 1)
        self.node = render2d.attachNewNode(cm.generate())
        self.node.setTexture(vignette_texture())
        self.node.setTransparency(TransparencyAttrib.MAlpha)
        self.node.setBin("background", 30)
        self.node.setDepthWrite(False)
        self.node.hide()
        self.t = 0.0
        self.level = 0.0

    def update(self, dt: float, danger: float, bleeding: bool, enabled: bool = True) -> None:
        """danger 0..1 (1 = an infected right next to you)."""
        self.t += dt
        if not enabled or (danger <= 0 and not bleeding):
            self.level = max(0.0, self.level - dt * 2)
        else:
            rate = 1.1 + 1.6 * danger
            beat = max(0.0, math.sin(self.t * rate * math.pi * 2)) ** 6  # a sharp double beat
            target = 0.18 + 0.40 * danger * (0.5 + 0.5 * beat) + (0.25 if bleeding else 0.0)
            self.level += (min(0.7, target) - self.level) * min(1.0, dt * 8)
        if self.level <= 0.01:
            self.node.hide()
        else:
            self.node.show()
            self.node.setAlphaScale(self.level)
