"""The HOW TO PLAY screen (shown after "First time playing"), drawn as a styled survival-horror guide.

Visual only. The words are exactly the lines the game already shows on this screen (the same cleaned text the plain
screen used); this module only groups them into a title, an intro card, numbered step cards and a list of tips, and
gives them depth (stacked shadows), a soft red glow and gentle, short entrance animations with a slow float on the
title. No instruction, control or game rule is changed here, and the screen's buttons and command box stay as they
were (they are drawn by the app, not by this module).
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from typing import Any

_STEP = re.compile(r"^\s*(\d+)\.\s+([A-Z][A-Z ]*?[A-Z])\s{2,}(.*)$")
_BULLET = re.compile(r"^\s*\*\s+(.*)$")

# colours (red-and-black theme)
BONE = (0.96, 0.93, 0.88, 1.0)
BLOOD = (0.86, 0.08, 0.08, 1.0)
BLOOD_DIM = (0.42, 0.03, 0.04, 1.0)
EMBER = (1.0, 0.42, 0.40, 1.0)
CARD = (0.07, 0.02, 0.025, 0.88)
CARD_EDGE = (0.55, 0.05, 0.06, 0.95)


@dataclass
class Guide:
    """The instruction lines, grouped. Every word of the input lines ends up in exactly one place."""

    title: str = ""
    intro: list[str] = field(default_factory=list)
    sections: list[tuple[str, list[tuple[str, str, str]]]] = field(default_factory=list)  # (heading, items)
    # an item is (kind, label, text): kind "step" (label = "1. BRIEFING"), "tip" (label = ""), "line"

    def words(self) -> list[str]:
        out = self.title.split()
        for line in self.intro:
            out += line.split()
        for heading, items in self.sections:
            out += heading.split()
            for kind, label, text in items:
                if kind == "step":
                    out += label.split()
                out += text.split()
        return out


def parse_guide(lines: list[str]) -> Guide | None:
    """Group the HOW TO PLAY lines. Returns None if they do not look like a guide (the plain screen is used then)."""
    rows = [line.rstrip() for line in lines]
    while rows and not rows[0].strip():
        rows.pop(0)
    if not rows:
        return None
    guide = Guide(title=rows[0].strip())
    items: list[tuple[str, str, str]] | None = None
    last: list[str] | None = None  # [kind, label, text] of the item that continuation lines join
    for row in rows[1:]:
        text = row.strip()
        if not text:
            last = None
            continue
        step, bullet = _STEP.match(row), _BULLET.match(row)
        if text.endswith(":") and not step and not bullet:
            items = []
            guide.sections.append((text, items))
            last = None
        elif step:
            if items is None:
                items = []
                guide.sections.append(("", items))
            last = ["step", f"{step.group(1)}. {step.group(2).strip()}", step.group(3).strip()]
            items.append(tuple(last))  # type: ignore[arg-type]
        elif bullet:
            if items is None:
                items = []
                guide.sections.append(("", items))
            last = ["tip", "", bullet.group(1).strip()]
            items.append(tuple(last))  # type: ignore[arg-type]
        elif last is not None and items:
            last[2] = f"{last[2]} {text}"  # a wrapped line continues the item above it
            items[-1] = tuple(last)  # type: ignore[assignment]
        elif items is None:
            guide.intro.append(text)
        else:
            last = ["line", "", text]
            items.append(tuple(last))  # type: ignore[arg-type]
    if not guide.sections:
        return None
    return guide


def _ease(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 1.0 - (1.0 - t) ** 3  # ease-out cubic: quick start, soft landing


class HowToScreen:
    """Builds the styled guide under `parent` (aspect2d) inside the box left..right, top..bottom."""

    INTRO_TIME = 0.55   # seconds each element takes to settle
    STAGGER = 0.07      # delay between one element and the next
    FLOAT = 0.006       # title float amplitude (screen units): gentle, never distracting
    BODY = 0.041        # body text size: as large as the plain screen's text, easy to read

    def __init__(self, parent: Any, fonts: Any, guide: Guide, left: float, right: float, top: float,
                 bottom: float) -> None:
        from panda3d.core import NodePath, TextNode, TransparencyAttrib
        self.TextNode = TextNode
        self.root = NodePath("howto")
        self.root.reparentTo(parent)
        self.root.setTransparency(TransparencyAttrib.MAlpha)
        self.fonts = fonts
        self.guide = guide
        self.time = 0.0
        self._anim: list[tuple[Any, float, float, float, float]] = []  # node, delay, x, z, start-scale
        self.title_np: Any = None
        self.text_nodes: list[Any] = []
        self._build(left, right, top, bottom)

    # ----- drawing helpers ----------------------------------------------------------------------------------------
    def _text(self, parent: Any, text: str, x: float, z: float, scale: float, colour, font=None,  # noqa: ANN001
              wrap: float | None = None, align: str = "left") -> Any:
        tn = self.TextNode("t")
        tn.setText(text)
        tn.setFont(font or self.fonts.text)
        tn.setTextColor(*colour)
        tn.setAlign({"left": self.TextNode.ALeft, "center": self.TextNode.ACenter}[align])
        if wrap:
            tn.setWordwrap(wrap / scale)
        np_ = parent.attachNewNode(tn)
        np_.setScale(scale)
        np_.setPos(x, 0, z)
        self.text_nodes.append(np_)
        return np_

    def _deep_text(self, parent: Any, text: str, x: float, z: float, scale: float, face, font=None,  # noqa: ANN001
                   depth: int = 5, align: str = "left") -> Any:
        """Text with depth: stacked copies stepping down-right from dark red to near black (an extruded look),
        a soft glow behind, then the lit face on top."""
        holder = parent.attachNewNode("deep")
        holder.setPos(x, 0, z)
        for i in range(depth, 0, -1):
            k = i / depth
            col = (0.30 * (1 - k) + 0.05 * k, 0.02, 0.02, 1.0)
            self._text(holder, text, 0.0028 * i, -0.0028 * i, scale, col, font, align=align)
        glow = self._text(holder, text, 0, 0, scale * 1.015, (0.9, 0.05, 0.05, 0.28), font, align=align)
        glow.setPos(-0.002 * scale / 0.05, 0, 0.001)
        self._text(holder, text, 0, 0, scale, face, font, align=align)
        hi = self._text(holder, text, -0.0012, 0.0012, scale, (1, 1, 1, 0.18), font, align=align)  # top-left light
        hi.setBin("fixed", 1)
        return holder

    def _card(self, parent: Any, l: float, r: float, b: float, t: float, accent: bool = True) -> Any:
        from direct.gui.DirectGui import DirectFrame
        shadow = DirectFrame(parent=parent, frameColor=(0, 0, 0, 0.55), frameSize=(l + 0.012, r + 0.012, b - 0.014, t - 0.014))
        card = DirectFrame(parent=parent, frameColor=CARD, frameSize=(l, r, b, t))
        DirectFrame(parent=parent, frameColor=CARD_EDGE, frameSize=(l, r, t - 0.004, t))      # top light edge
        DirectFrame(parent=parent, frameColor=(0.02, 0, 0, 0.9), frameSize=(l, r, b, b + 0.004))  # bottom dark edge
        if accent:
            DirectFrame(parent=parent, frameColor=BLOOD, frameSize=(l, l + 0.008, b, t))  # red accent bar
        return shadow, card

    def _group(self, delay: float, ax: float, az: float, start_scale: float = 0.96) -> Any:
        """A block that animates as one, zooming about its own anchor (ax, az); its children use screen units."""
        g = self.root.attachNewNode("g")
        g.setPos(ax, 0, az)
        g.setAlphaScale(0.0)
        inner = g.attachNewNode("inner")
        inner.setPos(-ax, 0, -az)
        self._anim.append((g, delay, ax, az, start_scale))
        return inner

    # ----- layout -------------------------------------------------------------------------------------------------
    def _build(self, left: float, right: float, top: float, bottom: float) -> None:
        f = self.fonts
        width = right - left
        g = self._group(0.0, left + 0.04, top - 0.12, start_scale=1.18)  # the title zooms in
        self.title_np = g.getParent()
        self._deep_text(g, self.guide.title.upper(), left + 0.04, top - 0.12, 0.100, BONE, f.title, depth=6)
        from direct.gui.DirectGui import DirectFrame
        DirectFrame(parent=g, frameColor=BLOOD, frameSize=(left + 0.04, left + 0.04 + min(0.62, width * 0.45),
                                                           top - 0.155, top - 0.148))
        y = top - 0.21
        delay = 0.15
        if self.guide.intro:
            g = self._group(delay, (left + right) / 2, y)
            n = len(self.guide.intro)
            h = 0.062 * n + 0.045
            self._card(g, left + 0.03, right - 0.03, y - h, y, accent=True)
            for i, line in enumerate(self.guide.intro):
                self._text(g, line, left + 0.07, y - 0.058 - 0.062 * i, 0.046, BONE, f.italic, wrap=width - 0.14)
            y -= h + 0.045
            delay += self.STAGGER
        for heading, items in self.guide.sections:
            if heading:
                g = self._group(delay, left + 0.04, y)
                self._deep_text(g, heading, left + 0.04, y - 0.045, 0.060, EMBER, f.title, depth=4)
                y -= 0.085
                delay += self.STAGGER
            steps = [it for it in items if it[0] == "step"]
            others = [it for it in items if it[0] != "step"]
            if steps:
                cols = 2
                gap = 0.03
                cw = (width - 0.06 - gap * (cols - 1)) / cols
                ch = 0.205
                for k, (_, label, text) in enumerate(steps):
                    r_, c_ = divmod(k, cols)
                    x0 = left + 0.03 + c_ * (cw + gap)
                    y0 = y - r_ * (ch + gap * 0.7)
                    g = self._group(delay, x0 + cw / 2, y0 - ch / 2)
                    self._card(g, x0, x0 + cw, y0 - ch, y0)
                    num, word = label.split(". ", 1)
                    badge = DirectFrame(parent=g, frameColor=BLOOD, frameSize=(-0.033, 0.033, -0.033, 0.033),
                                        pos=(x0 + 0.06, 0, y0 - 0.058))
                    badge.setR(45)  # a diamond badge
                    self._text(g, num + ".", x0 + 0.062, y0 - 0.072, 0.040, BONE, f.title, align="center")
                    self._deep_text(g, word, x0 + 0.12, y0 - 0.076, 0.056, BONE, f.title, depth=4)
                    self._text(g, text, x0 + 0.04, y0 - 0.135, self.BODY, (0.93, 0.90, 0.87, 1), f.text, wrap=cw - 0.07)
                    delay += self.STAGGER
                rows = (len(steps) + cols - 1) // cols
                y -= rows * ch + (rows - 1) * gap * 0.7 + 0.05
            if others:
                g = self._group(delay, (left + right) / 2, y)
                bg = g.attachNewNode("card")  # drawn first (behind); sized once the text is measured
                wrap = width - 0.16
                yy = y - 0.055
                for kind, _, text in others:
                    if kind == "tip":
                        mark = DirectFrame(parent=g, frameColor=BLOOD, frameSize=(-0.012, 0.012, -0.012, 0.012),
                                           pos=(left + 0.075, 0, yy + 0.013))
                        mark.setR(45)
                    t = self._text(g, text, left + 0.105, yy, self.BODY, (0.93, 0.90, 0.87, 1), f.text, wrap=wrap)
                    rows = max(1, t.node().getNumRows())
                    yy -= rows * self.BODY * t.node().getLineHeight() + 0.018
                h = (y - yy) + 0.005
                self._card(bg, left + 0.03, right - 0.03, y - h, y, accent=False)
                y -= h + 0.04
                delay += self.STAGGER
        self.bottom_used = y
        self.update(0.0)

    # ----- animation ----------------------------------------------------------------------------------------------
    def update(self, dt: float) -> None:
        """Entrance: each block fades in, rises a little and settles from a slight zoom (the title from further);
        afterwards only the title keeps a slow, small float. Everything is still after a few seconds of reading."""
        self.time += dt
        for node, delay, _, az, s0 in self._anim:
            t = _ease((self.time - delay) / self.INTRO_TIME)
            node.setAlphaScale(t)
            node.setScale(s0 + (1.0 - s0) * t)
            float_z = 0.0
            if node == self.title_np and self.time > self.INTRO_TIME:
                float_z = self.FLOAT * math.sin((self.time - self.INTRO_TIME) * 1.6)
            node.setZ(az - 0.03 * (1.0 - t) + float_z)

    def settled(self) -> bool:
        return self.time >= self._anim[-1][1] + self.INTRO_TIME if self._anim else True

    def destroy(self) -> None:
        self.root.removeNode()
        self._anim.clear()
        self.text_nodes.clear()
