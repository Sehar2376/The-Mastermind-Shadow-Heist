"""Room-model dressing for the 3D levels (Phase 4). Visual only: the grid underneath keeps every collision, door, AI
route and puzzle exactly as before.

For one placed room model (its holder sits at the room's top-left corner, floor plan 0..W x -H..0):
  * carve()  removes the model's wall pieces where a door opens (so the doorway is open), and removes small furniture
             pieces that stand on a walking lane (door to door, door to terminal / notes / exit / start)
  * split()  separates the floor from everything standing on it, so a camera cutaway can clip the upper part
             without cutting holes in the floor
Uses numpy to rewrite triangle lists; without numpy it does nothing (the room is shown as in v3).
"""

from __future__ import annotations

from typing import Any, Iterable

try:  # numpy is listed in requirements-3d.txt; the game still runs without it (no carving)
    import numpy as np
except ImportError:  # pragma: no cover
    np = None

from panda3d.core import GeomTriangles, NodePath

FLOOR_Z = 0.07          # triangles entirely below this (in room units) are floor
DOOR_DEPTH = 0.75       # how far into the room a doorway is cut
LANE_PIECE_MAX = 1.3    # only pieces smaller than this (furniture) are removed from lanes, never walls/floors
PIECE_MAX = 2.3         # 16 Dec 2026: a whole furniture piece (connected mesh part) up to this size is removed at once
PLATFORM_Z = 0.7        # a big piece lower than this (platform, low bed) is walked into: it is removed like furniture
PIECE_MARGIN = 0.12     # a piece counts as standing on a tile when its footprint reaches this far into it


def _positions(vdata) -> Any:  # noqa: ANN001
    """Vertex positions as an (n, 3) float array (any layout panda3d-gltf produces)."""
    fmt = vdata.getFormat()
    for a in range(fmt.getNumArrays()):
        afmt = fmt.getArray(a)
        col = afmt.getColumn("vertex")
        if col is None:
            continue
        arr = vdata.getArray(a)
        raw = memoryview(arr.getHandle().getData()) if hasattr(arr.getHandle(), "getData") else memoryview(arr)
        buf = np.frombuffer(bytes(raw), dtype=np.uint8)
        stride = afmt.getStride()
        n = vdata.getNumRows()
        start = col.getStart()
        width = col.getComponentBytes()
        dtype = np.float32 if width == 4 else np.float64
        rows = buf[: n * stride].reshape(n, stride)[:, start:start + 3 * width]
        return np.frombuffer(rows.tobytes(), dtype=dtype).reshape(n, 3).astype(np.float64)
    return None


def _indices(prim) -> Any:  # noqa: ANN001
    prim = prim.decompose()
    if prim.isIndexed():
        handle = prim.getVertices().getHandle()
        raw = bytes(handle.getData())
        dt = {1: np.uint8, 2: np.uint16, 4: np.uint32}[prim.getIndexStride()]
        idx = np.frombuffer(raw, dtype=dt).astype(np.int64)
    else:
        idx = np.arange(prim.getFirstVertex(), prim.getFirstVertex() + prim.getNumVertices(), dtype=np.int64)
    return prim, idx


def _set_triangles(geom, i: int, prim, keep_idx) -> None:  # noqa: ANN001
    new = GeomTriangles(prim.getUsageHint())
    new.setIndexType(GeomTriangles.NT_uint32)
    data = keep_idx.astype(np.uint32).tobytes()
    arr = new.modifyVertices()
    arr.uncleanSetNumRows(len(keep_idx))
    arr.modifyHandle().copyDataFrom(data)
    geom.setPrimitive(i, new)


def _filter(root: NodePath, holder: NodePath, keep_fn) -> tuple[int, int]:  # noqa: ANN001
    """Keep only the triangles for which keep_fn(centroids, sizes, zmin, zmax) is True. Returns (kept, removed)."""
    kept = removed = 0
    for gnp in root.findAllMatches("**/+GeomNode"):
        mat = gnp.getMat(holder)
        m = np.array([[mat.getCell(r, c) for c in range(4)] for r in range(4)])
        gnode = gnp.node()
        for gi in range(gnode.getNumGeoms()):
            geom = gnode.modifyGeom(gi)
            pos = _positions(geom.getVertexData())
            if pos is None:
                continue
            world = np.c_[pos, np.ones(len(pos))] @ m  # Panda row-vector convention
            for pi in range(geom.getNumPrimitives()):
                prim, idx = _indices(geom.getPrimitive(pi))
                if not isinstance(prim, GeomTriangles) or len(idx) < 3:
                    continue
                tri = idx[: len(idx) // 3 * 3].reshape(-1, 3)
                p = world[tri][:, :, :3]                        # (t, 3, 3)
                cen = p.mean(axis=1)
                size = (p.max(axis=1) - p.min(axis=1))[:, :2].max(axis=1)
                keep = keep_fn(cen, size, p[:, :, 2].min(axis=1), p[:, :, 2].max(axis=1), p)
                kept += int(keep.sum())
                removed += int((~keep).sum())
                if not keep.all():
                    _set_triangles(geom, pi, prim, tri[keep].reshape(-1))
    return kept, removed


def _pieces(tri: Any, pos: Any) -> Any:
    """Label of the connected mesh part (piece of furniture) each triangle belongs to. Vertices at the same position
    count as one (models split vertices along texture seams)."""
    key = np.round(pos * 1e4).astype(np.int64)
    _, vid = np.unique(key, axis=0, return_inverse=True)
    vid = vid.reshape(-1)
    t = vid[tri]                                   # (n, 3) welded vertex ids
    label = np.arange(int(vid.max()) + 1 if len(vid) else 0)
    a = np.r_[t[:, 0], t[:, 1]]
    b = np.r_[t[:, 1], t[:, 2]]
    while True:
        low = np.minimum(label[a], label[b])
        before = label.copy()
        np.minimum.at(label, a, low)
        np.minimum.at(label, b, low)
        label = label[label]
        if np.array_equal(label, before):
            break
    return label[t[:, 0]]


def floor_height(skin: NodePath, holder: NodePath, rect: tuple[int, int, int, int]) -> float:
    """16 Dec 2026: height of a room model's own walking floor (the level with the most upward-facing surface inside
    the room). Some models stand on a thick base (Old Barracks: about chest high), so everyone looked sunk into the
    floor; the caller lowers such a model by this much. 0.0 when the floor is already at ground level."""
    if np is None:
        return 0.0
    x, y, w, h = rect
    area_at: dict[int, float] = {}
    for gnp in skin.findAllMatches("**/+GeomNode"):
        mat = gnp.getMat(holder)
        m = np.array([[mat.getCell(r, c) for c in range(4)] for r in range(4)])
        gnode = gnp.node()
        for gi in range(gnode.getNumGeoms()):
            geom = gnode.getGeom(gi)
            pos = _positions(geom.getVertexData())
            if pos is None:
                continue
            world = (np.c_[pos, np.ones(len(pos))] @ m)[:, :3]
            for pi in range(geom.getNumPrimitives()):
                prim, idx = _indices(geom.getPrimitive(pi))
                if not isinstance(prim, GeomTriangles) or len(idx) < 3:
                    continue
                p = world[idx[: len(idx) // 3 * 3].reshape(-1, 3)]
                n = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
                area = np.linalg.norm(n, axis=1) / 2
                up = np.abs(n[:, 2]) > 0.95 * np.maximum(np.linalg.norm(n, axis=1), 1e-12)
                cen = p.mean(axis=1)
                inside = (cen[:, 0] > 0) & (cen[:, 0] < w) & (cen[:, 1] < 0) & (cen[:, 1] > -h) & (cen[:, 2] < 1.5)
                for z, a in zip(cen[up & inside, 2], area[up & inside]):
                    k = int(round(z / 0.05))
                    area_at[k] = area_at.get(k, 0.0) + float(a)
    if not area_at:
        return 0.0
    bounds = skin.getTightBounds(holder)
    foot = w * h
    if bounds:  # the model may cover only part of the room (narrow models are centred): its own footprint counts
        lo, hi = bounds
        foot = max(0.5, min(w, hi.x) - max(0.0, lo.x)) * max(0.5, min(0.0, hi.y) - max(-h, lo.y))
    k, a = max(area_at.items(), key=lambda kv: kv[1])
    return k * 0.05 if a > 0.3 * foot else 0.0


def clear_pieces(skin: NodePath, holder: NodePath, rect: tuple[int, int, int, int],
                 clear_tiles: Iterable[tuple[int, int]]) -> int:
    """16 Dec 2026: remove every WHOLE piece of furniture that stands on one of `clear_tiles` (walking lanes, patrol
    routes, the game's own props). Before, single triangles were cut out, which left furniture sliced in half and
    pieces floating in or over other pieces. Walls, floors and pieces bigger than PIECE_MAX stay. Returns the number
    of triangles removed."""
    if np is None:
        return 0
    x, y, w, h = rect
    tiles = [(tx - x, ty - y) for tx, ty in clear_tiles if x <= tx < x + w and y <= ty < y + h]
    if not tiles:
        return 0
    removed = 0
    for gnp in skin.findAllMatches("**/+GeomNode"):
        mat = gnp.getMat(holder)
        m = np.array([[mat.getCell(r, c) for c in range(4)] for r in range(4)])
        gnode = gnp.node()
        for gi in range(gnode.getNumGeoms()):
            geom = gnode.modifyGeom(gi)
            pos = _positions(geom.getVertexData())
            if pos is None:
                continue
            world = (np.c_[pos, np.ones(len(pos))] @ m)[:, :3]
            for pi in range(geom.getNumPrimitives()):
                prim, idx = _indices(geom.getPrimitive(pi))
                if not isinstance(prim, GeomTriangles) or len(idx) < 3:
                    continue
                tri = idx[: len(idx) // 3 * 3].reshape(-1, 3)
                label = _pieces(tri, world)
                p = world[tri]
                drop = np.zeros(len(tri), bool)
                for lab in np.unique(label):
                    sel = label == lab
                    q = p[sel].reshape(-1, 3)
                    lo, hi = q.min(axis=0), q.max(axis=0)
                    big = max(hi[0] - lo[0], hi[1] - lo[1]) > PIECE_MAX
                    if hi[2] <= FLOOR_Z or (big and hi[2] >= PLATFORM_Z):
                        continue  # floor and rugs, walls, big tall fixed parts (a big LOW piece is a platform: removed)
                    for lx, ly in tiles:  # tile lx..lx+1, holder y -(ly+1)..-ly
                        if (lo[0] < lx + 1 - PIECE_MARGIN and hi[0] > lx + PIECE_MARGIN
                                and lo[1] < -ly - PIECE_MARGIN and hi[1] > -ly - 1 + PIECE_MARGIN):
                            drop |= sel
                            break
                if drop.any():
                    removed += int(drop.sum())
                    _set_triangles(geom, pi, prim, tri[~drop].reshape(-1))
    return removed


def carve(skin: NodePath, holder: NodePath, rect: tuple[int, int, int, int], door_tiles: Iterable[tuple[int, int]],
          lane_tiles: Iterable[tuple[int, int]]) -> dict[str, int]:
    """Open the doorways and clear the walking lanes of one room model (in place)."""
    if np is None:
        return {"doorway_removed": 0, "lane_removed": 0}
    x, y, w, h = rect
    cuts = []  # boxes in holder coordinates: (x0, x1, y0, y1) with holder y = -(grid y - room y)
    for dx, dy in door_tiles:
        lx = dx - x
        if dy < y:            # door above the room: cut the top band
            cuts.append((lx, lx + 1, -DOOR_DEPTH, 0.6))
        elif dy >= y + h:     # below
            cuts.append((lx, lx + 1, -h - 0.6, -h + DOOR_DEPTH))
        elif dx < x:          # left
            ly = dy - y
            cuts.append((-0.6, DOOR_DEPTH, -(ly + 1), -ly))
        else:                 # right
            ly = dy - y
            cuts.append((w - DOOR_DEPTH, w + 0.6, -(ly + 1), -ly))
    lanes = [(tx - x, ty - y) for tx, ty in lane_tiles if x <= tx < x + w and y <= ty < y + h]

    def keep_doors(cen, size, zmin, zmax, p):  # noqa: ANN001
        # 19 Dec 2026: a wall triangle that reaches INTO the doorway is removed too (before, only triangles whose
        # centre was inside: the rest stayed as long spikes across the opening, very visible from the eagle eye)
        keep = np.ones(len(cen), bool)
        upper = zmax > FLOOR_Z
        lo, hi = p[:, :, :2].min(axis=1), p[:, :, :2].max(axis=1)
        for x0, x1, y0, y1 in cuts:
            inside = (cen[:, 0] >= x0) & (cen[:, 0] <= x1) & (cen[:, 1] >= y0) & (cen[:, 1] <= y1)
            ox = np.minimum(hi[:, 0], x1) - np.maximum(lo[:, 0], x0)
            oy = np.minimum(hi[:, 1], y1) - np.maximum(lo[:, 1], y0)
            reaches = (ox > 0.12) & (oy > 0.12) & (size < 3.0)  # never a whole long wall or the floor
            keep &= ~((inside | reaches) & upper)
        return keep

    def keep_lanes(cen, size, zmin, zmax, _p):  # noqa: ANN001
        keep = np.ones(len(cen), bool)
        small = (size < LANE_PIECE_MAX) & (zmax > FLOOR_Z) & (zmin < 1.6)
        for lx, ly in lanes:
            inside = (cen[:, 0] >= lx + 0.05) & (cen[:, 0] <= lx + 0.95) & (cen[:, 1] <= -ly - 0.05) & (cen[:, 1] >= -ly - 0.95)
            keep &= ~(inside & small)
        return keep

    _, door_removed = _filter(skin, holder, keep_doors)
    _, lane_removed = _filter(skin, holder, keep_lanes) if lanes else (0, 0)
    return {"doorway_removed": door_removed, "lane_removed": lane_removed}


def split(skin: NodePath, holder: NodePath) -> NodePath:
    """Move everything above the floor into a copy ("upper") and keep only the floor in `skin`. Returns upper."""
    upper = skin.copyTo(holder)
    upper.setName("room-upper")
    if np is None:
        skin.hide()  # nothing to split: the whole model is in `upper`
        return upper
    _filter(skin, holder, lambda c, s, zmin, zmax, _p: zmax <= FLOOR_Z)
    _filter(upper, holder, lambda c, s, zmin, zmax, _p: zmax > FLOOR_Z)
    return upper
