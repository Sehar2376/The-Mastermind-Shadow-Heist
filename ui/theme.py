"""Red-and-black visual theme for the Panda3D window: colours, fonts and the generated artwork in assets/ui.

Everything here is optional. A missing font or image falls back to Panda3D's built-in font or a plain colour, so
the window never fails because of artwork. Only the Panda3D front end imports this module.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

ASSETS = Path(__file__).resolve().parents[1] / "assets"
UI_DIR = ASSETS / "ui"
FONT_DIR = ASSETS / "fonts"

# palette (r, g, b, a)
BLACK = (0.02, 0.0, 0.0, 1.0)
PANEL = (0.03, 0.0, 0.01, 0.90)
PANEL_EDGE = (0.62, 0.04, 0.05, 1.0)
RED = (0.86, 0.08, 0.08, 1.0)
WHITE = (0.94, 0.92, 0.90, 1.0)
GREY = (0.62, 0.58, 0.58, 1.0)
GREEN = (0.35, 0.85, 0.45, 1.0)
AMBER = (0.95, 0.72, 0.25, 1.0)
TEXT = (0.97, 0.95, 0.93, 1.0)        # body text: near-white on the dark panels (contrast about 15:1)
RED_TEXT = (1.0, 0.42, 0.40, 1.0)     # red that stays readable on black (contrast about 6:1)
GREY_TEXT = (0.80, 0.77, 0.76, 1.0)
# 19 Dec 2026: Developer Mode has its own cold "console" colours, so it never looks like the player's game
DEV = (0.30, 0.86, 0.82, 1.0)          # teal accent (titles, edges, the frame around the screen)
DEV_DIM = (0.10, 0.36, 0.36, 1.0)
DEV_PANEL = (0.01, 0.05, 0.06, 0.90)

TITLE = "MASTERMIND: SHADOW HEIST"

# who appears in story lines -> portrait id (assets/ui/portraits/<id>.png). Portrait update (Dec 2026): Noah and the
# female scientist, Dr. Nadia Rourke, now have static portraits rendered from uploaded models (no 3D model in game).
PORTRAITS = {"emma": "emma", "ryan": "ryan", "sophia": "sophia", "daniel": "daniel", "leah": "anna", "ines": "anna",
             "anna": "anna", "hale": "hale", "mercer": "mercer", "noah": "noah", "rourke": "rourke"}
# The Professor stays a silhouette ("VOICE ON THE RADIO") until his reveal in the Level 3.3 outro, "The Professor
# Arrives" (Story V4).
PROFESSOR_NAMES = ("professor", "voss")
REVEAL_SCENE_TITLES = ("The Professor Arrives",)
RADIO_LABEL = "VOICE ON THE RADIO"


def speaker_card(speaker: str, professor_revealed: bool = False) -> tuple[Path | None, str] | None:
    """(portrait image, name label) for a speaker such as 'Professor (radio)' or 'Daniel (to Sophia)', or None
    when nobody should be pictured (narration)."""
    key = speaker.split("(")[0].strip().lower()
    if key.startswith("the "):
        key = key[4:]
    if not key or key == "narrator":
        return None
    portraits = UI_DIR / "portraits"
    if key.split(" ")[0] in PROFESSOR_NAMES:
        if professor_revealed:
            return portraits / "professor.png", "PROFESSOR VOSS" if key.startswith("voss") else "THE PROFESSOR"
        return portraits / "silhouette_radio.png", RADIO_LABEL
    if key in ("dr. rourke", "rourke", "dr rourke"):
        face = portraits / "rourke.png"
        return (face if face.is_file() else portraits / "silhouette_rourke.png"), "DR. NADIA ROURKE"
    pid = PORTRAITS.get(key) or PORTRAITS.get(key.split(" ")[0])
    if pid is None:
        return None
    path = portraits / f"{pid}.png"
    return (path if path.is_file() else None), speaker.split("(")[0].strip().upper()


def portrait_for(speaker: str, professor_revealed: bool = False) -> Path | None:
    """The portrait image for a speaker (a silhouette for the hidden Professor), or None."""
    card = speaker_card(speaker, professor_revealed)
    return card[0] if card else None


_RULE = re.compile(r"^[\s=\-+|~*_#.:!]*$")
_BOX_TITLE = re.compile(r"^\s*\+?[=*!~#\-]*\[\s*(.+?)\s*\][=*!~#\-]*(.*)$")
_FOOTER = re.compile(r"(press enter|type a number|type quit|\|\s*quit\s*$|^\s*quit\s*$|type 'help')", re.IGNORECASE)


def clean_screen(text: str) -> list[str]:
    """Turn a text-game screen into readable lines for the window: drop ASCII rules and box borders, keep box
    titles as plain words, drop the keyboard footer ('Press Enter to continue | quit') that buttons replace.
    No content line is removed."""
    out: list[str] = []
    for raw in text.split("\n"):
        line = raw.rstrip()
        box = _BOX_TITLE.match(line)
        if box and re.search(r"[=*!~#\-]{3,}", line):
            rest = line[line.index("]") + 1:].strip("=*!~#- +")
            out.append((box.group(1).strip() + ("   " + rest.strip() if rest.strip() else "")))
            continue
        if _RULE.match(line) and line.strip():
            continue
        if _FOOTER.search(line):
            continue
        if line.strip()[:1] in ("|", "!"):
            line = " " + line.strip()[1:].replace("|", " ").strip()
        if not line.strip() and out and not out[-1].strip():
            continue
        out.append(line)
    while out and not out[0].strip():
        out.pop(0)
    while out and not out[-1].strip():
        out.pop()
    return out


class Fonts:
    """The OFL fonts in assets/fonts: Anton for titles, Source Sans 3 for text, Anonymous Pro for tables."""

    def __init__(self, loader: Any) -> None:
        self.title = self._load(loader, "Anton-Regular.ttf")
        # Phase 2: bold everywhere. SourceSans3.ttf is a variable font whose default weight is 200 (extra light), which
        # is what Panda3D drew; the static weight-700 files (made from it with fontTools) read clearly on dark screens
        self.text = self._load(loader, "SourceSans3-Bold.ttf") or self._load(loader, "SourceSans3.ttf")
        self.italic = self._load(loader, "SourceSans3-BoldItalic.ttf") or self._load(loader, "SourceSans3-Italic.ttf") \
            or self.text
        self.body = self._load(loader, "AnonymousPro-Bold.ttf") or self._load(loader, "AnonymousPro-Regular.ttf")  # monospace: tables and maps keep their columns
        self.bold = self._load(loader, "AnonymousPro-Bold.ttf") or self.body
        if self.text is None:
            self.text = self.body

    @staticmethod
    def _load(loader: Any, name: str) -> Any:
        from panda3d.core import Filename, SamplerState
        path = FONT_DIR / name
        if not path.is_file():
            return None
        try:
            font = loader.loadFont(Filename.fromOsSpecific(str(path)).getFullpath())
            try:  # sharp text: glyphs rendered large and mip-mapped, so they stay crisp when drawn smaller
                font.setPixelsPerUnit(96)
                font.setPageSize(1024, 1024)
            except AssertionError:  # fonts are cached between windows; settings only allowed before first use
                pass
            font.setMinfilter(SamplerState.FT_linear_mipmap_linear)
            font.setMagfilter(SamplerState.FT_linear)
            font.setAnisotropicDegree(4)
            return font
        except Exception:  # noqa: BLE001 - a broken font file must not stop the game
            return None


def load_texture(loader: Any, name: str) -> Any:
    """A texture from assets/ui, or None."""
    from panda3d.core import Filename
    path = UI_DIR / name
    if not path.is_file():
        return None
    try:
        return loader.loadTexture(Filename.fromOsSpecific(str(path)))
    except Exception:  # noqa: BLE001
        return None
