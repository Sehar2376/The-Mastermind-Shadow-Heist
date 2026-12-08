"""Phase 2: the ACHIEVEMENTS screen (main menu, Player Mode and Developer Mode) and the unlock toast.

The screen lists every achievement with a badge (a lit hexagon with a tick when earned, a dark one with a lock when
not), its name, what earns it, and a progress bar for counted goals (for example 4 / 10 puzzles). Category tabs:
ALL, STORY, PUZZLES, SURVIVAL, EXPLORER; totals per category at the bottom. Story achievements that would give the
plot away are shown as HIDDEN ACHIEVEMENT until they are earned.
"""
from __future__ import annotations

import math
from typing import Any

from core.achievements import CATEGORIES

WHITE = (0.97, 0.95, 0.93, 1)
GREY = (0.60, 0.56, 0.54, 1)
AMBER = (1.0, 0.70, 0.20, 1)
RED = (0.85, 0.10, 0.10, 1)
GREEN = (0.40, 1.0, 0.50, 1)
COLOURS = {"STORY": (0.85, 0.15, 0.12, 1), "PUZZLES": (1.0, 0.70, 0.20, 1), "SURVIVAL": (0.40, 0.85, 1.0, 1),
           "EXPLORER": (0.40, 1.0, 0.50, 1)}
PER_PAGE = 7


def _hexagon(parent: Any, x: float, y: float, r: float, colour, filled: bool) -> Any:  # noqa: ANN001
    from panda3d.core import Geom, GeomNode, GeomTriangles, GeomVertexData, GeomVertexFormat, GeomVertexWriter, LineSegs
    if filled:
        vd = GeomVertexData("hex", GeomVertexFormat.getV3c4(), Geom.UHStatic)
        vw, cw = GeomVertexWriter(vd, "vertex"), GeomVertexWriter(vd, "color")
        vw.addData3(x, 0, y)
        cw.addData4(*colour)
        for k in range(7):
            a = math.pi / 6 + k * math.pi / 3
            vw.addData3(x + r * math.cos(a), 0, y + r * math.sin(a))
            cw.addData4(colour[0] * 0.7, colour[1] * 0.7, colour[2] * 0.7, colour[3])
        tris = GeomTriangles(Geom.UHStatic)
        for k in range(6):
            tris.addVertices(0, k + 1, k + 2)
        g = Geom(vd)
        g.addPrimitive(tris)
        gn = GeomNode("hex")
        gn.addGeom(g)
        node = parent.attachNewNode(gn)
        node.setTwoSided(True)
    ls = LineSegs("hex-edge")
    ls.setThickness(2.0)
    ls.setColor(*colour)
    for k in range(7):
        a = math.pi / 6 + k * math.pi / 3
        (ls.moveTo if k == 0 else ls.drawTo)(x + r * math.cos(a), 0, y + r * math.sin(a))
    return parent.attachNewNode(ls.create())


def _tick(parent: Any, x: float, y: float, size: float) -> Any:
    """A tick mark drawn with lines (no font needed)."""
    from panda3d.core import LineSegs
    ls = LineSegs("tick")
    ls.setThickness(4.0)
    ls.setColor(0.05, 0.02, 0.02, 1)
    ls.moveTo(x - size, 0, y)
    ls.drawTo(x - size * 0.25, 0, y - size * 0.7)
    ls.drawTo(x + size, 0, y + size * 0.8)
    return parent.attachNewNode(ls.create())


class AchievementsScreen:
    def __init__(self, app: Any, book: Any, on_close: Any = None) -> None:
        self.app, self.book, self.on_close = app, book, on_close
        self.category = "ALL"
        self.page = 0
        self.root = None
        self.build()

    def build(self) -> None:
        from direct.gui.DirectGui import DGG, DirectButton, DirectFrame
        from direct.gui.OnscreenText import OnscreenText
        from panda3d.core import TextNode
        self.destroy()
        app, f, a = self.app, self.app.fonts, self.app.aspect
        root = DirectFrame(frameColor=(0.0, 0.0, 0.0, 0.97), frameSize=(-a, a, -1, 1), parent=app.aspect2d,
                           state=DGG.NORMAL)
        root.setBin("gui-popup", 60)
        self.root = root
        half = min(1.45, a - 0.12)
        DirectFrame(frameColor=(0.04, 0.0, 0.01, 1), frameSize=(-half, half, -0.86, 0.80), parent=root)
        DirectFrame(frameColor=(0.62, 0.05, 0.06, 1), frameSize=(-half, half, 0.794, 0.80), parent=root)
        title = OnscreenText(text="ACHIEVEMENTS", pos=(-half + 0.06, 0.69), scale=0.075, fg=WHITE, font=f.title,
                             align=TextNode.ALeft, parent=root)
        title.setBin("gui-popup", 61)
        totals = self.book.totals()
        done, total = totals["ALL"]
        OnscreenText(text=f"{done} OF {total} UNLOCKED", pos=(half - 0.06, 0.70), scale=0.045, fg=AMBER, font=f.title,
                     align=TextNode.ARight, parent=root)
        colours = ((0.22, 0.02, 0.03, 0.95), (0.62, 0.05, 0.06, 1), (0.40, 0.03, 0.04, 1), (0.2, 0.2, 0.2, 0.6))
        for k, cat in enumerate(("ALL",) + CATEGORIES):
            on = cat == self.category
            w = 0.40
            DirectButton(text=cat, text_font=f.title, text_scale=0.038, text_fg=WHITE if on else GREY,
                         frameSize=(0, w, -0.035, 0.05), text_pos=(w / 2, -0.008), relief=DGG.FLAT,
                         frameColor=((0.62, 0.05, 0.06, 1),) * 4 if on else colours, pos=(-half + 0.06 + k * (w + 0.03), 0, 0.57),
                         command=self.show_category, extraArgs=[cat], parent=root, clickSound=app._click)
        rows = self.book.rows(self.category)
        pages = max(1, math.ceil(len(rows) / PER_PAGE))
        self.page = max(0, min(self.page, pages - 1))
        y = 0.45
        for ach, earned, progress in rows[self.page * PER_PAGE:(self.page + 1) * PER_PAGE]:
            secret = ach.hidden and not earned
            colour = COLOURS.get(ach.category, AMBER)
            DirectFrame(frameColor=(0.10, 0.06, 0.06, 1) if earned else (0.07, 0.06, 0.06, 1),
                        frameSize=(-half + 0.06, half - 0.06, y - 0.155, y), parent=root)
            DirectFrame(frameColor=colour if earned else (0.3, 0.27, 0.27, 1),
                        frameSize=(-half + 0.06, -half + 0.07, y - 0.155, y), parent=root)
            hx = -half + 0.18
            hexnode = root.attachNewNode("badge")
            _hexagon(hexnode, hx, y - 0.078, 0.055, colour if earned else (0.35, 0.32, 0.32, 1), earned)
            if earned:
                _tick(root, hx, y - 0.078, 0.028)
            else:
                OnscreenText(text="?" if secret else "-", pos=(hx, y - 0.095), scale=0.05, fg=GREY, font=f.title,
                             align=TextNode.ACenter, parent=root)
            OnscreenText(text="HIDDEN ACHIEVEMENT" if secret else ach.title.upper(), pos=(-half + 0.30, y - 0.060),
                         scale=0.046, fg=WHITE if earned else (0.80, 0.76, 0.74, 1), font=f.title, align=TextNode.ALeft,
                         parent=root)
            OnscreenText(text="Keep playing the story to find out." if secret else ach.description,
                         pos=(-half + 0.30, y - 0.120), scale=0.038, fg=(0.90, 0.86, 0.82, 1) if earned else GREY,
                         font=f.text, align=TextNode.ALeft, parent=root)
            right = half - 0.10
            if earned:
                OnscreenText(text="UNLOCKED", pos=(right, y - 0.090), scale=0.038, fg=GREEN, font=f.title,
                             align=TextNode.ARight, parent=root)
            elif ach.goal > 1 and not secret:
                bw = 0.40
                DirectFrame(frameColor=(0.2, 0.18, 0.18, 1), frameSize=(right - bw, right, y - 0.100, y - 0.080),
                            parent=root)
                DirectFrame(frameColor=colour, frameSize=(right - bw, right - bw + bw * progress / ach.goal,
                                                          y - 0.100, y - 0.080), parent=root)
                OnscreenText(text=f"{progress} / {ach.goal}", pos=(right, y - 0.060), scale=0.034, fg=WHITE,
                             font=f.text, align=TextNode.ARight, parent=root)
            else:
                OnscreenText(text="LOCKED", pos=(right, y - 0.090), scale=0.036, fg=GREY, font=f.title,
                             align=TextNode.ARight, parent=root)
            y -= 0.17
        # totals per category and the buttons
        x = -half + 0.06
        for cat in CATEGORIES:
            d, t = totals[cat]
            lab = OnscreenText(text=f"{cat}  {d}/{t}", pos=(x, -0.80), scale=0.036, fg=COLOURS[cat], font=f.title,
                               align=TextNode.ALeft, parent=root)
            x += 0.42
        for label, fn, xx, enabled in (("<  PREVIOUS", self.prev_page, half - 1.30, self.page > 0),
                                       ("NEXT  >", self.next_page, half - 0.86, self.page < pages - 1),
                                       ("CLOSE  (Esc)", self.close, half - 0.44, True)):
            DirectButton(text=label, text_font=f.title, text_scale=0.038, text_fg=WHITE if enabled else GREY,
                         frameSize=(0, 0.40, -0.04, 0.055), text_pos=(0.20, -0.008), relief=DGG.FLAT, frameColor=colours,
                         pos=(xx, 0, -0.95), command=fn if enabled else None, parent=root, clickSound=app._click)

    def show_category(self, cat: str) -> None:
        self.category, self.page = cat, 0
        self.build()

    def next_page(self) -> None:
        self.page += 1
        self.build()

    def prev_page(self) -> None:
        self.page = max(0, self.page - 1)
        self.build()

    def close(self) -> None:
        self.destroy()
        if self.on_close is not None:
            self.on_close()

    def destroy(self) -> None:
        if self.root is not None:
            self.root.destroy()
            self.root = None


class AchievementToast:
    """ACHIEVEMENT UNLOCKED: a banner slides down at the top of the screen for a few seconds."""

    SECONDS = 4.0

    def __init__(self, app: Any, ach: Any) -> None:
        from direct.gui.DirectGui import DirectFrame
        from direct.gui.OnscreenText import OnscreenText
        from panda3d.core import TextNode
        self.app = app
        self.time = 0.0
        self.done = False
        f = app.fonts
        self.root = app.aspect2d.attachNewNode("achievement-toast")
        self.root.setBin("gui-popup", 97)
        colour = COLOURS.get(ach.category, AMBER)
        DirectFrame(frameColor=(0.02, 0.0, 0.0, 0.95), frameSize=(-0.62, 0.62, -0.08, 0.08), parent=self.root)
        DirectFrame(frameColor=colour, frameSize=(-0.62, 0.62, 0.074, 0.08), parent=self.root)
        _hexagon(self.root, -0.53, 0.0, 0.05, colour, True)
        _tick(self.root, -0.53, 0.0, 0.026)
        OnscreenText(text="ACHIEVEMENT UNLOCKED", pos=(-0.44, 0.022), scale=0.034, fg=colour, font=f.title,
                     align=TextNode.ALeft, parent=self.root)
        OnscreenText(text=ach.title.upper(), pos=(-0.44, -0.040), scale=0.048, fg=WHITE, font=f.title,
                     align=TextNode.ALeft, parent=self.root)
        self.update(0.0)

    def update(self, dt: float) -> bool:
        if self.done:
            return False
        self.time += dt
        t = self.time
        k = min(1.0, t / 0.35)
        out = max(0.0, (t - (self.SECONDS - 0.4)) / 0.4)
        y = 1.12 - 0.22 * (1 - (1 - k) ** 3) + 0.22 * out
        self.root.setPos(0, 0, y)
        if t >= self.SECONDS:
            self.destroy()
            return False
        return True

    def destroy(self) -> None:
        if not self.done:
            self.done = True
            self.root.removeNode()
