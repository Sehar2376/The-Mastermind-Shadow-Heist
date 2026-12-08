"""The map in the 3D level (Phase 2 redesign): a minimap in the corner and a full tactical map (M).

Directions agree everywhere:
  * the MINIMAP turns with the camera: up on the minimap is always the way the camera looks, so W (forward) moves
    the arrow up, A left, D right, S down. A small N on its rim shows where north is;
  * the FULL MAP is north-up, like a printed plan, with a compass; the player's arrow points the way they face and a
    pale cone shows where the camera looks.

What it shows: every room of the level as a panel (rooms already entered are lit and named, the others are dim),
the corridors, the doors, the checkpoints numbered in the order to visit (01, 02 ...), the START and the EXIT, the
route still to walk (a moving dashed line from the player through the next checkpoints to the exit, along the real
corridors), terminals (red = to solve, green = solved), lockers found (H), notes and clues (gold), and the infected
in the places the player has found (a diamond in its type's colour with a zombie symbol; it pulses while it hunts).
The full map has a LEGEND and OBJECTIVES panel; the mouse wheel or + / - zooms it. Holds no game rules.
"""

from __future__ import annotations

import math
from typing import Any

from panda3d.core import CardMaker, LineSegs, NodePath, PNMImage, SamplerState, TextNode, Texture, TransparencyAttrib

ENEMY_COLOURS = {"normal": (0.95, 0.12, 0.12, 1), "fast": (1.0, 0.55, 0.05, 1), "strong": (0.78, 0.25, 1.0, 1),
                 "screamer": (1.0, 1.0, 0.35, 1)}
SEEN_RADIUS = 3.5
ROOM_FOUND = (0.20, 0.05, 0.05, 0.95)
ROOM_DIM = (0.13, 0.11, 0.11, 0.92)
EDGE_FOUND = (0.85, 0.16, 0.12, 1)
EDGE_DIM = (0.50, 0.44, 0.44, 1)
CORRIDOR = (0.16, 0.14, 0.14, 0.95)
DOOR = (1.0, 0.70, 0.20, 1)
ROUTE = (0.35, 1.0, 0.45)
WHITE = (0.97, 0.95, 0.93, 1)
AMBER = (1.0, 0.70, 0.20, 1)
MINI_TILES = 11.0   # the minimap shows about this many tiles from the player to its edge


def _grid_path(world: Any, start: tuple[int, int], goal: tuple[int, int]) -> list[tuple[int, int]]:
    from ui.autoplay import grid_path
    return grid_path(world, start, goal)


class MapView:
    """One per window. `build(state)` for a new level, `update(state, heading, aspect)` every frame."""

    def __init__(self, parent: NodePath, font: Any, title_font: Any) -> None:
        self.parent = parent
        self.font, self.title_font = font, title_font
        self.root = parent.attachNewNode("map-root")
        self.root.setBin("fixed", 40)
        self.full = False
        self.zoom = 1.0
        self.cam_yaw = 0.0
        self.state: Any = None
        self.seen: set[tuple[int, int]] = set()
        self.documents: dict = {}
        self.enemy_markers: list[tuple[str, str, float, float, bool]] = []
        self.warned: set[str] = set()
        self.highlight = None
        self.card: NodePath | None = None      # the map picture (static layer)
        self.frame: NodePath | None = None
        self.legend: NodePath | None = None
        self.objective = TextNode("objective")
        self.pivot = self.root.attachNewNode("map-pivot")
        self.content = self.pivot.attachNewNode("map-content")
        self.markers: NodePath = self.content.attachNewNode("markers")
        self.labels: NodePath = self.content.attachNewNode("labels")
        self.chrome: NodePath = self.root.attachNewNode("map-chrome")  # frame, compass, legend (not rotated)
        self._static_key: Any = None
        self._route_key: Any = None
        self._route: list[tuple[int, int]] = []
        self._open_time = 1.0
        self._icon_tex = None
        self.aspect = 16 / 9
        self.w = self.h = 1
        self.root.hide()

    # ----- level and layout -----------------------------------------------------------------------------------
    def build(self, state: Any) -> None:
        self.state = state
        world = state.sim.world
        self.w, self.h = world.width, world.height
        self.seen = set()
        self._static_key = None
        self._route_key = None
        self.zoom = 1.0
        self.root.show()
        self._layout()

    def toggle_full(self) -> None:
        self.full = not self.full
        self.zoom = 1.0
        self._open_time = 0.0
        self._layout()

    def zoom_by(self, factor: float) -> None:
        """Mouse wheel or + / - while the full map is open."""
        self.zoom = max(1.0, min(3.0, self.zoom * factor))

    def _box(self) -> tuple[float, float, float, float]:
        """The map area on screen: (centre x, centre y, half width, half height)."""
        a = self.aspect
        if self.full:
            left, right, bottom, top = -a + 0.95, a - 0.06, -0.92, 0.86
        else:
            size = 0.25
            cx, cy = a - 0.06 - size, 0.97 - size - 0.02
            return cx, cy, size, size
        return (left + right) / 2, (bottom + top) / 2, (right - left) / 2, (top - bottom) / 2

    def _layout(self) -> None:
        for node in self.chrome.getChildren():
            node.removeNode()
        a = self.aspect
        cx, cy, hw, hh = self._box()
        self.pivot.setPos(cx, 0, cy)
        if self.full:
            fm = CardMaker("map-frame")
            fm.setFrame(-a - 0.01, a + 0.01, -1.01, 1.01)
            self.frame = self.chrome.attachNewNode(fm.generate())
            self.frame.setColor(0.0, 0.0, 0.0, 0.96)
            self.frame.setTransparency(TransparencyAttrib.MAlpha)
            self.frame.setBin("fixed", 39)
            self._legend_panel()
            # the map area's border
            self._rect(self.chrome, cx - hw, cx + hw, cy - hh, cy + hh, (0.45, 0.05, 0.06, 1), 2.0)
            self._compass(cx + hw - 0.10, cy + hh - 0.12, north_angle=0.0)
            self.pivot.setScissor(self._frac_x(cx - hw), self._frac_x(cx + hw), self._frac_y(cy - hh), self._frac_y(cy + hh))
        else:
            fm = CardMaker("map-frame")
            pad = 0.02
            fm.setFrame(cx - hw - pad, cx + hw + pad, cy - hh - pad, cy + hh + pad)
            self.frame = self.chrome.attachNewNode(fm.generate())
            self.frame.setColor(0.0, 0.0, 0.0, 0.88)
            self.frame.setTransparency(TransparencyAttrib.MAlpha)
            self.frame.setBin("fixed", 39)
            self._rect(self.chrome, cx - hw - pad, cx + hw + pad, cy - hh - pad, cy + hh + pad, (0.62, 0.05, 0.06, 1), 2.0)
            self.pivot.setScissor(self._frac_x(cx - hw), self._frac_x(cx + hw), self._frac_y(cy - hh), self._frac_y(cy + hh))
            self.mini_north = self.chrome.attachNewNode("mini-north")
            t = TextNode("N")
            t.setText("N")
            t.setFont(self.title_font)
            t.setAlign(TextNode.ACenter)
            t.setTextColor(*AMBER)
            t.setCardColor(0, 0, 0, 0.8)
            t.setCardAsMargin(0.2, 0.2, 0.1, 0.1)
            n = self.mini_north.attachNewNode(t)
            n.setScale(0.036)
            n.setPos(0, 0, -0.012)
        self.chrome.setBin("fixed", 44)
        self.pivot.setBin("fixed", 41)
        self._static_key = None

    def _frac_x(self, x: float) -> float:
        return max(0.0, min(1.0, (x + self.aspect) / (2 * self.aspect)))

    @staticmethod
    def _frac_y(y: float) -> float:
        return max(0.0, min(1.0, (y + 1.0) / 2.0))

    def _scale(self) -> float:
        _cx, _cy, hw, hh = self._box()
        if self.full:
            return min(2 * hw / (self.w + 2), 2 * hh / (self.h + 2)) * self.zoom
        return hw / MINI_TILES

    # ----- drawing helpers (in tile units inside `content`) ---------------------------------------------------
    @staticmethod
    def _rect(parent: NodePath, l: float, r: float, b: float, t: float, colour, thick: float = 1.5) -> NodePath:  # noqa: ANN001
        ls = LineSegs("rect")
        ls.setThickness(thick)
        ls.setColor(*colour)
        ls.moveTo(l, 0, b)
        for x, y in ((r, b), (r, t), (l, t), (l, b)):
            ls.drawTo(x, 0, y)
        return parent.attachNewNode(ls.create())

    @staticmethod
    def _fill(parent: NodePath, l: float, r: float, b: float, t: float, colour, name: str = "fill") -> NodePath:  # noqa: ANN001
        cm = CardMaker(name)
        cm.setFrame(l, r, b, t)
        n = parent.attachNewNode(cm.generate())
        n.setColor(*colour)
        n.setTransparency(TransparencyAttrib.MAlpha)
        return n

    def _text(self, parent: NodePath, text: str, x: float, y: float, size: float, colour, font=None,  # noqa: ANN001
              align=TextNode.ACenter, card: bool = False) -> NodePath:
        t = TextNode("map-text")
        t.setText(text)
        t.setFont(font or self.font)
        t.setAlign(align)
        t.setTextColor(*colour)
        if card:
            t.setCardColor(0, 0, 0, 0.75)
            t.setCardAsMargin(0.25, 0.25, 0.12, 0.08)
        n = parent.attachNewNode(t)
        n.setScale(size)
        n.setPos(x, 0, y)
        return n

    def _compass(self, x: float, y: float, north_angle: float) -> None:
        node = self.chrome.attachNewNode("compass")
        node.setPos(x, 0, y)
        ls = LineSegs("compass")
        ls.setThickness(2.0)
        ls.setColor(0.6, 0.55, 0.55, 1)
        for k in range(25):
            ang = 2 * math.pi * k / 24
            (ls.moveTo if k == 0 else ls.drawTo)(0.06 * math.cos(ang), 0, 0.06 * math.sin(ang))
        ls.setColor(*AMBER)
        ls.moveTo(0, 0, -0.04)
        ls.drawTo(0, 0, 0.055)
        node.attachNewNode(ls.create())
        self._text(node, "N", 0, 0.075, 0.04, AMBER, self.title_font)
        node.setR(north_angle)

    # ----- the full-map side panel ------------------------------------------------------------------------------
    def _legend_panel(self) -> None:
        a = self.aspect
        left, right = -a + 0.05, -a + 0.88
        panel = self.chrome.attachNewNode("legend")
        self.legend = panel
        self._fill(panel, left, right, -0.92, 0.86, (0.04, 0.0, 0.01, 1))
        self._fill(panel, left, right, 0.852, 0.86, (0.62, 0.05, 0.06, 1))
        self._text(panel, "TACTICAL MAP", left + 0.04, 0.76, 0.06, WHITE, self.title_font, TextNode.ALeft)
        self._text(panel, "LEGEND", left + 0.04, 0.67, 0.04, (1.0, 0.45, 0.40, 1), self.title_font, TextNode.ALeft)
        y = 0.60
        samples = (("arrow", "You (points the way you face)"), ("cone", "Where the camera looks"),
                   ("route", "Your route to the next goal"), ("cp", "Checkpoint, in order (01, 02 ...)"),
                   ("term", "Terminal to solve"), ("termok", "Terminal solved"), ("exit", "EXIT (green when open)"),
                   ("door", "Door"), ("doc", "Notes and clues"), ("lock", "Locker found (H to hide)"),
                   ("zom", "Infected: red normal, orange fast,"), ("", "purple strong, yellow screamer"))
        for kind, label in samples:
            sx = left + 0.08
            self._legend_symbol(panel, kind, sx, y + 0.012)
            self._text(panel, label, left + 0.16, y, 0.036, WHITE, self.font, TextNode.ALeft)
            y -= 0.062
        self._text(panel, "OBJECTIVES", left + 0.04, y - 0.03, 0.04, (1.0, 0.45, 0.40, 1), self.title_font,
                   TextNode.ALeft)
        self.objective = TextNode("objective")
        self.objective.setFont(self.font)
        self.objective.setTextColor(*WHITE)
        self.objective.setWordwrap((right - left - 0.10) / 0.036)
        obj = panel.attachNewNode(self.objective)
        obj.setScale(0.036)
        obj.setPos(left + 0.04, 0, y - 0.10)
        self._text(panel, "M: close     Mouse wheel or + / - : zoom", left + 0.04, -0.88, 0.032, (0.8, 0.77, 0.76, 1),
                   self.font, TextNode.ALeft)

    def _legend_symbol(self, parent: NodePath, kind: str, x: float, y: float) -> None:
        s = 0.022
        if kind == "arrow":
            self._arrow_shape(parent, x, y, 0.0, 0.03)
        elif kind == "cone":
            self._cone_shape(parent, x - 0.02, y - 0.02, 45.0, 0.06)
        elif kind == "route":
            ls = LineSegs()
            ls.setThickness(3.0)
            ls.setColor(*ROUTE, 1)
            ls.moveTo(x - 0.03, 0, y)
            ls.drawTo(x + 0.03, 0, y)
            parent.attachNewNode(ls.create())
        elif kind == "cp":
            self._text(parent, "01", x, y - 0.012, 0.032, (0.6, 0.8, 1.0, 1), self.title_font, card=True)
        elif kind in ("term", "termok", "exit", "doc", "lock", "door"):
            col = {"term": (1, 0.25, 0.2, 1), "termok": (0.35, 1, 0.45, 1), "exit": AMBER, "doc": (1, 0.85, 0.3, 1),
                   "lock": (0.25, 0.95, 0.45, 1), "door": DOOR}[kind]
            if kind == "door":
                self._fill(parent, x - s, x + s, y - 0.006, y + 0.006, col)
            else:
                self._fill(parent, x - s, x + s, y - s, y + s, col)
            if kind == "lock":
                self._text(parent, "H", x, y - 0.012, 0.03, (0, 0, 0, 1), self.title_font)
        elif kind == "zom":
            n = self._fill(parent, -s, s, -s, s, ENEMY_COLOURS["normal"])
            n.setPos(x, 0, y)
            n.setR(45)

    # ----- shapes in tile units ---------------------------------------------------------------------------------
    @staticmethod
    def _arrow_shape(parent: NodePath, x: float, y: float, heading_deg: float, size: float) -> NodePath:
        cm_pts = [(0, size), (-size * 0.65, -size * 0.6), (0, -size * 0.25), (size * 0.65, -size * 0.6), (0, size)]
        a = math.radians(heading_deg)
        c, s = math.cos(a), math.sin(a)
        ls = LineSegs("player")
        ls.setThickness(3.0)
        ls.setColor(1, 1, 1, 1)
        for k, (px, py) in enumerate(cm_pts):
            rx, ry = px * c - py * s, px * s + py * c
            (ls.moveTo if k == 0 else ls.drawTo)(x + rx, 0, y + ry)
        return parent.attachNewNode(ls.create())

    @staticmethod
    def _cone_shape(parent: NodePath, x: float, y: float, screen_angle_deg: float, length: float) -> NodePath:
        """A pale view cone from (x, y) toward a screen angle (degrees clockwise from up)."""
        from panda3d.core import Geom, GeomNode, GeomTriangles, GeomVertexData, GeomVertexFormat, GeomVertexWriter
        fmt = GeomVertexFormat.getV3c4()
        vd = GeomVertexData("cone", fmt, Geom.UHStatic)
        vw, cw = GeomVertexWriter(vd, "vertex"), GeomVertexWriter(vd, "color")
        base = math.radians(screen_angle_deg)
        pts = [(x, y)] + [(x + length * math.sin(base + d), y + length * math.cos(base + d))
                          for d in (math.radians(-30), 0.0, math.radians(30))]
        for k, (px, py) in enumerate(pts):
            vw.addData3(px, 0, py)
            cw.addData4(1, 1, 0.85, 0.30 if k == 0 else 0.0)
        tris = GeomTriangles(Geom.UHStatic)
        tris.addVertices(0, 2, 1)
        tris.addVertices(0, 3, 2)
        g = Geom(vd)
        g.addPrimitive(tris)
        gn = GeomNode("cone")
        gn.addGeom(g)
        n = parent.attachNewNode(gn)
        n.setTransparency(TransparencyAttrib.MAlpha)
        n.setTwoSided(True)
        return n

    def _square(self, gx: float, gy: float, size: float, colour, name: str = "m") -> None:  # noqa: ANN001
        half = size / 2
        self._fill(self.markers, gx - half, gx + half, -gy - half, -gy + half, colour, name)

    def _diamond(self, gx: float, gy: float, size: float, colour) -> None:  # noqa: ANN001
        half = size / 2
        for grow, col in ((1.35, (0.05, 0.0, 0.0, 1)), (1.0, colour)):
            n = self._fill(self.markers, -half * grow, half * grow, -half * grow, half * grow, col, "infected")
            n.setPos(gx, 0, -gy)
            n.setR(45)

    def _zombie_icon(self, gx: float, gy: float, size: float) -> None:
        if self._icon_tex is None:
            self._icon_tex = zombie_icon_texture()
        half = size / 2
        n = self._fill(self.markers, -half, half, -half, half, (1, 1, 1, 1), "infected-icon")
        n.setPos(gx, 0, -gy)
        n.setTexture(self._icon_tex)
        n.setR(self._counter_r())

    def _ring(self, gx: float, gy: float, w: float, h: float, colour) -> None:  # noqa: ANN001
        self._rect(self.markers, gx, gx + w, -gy - h, -gy, colour, 2.0)

    def _counter_r(self) -> float:
        """Symbols and words stay upright while the minimap turns."""
        return 0.0 if self.full else -self.pivot.getR()

    # ----- static layer: rooms, corridors, doors, names ---------------------------------------------------------
    def _redraw_static(self, state: Any) -> None:
        if self.card is not None:
            self.card.removeNode()
        self.card = self.content.attachNewNode("map-static")
        self.card.setBin("fixed", 40)
        world, sim = state.sim.world, state.sim
        rects = {room: rect for room, rect in sim.level.rooms}
        found = set(state.visited)
        inside = set()
        for room, (x, y, w, h) in rects.items():
            inside |= {(i, j) for j in range(y, y + h) for i in range(x, x + w)}
        # corridors: walkable tiles outside the rooms (seen ones brighter)
        for j in range(self.h):
            for i in range(self.w):
                ch = world.tile_at(i, j)
                if ch in "# " or (i, j) in inside:
                    continue
                if ch == "D":
                    continue
                col = CORRIDOR if (i, j) in self.seen else (0.13, 0.12, 0.12, 0.9)
                self._fill(self.card, i, i + 1, -j - 1, -j, col)
        cps = list(state.mission.checkpoints)
        for room, (x, y, w, h) in rects.items():
            lit = room in found
            self._fill(self.card, x, x + w, -y - h, -y, ROOM_FOUND if lit else ROOM_DIM)
            self._rect(self.card, x, x + w, -y - h, -y, EDGE_FOUND if lit else EDGE_DIM, 2.0 if lit else 1.2)
        for (i, j) in world.find("D"):
            horizontal = world.walkable(i - 1, j) or world.walkable(i + 1, j)
            if horizontal:
                self._fill(self.card, i + 0.1, i + 0.9, -j - 0.62, -j - 0.38, DOOR)
            else:
                self._fill(self.card, i + 0.38, i + 0.62, -j - 0.9, -j - 0.1, DOOR)
        self.card.flattenStrong()  # one piece of geometry: cheap to draw
        # names and checkpoint numbers (full map only: the minimap is too small for words)
        if self.labels is not None:
            self.labels.removeNode()
        self.labels = self.content.attachNewNode("labels")
        self.labels.setBin("fixed", 43)
        if not self.full:
            return
        sc = self._scale()
        start_room, goal_room = state.mission.start, state.mission.goal
        for room, (x, y, w, h) in rects.items():
            name = state.mission.name_of(room) if (room in found or room in cps or room in (start_room, goal_room)) \
                else "?"
            colour = WHITE if room in found else (0.62, 0.58, 0.56, 1)
            self._text(self.labels, name.upper(), x + w / 2, -y - 0.75, 0.032 / sc, colour, self.title_font, card=True)
            tag = ""
            if room in cps:
                tag = f"{cps.index(room) + 1:02d}"
            elif room == start_room:
                tag = "START"
            elif room == goal_room:
                tag = "EXIT"
            if tag:
                done = room in found and room in cps
                self._text(self.labels, tag, x + w / 2, -y - h / 2 - 0.35, (0.06 if len(tag) == 2 else 0.04) / sc,
                           (0.45, 1.0, 0.5, 1) if done else ((0.6, 0.8, 1.0, 1) if tag not in ("START", "EXIT") else AMBER),
                           self.title_font, card=True)

    # ----- the route still to walk -----------------------------------------------------------------------------
    def _route_targets(self, state: Any) -> list[tuple[int, int]]:
        sim = state.sim
        rects = {room: rect for room, rect in sim.level.rooms}
        targets = []
        for room in state.remaining_checkpoints():
            term = next((t for t, r in sim.level.terminals if r == room and not state.board.slot(r).puzzle.solved), None)
            if term is not None:
                targets.append(term)
            elif room in rects:
                x, y, w, h = rects[room]
                targets.append((x + w // 2, y + h // 2))
        for t, r in sim.level.terminals:
            if not state.board.slot(r).puzzle.solved and t not in targets:
                targets.append(t)
        if sim.level.exit is not None:
            targets.append(tuple(sim.level.exit))
        return targets

    def _update_route(self, state: Any) -> None:
        sim = state.sim
        here = sim.player.tile
        targets = self._route_targets(state)
        key = (here, tuple(targets))
        if key == self._route_key:
            return
        self._route_key = key
        path: list[tuple[int, int]] = [here]
        cur = here
        for goal in targets[:3]:
            seg = _grid_path(sim.world, cur, goal)
            if len(seg) < 1:
                break
            path += seg[1:]
            cur = goal
        self._route = path

    def _draw_route(self, t: float) -> None:
        """The route still to walk: a solid green line, with a bright pulse running along it toward the goal."""
        if len(self._route) < 2:
            return
        pts = [(x + 0.5, -(y + 0.5)) for x, y in self._route]
        ls = LineSegs("route")
        ls.setThickness(4.0 if self.full else 3.0)
        ls.setColor(ROUTE[0], ROUTE[1], ROUTE[2], 0.85)
        ls.moveTo(pts[0][0], 0, pts[0][1])
        for x, y in pts[1:]:
            ls.drawTo(x, 0, y)
        n = self.markers.attachNewNode(ls.create())
        n.setTransparency(TransparencyAttrib.MAlpha)
        k = int(t * 8) % len(pts)
        for d in range(3):
            i = (k - d) % len(pts)
            self._fill(self.markers, pts[i][0] - 0.22, pts[i][0] + 0.22, pts[i][1] - 0.22, pts[i][1] + 0.22,
                       (0.8, 1.0, 0.8, 0.9 - d * 0.28), "route-pulse")

    # ----- every frame -----------------------------------------------------------------------------------------
    def update(self, state: Any, heading_deg: float, aspect: float) -> None:
        if state is not self.state:
            self.build(state)
        if abs(self.aspect - aspect) > 1e-3:
            self.aspect = aspect
            self._layout()
        from panda3d.core import ClockObject
        now = ClockObject.getGlobalClock().getFrameTime()
        sim = state.sim
        px, py = sim.player.x, sim.player.y
        r = int(math.ceil(SEEN_RADIUS))
        before = len(self.seen)
        for j in range(int(py) - r, int(py) + r + 1):
            for i in range(int(px) - r, int(px) + r + 1):
                if (i - px) ** 2 + (j - py) ** 2 <= SEEN_RADIUS ** 2 and sim.world.line_of_sight((int(px), int(py)), (i, j)):
                    self.seen.add((i, j))
        sc = self._scale()
        key = (len(self.seen) // 6, tuple(sorted(state.visited)), self.full, round(sc, 4))
        if key != self._static_key or (len(self.seen) != before and not self.full and len(self.seen) % 6 == 0):
            self._static_key = key
            self._redraw_static(state)
        # place and turn the map
        self.content.setScale(sc)
        if self.full:
            self.pivot.setR(0.0)
            if self.zoom > 1.0:
                self.content.setPos(-px * sc, 0, py * sc)
            else:
                self.content.setPos(-(self.w / 2) * sc, 0, (self.h / 2) * sc)
            self._open_time = min(1.0, self._open_time + 1 / 30)
            k = 1 - (1 - min(1.0, self._open_time / 0.25)) ** 3
            self.root.setAlphaScale(k)
            self.pivot.setScale(0.94 + 0.06 * k)
        else:
            self.root.setAlphaScale(1.0)
            self.pivot.setScale(1.0)
            self.pivot.setR(-self.cam_yaw)  # forward (the camera's view) is up on the minimap
            self.content.setPos(-px * sc, 0, py * sc)
            if hasattr(self, "mini_north"):
                cx, cy, hw, _hh = self._box()
                ang = math.radians(-self.cam_yaw)
                rr = hw - 0.025
                self.mini_north.setPos(cx + rr * math.sin(-ang), 0, cy + rr * math.cos(-ang))
        # moving layer
        for child in self.markers.getChildren():
            child.removeNode()
        self._update_route(state)
        self._draw_route(now)
        rects = {room: rect for room, rect in sim.level.rooms}
        found = set(state.visited)
        for room in state.remaining_checkpoints():
            if room in rects and room in found:
                x, y, w, h = rects[room]
                self._ring(x, y, w, h, (0.6, 0.8, 1.0, 0.9))
        for tile, room in sim.level.terminals:
            if room in found or tile in self.seen:
                solved = state.board.slot(room).puzzle.solved
                self._square(tile[0] + 0.5, tile[1] + 0.5, 1.1, (0.35, 1, 0.45, 1) if solved else (1, 0.25, 0.2, 1))
        if sim.level.exit is not None:
            ex, ey = sim.level.exit
            pulse = 1.2 + (0.25 * abs(math.sin(now * 3)) if state.can_exit else 0.0)
            self._square(ex + 0.5, ey + 0.5, pulse, (0.35, 1, 0.45, 1) if state.can_exit else AMBER)
        for room, (dx, dy) in (self.documents or {}).items():
            if room in found:
                self._square(dx, dy, 0.8, (1, 0.85, 0.3, 1))
        for spot in getattr(sim, "discovered_spots", ()):
            self._square(spot[0] + 0.5, spot[1] + 0.5, 1.1, (0.25, 0.95, 0.45, 1))
        # infected in found rooms or seen corridors only (fog of war)
        self.enemy_markers = []
        pulse = 1.0 + 0.45 * abs(math.sin(now * 6.0))
        for enemy in sim.enemies:
            tile = (int(enemy.x), int(enemy.y))
            in_found = any(rects[rr][0] <= tile[0] < rects[rr][0] + rects[rr][2] and
                           rects[rr][1] <= tile[1] < rects[rr][1] + rects[rr][3] for rr in found if rr in rects)
            if not (in_found or tile in self.seen):
                continue
            kind = getattr(enemy, "kind", "normal")
            alarmed = enemy.state.name in ("CHASE", "ATTACK") or getattr(enemy, "screaming", 0.0) > 0
            grow = pulse if alarmed else 1.0
            self._diamond(enemy.x, enemy.y, 1.3 * grow, ENEMY_COLOURS.get(kind, ENEMY_COLOURS["normal"]))
            self._zombie_icon(enemy.x, enemy.y, 1.6 * grow)
            if enemy.enemy_id in self.warned:
                size = 3.2 + 1.2 * abs(math.sin(now * 5.0))
                self._ring(enemy.x - size / 2, enemy.y - size / 2, size, size, (1.0, 0.85, 0.2, 1))
            self.enemy_markers.append((enemy.enemy_id, kind, round(enemy.x, 2), round(enemy.y, 2), alarmed))
        target = self.highlight
        if target is not None:
            size = 2.2 + 1.0 * abs(math.sin(now * 5.0))
            self._ring(target[0] + 0.5 - size / 2, target[1] + 0.5 - size / 2, size, size, (1.0, 0.85, 0.25, 1))
        # the player: the camera's view cone and the arrow (the way they face)
        view_angle = self.cam_yaw  # degrees clockwise from north on the grid
        self._cone_shape(self.markers, px, -py, view_angle, 5.5)
        self._arrow_shape(self.markers, px, -py, heading_deg, 1.1 if self.full else 1.3)
        if self.full:
            left = [state.mission.name_of(rr) for rr in state.remaining_checkpoints()]
            nxt = state.next_goal() if hasattr(state, "next_goal") else None
            text = (f"NEXT: {nxt['label']}\n\n" if nxt else "") + f"Terminals solved: {state.solved} of {state.total_puzzles}\n"
            text += ("Still to check: " + ", ".join(left) + "\n") if left else "Every checkpoint visited.\n"
            text += "Exit: OPEN - follow the green line" if state.can_exit else "Exit: locked until every terminal is solved"
            self.objective.setText(text)

    def hide(self) -> None:
        self.root.hide()

    def show(self) -> None:
        self.root.show()


def zombie_icon_texture() -> Texture:
    """A small zombie face (skull: dark eye holes, a jagged mouth) drawn into a 32 x 32 texture."""
    img = PNMImage(32, 32, 4)
    img.fill(0, 0, 0)
    img.alphaFill(0)
    for y in range(32):
        for x in range(32):
            dx, dy = (x - 15.5) / 12.0, (y - 14.0) / 13.0
            if dx * dx + dy * dy <= 1.0 or (10 <= x <= 21 and 20 <= y <= 27):
                img.setXelA(x, y, 0.92, 0.90, 0.84, 1)
    for cx, cy in ((11, 13), (20, 13)):
        for y in range(cy - 3, cy + 3):
            for x in range(cx - 3, cx + 3):
                if (x - cx + 0.5) ** 2 + (y - cy + 0.5) ** 2 <= 9:
                    img.setXelA(x, y, 0.08, 0.0, 0.0, 1)
    for x in range(11, 21):
        y = 23 + (x % 2)
        img.setXelA(x, y, 0.15, 0.0, 0.0, 1)
    tex = Texture("zombie-icon")
    tex.load(img)
    tex.setMagfilter(SamplerState.FT_linear)
    return tex
