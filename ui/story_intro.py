"""Phase 2: the story introduction (about one minute), shown to a new player before the gameplay tutorial.

Ten slides, one at a time, each on a full black screen: it fades in from black, holds while the narrator speaks, and
fades back to black before the next one (nothing shows through from behind). Slides are one of:
  video     one of the story clips (assets/video), slowly pushing in, darkened, with the title on a black box
  image     a picture (the level 1.1 briefing art), slowly pushing in
  portrait  a character's portrait on black, with name and role
  title     the game's title card
The words spoken are shown as subtitles, cut into short parts and timed to the voice. No spoilers: the Professor is
only "the voice on the radio". The script is data/story_intro.json.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from ui import theme

SCRIPT = Path(__file__).resolve().parents[1] / "data" / "story_intro.json"
WHITE = (0.97, 0.95, 0.93, 1)
RED = (0.85, 0.10, 0.10, 1)
AMBER = (1.0, 0.70, 0.20, 1)
FADE_IN, FADE_OUT = 0.35, 0.40


def load_slides(path: Path = SCRIPT) -> list[dict]:
    return json.loads(path.read_text(encoding="utf-8"))["slides"]


class IntroSlide:
    """One slide's picture and words, on its own black root (above the game, below the subtitles)."""

    def __init__(self, app: Any, slide: dict, parent: Any) -> None:
        from direct.gui.DirectGui import DirectFrame
        from direct.gui.OnscreenText import OnscreenText
        from panda3d.core import CardMaker, Filename, TextNode, TransparencyAttrib
        self.app = app
        self.time = 0.0
        self.tex = None
        a = app.aspect
        f = app.fonts
        self.root = parent.attachNewNode("intro-slide")
        self.root.setTransparency(TransparencyAttrib.MAlpha)
        DirectFrame(frameColor=(0, 0, 0, 1), frameSize=(-a - 0.1, a + 0.1, -1.1, 1.1), parent=self.root)
        self.picture = None
        kind, asset = slide.get("kind"), slide.get("asset", "")
        if kind in ("video", "image"):
            tex = None
            try:
                if kind == "video":
                    from ui.video_backdrop import CLIPS, VIDEO_DIR
                    tex = app.loader.loadTexture(Filename.fromOsSpecific(str(VIDEO_DIR / CLIPS.get(asset, ""))))
                    tex.setLoop(True)
                    tex.play()
                    self.tex = tex
                else:
                    tex = theme.load_texture(app.loader, asset)
            except Exception:  # noqa: BLE001 - no picture: the slide is words on black
                tex = None
            if tex is not None:
                cm = CardMaker("intro-picture")
                cm.setFrame(-a, a, -1, 1)
                try:
                    cm.setUvRange(tex)
                except Exception:  # noqa: BLE001
                    pass
                self.picture = self.root.attachNewNode(cm.generate())
                self.picture.setTexture(tex)
                self.picture.setColorScale(0.55, 0.55, 0.55, 1)
            from ui.video_backdrop import WATERMARKS
            # 8 Dec 2026: on a clip with a watermark the title box sits over the mark (centre of the picture) and is
            # almost opaque, so the mark does not show through; elsewhere it stays near the top, as before.
            covers = kind == "video" and asset in WATERMARKS
            low, high, alpha = (-0.27, 0.27, 0.95) if covers else (0.10, 0.52, 0.78)
            box = DirectFrame(frameColor=(0, 0, 0, alpha), frameSize=(-1.05, 1.05, low, high), parent=self.root)
            DirectFrame(frameColor=RED, frameSize=(-1.05, 1.05, high - 0.006, high), parent=box)
            OnscreenText(text=slide["kicker"], pos=(0, high - 0.10), scale=0.048, fg=AMBER, font=f.title,
                         align=TextNode.ACenter, parent=self.root)
            size = min(0.13, 1.9 / max(1, len(slide["title"]) * 0.50))
            OnscreenText(text=slide["title"], pos=(0, high - 0.31), scale=size, fg=WHITE, font=f.title,
                         align=TextNode.ACenter, parent=self.root, shadow=(0.4, 0, 0, 1))
        elif kind == "portrait":
            tex = theme.load_texture(app.loader, asset)
            if tex is not None:
                from direct.gui.OnscreenImage import OnscreenImage
                DirectFrame(frameColor=RED, frameSize=(-1.27, -0.33, -0.43, 0.51), parent=self.root)
                img = OnscreenImage(image=tex, pos=(-0.80, 0, 0.04), scale=(0.45, 1, 0.45), parent=self.root)
                img.setTransparency(TransparencyAttrib.MAlpha)
                self.picture = img
            OnscreenText(text=slide["kicker"], pos=(-0.20, 0.22), scale=0.050, fg=AMBER, font=f.title,
                         align=TextNode.ALeft, parent=self.root)
            size = min(0.12, 1.55 / max(1, len(slide["title"]) * 0.50))
            OnscreenText(text=slide["title"], pos=(-0.20, 0.05), scale=size, fg=WHITE, font=f.title,
                         align=TextNode.ALeft, parent=self.root, shadow=(0.4, 0, 0, 1))
            DirectFrame(frameColor=RED, frameSize=(-0.20, 1.15, 0.0, 0.008), parent=self.root)
        else:  # the title card
            size = min(0.16, 2.6 / max(1, len(slide["title"]) * 0.50))
            OnscreenText(text=slide["title"], pos=(0, 0.10), scale=size, fg=WHITE, font=f.title,
                         align=TextNode.ACenter, parent=self.root, shadow=(0.45, 0, 0, 1))
            DirectFrame(frameColor=RED, frameSize=(-1.0, 1.0, 0.03, 0.04), parent=self.root)
            OnscreenText(text=slide["kicker"], pos=(0, -0.08), scale=0.060, fg=(0.95, 0.25, 0.22, 1), font=f.title,
                         align=TextNode.ACenter, parent=self.root)
        # explicit drawing order inside the slide (equal orders may be drawn in any order): the black ground first,
        # then the picture, then the boxes and words on top
        for child in self.root.getChildren():
            child.setBin("gui-popup", 92 if child is self.root.getChild(0) else (93 if child == self.picture else 94))
        for child in self.root.getChildren():
            if child.getName().startswith("DirectFrame") and child is not self.root.getChild(0):
                for sub in child.getChildren():
                    sub.setBin("gui-popup", 94)
        self.root.setAlphaScale(0.0)

    def update(self, dt: float, alpha: float) -> None:
        self.time += dt
        self.root.setAlphaScale(alpha)
        if self.picture is not None:
            self._push_in()

    def _push_in(self) -> None:
        """A slow push in (the picture grows a little while the slide is on screen)."""
        base = getattr(self, "_base_scale", None)
        if base is None:
            base = self._base_scale = self.picture.getScale()
        k = 1.0 + 0.010 * self.time
        self.picture.setScale(base[0] * k, base[1], base[2] * k)

    def destroy(self) -> None:
        if self.tex is not None:
            try:
                self.tex.stop()
            except Exception:  # noqa: BLE001
                pass
        self.root.removeNode()
