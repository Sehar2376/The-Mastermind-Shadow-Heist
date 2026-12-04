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


def available() -> bool:
    return np is not None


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
                keep = keep_fn(cen, size, p[:, :, 2].min(axis=1), p[:, :, 2].max(axis=1))
                kept += int(keep.sum())
                removed += int((~keep).sum())
                if not keep.all():
                    _set_triangles(geom, pi, prim, tri[keep].reshape(-1))
    return kept, removed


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

    def keep_doors(cen, size, zmin, zmax):  # noqa: ANN001
        keep = np.ones(len(cen), bool)
        upper = zmax > FLOOR_Z
        for x0, x1, y0, y1 in cuts:
            inside = (cen[:, 0] >= x0) & (cen[:, 0] <= x1) & (cen[:, 1] >= y0) & (cen[:, 1] <= y1)
            keep &= ~(inside & upper)
        return keep

    def keep_lanes(cen, size, zmin, zmax):  # noqa: ANN001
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
    _filter(skin, holder, lambda c, s, zmin, zmax: zmax <= FLOOR_Z)
    _filter(upper, holder, lambda c, s, zmin, zmax: zmax > FLOOR_Z)
    return upper
