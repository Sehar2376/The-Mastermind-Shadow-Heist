"""Delivery B: the modelled architecture of a 3D level, built from the level grid.

The grid (world/) still decides every collision, door and AI route. This module only BUILDS MESHES around it:
  * walls with real depth: a wainscot panel, a baseboard, a chair rail, a top cornice and pilasters
  * a ceiling over every walkable tile, with cross beams in corridors and recessed light fittings
  * corridor services: two pipes with brackets along the walls, a cable tray, wall vents and floor edge strips
  * door frames (posts, a header with a status lamp) and two-leaf sliding doors that open into the wall
Everything is merged into a few GeomNodes (fast), with normals and UVs so it is lit (and shadowed with the shader
pipeline). Deterministic: the same level always looks the same.

Coordinates: tile (x, y) covers world X x..x+1 and Y -y-1..-y (north = +Y), the same mapping as field_view.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field
from typing import Any

from panda3d.core import (Geom, GeomNode, GeomTriangles, GeomVertexData, GeomVertexFormat, GeomVertexWriter, NodePath,
                          Vec3)

CEILING = 1.78          # ceiling height (world units; a tile is about 1.6 m, so about 2.8 m)
DOOR_HEIGHT = 1.30      # door opening height
WAINSCOT = 0.42         # top of the lower wall panel
PIPE_Z = (1.60, 1.69)   # corridor pipes (above the camera's height)
LIGHT_EVERY = 3         # corridor tiles between ceiling light fittings

WALL_COL = (0.46, 0.44, 0.43, 1)
PANEL_COL = (0.24, 0.20, 0.20, 1)
TRIM_COL = (0.16, 0.13, 0.13, 1)
PIPE_COL = (0.38, 0.30, 0.24, 1)
RUST_COL = (0.42, 0.20, 0.12, 1)
CEIL_COL = (0.22, 0.21, 0.22, 1)
BEAM_COL = (0.14, 0.12, 0.12, 1)
FRAME_COL = (0.20, 0.18, 0.19, 1)
LEAF_COL = (0.42, 0.36, 0.34, 1)
STRIPE_COL = (0.85, 0.62, 0.10, 1)


# 13 Dec 2026: the shader pipeline (simplepbr) reads vertex colours as linear light, so the plaster colour 0.46 showed
# as about 0.71: pale, almost white walls. The views set this to True when the shader pipeline is on; the lit
# architecture meshes then store their colours as linear light and look as designed. Fixed-function lighting: unchanged.
LINEAR_COLOURS = False


def _to_linear(colour):  # noqa: ANN001, ANN202
    """sRGB colour (r, g, b, a) -> linear light; alpha unchanged."""
    def one(c: float) -> float:
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return (one(colour[0]), one(colour[1]), one(colour[2]), colour[3])


class Mesh:
    """Collects triangles (position, normal, colour, uv) and makes one GeomNode."""

    def __init__(self, name: str, linear: bool = False) -> None:
        self.name = name
        self.linear = linear  # 13 Dec 2026: colours given in sRGB, written as linear light (shader pipeline only)
        self.vdata = GeomVertexData(name, GeomVertexFormat.getV3n3c4t2(), Geom.UHStatic)
        self.v = GeomVertexWriter(self.vdata, "vertex")
        self.n = GeomVertexWriter(self.vdata, "normal")
        self.c = GeomVertexWriter(self.vdata, "color")
        self.t = GeomVertexWriter(self.vdata, "texcoord")
        self.tris = GeomTriangles(Geom.UHStatic)
        self.tris.setIndexType(Geom.NT_uint32)  # big meshes pass 65 535 vertices (16-bit indices would wrap)
        self.count = 0
        self.quads = 0

    def quad(self, p0, p1, p2, p3, normal, colour, uv=((0, 0), (1, 0), (1, 1), (0, 1))) -> None:  # noqa: ANN001
        """Four corners counter-clockwise as seen from the side the normal points to."""
        for p, (u, w) in zip((p0, p1, p2, p3), uv):
            self.v.addData3(*p)
            self.n.addData3(*normal)
            self.c.addData4(*(_to_linear(colour) if self.linear else colour))
            self.t.addData2(u, w)
        i = self.count
        self.tris.addVertices(i, i + 1, i + 2)
        self.tris.addVertices(i, i + 2, i + 3)
        self.count += 4
        self.quads += 1

    def box(self, lo, hi, colour, uv_scale: float = 1.0, skip: tuple[str, ...] = ()) -> None:  # noqa: ANN001
        """An axis-aligned box (lo, hi corners). `skip` faces: 'bottom', 'top', 'n', 's', 'e', 'w'."""
        x0, y0, z0 = lo
        x1, y1, z1 = hi
        sx, sy, sz = (x1 - x0) * uv_scale, (y1 - y0) * uv_scale, (z1 - z0) * uv_scale
        if "top" not in skip:
            self.quad((x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1), (0, 0, 1), colour,
                      ((0, 0), (sx, 0), (sx, sy), (0, sy)))
        if "bottom" not in skip:
            self.quad((x0, y1, z0), (x1, y1, z0), (x1, y0, z0), (x0, y0, z0), (0, 0, -1), colour,
                      ((0, 0), (sx, 0), (sx, sy), (0, sy)))
        if "s" not in skip:
            self.quad((x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1), (0, -1, 0), colour,
                      ((0, 0), (sx, 0), (sx, sz), (0, sz)))
        if "n" not in skip:
            self.quad((x1, y1, z0), (x0, y1, z0), (x0, y1, z1), (x1, y1, z1), (0, 1, 0), colour,
                      ((0, 0), (sx, 0), (sx, sz), (0, sz)))
        if "w" not in skip:
            self.quad((x0, y1, z0), (x0, y0, z0), (x0, y0, z1), (x0, y1, z1), (-1, 0, 0), colour,
                      ((0, 0), (sy, 0), (sy, sz), (0, sz)))
        if "e" not in skip:
            self.quad((x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1), (1, 0, 0), colour,
                      ((0, 0), (sy, 0), (sy, sz), (0, sz)))

    def cylinder(self, a, b, radius: float, colour, segments: int = 8) -> None:  # noqa: ANN001
        """A capped-free tube from point a to point b (axis-aligned or not)."""
        ax, ay, az = a
        d = Vec3(b[0] - ax, b[1] - ay, b[2] - az)
        length = d.length()
        if length < 1e-6:
            return
        d /= length
        up = Vec3(0, 0, 1) if abs(d.z) < 0.9 else Vec3(1, 0, 0)
        u = d.cross(up)
        u.normalize()
        w = d.cross(u)
        for k in range(segments):
            t0, t1 = 2 * math.pi * k / segments, 2 * math.pi * (k + 1) / segments
            n0 = u * math.cos(t0) + w * math.sin(t0)
            n1 = u * math.cos(t1) + w * math.sin(t1)
            p0 = Vec3(ax, ay, az) + n0 * radius
            p1 = Vec3(ax, ay, az) + n1 * radius
            p2 = p1 + d * length
            p3 = p0 + d * length
            nm = (n0 + n1) * 0.5
            nm.normalize()
            self.quad(tuple(p0), tuple(p1), tuple(p2), tuple(p3), tuple(nm), colour,
                      ((k / segments, 0), ((k + 1) / segments, 0), ((k + 1) / segments, length), (k / segments, length)))

    def node(self) -> NodePath:
        geom = Geom(self.vdata)
        geom.addPrimitive(self.tris)
        gn = GeomNode(self.name)
        gn.addGeom(geom)
        return NodePath(gn)


@dataclass
class Built:
    """What build() made: the scene nodes plus data the view animates or lights."""

    root: NodePath
    lights: list[tuple[tuple[float, float, float], tuple[float, float, float], str]] = field(default_factory=list)
    fixtures: list[NodePath] = field(default_factory=list)     # glowing light fittings (flicker)
    doors: dict[tuple[int, int], dict] = field(default_factory=dict)  # tile -> {'holder', 'leaves', 'axis', 'lamp'}
    stats: dict[str, int] = field(default_factory=dict)
    corridor_tiles: set = field(default_factory=set)
    ceiling: NodePath | None = None


def _walkable(ch: str) -> bool:
    return ch not in "# "


def build(world: Any, rooms: tuple, wall_tex: Any = None, ceil_tex: Any = None, seed: str = "") -> Built:  # noqa: C901
    """Build the modelled architecture for one level grid."""
    root = NodePath("walls")  # the modelled architecture (kept under the old node name "walls")
    rng = random.Random(f"arch:{seed}")
    rects = {name: rect for name, rect in rooms}

    def room_of(x: int, y: int) -> str | None:
        for name, (rx, ry, rw, rh) in rects.items():
            if rx <= x < rx + rw and ry <= y < ry + rh:
                return name
        return None

    walls = Mesh("arch-walls", linear=LINEAR_COLOURS)       # textured plaster
    trims = Mesh("arch-trims", linear=LINEAR_COLOURS)       # panels, baseboards, rails, pilasters, frames (untextured, vertex colour)
    services = Mesh("arch-services", linear=LINEAR_COLOURS)  # pipes, trays, vents, brackets
    ceiling = Mesh("arch-ceiling", linear=LINEAR_COLOURS)
    floor_marks = Mesh("arch-floor-marks", linear=LINEAR_COLOURS)
    out = Built(root)
    corridor: set[tuple[int, int]] = set()
    W, H = world.width, world.height
    for y in range(H):
        for x in range(W):
            ch = world.tile_at(x, y)
            if _walkable(ch) and ch != "D" and room_of(x, y) is None:
                corridor.add((x, y))
    out.corridor_tiles = corridor
    sides = {"n": (0, -1), "s": (0, 1), "e": (1, 0), "w": (-1, 0)}  # grid neighbour per side
    for y in range(H):
        for x in range(W):
            ch = world.tile_at(x, y)
            if not _walkable(ch):
                continue
            X0, X1, Y0, Y1 = x, x + 1, -y - 1, -y  # world rectangle of the tile
            in_corridor = (x, y) in corridor
            # ceiling tile (facing down) with a recessed seam pattern given by the texture
            ceiling.quad((X0, Y0, CEILING), (X0, Y1, CEILING), (X1, Y1, CEILING), (X1, Y0, CEILING), (0, 0, -1),
                         CEIL_COL, ((0, 0), (0, 1), (1, 1), (1, 0)))
            if ch == "D":
                continue  # door tiles get a frame and leaves (below); their side walls come from the wall test
            for side, (dx, dy) in sides.items():
                nx, ny = x + dx, y + dy
                if world.in_bounds(nx, ny) and _walkable(world.tile_at(nx, ny)):
                    continue
                # the wall face on this side of the tile, facing into the tile
                if side == "n":
                    a, b, nrm, along = (X1, Y1), (X0, Y1), (0, -1, 0), (-1, 0)
                elif side == "s":
                    a, b, nrm, along = (X0, Y0), (X1, Y0), (0, 1, 0), (1, 0)
                elif side == "e":
                    a, b, nrm, along = (X1, Y0), (X1, Y1), (-1, 0, 0), (0, 1)
                else:
                    a, b, nrm, along = (X0, Y1), (X0, Y0), (1, 0, 0), (0, -1)
                # counter-clockwise as seen from inside the tile (b is on the viewer's left)
                walls.quad((b[0], b[1], 0), (a[0], a[1], 0), (a[0], a[1], CEILING), (b[0], b[1], CEILING), nrm, WALL_COL,
                           ((0, 0), (1, 0), (1, CEILING), (0, CEILING)))
                _wall_details(trims, services, a, b, nrm, in_corridor, x, y, rng)
                out.stats["wall_faces"] = out.stats.get("wall_faces", 0) + 1
            if in_corridor:
                _corridor_details(trims, services, ceiling, floor_marks, world, x, y, out, rng)
    # doors: a frame and two sliding leaves per door tile
    for (x, y) in world.find("D"):
        out.doors[(x, y)] = _door(root, trims, world, x, y)
    # recessed ceiling lights in rooms (one or two per room; the room's own lamp position)
    for name, (rx, ry, rw, rh) in rooms:
        spots = [(rx + rw / 2, ry + rh / 2)] if rw * rh < 30 else [(rx + rw * 0.3, ry + rh / 2), (rx + rw * 0.7, ry + rh / 2)]
        for k, (lx, ly) in enumerate(spots):
            _fixture(trims, lx, ly, 0.7, 0.18)
            out.lights.append(((lx, -ly, CEILING - 0.12), (0.95, 0.80, 0.62), f"room:{name}:{k}"))
    for mesh, name in ((walls, "walls"), (trims, "trims"), (services, "services"), (ceiling, "ceiling"),
                       (floor_marks, "floor")):
        out.stats[f"quads_{name}"] = mesh.quads
        if mesh.quads == 0:
            continue
        np_ = mesh.node()
        np_.reparentTo(root)
        if name == "services":
            np_.setTwoSided(True)  # tubes: drawn from every side
        if name == "walls" and wall_tex is not None:
            np_.setTexture(wall_tex, 1)
        if name == "ceiling":
            if ceil_tex is not None:
                np_.setTexture(ceil_tex, 1)
            out.ceiling = np_
    out.stats["lights"] = len(out.lights)
    out.stats["doors"] = len(out.doors)
    out.stats["corridor_tiles"] = len(corridor)
    return out


def _wall_details(trims: Mesh, services: Mesh, a, b, nrm, corridor: bool, x: int, y: int,  # noqa: ANN001, PLR0913
                  rng: random.Random) -> None:
    """Depth on one wall face: wainscot panel, baseboard, chair rail, cornice; a pilaster on every second tile."""
    nx, ny = nrm[0], nrm[1]
    ax, ay = a
    bx, by = b

    def slab(z0: float, z1: float, depth: float, colour, inset: float = 0.0) -> None:  # noqa: ANN001
        # a thin box lying against the wall face between a and b (shrunk by `inset` at both ends)
        ux, uy = (bx - ax), (by - ay)
        p0 = (ax + ux * inset, ay + uy * inset)
        p1 = (bx - ux * inset, by - uy * inset)
        q0 = (p0[0] + nx * depth, p0[1] + ny * depth)
        q1 = (p1[0] + nx * depth, p1[1] + ny * depth)
        lo = (min(p0[0], p1[0], q0[0], q1[0]), min(p0[1], p1[1], q0[1], q1[1]), z0)
        hi = (max(p0[0], p1[0], q0[0], q1[0]), max(p0[1], p1[1], q0[1], q1[1]), z1)
        trims.box(lo, hi, colour, skip=("bottom",))

    slab(0.0, WAINSCOT, 0.022, PANEL_COL)              # lower panel
    slab(0.0, 0.07, 0.04, TRIM_COL)                    # baseboard
    slab(WAINSCOT, WAINSCOT + 0.035, 0.035, TRIM_COL)  # chair rail
    slab(CEILING - 0.08, CEILING, 0.05, TRIM_COL)      # cornice
    if (x + y) % 2 == 0:  # a pilaster (structural rib) at the start of every second tile
        ux, uy = (bx - ax), (by - ay)
        cx, cy = ax + ux * 0.04, ay + uy * 0.04
        lo = (min(cx, cx + ux * 0.09 + nx * 0.07), min(cy, cy + uy * 0.09 + ny * 0.07), 0.0)
        hi = (max(cx, cx + ux * 0.09 + nx * 0.07), max(cy, cy + uy * 0.09 + ny * 0.07), CEILING)
        trims.box(lo, hi, TRIM_COL, skip=("bottom", "top"))
    if not corridor and rng.random() < 0.10:  # an air vent high on a room wall
        mx, my = (ax + bx) / 2 + nx * 0.02, (ay + by) / 2 + ny * 0.02
        half = 0.16
        lo = (min(mx - abs(ny) * half, mx + nx * 0.03), min(my - abs(nx) * half, my + ny * 0.03), 1.18)
        hi = (max(mx + abs(ny) * half, mx + nx * 0.03), max(my + abs(nx) * half, my + ny * 0.03), 1.40)
        services.box(lo, hi, (0.30, 0.30, 0.31, 1), skip=("bottom",))
        for k in range(4):  # louvre slats
            z = 1.21 + k * 0.05
            services.box((lo[0] - abs(nx) * 0.01, lo[1] - abs(ny) * 0.01, z),
                         (hi[0] + abs(nx) * 0.01, hi[1] + abs(ny) * 0.01, z + 0.012), (0.12, 0.12, 0.12, 1))


def _corridor_details(trims: Mesh, services: Mesh, ceiling: Mesh, floor_marks: Mesh, world: Any,  # noqa: PLR0913
                      x: int, y: int, out: Built, rng: random.Random) -> None:
    """Pipes and a cable tray along corridor walls, a cross beam, floor edge stripes and a light every few tiles."""
    X0, X1, Y0, Y1 = x, x + 1, -y - 1, -y
    walk = lambda gx, gy: world.in_bounds(gx, gy) and _walkable(world.tile_at(gx, gy))  # noqa: E731
    ns_open = walk(x, y - 1) or walk(x, y + 1)
    ew_open = walk(x - 1, y) or walk(x + 1, y)
    runs_ew = ew_open and not ns_open
    runs_ns = ns_open and not ew_open
    if runs_ew or not (runs_ew or runs_ns):
        # pipes along the north wall (if there is one), a tray along the south wall
        if not walk(x, y - 1):
            for k, z in enumerate(PIPE_Z):
                services.cylinder((X0, Y1 - 0.09 - 0.07 * k, z), (X1, Y1 - 0.09 - 0.07 * k, z), 0.032,
                                  RUST_COL if (x + k) % 5 == 0 else PIPE_COL)
            services.box((X0 + 0.45, Y1 - 0.20, PIPE_Z[0] - 0.05), (X0 + 0.52, Y1, PIPE_Z[1] + 0.05), TRIM_COL)
        if not walk(x, y + 1):
            services.box((X0, Y0 + 0.04, 1.55), (X1, Y0 + 0.20, 1.58), (0.22, 0.22, 0.23, 1))
            services.box((X0, Y0 + 0.19, 1.55), (X1, Y0 + 0.20, 1.61), (0.22, 0.22, 0.23, 1))
        trims.box((X0 + 0.46, Y0, CEILING - 0.10), (X0 + 0.54, Y1, CEILING), BEAM_COL, skip=("top",))
        floor_marks.box((X0, Y1 - 0.06, 0.0), (X1, Y1 - 0.02, 0.006), STRIPE_COL, skip=("bottom",))
        floor_marks.box((X0, Y0 + 0.02, 0.0), (X1, Y0 + 0.06, 0.006), STRIPE_COL, skip=("bottom",))
        along_index = x
    else:
        if not walk(x - 1, y):
            for k, z in enumerate(PIPE_Z):
                services.cylinder((X0 + 0.09 + 0.07 * k, Y0, z), (X0 + 0.09 + 0.07 * k, Y1, z), 0.032,
                                  RUST_COL if (y + k) % 5 == 0 else PIPE_COL)
            services.box((X0, Y0 + 0.45, PIPE_Z[0] - 0.05), (X0 + 0.20, Y0 + 0.52, PIPE_Z[1] + 0.05), TRIM_COL)
        if not walk(x + 1, y):
            services.box((X1 - 0.20, Y0, 1.55), (X1 - 0.04, Y1, 1.58), (0.22, 0.22, 0.23, 1))
            services.box((X1 - 0.20, Y0, 1.55), (X1 - 0.19, Y1, 1.61), (0.22, 0.22, 0.23, 1))
        trims.box((X0, Y0 + 0.46, CEILING - 0.10), (X1, Y0 + 0.54, CEILING), BEAM_COL, skip=("top",))
        floor_marks.box((X0 + 0.02, Y0, 0.0), (X0 + 0.06, Y1, 0.006), STRIPE_COL, skip=("bottom",))
        floor_marks.box((X1 - 0.06, Y0, 0.0), (X1 - 0.02, Y1, 0.006), STRIPE_COL, skip=("bottom",))
        along_index = y
    if along_index % LIGHT_EVERY == 0:
        _fixture(trims, x + 0.5, y + 0.5, 0.42, 0.10)
        colour = (0.85, 0.30, 0.22) if rng.random() < 0.35 else (0.80, 0.72, 0.60)  # some emergency-red lights
        out.lights.append(((x + 0.5, -y - 0.5, CEILING - 0.10), colour, f"corridor:{x},{y}"))


def _fixture(trims: Mesh, gx: float, gy: float, length: float, width: float) -> None:
    """A recessed light housing (dark frame); the glowing panel itself is a separate node (see light_panels)."""
    wx, wy = gx, -gy
    trims.box((wx - length / 2 - 0.03, wy - width / 2 - 0.03, CEILING - 0.035), (wx + length / 2 + 0.03,
              wy + width / 2 + 0.03, CEILING), FRAME_COL, skip=("top",))


def light_panel(parent: NodePath, pos: tuple[float, float, float], colour: tuple[float, float, float],
                length: float = 0.42, width: float = 0.10) -> NodePath:
    """The glowing face of a light fitting: an unlit emissive panel just under the housing."""
    mesh = Mesh("light-panel")
    x, y, z = pos
    zz = CEILING - 0.037
    mesh.quad((x - length / 2, y - width / 2, zz), (x - length / 2, y + width / 2, zz), (x + length / 2, y + width / 2, zz),
              (x + length / 2, y - width / 2, zz), (0, 0, -1), (*colour, 1))
    node = mesh.node()
    node.reparentTo(parent)
    node.setLightOff(1)
    return node


def _door(root: NodePath, trims: Mesh, world: Any, x: int, y: int) -> dict:
    """A door frame (two posts and a header with a status lamp) and two leaves that slide apart into the walls."""
    # passage direction: walls left and right -> the passage runs north-south and the door plane runs along X
    along_x = world.tile_at(x - 1, y) in "# " and world.tile_at(x + 1, y) in "# "
    X0, X1, Y0, Y1 = x, x + 1, -y - 1, -y
    cx, cy = x + 0.5, -y - 0.5
    post, depth = 0.09, 0.16
    if along_x:
        trims.box((X0, cy - depth, 0), (X0 + post, cy + depth, CEILING), FRAME_COL)
        trims.box((X1 - post, cy - depth, 0), (X1, cy + depth, CEILING), FRAME_COL)
        trims.box((X0, cy - depth, DOOR_HEIGHT), (X1, cy + depth, CEILING), FRAME_COL)
        trims.box((X0 + 0.25, cy - depth - 0.01, DOOR_HEIGHT + 0.10), (X1 - 0.25, cy - depth, DOOR_HEIGHT + 0.16),
                  STRIPE_COL)
        trims.box((X0 + 0.25, cy + depth, DOOR_HEIGHT + 0.10), (X1 - 0.25, cy + depth + 0.01, DOOR_HEIGHT + 0.16),
                  STRIPE_COL)
    else:
        trims.box((cx - depth, Y0, 0), (cx + depth, Y0 + post, CEILING), FRAME_COL)
        trims.box((cx - depth, Y1 - post, 0), (cx + depth, Y1, CEILING), FRAME_COL)
        trims.box((cx - depth, Y0, DOOR_HEIGHT), (cx + depth, Y1, CEILING), FRAME_COL)
        trims.box((cx - depth - 0.01, Y0 + 0.25, DOOR_HEIGHT + 0.10), (cx - depth, Y1 - 0.25, DOOR_HEIGHT + 0.16),
                  STRIPE_COL)
        trims.box((cx + depth, Y0 + 0.25, DOOR_HEIGHT + 0.10), (cx + depth + 0.01, Y1 - 0.25, DOOR_HEIGHT + 0.16),
                  STRIPE_COL)
    holder = root.attachNewNode(f"door-{x}-{y}")
    holder.setPos(cx, cy, 0)
    leaves = []
    half = 0.5 - post
    for sign in (-1, 1):
        mesh = Mesh("door-leaf", linear=LINEAR_COLOURS)
        if along_x:
            mesh.box((sign * half if sign < 0 else 0, -0.04, 0), (0 if sign < 0 else half, 0.04, DOOR_HEIGHT), LEAF_COL)
            mesh.box((sign * half if sign < 0 else 0, -0.05, 0.55), (0 if sign < 0 else half, 0.05, 0.60), STRIPE_COL)
            mesh.box((-0.012 if sign < 0 else 0, -0.05, 0.05), (0 if sign < 0 else 0.012, 0.05, DOOR_HEIGHT - 0.05),
                     TRIM_COL)
        else:
            mesh.box((-0.04, sign * half if sign < 0 else 0, 0), (0.04, 0 if sign < 0 else half, DOOR_HEIGHT), LEAF_COL)
            mesh.box((-0.05, sign * half if sign < 0 else 0, 0.55), (0.05, 0 if sign < 0 else half, 0.60), STRIPE_COL)
            mesh.box((-0.05, -0.012 if sign < 0 else 0, 0.05), (0.05, 0 if sign < 0 else 0.012, DOOR_HEIGHT - 0.05),
                     TRIM_COL)
        leaf = mesh.node()
        leaf.reparentTo(holder)
        leaves.append((leaf, sign))
    lamp = Mesh("door-lamp")
    if along_x:
        lamp.box((-0.05, -depth - 0.03, DOOR_HEIGHT + 0.22), (0.05, depth + 0.03, DOOR_HEIGHT + 0.28), (1, 1, 1, 1))
    else:
        lamp.box((-depth - 0.03, -0.05, DOOR_HEIGHT + 0.22), (depth + 0.03, 0.05, DOOR_HEIGHT + 0.28), (1, 1, 1, 1))
    lamp_np = lamp.node()
    lamp_np.reparentTo(holder)
    lamp_np.setLightOff(1)
    return {"holder": holder, "leaves": leaves, "along_x": along_x, "lamp": lamp_np, "half": half}
