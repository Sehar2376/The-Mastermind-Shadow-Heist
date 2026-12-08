"""Developer screens drawn as graphics (8 Dec 2026): the Logic and Technology chart and Level Select.

Before, both were monospace console text. Now:

* LOGIC AND TECHNOLOGY CHART: tabs. CONNECTIONS is a diagram: data structures on the left, the algorithms and logic that
  use them in the middle, and where each one works in the game on the right, joined by lines. The other tabs show every
  row of data/tech_chart.json as a card (name, cost, where it is used). Every word on the cards comes from that file;
  the links only join rows whose own text says they work together. The text game shows the same chart as before.
* LEVEL SELECT: the three missions as columns of linked level tiles, a card for the selected level, and the same
  START / PLAY AS / MODE / BACK buttons. The levels, their order and what START launches are unchanged.

Nothing here changes game logic, story or puzzle answers: these functions only draw.
"""

from __future__ import annotations

from typing import Any

from ui import theme

# ----- the chart ------------------------------------------------------------------------------------------------------
TABS = (("connections", "CONNECTIONS"), ("data structure", "DATA STRUCTURES"), ("algorithm", "ALGORITHMS"),
        ("logic", "LOGIC AND GAME AI"), ("technology", "TECHNOLOGY"))
TAB_KINDS = {"data structure": ("data structure",), "algorithm": ("algorithm",), "logic": ("logic", "game AI"),
             "technology": ("technology",)}
KIND_COLOURS = {"data structure": (0.30, 0.62, 0.95, 1), "algorithm": (0.95, 0.72, 0.25, 1),
                "logic": (0.62, 0.85, 0.45, 1), "game AI": (0.95, 0.35, 0.33, 1), "technology": (0.70, 0.66, 0.66, 1),
                "feature": (0.94, 0.92, 0.90, 1)}

# Where each algorithm or rule works in the game (the right-hand column of CONNECTIONS). The words are short labels
# for what the rows' own "used" text says.
FEATURES = ("Route planning and review", "The assistant's hints", "The infected (field mode)", "Puzzle order",
            "Gear Chamber puzzle", "Walking and collision", "Screens and story flow")

# (from, to): rows are matched by the start of their name. Each link is stated in the rows' own text, for example
# "Min-heap: priority queue for Dijkstra and A*" or "Rule-based hint system: route hints come from A*".
LINKS = (
    ("Graph", "BFS"), ("Graph", "Dijkstra"), ("Graph", "A*"),
    ("Min-heap", "Dijkstra"), ("Min-heap", "A*"), ("Min-heap", "A* on the tile grid"),
    ("Min-heap", "Dijkstra sound map"),
    ("Event queue of noises", "Dijkstra sound map"),
    ("Circular list patrol route", "Finite-state machine"),
    ("Hash map", "Clue chain"),
    ("Stack", "Finite story state"), ("Queue", "Finite story state"),
    ("BFS", "Route planning and review"), ("Dijkstra", "Route planning and review"),
    ("A*", "Route planning and review"), ("A*", "The assistant's hints"),
    ("Rule-based hint system", "The assistant's hints"),
    ("Bresenham line", "The infected (field mode)"), ("A* on the tile grid", "The infected (field mode)"),
    ("BFS search area", "The infected (field mode)"), ("Dijkstra sound map", "The infected (field mode)"),
    ("Finite-state machine", "The infected (field mode)"),
    ("Clue chain", "Puzzle order"), ("Modular arithmetic", "Gear Chamber puzzle"),
    ("Fixed time step", "Walking and collision"), ("Finite story state", "Screens and story flow"),
)


def short_name(name: str) -> str:
    """'Stack (own, ds/stack.py)' -> 'Stack'; 'Fixed time step with axis-separated collision' -> 'Fixed time step'."""
    name = name.split(" (")[0].strip()
    return name.split(" with ")[0] if len(name) > 26 else name


def _curve(segs, start: tuple[float, float], end: tuple[float, float], steps: int = 18) -> None:  # noqa: ANN001
    """An S-shaped line from start to end (a cubic curve with level ends), so every link can be followed."""
    (x0, z0), (x1, z1) = start, end
    dx = (x1 - x0) * 0.5
    segs.moveTo(x0, 0, z0)
    for i in range(1, steps + 1):
        t = i / steps
        u = 1 - t
        x = u ** 3 * x0 + 3 * u * u * t * (x0 + dx) + 3 * u * t * t * (x1 - dx) + t ** 3 * x1
        z = u ** 3 * z0 + 3 * u * u * t * z0 + 3 * u * t * t * z1 + t ** 3 * z1
        segs.drawTo(x, 0, z)


def _match(rows: list[dict], key: str) -> dict | None:
    """The row whose short name is `key` (exactly), else the first one that starts with it."""
    exact = [r for r in rows if short_name(r["name"]) == key]
    if exact:
        return exact[0]
    return next((r for r in rows if r["name"].startswith(key)), None)


def chart_links(rows: list[dict]) -> list[tuple[str, str]]:
    """The links as (row or feature name, row or feature name); a link whose row is missing is left out."""
    out = []
    for a, b in LINKS:
        ra = _match(rows, a)
        rb = b if b in FEATURES else _match(rows, b)
        if ra is not None and rb is not None:
            out.append((ra["name"], rb if isinstance(rb, str) else rb["name"]))
    return out


class ChartView:
    """Draws the chart into the app's left panel. All nodes are registered in app._buttons / app._frames, so the
    screen's normal clean-up removes them."""

    def __init__(self, app: Any, state: Any, left: float, right: float, top: float, bottom: float, tab: str) -> None:
        self.app, self.state = app, state
        self.left, self.right, self.top, self.bottom = left, right, top, bottom
        self.tab = tab if tab in dict(TABS) else "connections"
        self.rows = list(state.rows)
        self.nodes: dict[str, Any] = {}
        self._header()
        if self.tab == "connections":
            self._connections()
        else:
            self._cards()

    # ----- helpers --------------------------------------------------------------------------------------------------
    def _frame(self, l: float, r: float, b: float, t: float, colour, parent=None) -> Any:  # noqa: ANN001
        from direct.gui.DirectGui import DirectFrame
        f = DirectFrame(frameColor=colour, frameSize=(l, r, b, t), parent=parent or self.app.aspect2d)
        if parent is None:
            self.app._frames.append(f)
        return f

    def _label(self, text: str, x: float, y: float, scale: float, colour, font=None, align="left",  # noqa: ANN001
               wrap: float | None = None, parent=None) -> Any:  # noqa: ANN001
        from direct.gui.DirectGui import DirectLabel
        from panda3d.core import TextNode
        lab = DirectLabel(text=text, text_scale=scale, text_fg=colour, text_font=font or self.app.fonts.text,
                          text_align={"left": TextNode.ALeft, "center": TextNode.ACenter}[align],
                          text_wordwrap=wrap, frameColor=(0, 0, 0, 0), pos=(x, 0, y),
                          parent=parent or self.app.aspect2d)
        if parent is None:
            self.app._frames.append(lab)
        return lab

    def _header(self) -> None:
        from direct.gui.DirectGui import DGG, DirectButton
        app = self.app
        self._label(self.state.note, self.left + 0.07, self.top - 0.07, 0.032, theme.GREY_TEXT,
                    wrap=(self.right - self.left - 0.14) / 0.032)
        y = self.top - 0.20
        count = len(TABS)
        gap = 0.02
        width = (self.right - self.left - 0.14 - gap * (count - 1)) / count
        for k, (key, label) in enumerate(TABS):
            kinds = TAB_KINDS.get(key, ())
            n = sum(1 for r in self.rows if r["kind"] in kinds)
            text = label if key == "connections" else f"{label} ({n})"
            on = key == self.tab
            colours = (((0.62, 0.05, 0.06, 1),) * 3 if on else ((0.16, 0.03, 0.04, 0.95), (0.45, 0.06, 0.07, 1),
                                                                 (0.30, 0.04, 0.05, 1))) + ((0.3, 0.1, 0.1, 0.6),)
            x = self.left + 0.07 + k * (width + gap)
            b = DirectButton(text=text, text_font=app.fonts.title, text_scale=min(0.034, width / max(8, len(text)) * 1.9),
                             text_fg=theme.WHITE, frameSize=(0, width, -0.035, 0.065), frameColor=colours,
                             text_pos=(width / 2, 0.0), relief=DGG.FLAT, pos=(x, 0, y),
                             command=app.chart_tab, extraArgs=[key], parent=app.aspect2d,
                             clickSound=app._click, rolloverSound=app._hover)
            app._buttons.append(b)
            if on:
                self._frame(x, x + width, y - 0.047, y - 0.037, theme.AMBER)

    # ----- CONNECTIONS ----------------------------------------------------------------------------------------------
    def _connections(self) -> None:
        from direct.gui.DirectGui import DirectFrame
        from panda3d.core import LineSegs
        app = self.app
        top, bottom = self.top - 0.33, self.bottom + 0.16
        width = self.right - self.left - 0.14
        col_w = width * 0.27
        gap = (width - 3 * col_w) / 2
        xs = [self.left + 0.07 + k * (col_w + gap) for k in range(3)]
        columns = [
            ("DATA STRUCTURES", [r for r in self.rows if r["kind"] == "data structure"]),
            ("ALGORITHMS AND LOGIC", [r for r in self.rows if r["kind"] in ("algorithm", "logic", "game AI")]),
            ("WHERE IT WORKS IN THE GAME", [{"name": f, "kind": "feature"} for f in FEATURES]),
        ]
        # the lines go first, so the boxes are drawn over their ends
        holder = DirectFrame(frameColor=(0, 0, 0, 0), frameSize=(0, 0, 0, 0), parent=app.aspect2d)
        app._frames.append(holder)
        places: dict[str, tuple[float, float, float]] = {}  # name -> (left x, right x, centre z)
        for k, (title, items) in enumerate(columns):
            x = xs[k]
            self._label(title, x + col_w / 2, top + 0.005, 0.034, theme.RED_TEXT, font=app.fonts.title, align="center")
            n = len(items)
            step = min(0.115, (top - 0.06 - bottom) / max(1, n))
            box_h = min(0.085, step - 0.018)
            z0 = top - 0.06 - (top - 0.06 - bottom - n * step) / 2
            for i, row in enumerate(items):
                cz = z0 - i * step - step / 2
                colour = KIND_COLOURS.get(row["kind"], theme.GREY)
                box = self._frame(x, x + col_w, cz - box_h / 2, cz + box_h / 2, (0.07, 0.02, 0.03, 0.95))
                self._frame(x, x + 0.012, cz - box_h / 2, cz + box_h / 2, colour)
                text = short_name(row["name"])
                size = min(0.030, (col_w - 0.05) / max(6, len(text)) * 1.85)
                self._label(text, x + 0.028, cz - size * 0.33, size, theme.WHITE, font=app.fonts.text)
                places[row["name"]] = (x, x + col_w, cz)
                self.nodes[row["name"]] = box
        links = chart_links(self.rows)
        segs = LineSegs("chart-links")
        segs.setThickness(2.2)
        for a, b in links:
            if a not in places or b not in places:
                continue
            ax0, ax1, az = places[a]
            bx0, bx1, bz = places[b]
            if ax1 <= bx0:
                start, end = (ax1, az), (bx0, bz)
            elif bx1 <= ax0:
                start, end = (bx1, bz), (ax0, az)
            else:  # in the same column: a short bracket on the right
                start, end = (ax1, az), (bx1, bz)
                kind = next((r["kind"] for r in self.rows if r["name"] == a), "feature")
                c = KIND_COLOURS.get(kind, theme.GREY)
                segs.setColor(c[0], c[1], c[2], 0.75)
                segs.moveTo(start[0], 0, start[1])
                segs.drawTo(start[0] + 0.05, 0, start[1])
                segs.drawTo(end[0] + 0.05, 0, end[1])
                segs.drawTo(end[0], 0, end[1])
                continue
            kind = next((r["kind"] for r in self.rows if r["name"] == a), "feature")
            c = KIND_COLOURS.get(kind, theme.GREY)
            segs.setColor(c[0], c[1], c[2], 0.80)
            _curve(segs, start, end)
        lines = holder.attachNewNode(segs.create())
        from panda3d.core import TransparencyAttrib
        lines.setTransparency(TransparencyAttrib.MAlpha)
        self.link_count = len(links)
        # what the colours mean, and what the game is built with
        legend = [("data structure", "Data structure"), ("algorithm", "Algorithm"), ("logic", "Logic"),
                  ("game AI", "Game AI"), ("feature", "Game feature")]
        x = self.left + 0.07
        for kind, label in legend:
            c = KIND_COLOURS[kind]
            self._frame(x, x + 0.03, self.bottom + 0.085, self.bottom + 0.105, c)
            self._label(label, x + 0.045, self.bottom + 0.083, 0.028, theme.GREY_TEXT)
            x += 0.08 + len(label) * 0.016
        tech = [short_name(r["name"]) for r in self.rows if r["kind"] == "technology"]
        self._label("BUILT WITH:  " + "   |   ".join(tech), self.left + 0.07, self.bottom + 0.03, 0.028, theme.AMBER)

    # ----- the category cards ---------------------------------------------------------------------------------------
    def _cards(self) -> None:
        app = self.app
        rows = [r for r in self.rows if r["kind"] in TAB_KINDS[self.tab]]
        top, bottom = self.top - 0.30, self.bottom + 0.06
        width = self.right - self.left - 0.14
        cols = 3 if len(rows) > 4 else 2
        gap = 0.035
        card_w = (width - gap * (cols - 1)) / cols
        count_rows = max(1, -(-len(rows) // cols))
        card_h = min(0.44, (top - bottom - gap * (count_rows - 1)) / count_rows)
        for i, row in enumerate(rows):
            col, line = i % cols, i // cols
            x = self.left + 0.07 + col * (card_w + gap)
            y = top - line * (card_h + gap)
            colour = KIND_COLOURS.get(row["kind"], theme.GREY)
            card = self._frame(x, x + card_w, y - card_h, y, (0.07, 0.02, 0.03, 0.95))
            self._frame(x, x + card_w, y - 0.006, y, colour)
            name_size = 0.036
            name = self._label(row["name"], x + 0.03, y - 0.06, name_size, theme.WHITE, font=app.fonts.title,
                               wrap=(card_w - 0.06) / name_size)
            name_rows = max(1, name.component("text0").textNode.getNumRows()) if hasattr(name, "component") else 1
            y_cost = y - 0.06 - name_rows * name_size * 1.15 - 0.01
            cost = row.get("cost", "-")
            if cost and cost != "-":
                chip_w = min(card_w - 0.06, 0.05 + len(cost) * 0.017)
                self._frame(x + 0.03, x + 0.03 + chip_w, y_cost - 0.022, y_cost + 0.034, (0.20, 0.13, 0.03, 1))
                self._label(cost, x + 0.045, y_cost - 0.008, 0.028, theme.AMBER, font=app.fonts.body)
                y_used = y_cost - 0.075
            else:
                y_used = y_cost - 0.02
            kind = row["kind"].upper()
            self._label(kind, x + card_w - 0.03 - len(kind) * 0.0155, y - 0.06, 0.024, colour, font=app.fonts.title)
            self._label(row["used"], x + 0.03, y_used, 0.030, theme.TEXT, wrap=(card_w - 0.06) / 0.030)
            self.nodes[row["name"]] = card


# ----- level select ---------------------------------------------------------------------------------------------------
TESTING_NOTE = ("TESTING MODE: a level started here is a temporary copy. Your real campaign progress and saved game "
                "are NOT changed.")


class LevelSelectView:
    """The three missions as columns of level tiles (the chosen one lit), linked in story order."""

    def __init__(self, app: Any, state: Any, left: float, right: float, top: float, bottom: float) -> None:
        from direct.gui.DirectGui import DGG, DirectButton, DirectFrame
        from panda3d.core import LineSegs, TextNode
        self.app, self.state = app, state
        chart = ChartView.__new__(ChartView)  # borrow the small drawing helpers
        chart.app = app
        label, frame = chart._label, chart._frame
        chosen = state.entries[state.cursor]
        label(TESTING_NOTE, left + 0.07, top - 0.07, 0.032, theme.AMBER, wrap=(right - left - 0.14) / 0.032)
        mode = "WALK THE MAP (3D)" if state.field_mode else "ROUTE PLANNING"
        label(f"PLAYING AS: {state.lead_name.upper()}        MODE: {mode}", left + 0.07, top - 0.20, 0.034,
              theme.WHITE, font=app.fonts.title)
        missions: list[int] = []
        for e in state.entries:
            if e.mission_number not in missions:
                missions.append(e.mission_number)
        width = right - left - 0.14
        gap = 0.09
        col_w = (width - gap * (len(missions) - 1)) / max(1, len(missions))
        head_top = top - 0.30
        holder = DirectFrame(frameColor=(0, 0, 0, 0), frameSize=(0, 0, 0, 0), parent=app.aspect2d)
        app._frames.append(holder)
        segs = LineSegs("level-links")
        segs.setThickness(2.5)
        self.tiles = {}
        lit = ((0.62, 0.05, 0.06, 1), (0.80, 0.10, 0.10, 1), (0.70, 0.08, 0.08, 1), (0.3, 0.1, 0.1, 0.6))
        plain = ((0.10, 0.03, 0.04, 0.96), (0.40, 0.06, 0.07, 1), (0.28, 0.04, 0.05, 1), (0.3, 0.1, 0.1, 0.6))
        tile_h = 0.21
        for k, number in enumerate(missions):
            x = left + 0.07 + k * (col_w + gap)
            entries = [(i, e) for i, e in enumerate(state.entries) if e.mission_number == number]
            on = number == chosen.mission_number
            b = DirectButton(text=f"MISSION {number}", text_font=app.fonts.title, text_scale=0.044,
                             text_fg=theme.WHITE, text_align=TextNode.ALeft, text_pos=(0.03, -0.012),
                             frameSize=(0, col_w, -0.045, 0.06), frameColor=lit if on else plain, relief=DGG.FLAT,
                             pos=(x, 0, head_top), command=app._select_mission, extraArgs=[number],
                             parent=app.aspect2d, clickSound=app._click, rolloverSound=app._hover)
            app._buttons.append(b)
            label(entries[0][1].mission_title, x + 0.01, head_top - 0.115, 0.032, theme.AMBER, font=app.fonts.title,
                  wrap=col_w / 0.032)
            y = head_top - 0.20
            for row, (index, entry) in enumerate(entries):
                selected = index == state.cursor
                top_y = y - row * (tile_h + 0.07)
                t = DirectButton(text=("> " if selected else "") + f"LEVEL {entry.code}", text_font=app.fonts.title,
                                 text_scale=0.040, text_fg=theme.WHITE, text_align=TextNode.ALeft,
                                 text_pos=(0.03, -0.065), frameSize=(0, col_w, -tile_h, 0),
                                 frameColor=lit if selected else plain, relief=DGG.FLAT, pos=(x, 0, top_y),
                                 command=app._select_level, extraArgs=[index], parent=app.aspect2d,
                                 clickSound=app._click, rolloverSound=app._hover)
                app._buttons.append(t)
                DirectFrame(frameColor=theme.AMBER if selected else theme.PANEL_EDGE,
                            frameSize=(0, 0.012, -tile_h, 0), parent=t)
                DirectFrame(text=entry.title, text_font=app.fonts.text, text_scale=0.034,
                            text_fg=theme.WHITE if selected else theme.GREY_TEXT, text_align=TextNode.ALeft,
                            text_pos=(0.03, -0.15), text_wordwrap=(col_w - 0.06) / 0.034, frameColor=(0, 0, 0, 0),
                            frameSize=(0, 0, 0, 0), parent=t)
                self.tiles[entry.code] = t
                if row:  # a link down from the level before
                    cx = x + col_w / 2
                    segs.setColor(*theme.PANEL_EDGE)
                    segs.moveTo(cx, 0, top_y + 0.07)
                    segs.drawTo(cx, 0, top_y)
            if k:  # story order: the last level of the mission before leads into this one
                prev_x = left + 0.07 + (k - 1) * (col_w + gap) + col_w
                rows = len(entries)
                yl = y - (rows - 1) * (tile_h + 0.07) - tile_h / 2
                segs.setColor(*theme.AMBER)
                segs.moveTo(prev_x, 0, yl)
                segs.drawTo(x - 0.012, 0, y - tile_h / 2)
                segs.moveTo(x - 0.035, 0, y - tile_h / 2 + 0.018)
                segs.drawTo(x - 0.012, 0, y - tile_h / 2)
                segs.drawTo(x - 0.035, 0, y - tile_h / 2 - 0.018)
        holder.attachNewNode(segs.create())
        label("Click a level (or use the arrow keys), then START. Enter starts the lit level.", left + 0.07,
              bottom + 0.05, 0.030, theme.GREY_TEXT)


def level_select_card(app: Any, state: Any, x: float, y: float, width: float) -> float:
    """The selected level's card in the right column. Returns the y under it."""
    chart = ChartView.__new__(ChartView)
    chart.app = app
    chosen = state.entries[state.cursor]
    height = 0.36
    chart._frame(x, x + width, y - height, y + 0.06, (0.07, 0.02, 0.03, 0.95))
    chart._frame(x, x + width, y + 0.054, y + 0.06, theme.RED)
    chart._label("SELECTED", x + 0.03, y - 0.01, 0.030, theme.RED_TEXT, font=app.fonts.title)
    chart._label(f"LEVEL {chosen.code}", x + 0.03, y - 0.10, 0.065, theme.WHITE, font=app.fonts.title)
    chart._label(chosen.title, x + 0.03, y - 0.17, 0.036, theme.AMBER, font=app.fonts.title,
                 wrap=(width - 0.06) / 0.036)
    chart._label(f"Mission {chosen.mission_number}: {chosen.mission_title}", x + 0.03, y - 0.27, 0.030,
                 theme.GREY_TEXT, wrap=(width - 0.06) / 0.030)
    return y - height - 0.08
