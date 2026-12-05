"""Graphical puzzle interfaces (Phase 4).

Each interface is a control panel for one puzzle kind. Pressing its controls only builds the SAME answer text the
player could type (for example "red:a blue:b" or "alpha=1 beta=7"); the answer still goes through the puzzle's own
`submit` exactly as a typed answer does. Answers, clues, scoring, attempts and progression are therefore unchanged.

The models below hold no Panda3D code, so they are tested headless. `build_widgets` draws a model with DirectGui.
`plan(solution)` returns the control presses that build a given answer; the Auto-Play demo and the tests use it.
"""

from __future__ import annotations

from typing import Any

from puzzles.cipher import caesar
from puzzles.gears import apply_clicks

KIND_TITLES = {"keypad": "KEYPAD", "password": "PASSWORD TERMINAL", "wires": "WIRE BOARD", "symbols": "SYMBOL TILES",
               "chemicals": "MIXING STATION", "gears": "GEAR DIALS", "ordering": "ORDER CARDS",
               "cipher": "CIPHER WHEEL"}


class Interface:
    kind = ""

    def __init__(self, puzzle: Any) -> None:
        self.puzzle_id = puzzle.puzzle_id
        self.version = 0

    def answer(self) -> str:
        raise NotImplementedError

    def press(self, action: str, *args: Any) -> None:
        getattr(self, "do_" + action)(*args)
        self.version += 1

    def plan(self, solution: str) -> list[tuple]:
        raise NotImplementedError


class _Sequence(Interface):
    """Press items in order (keypad digits, symbol tiles, order cards)."""

    joiner = " "
    unique = False

    def __init__(self, puzzle: Any, options: tuple[str, ...], length: int) -> None:
        super().__init__(puzzle)
        self.options = tuple(options)
        self.length = length
        self.chosen: list[str] = []

    def do_add(self, item: str) -> None:
        if item in self.options and len(self.chosen) < self.length and not (self.unique and item in self.chosen):
            self.chosen.append(item)

    def do_back(self) -> None:
        if self.chosen:
            self.chosen.pop()

    def do_clear(self) -> None:
        self.chosen = []

    def answer(self) -> str:
        return self.joiner.join(self.chosen)

    def plan(self, solution: str) -> list[tuple]:
        parts = list(solution) if self.joiner == "" else solution.split()
        return [("clear",)] + [("add", p) for p in parts]


class KeypadInterface(_Sequence):
    kind = "keypad"
    joiner = ""

    def __init__(self, puzzle: Any) -> None:
        super().__init__(puzzle, tuple("1234567890"), puzzle.length)


class SymbolsInterface(_Sequence):
    kind = "symbols"

    def __init__(self, puzzle: Any) -> None:
        super().__init__(puzzle, puzzle.panel, puzzle.length)


class OrderingInterface(_Sequence):
    kind = "ordering"
    unique = True

    def __init__(self, puzzle: Any) -> None:
        super().__init__(puzzle, puzzle.items, len(puzzle.items))


class PasswordInterface(Interface):
    """A styled terminal: the password is typed with the keyboard into the answer box (letters are never shown
    as buttons, so nothing about the password is given away)."""

    kind = "password"

    def __init__(self, puzzle: Any) -> None:
        super().__init__(puzzle)
        self.length = puzzle.length
        self.text = ""

    def do_type(self, text: str) -> None:
        self.text = text[:40]

    def do_clear(self) -> None:
        self.text = ""

    def answer(self) -> str:
        return self.text

    def plan(self, solution: str) -> list[tuple]:
        return [("clear",)] + [("type", solution[:i]) for i in range(1, len(solution) + 1)]


class WiresInterface(Interface):
    kind = "wires"

    def __init__(self, puzzle: Any) -> None:
        super().__init__(puzzle)
        self.wires = tuple(puzzle.wires)
        self.terminals = tuple(puzzle.terminals)
        self.links: dict[str, str] = {}
        self.selected: str | None = None

    def do_pick(self, wire: str) -> None:
        if wire in self.wires:
            self.selected = wire

    def do_plug(self, terminal: str) -> None:
        if self.selected is None or terminal not in self.terminals:
            return
        for w, t in list(self.links.items()):  # a terminal takes one wire
            if t == terminal:
                del self.links[w]
        self.links[self.selected] = terminal
        self.selected = None

    def do_clear(self) -> None:
        self.links, self.selected = {}, None

    def answer(self) -> str:
        return " ".join(f"{w}:{self.links[w]}" for w in self.wires if w in self.links)

    def plan(self, solution: str) -> list[tuple]:
        steps: list[tuple] = [("clear",)]
        for pair in solution.split():
            wire, _, terminal = pair.partition(":")
            steps += [("pick", wire), ("plug", terminal)]
        return steps


class ChemicalsInterface(Interface):
    kind = "chemicals"

    def __init__(self, puzzle: Any) -> None:
        super().__init__(puzzle)
        self.shelf = tuple(puzzle.shelf)
        self.amounts = {name: 0 for name in self.shelf}

    def do_more(self, name: str) -> None:
        if name in self.amounts:
            self.amounts[name] = min(9, self.amounts[name] + 1)

    def do_less(self, name: str) -> None:
        if name in self.amounts:
            self.amounts[name] = max(0, self.amounts[name] - 1)

    def do_clear(self) -> None:
        self.amounts = {name: 0 for name in self.shelf}

    def answer(self) -> str:
        return " ".join(f"{n}={a}" for n, a in self.amounts.items() if a > 0)

    def plan(self, solution: str) -> list[tuple]:
        steps: list[tuple] = [("clear",)]
        for pair in solution.split():
            name, _, amount = pair.partition("=")
            steps += [("more", name)] * int(amount)
        return steps


class GearsInterface(Interface):
    kind = "gears"

    def __init__(self, puzzle: Any) -> None:
        super().__init__(puzzle)
        self.start = list(puzzle.start_state)
        self.positions = puzzle.positions
        self.clicks = [0] * len(self.start)

    def do_turn(self, gear: int) -> None:
        self.clicks[gear] = (self.clicks[gear] + 1) % self.positions

    def do_clear(self) -> None:
        self.clicks = [0] * len(self.start)

    def dials(self) -> list[int]:
        return apply_clicks(self.start, self.clicks, self.positions)

    def answer(self) -> str:
        return " ".join(str(c) for c in self.clicks)

    def plan(self, solution: str) -> list[tuple]:
        steps: list[tuple] = [("clear",)]
        for gear, count in enumerate(solution.split()):
            steps += [("turn", gear)] * int(count)
        return steps


class CipherInterface(Interface):
    kind = "cipher"

    def __init__(self, puzzle: Any) -> None:
        super().__init__(puzzle)
        self.ciphertext = puzzle.ciphertext
        self.shift = 0
        self.used = ""

    def decoded(self) -> str:
        return caesar(self.ciphertext, -self.shift)

    def do_turn(self, step: int) -> None:
        self.shift = (self.shift + step) % 26

    def do_use(self) -> None:
        self.used = self.decoded()

    def do_clear(self) -> None:
        self.shift, self.used = 0, ""

    def answer(self) -> str:
        return self.used

    def plan(self, solution: str) -> list[tuple]:
        for shift in range(26):
            if caesar(self.ciphertext, -shift) == solution:
                return [("clear",)] + [("turn", 1)] * shift + [("use",)]
        return [("clear",)]


_CLASSES = {c.kind: c for c in (KeypadInterface, SymbolsInterface, OrderingInterface, PasswordInterface,
                                WiresInterface, ChemicalsInterface, GearsInterface, CipherInterface)}


def interface_for(puzzle: Any) -> Interface | None:
    cls = _CLASSES.get(getattr(puzzle, "kind", ""))
    return cls(puzzle) if cls is not None else None


# ----- widgets ---------------------------------------------------------------------------------------------------
WIRE_COLOURS = {"red": (0.85, 0.12, 0.10, 1), "blue": (0.20, 0.40, 0.95, 1), "green": (0.20, 0.75, 0.30, 1),
                "yellow": (0.95, 0.85, 0.20, 1), "white": (0.92, 0.92, 0.92, 1), "black": (0.15, 0.15, 0.15, 1)}


def build_widgets(app: Any, model: Interface, left: float, right: float, top: float, bottom: float,
                  on_change: Any) -> list:
    """Draw `model` inside the box; every control calls model.press(...) then on_change(). Returns the widgets."""
    from direct.gui import DirectGuiGlobals as DGG
    from direct.gui.DirectGui import DirectButton, DirectFrame, DirectLabel
    from panda3d.core import LineSegs, TextNode

    from ui import theme

    out: list = []
    btn_colours = ((0.20, 0.01, 0.02, 0.95), (0.62, 0.05, 0.06, 1), (0.36, 0.02, 0.03, 1), (0.12, 0.10, 0.10, 0.6))
    frame = DirectFrame(frameColor=(0.05, 0.03, 0.03, 0.92), frameSize=(left, right, bottom, top),
                        parent=app.aspect2d)
    out.append(frame)
    terminal_style = model.kind in ("password", "cipher")
    if terminal_style:
        frame["frameColor"] = (0.01, 0.06, 0.03, 0.95)

    def label(text: str, x: float, y: float, scale: float = 0.045, fg=theme.TEXT, align=TextNode.ALeft,
              font=None) -> DirectLabel:
        lab = DirectLabel(text=text, text_scale=scale, text_fg=fg, text_align=align, frameColor=(0, 0, 0, 0),
                          pos=(x, 0, y), parent=frame, text_font=font or app.fonts.text)
        out.append(lab)
        return lab

    def button(text: str, x: float, y: float, w: float, h: float, action: tuple, colour=None,
               scale: float = 0.042, fg=theme.WHITE) -> DirectButton:
        def run(*_args: Any) -> None:
            model.press(*action)
            on_change()
        b = DirectButton(text=text, text_scale=scale, text_fg=fg, text_font=app.fonts.text,
                         frameSize=(0, w, -h / 2, h / 2), text_pos=(w / 2, -scale * 0.35),
                         frameColor=btn_colours if colour is None else (colour, colour, colour, colour),
                         relief=DGG.FLAT, pos=(x, 0, y), command=run, parent=frame,
                         clickSound=getattr(app, "_click", None), rolloverSound=getattr(app, "_hover", None))
        out.append(b)
        return b

    title = KIND_TITLES.get(model.kind, model.kind.upper())
    label(f"CONTROL PANEL: {title}", left + 0.04, top - 0.07, 0.048, theme.RED_TEXT, font=app.fonts.title)
    label("Controls fill the answer box. Press SUBMIT ANSWER to try it.", left + 0.04, top - 0.13, 0.034,
          theme.GREY_TEXT)
    x0, y0 = left + 0.06, top - 0.24
    width = right - left - 0.12
    kind = model.kind

    if kind == "keypad":
        slots = " ".join((model.chosen[i] if i < len(model.chosen) else "_") for i in range(model.length))
        label(slots, x0, y0 - 0.02, 0.085, theme.AMBER, font=app.fonts.title)
        keys = ["1", "2", "3", "4", "5", "6", "7", "8", "9", "0"]
        for k, d in enumerate(keys):
            col, row = (k % 5), (k // 5)
            button(d, x0 + col * 0.19, y0 - 0.16 - row * 0.15, 0.16, 0.12, ("add", d), scale=0.06)
        button("BACK", x0 + 5 * 0.19 + 0.05, y0 - 0.16, 0.30, 0.12, ("back",))
        button("CLEAR", x0 + 5 * 0.19 + 0.05, y0 - 0.31, 0.30, 0.12, ("clear",))
    elif kind == "password":
        typed = model.text
        slots = "".join(typed[i] if i < len(typed) else "_" for i in range(max(model.length, len(typed))))
        label("SECURE TERMINAL  //  ACCESS KEY REQUIRED", x0, y0, 0.04, theme.GREEN, font=app.fonts.body)
        label("> " + slots.upper(), x0, y0 - 0.12, 0.07, theme.GREEN, font=app.fonts.body)
        label(f"{len(typed)} of {model.length} characters. Type with the keyboard in the answer box.",
              x0, y0 - 0.22, 0.036, theme.GREY_TEXT)
        button("CLEAR", x0, y0 - 0.34, 0.30, 0.10, ("clear",))
    elif kind in ("symbols", "ordering"):
        n = len(model.options)
        per = max(1, min(n, int(width // 0.30)))
        bw = min(0.36, (width - 0.02 * per) / per)
        slots = "   ".join((model.chosen[i].upper() if i < len(model.chosen) else "____") for i in range(model.length))
        label(slots, x0, y0 - 0.02, 0.05, theme.AMBER)
        for k, item in enumerate(model.options):
            used = kind == "ordering" and item in model.chosen
            button(item.upper(), x0 + (k % per) * (bw + 0.02), y0 - 0.15 - (k // per) * 0.14, bw, 0.11,
                   ("add", item), colour=(0.12, 0.10, 0.10, 0.8) if used else None, scale=0.045)
        rows = (n - 1) // per + 1
        yb = y0 - 0.15 - rows * 0.14
        button("BACK", x0, yb, 0.26, 0.10, ("back",))
        button("CLEAR", x0 + 0.30, yb, 0.26, 0.10, ("clear",))
    elif kind == "wires":
        n = len(model.wires)
        gap = min(0.10, (top - bottom - 0.40) / max(1, n))
        lx, rx = x0, x0 + width - 0.30
        seg = LineSegs()
        seg.setThickness(4)
        for k, wire in enumerate(model.wires):
            y = y0 - 0.02 - k * gap
            col = WIRE_COLOURS.get(wire, (0.6, 0.6, 0.6, 1))
            mark = ">" if model.selected == wire else ""
            button(f"{mark}{wire.upper()}", lx, y, 0.30, gap * 0.85, ("pick", wire),
                   colour=col, fg=(0, 0, 0, 1) if wire in ("white", "yellow") else theme.WHITE, scale=0.036)
            if wire in model.links:
                t = model.terminals.index(model.links[wire])
                seg.setColor(*col)
                seg.moveTo(lx + 0.30, 0, y)
                seg.drawTo(rx, 0, y0 - 0.02 - t * gap)
        for k, term in enumerate(model.terminals):
            button(term.upper(), rx, y0 - 0.02 - k * gap, 0.30, gap * 0.85, ("plug", term), scale=0.036)
        frame.attachNewNode(seg.create())
        button("CLEAR", x0, y0 - 0.02 - n * gap - 0.04, 0.26, 0.09, ("clear",))
        label("Click a wire, then a terminal.", x0 + 0.32, y0 - 0.02 - n * gap - 0.05, 0.034, theme.GREY_TEXT)
    elif kind == "chemicals":
        n = len(model.shelf)
        cw = min(0.42, width / max(1, n))
        for k, name in enumerate(model.shelf):
            x = x0 + k * cw
            amount = model.amounts[name]
            label(name.upper(), x + 0.02, y0, 0.042, theme.WHITE)
            bar = DirectFrame(frameColor=(0.15, 0.55, 0.75, 0.9), frameSize=(0, 0.08, 0, 0.03 * amount + 0.001),
                              pos=(x + 0.04, 0, y0 - 0.38), parent=frame)
            out.append(bar)
            label(str(amount), x + 0.16, y0 - 0.20, 0.07, theme.AMBER, font=app.fonts.title)
            button("+", x + 0.02, y0 - 0.45, 0.13, 0.09, ("more", name), scale=0.06)
            button("-", x + 0.17, y0 - 0.45, 0.13, 0.09, ("less", name), scale=0.06)
        button("EMPTY", x0 + n * cw + 0.02, y0 - 0.45, 0.26, 0.09, ("clear",))
    elif kind == "gears":
        dials = model.dials()
        for k, dial in enumerate(dials):
            x = x0 + k * 0.40
            label(f"GEAR {k + 1}", x, y0, 0.04, theme.WHITE)
            label(f"( {dial} )", x, y0 - 0.14, 0.08, theme.GREEN if dial == 0 else theme.AMBER, font=app.fonts.title)
            label(f"clicks: {model.clicks[k]}", x, y0 - 0.24, 0.038, theme.GREY_TEXT)
            button("TURN", x, y0 - 0.34, 0.30, 0.10, ("turn", k))
        done = "ALL DIALS AT 0" if not any(dials) else f"dials: {' '.join(str(d) for d in dials)}  (goal: all 0)"
        label(done, x0, y0 - 0.48, 0.04, theme.GREEN if not any(dials) else theme.GREY_TEXT)
        button("RESET", x0 + len(dials) * 0.40, y0 - 0.34, 0.26, 0.10, ("clear",))
    elif kind == "cipher":
        label("CIPHER  > " + model.ciphertext.upper(), x0, y0, 0.05, theme.GREEN, font=app.fonts.body)
        label(f"SHIFT BACK  {model.shift:2d}", x0, y0 - 0.12, 0.05, theme.AMBER, font=app.fonts.body)
        label("PLAIN   > " + model.decoded().upper(), x0, y0 - 0.24, 0.05, theme.GREEN, font=app.fonts.body)
        button("<", x0 + 0.62, y0 - 0.11, 0.12, 0.09, ("turn", -1), scale=0.06)
        button(">", x0 + 0.76, y0 - 0.11, 0.12, 0.09, ("turn", 1), scale=0.06)
        button("USE THIS TEXT", x0, y0 - 0.38, 0.42, 0.10, ("use",))
        button("RESET", x0 + 0.46, y0 - 0.38, 0.26, 0.10, ("clear",))
    return out
