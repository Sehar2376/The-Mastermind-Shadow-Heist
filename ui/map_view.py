"""The map in the 3D level: a minimap in the corner and a full-screen map (M / Tab).

Shows only what the player has found: rooms they have entered and the corridor tiles they have seen. On top of that:
the player (an arrow that turns with them), terminals (red = to solve, green = solved), the exit (red = locked,
green = open), notes folders (gold) in found rooms, places the objective still asks for (outlined), and the infected
the player can currently see. The picture is a texture of the grid (4 pixels per tile), redrawn only when something
new is found; the moving markers are small cards on top. Holds no game rules: it reads the FieldState.
"""

from __future__ import annotations

import math
from typing import Any

from panda3d.core import (CardMaker, LineSegs, NodePath, PNMImage, SamplerState, TextNode, Texture,
                          TransparencyAttrib)

# zombie update: one colour per infected type on the map
ENEMY_COLOURS = {"normal": (0.95, 0.12, 0.12, 1), "fast": (1.0, 0.55, 0.05, 1), "strong": (0.78, 0.25, 1.0, 1),
                 "screamer": (1.0, 1.0, 0.35, 1)}

PX = 4  # pixels per tile in the map texture
FLOOR = (0.42, 0.40, 0.40)
FLOOR_ROOM = (0.55, 0.50, 0.48)
WALL = (0.12, 0.06, 0.06)
SEEN_RADIUS = 3.5


def _pot(n: int) -> int:
    p = 1
    while p < n:
        p *= 2
    return p


class MapView:
    """One per window. `build(state)` for a new level, `update(state, view)` every frame."""

    def __init__(self, parent: NodePath, font: Any, title_font: Any) -> None:
        self.parent = parent
        self.font, self.title_font = font, title_font
        self.root = parent.attachNewNode("map-root")
        self.root.setBin("fixed", 40)
        self.full = False
        self.state: Any = None
        self.seen: set[tuple[int, int]] = set()
        self._drawn_key: Any = None
        self.tex = Texture("map")
        self.tex.setMagfilter(SamplerState.FT_nearest)
        self.tex.setMinfilter(SamplerState.FT_linear)
        self.card: NodePath | None = None
        self.frame: NodePath | None = None
        self.markers: NodePath = self.root.attachNewNode("markers")
        self.enemy_markers: list[tuple[str, str, float, float, bool]] = []  # (id, type, x, y, alarmed) drawn now
        self.warned: set[str] = set()  # final 3D update: infected the early warning is about (ringed)
        self._icon_tex = None
        self.highlight = None  # Delivery A: the hiding spot the survival assistant points to (a pulsing ring)
        self.labels: NodePath = self.root.attachNewNode("labels")
        self.legend: NodePath | None = None
        self.w = self.h = 1
        self.root.hide()

    # ----- layout -------------------------------------------------------------------------------------------
    def build(self, state: Any) -> None:
        self.state = state
        world = state.sim.world
        self.w, self.h = world.width, world.height
        self.seen = set()
        self._drawn_key = None
        self.tw, self.th = _pot(self.w * PX), _pot(self.h * PX)
        self.image = PNMImage(self.tw, self.th, 4)
        self.image.fill(0, 0, 0)
        self.image.alphaFill(0)
        self.root.show()
        self._layout()

    def toggle_full(self) -> None:
        self.full = not self.full
        self._layout()

    def _layout(self) -> None:
        for node in (self.card, self.frame, self.legend):
            if node is not None:
                node.removeNode()
        self.labels.getChildren().detach()
        aspect = max(1.0, getattr(self, "aspect", 16 / 9))
        if self.full:
            box_w, box_h = 2 * aspect - 0.9, 1.55
            cx, cy = -0.35, -0.02
        else:
            box_w, box_h = 0.78, 0.48
            cx, cy = aspect - 0.06 - box_w / 2, 0.97 - box_h / 2 - 0.02
        scale = min(box_w / self.w, box_h / self.h)
        self.scale = scale
        self.origin = (cx - self.w * scale / 2, cy + self.h * scale / 2)  # screen position of tile (0, 0)'s corner
        fm = CardMaker("map-frame")
        pad = 0.025
        if self.full:  # the full map covers the whole screen
            fm.setFrame(-aspect - 0.01, aspect + 0.01, -1.01, 1.01)
        else:
            fm.setFrame(cx - box_w / 2 - pad, cx + box_w / 2 + pad, cy - box_h / 2 - pad, cy + box_h / 2 + pad)
        self.frame = self.root.attachNewNode(fm.generate())
        self.frame.setColor(0.03, 0.0, 0.01, 0.86 if not self.full else 0.94)
        self.frame.setTransparency(TransparencyAttrib.MAlpha)
        cm = CardMaker("map-card")
        ox, oy = self.origin
        cm.setFrame(ox, ox + self.w * scale, oy - self.h * scale, oy)
        cm.setUvRange((0, 1 - self.h * PX / self.th), (self.w * PX / self.tw, 1))
        self.card = self.root.attachNewNode(cm.generate())
        self.card.setTexture(self.tex)
        self.card.setTransparency(TransparencyAttrib.MAlpha)
        self.markers.reparentTo(self.root)
        self.labels.reparentTo(self.root)
        self.markers.setBin("fixed", 42)
        self.labels.setBin("fixed", 43)
        if self.full:
            self._legend(aspect)
        self._drawn_key = None

    def _legend(self, aspect: float) -> None:
        self.legend = self.root.attachNewNode("legend")
        x = aspect - 0.82
        rows = [("MAP", (0.95, 0.92, 0.9, 1), self.title_font, 0.08),
                ("You", (1, 1, 1, 1), self.font, 0.045), ("Terminal to solve", (1, 0.25, 0.2, 1), self.font, 0.045),
                ("Terminal solved", (0.35, 1, 0.45, 1), self.font, 0.045), ("Exit", (1, 0.7, 0.2, 1), self.font, 0.045),
                ("Notes and clues", (1, 0.85, 0.3, 1), self.font, 0.045),
                ("Place to check", (0.6, 0.8, 1, 1), self.font, 0.045),
                ("Infected (skull on a diamond): normal", ENEMY_COLOURS["normal"], self.font, 0.04),
                ("   fast", ENEMY_COLOURS["fast"], self.font, 0.04), ("   strong", ENEMY_COLOURS["strong"], self.font, 0.04),
                ("   screamer", ENEMY_COLOURS["screamer"], self.font, 0.04),
                ("Hiding spot found", (0.25, 0.95, 0.45, 1), self.font, 0.04),
                ("M: close the map", (0.8, 0.77, 0.76, 1), self.font, 0.04)]
        y = 0.70
        for text, colour, font, size in rows:
            t = TextNode("legend")
            t.setText(text)
            t.setFont(font)
            t.setTextColor(*colour)
            np_ = self.legend.attachNewNode(t)
            np_.setScale(size)
            np_.setPos(x, 0, y)
            y -= size * 1.9
        self.objective = TextNode("objective")
        self.objective.setFont(self.font)
        self.objective.setTextColor(0.97, 0.95, 0.93, 1)
        self.objective.setWordwrap(0.74 / 0.042)
        obj = self.legend.attachNewNode(self.objective)
        obj.setScale(0.042)
        obj.setPos(x, 0, y - 0.05)

    # ----- drawing ------------------------------------------------------------------------------------------
    def _to_screen(self, gx: float, gy: float) -> tuple[float, float]:
        ox, oy = self.origin
        return ox + gx * self.scale, oy - gy * self.scale

    def _paint_tile(self, x: int, y: int, colour: tuple[float, float, float], alpha: float = 1.0) -> None:
        for j in range(PX):
            for i in range(PX):
                self.image.setXelA(x * PX + i, y * PX + j, colour[0], colour[1], colour[2], alpha)

    def _redraw_static(self, state: Any) -> None:
        world, sim = state.sim.world, state.sim
        found_rooms = set(state.visited)
        rects = {room: rect for room, rect in sim.level.rooms}
        in_found = set()
        for room in found_rooms:
            if room in rects:
                x, y, w, h = rects[room]
                in_found |= {(i, j) for j in range(y, y + h) for i in range(x, x + w)}
        self.image.fill(0, 0, 0)
        self.image.alphaFill(0)
        show = in_found | self.seen
        for (x, y) in show:
            if world.tile_at(x, y) in "# ":
                continue
            self._paint_tile(x, y, FLOOR_ROOM if (x, y) in in_found else FLOOR, 0.95)
        # outline walls around what is shown
        for (x, y) in list(show):
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    nx, ny = x + dx, y + dy
                    if 0 <= nx < self.w and 0 <= ny < self.h and world.tile_at(nx, ny) in "# ":
                        self._paint_tile(nx, ny, WALL, 0.9)
        self.tex.load(self.image)
        # room names (full map) for found rooms
        self.labels.getChildren().detach()
        if self.full:
            for room in found_rooms:
                if room not in rects:
                    continue
                x, y, w, h = rects[room]
                sx, sy = self._to_screen(x + w / 2, y + 0.2)
                t = TextNode("room-name")
                t.setText(state.mission.name_of(room))
                t.setFont(self.font)
                t.setAlign(TextNode.ACenter)
                t.setTextColor(1, 1, 1, 0.95)
                t.setShadow(0.05, 0.05)
                t.setShadowColor(0, 0, 0, 1)
                n = self.labels.attachNewNode(t)
                n.setScale(max(0.028, min(0.045, self.scale * 0.9)))
                n.setPos(sx, 0, sy - 0.035)

    def _square(self, gx: float, gy: float, size: float, colour: tuple[float, float, float, float]) -> None:
        sx, sy = self._to_screen(gx, gy)
        half = max(0.008, size * self.scale / 2)
        cm = CardMaker("m")
        cm.setFrame(sx - half, sx + half, sy - half, sy + half)
        n = self.markers.attachNewNode(cm.generate())
        n.setColor(*colour)

    def _diamond(self, gx: float, gy: float, size: float, colour: tuple[float, float, float, float]) -> None:
        """An infected: a diamond (a square turned 45 degrees) with a dark outline, so it never looks like a terminal."""
        sx, sy = self._to_screen(gx, gy)
        half = max(0.010, size * self.scale / 2)
        for grow, col in ((1.35, (0.05, 0.0, 0.0, 1)), (1.0, colour)):
            cm = CardMaker("infected")
            cm.setFrame(-half * grow, half * grow, -half * grow, half * grow)
            n = self.markers.attachNewNode(cm.generate())
            n.setPos(sx, 0, sy)
            n.setR(45)
            n.setColor(*col)

    def _zombie_icon(self, gx: float, gy: float, size: float) -> None:
        """A small zombie head (skull face: dark eye holes, jagged mouth) over the infected's coloured diamond."""
        if self._icon_tex is None:
            self._icon_tex = zombie_icon_texture()
        sx, sy = self._to_screen(gx, gy)
        half = max(0.012, size * self.scale / 2)
        cm = CardMaker("infected-icon")
        cm.setFrame(-half, half, -half, half)
        n = self.markers.attachNewNode(cm.generate())
        n.setPos(sx, 0, sy)
        n.setTexture(self._icon_tex)
        n.setTransparency(TransparencyAttrib.MAlpha)

    def _ring(self, gx: float, gy: float, w: float, h: float, colour: tuple[float, float, float, float]) -> None:
        ls = LineSegs("ring")
        ls.setThickness(2.0)
        ls.setColor(*colour)
        x0, y0 = self._to_screen(gx, gy)
        x1, y1 = self._to_screen(gx + w, gy + h)
        for a, b in (((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))):
            ls.moveTo(a[0], 0, a[1])
            ls.drawTo(b[0], 0, b[1])
        self.markers.attachNewNode(ls.create())

    def _arrow(self, gx: float, gy: float, heading_deg: float) -> None:
        sx, sy = self._to_screen(gx, gy)
        size = max(0.022, self.scale * 1.3)
        ls = LineSegs("player")
        ls.setThickness(3.0)
        ls.setColor(1, 1, 1, 1)
        pts = [(0, size), (-size * 0.6, -size * 0.6), (0, -size * 0.25), (size * 0.6, -size * 0.6), (0, size)]
        a = math.radians(heading_deg)
        c, s = math.cos(a), math.sin(a)
        first = True
        for px, py in pts:
            rx, ry = px * c - py * s, px * s + py * c
            (ls.moveTo if first else ls.drawTo)(sx + rx, 0, sy + ry)
            first = False
        self.markers.attachNewNode(ls.create())

    def update(self, state: Any, heading_deg: float, aspect: float) -> None:
        if state is not self.state:
            self.build(state)
        if abs(getattr(self, "aspect", 0) - aspect) > 1e-3:
            self.aspect = aspect
            self._layout()
        sim = state.sim
        px, py = sim.player.x, sim.player.y
        r = int(math.ceil(SEEN_RADIUS))
        before = len(self.seen)
        for j in range(int(py) - r, int(py) + r + 1):
            for i in range(int(px) - r, int(px) + r + 1):
                if (i - px) ** 2 + (j - py) ** 2 <= SEEN_RADIUS ** 2 and sim.world.line_of_sight((int(px), int(py)), (i, j)):
                    self.seen.add((i, j))
        key = (len(self.seen), tuple(sorted(state.visited)), self.full)
        if key != self._drawn_key or len(self.seen) != before:
            self._redraw_static(state)
            self._drawn_key = key
        # moving markers
        self.markers.getChildren().detach()
        rects = {room: rect for room, rect in sim.level.rooms}
        found = set(state.visited)
        for room in state.remaining_checkpoints():
            if room in rects:
                x, y, w, h = rects[room]
                self._ring(x, y, w, h, (0.6, 0.8, 1.0, 0.9) if room in found else (0.6, 0.8, 1.0, 0.35))
        for tile, room in sim.level.terminals:
            if room in found or tile in self.seen:
                solved = state.board.slot(room).puzzle.solved
                self._square(tile[0] + 0.5, tile[1] + 0.5, 1.2, (0.35, 1, 0.45, 1) if solved else (1, 0.25, 0.2, 1))
        if sim.level.exit is not None:
            ex, ey = sim.level.exit
            if (ex, ey) in self.seen or any(rects[r][0] <= ex < rects[r][0] + rects[r][2] and rects[r][1] <= ey < rects[r][1] + rects[r][3]
                                            for r in found if r in rects):
                self._square(ex + 0.5, ey + 0.5, 1.4, (0.35, 1, 0.45, 1) if state.can_exit else (1, 0.7, 0.2, 1))
        for room, (dx, dy) in getattr(self, "documents", {}).items():
            if room in found:
                self._square(dx, dy, 0.9, (1, 0.85, 0.3, 1))
        # zombie update: every infected inside a FOUND room or on a corridor tile already SEEN, live, as a diamond in
        # its type's colour; it pulses while it chases or screams. Unexplored places stay dark (fog of war).
        self.enemy_markers = []
        from panda3d.core import ClockObject
        pulse = 1.0 + 0.45 * abs(math.sin(ClockObject.getGlobalClock().getFrameTime() * 6.0))
        for enemy in sim.enemies:
            tile = (int(enemy.x), int(enemy.y))
            in_found = any(rects[r][0] <= tile[0] < rects[r][0] + rects[r][2] and
                           rects[r][1] <= tile[1] < rects[r][1] + rects[r][3] for r in found if r in rects)
            if not (in_found or tile in self.seen):
                continue
            kind = getattr(enemy, "kind", "normal")
            alarmed = enemy.state.name in ("CHASE", "ATTACK") or getattr(enemy, "screaming", 0.0) > 0
            self._diamond(enemy.x, enemy.y, 1.4 * (pulse if alarmed else 1.0), ENEMY_COLOURS.get(kind, ENEMY_COLOURS["normal"]))
            self._zombie_icon(enemy.x, enemy.y, 1.9 * (pulse if alarmed else 1.0))  # final 3D update: a zombie symbol
            if enemy.enemy_id in self.warned:
                size = 3.2 + 1.2 * abs(math.sin(ClockObject.getGlobalClock().getFrameTime() * 5.0))
                self._ring(enemy.x - size / 2, enemy.y - size / 2, size, size, (1.0, 0.85, 0.2, 1))
            self.enemy_markers.append((enemy.enemy_id, kind, round(enemy.x, 2), round(enemy.y, 2), alarmed))
        # Delivery A: hiding spots the player has FOUND (green H squares); the assistant's target pulses
        for spot in getattr(sim, "discovered_spots", ()):
            self._square(spot[0] + 0.5, spot[1] + 0.5, 1.3, (0.25, 0.95, 0.45, 1))
        target = getattr(self, "highlight", None)
        if target is not None:
            size = 2.2 + 1.0 * abs(math.sin(ClockObject.getGlobalClock().getFrameTime() * 5.0))
            self._ring(target[0] + 0.5 - size / 2, target[1] + 0.5 - size / 2, size, size, (1.0, 0.85, 0.25, 1))
        self._arrow(px, py, heading_deg)
        if self.full and hasattr(self, "objective"):
            left = [state.mission.name_of(r) for r in state.remaining_checkpoints()]
            text = f"Terminals solved: {state.solved} of {state.total_puzzles}\n"
            text += ("Still to check: " + ", ".join(left) + "\n") if left else "Every place checked.\n"
            text += "Exit: OPEN - reach it" if state.can_exit else "Exit: locked until every terminal is solved"
            self.objective.setText(text)

    def hide(self) -> None:
        self.root.hide()

    def show(self) -> None:
        self.root.show()


def zombie_icon_texture() -> Texture:
    """32x32 zombie head: a pale skull with dark eye sockets and a jagged mouth, transparent outside."""
    img = PNMImage(32, 32, 4)
    img.alphaFill(0)
    for y in range(32):
        for x in range(32):
            u, v = (x - 15.5) / 15.5, (y - 14.0) / 15.5
            head = u * u / 0.62 + v * v / 0.70 < 1.0 and y < 27
            jaw = 21 <= y < 30 and abs(x - 15.5) < 8.5 - (y - 21) * 0.45
            if not (head or jaw):
                continue
            r = g = b = 0.92
            for ex in (10.0, 21.0):  # eye sockets
                if (x - ex) ** 2 / 9.0 + (y - 14.0) ** 2 / 12.0 < 1.0:
                    r, g, b = 0.75, 0.0, 0.0
            if 22 <= y <= 25 and 9 <= x <= 22 and (x + (y % 2)) % 3 == 0:  # teeth gaps
                r = g = b = 0.05
            img.setXelA(x, y, r, g, b, 1.0)
    tex = Texture("zombie-icon")
    tex.load(img)
    return tex
