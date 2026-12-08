"""Phase 2: moving video backgrounds behind the story screens (Sehar's three clips in assets/video/).

The clip fills the window behind the GUI, darkened so the text box on top always reads clearly. One clip at a time,
looped, with a short fade when the clip changes. If a clip cannot be played (no video support), nothing is drawn and
the screen's normal picture background stays.

Note on the clips: two of them carry a visible "iStock by Getty Images" watermark: they are unlicensed preview copies,
supplied by the project owner for this university project, and must be replaced by licensed files before any release.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

VIDEO_DIR = Path(__file__).resolve().parents[1] / "assets" / "video"
CLIPS = {"fire": "story_city_fire.mp4", "smoke": "story_city_smoke.mp4", "ruins": "story_ruins.mp4"}


def clip_for(mission: int | None, flashback: bool = False, ending: bool = False) -> str:
    """Which clip a story screen uses: mission 1 the smoking city, mission 2 the city on fire, mission 3 and the
    ending the lone figure in the ruins; memories (flashbacks) the ruins as well."""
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
