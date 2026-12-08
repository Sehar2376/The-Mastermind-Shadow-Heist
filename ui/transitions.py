"""Phase 2: cinematic title transitions on a full black screen.

Used for the mission cards (MISSION 01 - THE FORGOTTEN FACILITY, MISSION 01 COMPLETED) and, after every cleared 3D
level, a short LEVEL CLEARED transition with what the player did. Everything happens on an opaque black screen: the
title grows in, a red rule sweeps out under it, the lines below fade in one after another, then (for the timed
transition) everything fades back out. Nothing behind it shows through.
"""
from __future__ import annotations

import math
from typing import Any

WHITE = (0.97, 0.95, 0.93, 1)
TEXT = (0.90, 0.87, 0.84, 1)
RED = (0.85, 0.10, 0.10, 1)
AMBER = (1.0, 0.70, 0.20, 1)


class TitleTransition:
    """`seconds` None: stays until destroyed (a card screen with its own CONTINUE button)."""

    def __init__(self, app: Any, kicker: str, title: str, lines: list[str] | tuple[str, ...] = (),
                 seconds: float | None = 3.6, accent=RED, sort: int = 98) -> None:  # noqa: ANN001
        from direct.gui.DirectGui import DirectFrame
        from direct.gui.OnscreenText import OnscreenText
        from panda3d.core import TextNode, TransparencyAttrib
        self.app = app
        self.seconds = seconds
        self.time = 0.0
        self.done = False
        a = app.aspect
        self.root = app.aspect2d.attachNewNode("title-transition")
        self.root.setBin("gui-popup", sort)
        self.root.setTransparency(TransparencyAttrib.MAlpha)
        self.black = DirectFrame(frameColor=(0, 0, 0, 1), frameSize=(-a - 0.1, a + 0.1, -1.1, 1.1), parent=self.root)
        self.glow = DirectFrame(frameColor=(accent[0] * 0.35, accent[1] * 0.2, accent[2] * 0.2, 0.0),
                                frameSize=(-a, a, -0.12, 0.30), parent=self.root)
        self._accent = accent
        self.kicker = OnscreenText(text=kicker, pos=(0, 0.34), scale=0.050, fg=accent, font=app.fonts.title,
                                   align=TextNode.ACenter, parent=self.root, mayChange=True)
        size = min(0.14, (2 * a - 0.5) / max(1, len(title) * 0.52))
        self.title_np = self.root.attachNewNode("title")
        self.title_np.setPos(0, 0, 0.12)
        self.title = OnscreenText(text=title, pos=(0, 0), scale=size, fg=WHITE, font=app.fonts.title,
                                  align=TextNode.ACenter, parent=self.title_np, mayChange=True, shadow=(0.4, 0, 0, 1))
        self.rule = DirectFrame(frameColor=accent, frameSize=(-0.001, 0.001, 0.04, 0.052), parent=self.root)
        self.rule_half = min(1.1, size * len(title) * 0.30 + 0.15)
        self.lines = []
        self._line_cols = []
        y = -0.06
        width = min(2 * a - 0.5, 2.6)  # long lines wrap inside the screen (8 Dec 2026: a card ran off the edge)
        for i, text in enumerate(lines):
            scale = 0.050 if i else 0.056
            t = OnscreenText(text=text, pos=(0, y), scale=scale, fg=AMBER if i == 0 else TEXT, font=app.fonts.text,
                             align=TextNode.ACenter, parent=self.root, mayChange=True, wordwrap=width / scale)
            y -= scale * 1.25 * max(1, t.textNode.getNumRows()) + 0.03
            self.lines.append(t)
            self._line_cols.append(AMBER if i == 0 else TEXT)
        self._glow_col = (accent[0] * 0.35, accent[1] * 0.2, accent[2] * 0.2)
        self.update(0.0)

    def update(self, dt: float) -> bool:
        """Animate one frame. True while it is still on screen."""
        if self.done:
            return False
        self.time += dt
        t = self.time
        fade_in = min(1.0, t / 0.35)
        fade_out = 1.0
        if self.seconds is not None and t > self.seconds - 0.55:
            fade_out = max(0.0, (self.seconds - t) / 0.55)
        self.root.setAlphaScale(fade_in * fade_out if self.seconds is not None else fade_in)
        k = min(1.0, max(0.0, (t - 0.15) / 0.5))
        ease = 1 - (1 - k) ** 3
        self.title_np.setScale(1.25 - 0.25 * ease)
        self.title.setFg((WHITE[0], WHITE[1], WHITE[2], ease))
        c = self._accent
        self.kicker.setFg((c[0], c[1], c[2], min(1.0, t / 0.6)))
        r = min(1.0, max(0.0, (t - 0.45) / 0.55))
        half = self.rule_half * (1 - (1 - r) ** 2)
        self.rule["frameSize"] = (-half - 0.001, half + 0.001, 0.04, 0.052)
        g = self._glow_col
        self.glow["frameColor"] = (g[0], g[1], g[2], 0.25 * (0.6 + 0.4 * math.sin(t * 2.2)) * ease)
        for i, line in enumerate(self.lines):
            v = min(1.0, max(0.0, (t - 0.9 - i * 0.35) / 0.45))
            fg = self._line_cols[i]
            line.setFg((fg[0], fg[1], fg[2], v))
        if self.seconds is not None and t >= self.seconds:
            self.destroy()
            return False
        return True

    def destroy(self) -> None:
        if not self.done:
            self.done = True
            self.root.removeNode()


class SolvedStamp:
    """A solved puzzle: a green ACCESS GRANTED stamp slams onto the screen (big, then settling), a light sweeps across
    it and the puzzle's name and reward show under it. About 2.4 seconds; the puzzle then closes by itself."""

    SECONDS = 2.4

    def __init__(self, app: Any, title: str) -> None:
        from direct.gui.DirectGui import DirectFrame
        from direct.gui.OnscreenText import OnscreenText
        from panda3d.core import TextNode, TransparencyAttrib
        self.app = app
        self.time = 0.0
        self.done = False
        a = app.aspect
        self.root = app.aspect2d.attachNewNode("solved-stamp")
        self.root.setBin("gui-popup", 90)
        self.root.setTransparency(TransparencyAttrib.MAlpha)
        DirectFrame(frameColor=(0, 0, 0, 0.72), frameSize=(-a, a, -1, 1), parent=self.root)
        self.band = DirectFrame(frameColor=(0.02, 0.10, 0.03, 0.95), frameSize=(-a, a, -0.20, 0.26), parent=self.root)
        DirectFrame(frameColor=(0.30, 0.85, 0.35, 1), frameSize=(-a, a, 0.254, 0.26), parent=self.band)
        DirectFrame(frameColor=(0.30, 0.85, 0.35, 1), frameSize=(-a, a, -0.20, -0.194), parent=self.band)
        self.sweep = DirectFrame(frameColor=(0.6, 1.0, 0.65, 0.22), frameSize=(-0.12, 0.12, -0.194, 0.254),
                                 parent=self.root)
        self.stamp_np = self.root.attachNewNode("stamp")
        self.stamp_np.setPos(0, 0, 0.06)
        OnscreenText(text="ACCESS GRANTED", pos=(0, 0), scale=0.15, fg=(0.55, 1.0, 0.60, 1), font=app.fonts.title,
                     align=TextNode.ACenter, parent=self.stamp_np, shadow=(0, 0.2, 0, 1))
        OnscreenText(text=f"PUZZLE SOLVED: {title.upper()}", pos=(0, -0.10), scale=0.050, fg=(0.97, 0.95, 0.93, 1),
                     font=app.fonts.text, align=TextNode.ACenter, parent=self.root)
        self.a = a
        self.update(0.0)

    def update(self, dt: float) -> bool:
        if self.done:
            return False
        self.time += dt
        t = self.time
        k = min(1.0, t / 0.22)
        self.stamp_np.setScale(1.6 - 0.6 * (1 - (1 - k) ** 3))
        self.stamp_np.setR(-4.0 * (1 - k))
        self.sweep.setX(-self.a + (2 * self.a) * min(1.0, max(0.0, (t - 0.2) / 0.8)))
        fade = 1.0 if t < self.SECONDS - 0.4 else max(0.0, (self.SECONDS - t) / 0.4)
        self.root.setAlphaScale(min(1.0, t / 0.12) * fade)
        if t >= self.SECONDS:
            self.destroy()
            return False
        return True

    def destroy(self) -> None:
        if not self.done:
            self.done = True
            self.root.removeNode()
