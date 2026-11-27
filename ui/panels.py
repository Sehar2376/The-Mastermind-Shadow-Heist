"""The visual language of the text screen: one look for each kind of message, so the player can tell them apart at a glance.

Every panel is a titled block whose lines start with its own RAIL character (plain ASCII, so any terminal shows it):

    STORY / CINEMATIC     +==[ STORY ]===       rail  |      narration and dialogue in the present
    MEMORY (flashback)    +~~[ MEMORY ]~~~      rail  :      a character's memory, with a clear way in and out
    DOCUMENT / FILE       +--[ FILE ]---        rail  |  and a CONFIDENTIAL stamp: records, notes, the syndrome file
    OBJECTIVES            +==[ OBJECTIVES ]     rail  #      main objective, steps, progress bar, bonus goals
    WARNING / DANGER      +!![ WARNING ]!!      rail  !  and the icon /!\\
    PUZZLE                +**[ PUZZLE ]**       rail  *      the dedicated puzzle screen
    CONTROLS              [ CONTROLS ] one short line, shown only where it matters, never inside story panels

On a real terminal each role also gets its own colour (not everything is red: only warnings are). Colour is OFF unless a
front end switches it on (`theme.enabled = True`), so tests and piped output stay plain text.
Placeholder portraits (`portrait_tag`) are plain initials in brackets; a graphical front end replaces them with artwork.
"""

from __future__ import annotations

import textwrap

import settings

# role -> (ANSI colour code). Only "warning" is red.
_COLOURS = {"story": "37", "memory": "33", "document": "93", "objective": "92", "warning": "91", "puzzle": "96",
            "controls": "94", "title": "1;97", "dim": "90"}

RAILS = {"story": "|", "memory": ":", "document": "|", "objective": "#", "warning": "!", "puzzle": "*"}
_FILL = {"story": "=", "memory": "~", "document": "-", "objective": "=", "warning": "!", "puzzle": "*"}
ICONS = {"warning": "/!\\", "objective": "[>]", "document": "[#]", "puzzle": "[?]", "memory": "(~)", "story": "(*)", "controls": "[i]"}


class Theme:
    """Switches colour on or off."""

    def __init__(self, enabled: bool = False) -> None:
        self.enabled = enabled

    def paint(self, role: str, text: str) -> str:
        if not self.enabled or not text:
            return text
        return f"\033[{_COLOURS[role]}m{text}\033[0m"


theme = Theme(False)

# Placeholder portraits: initials only. Replace with artwork in a graphical front end (see assets/ASSETS.md).
_PORTRAITS = {"emma": "E.C", "ryan": "R.M", "sophia": "S.R", "daniel": "D.H", "professor": "RAD", "noah": "N.C",
              "rourke": "N.R", "voss": "A.V", "captain hale": "M.H", "leah": "L.M"}


def portrait_tag(name: str) -> str:
    """A bracketed placeholder portrait for a speaker, e.g. [E.C]. Unknown speakers get initials."""
    key = name.lower().replace("(radio)", "").replace("(phone)", "").replace("(message)", "").strip()
    first = key.split()[0] if key else ""
    if key in _PORTRAITS:
        return f"[{_PORTRAITS[key]}]"
    if first in _PORTRAITS:
        return f"[{_PORTRAITS[first]}]"
    initials = "".join(part[0] for part in key.split()[:2]).upper() or "?"
    return f"[{initials}]"


def wrap(text: str, width: int, indent: str = "", later: str | None = None) -> list[str]:
    return textwrap.wrap(text, width, initial_indent=indent, subsequent_indent=indent if later is None else later) or [""]


def header(role: str, title: str, tag: str = "", width: int = 0) -> str:
    """The top line of a panel:  +==[ TITLE ]=====....  TAG  (exactly the screen width, or `width` when indented)."""
    width = width or settings.TEXT_UI_WIDTH
    fill = _FILL[role]
    label = f"[ {title} ]"
    tag_part = f" {tag}" if tag else ""
    bar = fill * max(2, width - 2 - len(label) - len(tag_part) - 1)
    return theme.paint(role, f"+{fill}{label}{bar}{tag_part}")


def footer(role: str, text: str = "", width: int = 0) -> str:
    width = width or settings.TEXT_UI_WIDTH
    fill = _FILL[role]
    if not text:
        return theme.paint(role, "+" + fill * (width - 1))
    return theme.paint(role, f"+{fill} {text} " + fill * max(2, width - 5 - len(text)))


def rail(role: str, text: str = "") -> str:
    """One body line of a panel: the rail character, a space, then the text."""
    mark = theme.paint(role, RAILS[role])
    return f"{mark} {text}" if text else mark


def body(role: str, lines: list[str]) -> list[str]:
    return [rail(role, line) for line in lines]


def wrapped_rail(role: str, text: str, width: int | None = None, indent: str = "", later: str | None = None) -> list[str]:
    return body(role, wrap(text, (width or settings.TEXT_UI_WIDTH) - 4, indent, later))


def dialogue(role: str, who: str, text: str) -> list[str]:
    """A speaker label with a placeholder portrait, then the words on the rail under it."""
    label = f"{portrait_tag(who)} {who.upper()}"
    out = ["  " + theme.paint("title", label)]  # no rail on text lines: a sentence stays in one piece when it wraps
    out += wrap(f'"{text}"', settings.TEXT_UI_WIDTH - 4, "      ", "      ")
    return out


def stamp(text: str) -> str:
    return theme.paint("document", f"  *** {text} ***")


def progress_bar(done: int, total: int, cells: int = 12) -> str:
    filled = 0 if total <= 0 else round(cells * done / total)
    return f"[{'#' * filled}{'-' * (cells - filled)}] {done}/{total}"


def control_hint(*hints: str) -> str:
    """One quiet line of control hints, e.g.  [ CONTROLS ] 1-3 travel | undo | help ."""
    return theme.paint("controls", f"[ CONTROLS ] {' | '.join(hints)}")


def warning(text: str, title: str = "WARNING", width: int = 0) -> list[str]:
    """A warning block: its own border and icon, never styled like narration."""
    width = width or settings.TEXT_UI_WIDTH
    return [header("warning", f"{ICONS['warning']} {title}", width=width)] + [
        rail("warning", theme.paint("warning", line)) for line in wrap(text, width - 4)] + [footer("warning", width=width)]
