"""Phase 2: moving video backgrounds behind the story screens (Sehar's three clips in assets/video/).

The clip fills the window behind the GUI, darkened so the text box on top always reads clearly. One clip at a time,
looped, with a short fade when the clip changes. If a clip cannot be played (no video support), nothing is drawn and
the screen's normal picture background stays.

Note on the clips: "street" still carries a visible "iStock by Getty Images" watermark: an unlicensed preview copy,
supplied by the project owner for this university project, to be replaced by a licensed file before any release.
13 Dec 2026: "smoke", "ruins", "lab" and "office" were replaced by Sehar's new uploads (no watermark); their licence
terms are for the project owner to confirm.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

VIDEO_DIR = Path(__file__).resolve().parents[1] / "assets" / "video"
CLIPS = {"fire": "story_city_fire.mp4", "smoke": "story_city_smoke.mp4", "ruins": "story_ruins.mp4",
         # flashback clips supplied by Sehar (8 Dec 2026), shortened to 20 s, no sound
         "home": "flashback_home.mp4", "hospital": "flashback_hospital.mp4", "lab": "flashback_lab.mp4",
         "office": "flashback_office.mp4", "street": "flashback_street.mp4"}

# Which clip plays behind a scene, by the scene's title in the Story V4 files (the story itself is not changed).
SCENE_CLIPS = {
    "The Message": "hospital",          # Emma at her brother's bedside in the care home
    "The Kindest Voice": "hospital",    # the same care home corridor, the vending machine, the phone
    "The Wall": "street",               # Sector 6 after midnight: the Professor recruits Ryan
    "The Remembered": "street",         # Sector 6, the first week of the quarantine
    "LOG 311 - Dr. Rourke's Testimony": "lab",  # the doctor's recorded testimony
    "The Invoice": "office",            # the newsroom after midnight, four years earlier (Daniel)
    "The Month I Waited": "office",     # the newsroom again
    "Load-Bearing": "home",             # Leah's flat, a Sunday (Ryan)
    "If We Get Out": "home",            # the night before: dinner plans for after
}

# Where each clip's watermark is, as fractions of the picture (left, right, top, bottom; measured on the clips, with a
# small margin). A dark box in the style of the title boxes is drawn over it, so the mark does not show (8 Dec 2026).
# The fire clip has no watermark. The clips themselves are not cropped or changed.
# 13 Dec 2026: "smoke", "ruins", "lab" and "office" were replaced by clean clips from Sehar's uploads (no watermark, no
# box). Only "street" is still the watermarked preview copy and keeps its box until a clean street clip is supplied.
WATERMARKS = {name: (0.37, 0.63, 0.395, 0.605) for name in ("street",)}


def watermark_box(app: Any, parent: Any, name: str, half_width: float, text_scale_x: float = 1.0,
                  label: str = "MASTERMIND: SHADOW HEIST") -> Any:
    """Cover the watermark of clip `name` with a dark box (thin red rule on top, a small amber label), drawn on
    `parent`, whose picture spans x -half_width..half_width and z -1..1. Returns the box node, or None for a clip
    without a watermark. `text_scale_x` undoes a stretched parent (render2d) so the label keeps its shape."""
    mark = WATERMARKS.get(name)
    if mark is None:
        return None
    from direct.gui.DirectGui import DirectFrame
    from direct.gui.OnscreenText import OnscreenText
    from panda3d.core import TextNode
    from ui import theme
    left, right, top, bottom = mark
    x0, x1 = (2 * left - 1) * half_width, (2 * right - 1) * half_width
    z0, z1 = 1 - 2 * bottom, 1 - 2 * top
    box = DirectFrame(frameColor=(0, 0, 0, 0.94), frameSize=(x0, x1, z0, z1), parent=parent)
    DirectFrame(frameColor=theme.RED, frameSize=(x0, x1, z1 - 0.008, z1), parent=box)
    if label:
        holder = box.attachNewNode("watermark-label")
        holder.setPos((x0 + x1) / 2, 0, (z0 + z1) / 2 - 0.012)
        holder.setScale(text_scale_x, 1, 1)
        OnscreenText(text=label, pos=(0, 0), scale=0.036, fg=theme.AMBER, font=app.fonts.title,
                     align=TextNode.ACenter, parent=holder)
    box.setName("watermark-box")
    return box


def clip_for(mission: int | None, flashback: bool = False, ending: bool = False, title: str = "") -> str:
    """Which clip a story screen uses: a scene listed in SCENE_CLIPS its own clip; otherwise mission 1 the smoking
    city, mission 2 the city on fire, mission 3 and the ending the lone figure in the ruins; other flashbacks the
    ruins as well."""
    if title in SCENE_CLIPS:
        return SCENE_CLIPS[title]
    if ending or flashback:
        return "ruins"
    return {1: "smoke", 2: "fire", 3: "ruins"}.get(mission or 1, "smoke")


class VideoBackdrop:
    def __init__(self, app: Any, dim: float = 0.42) -> None:
        self.app = app
        self.dim = dim
        self.name: str | None = None
        self.card = None
        self.tex = None
        self._alpha = 0.0
        self._want = 0.0
        self.failed: set[str] = set()

    @property
    def showing(self) -> bool:
        return self.card is not None and self._want > 0

    def show(self, name: str) -> bool:
        """Play clip `name` behind the GUI (fades in). False if it cannot be played."""
        if name == self.name and self.card is not None:
            self._want = 1.0
            return True
        self._remove()
        path = VIDEO_DIR / CLIPS.get(name, "")
        if name in self.failed or not path.is_file():
            return False
        try:
            from panda3d.core import CardMaker, Filename, TransparencyAttrib
            tex = self.app.loader.loadTexture(Filename.fromOsSpecific(str(path)))
            if tex is None or not hasattr(tex, "setLoop"):
                raise RuntimeError("no movie support")
            tex.setLoop(True)
            tex.play()
            cm = CardMaker("story-video")
            cm.setFrameFullscreenQuad()
            try:
                cm.setUvRange(tex)
            except Exception:  # noqa: BLE001
                pass
            card = self.app.render2d.attachNewNode(cm.generate())
            card.setTexture(tex)
            card.setBin("background", 5)
            card.setDepthWrite(False)
            card.setDepthTest(False)
            card.setTransparency(TransparencyAttrib.MAlpha)
            card.setColorScale(self.dim, self.dim, self.dim, 0.0)
            # behind the story pages the mark lies under the story panel: a plain dark box, no label (a label would
            # show through the panel, under the story text)
            box = watermark_box(self.app, card, name, 1.0, text_scale_x=1.0 / max(0.1, self.app.aspect), label="")
            if box is not None:
                box.setColorScale(1 / self.dim, 1 / self.dim, 1 / self.dim, 1)  # the box is not darkened with the clip
                box.setBin("background", 6)
                for node in box.findAllMatches("**"):
                    node.setBin("background", 6)
        except Exception:  # noqa: BLE001 - a missing codec must never stop the game
            self.failed.add(name)
            return False
        self.card, self.tex, self.name = card, tex, name
        self._alpha, self._want = 0.0, 1.0
        return True

    def hide(self) -> None:
        self._want = 0.0
        if self._alpha <= 0.0:
            self._remove()

    def update(self, dt: float) -> None:
        if self.card is None:
            return
        step = dt * 2.0
        self._alpha = min(self._want, self._alpha + step) if self._alpha < self._want else max(self._want, self._alpha - step)
        self.card.setColorScale(self.dim, self.dim, self.dim, self._alpha)
        if self._alpha <= 0.0 and self._want <= 0.0:
            self._remove()

    def _remove(self) -> None:
        if self.tex is not None:
            try:
                self.tex.stop()
            except Exception:  # noqa: BLE001
                pass
        if self.card is not None:
            self.card.removeNode()
        self.card, self.tex, self.name = None, None, None
        self._alpha = 0.0
