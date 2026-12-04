"""Build a walkable field level from a mission's map (rooms and paths), so field mode uses the REAL campaign levels.

Layout rule: rooms are put in columns by their distance (in rooms) from the start; each room is a 7 x 5 chamber.
Every path of the mission becomes an L-shaped one-tile corridor between the two room centres, so rooms that are
connected in the mission are connected on the grid, and the level is solvable whenever the mission is.

Infected patrols (not story data, so they come from a fixed rule): levels get more infected the later they are
(1 in Mission 1, 2 in Mission 2, 3 in Mission 3); each patrols between a far room and one of its neighbours, never the start room.
"""

from __future__ import annotations

from ds.queue import Queue
from mission.models import Mission
from world.simulation import Level

ROOM_W, ROOM_H, GAP = 7, 5, 5


def _layers(mission: Mission) -> dict[str, int]:
    """Distance in rooms from the start (BFS), treating every path as two-way. Rooms not reachable get the last layer."""
    near: dict[str, list[str]] = {loc.id: [] for loc in mission.locations}
    for c in mission.connections:
        near[c.a].append(c.b)
        near[c.b].append(c.a)
    layer = {mission.start: 0}
    queue: Queue[str] = Queue()
    queue.enqueue(mission.start)
    while not queue.is_empty():
        here = queue.dequeue()
        for other in near[here]:
            if other not in layer:
                layer[other] = layer[here] + 1
                queue.enqueue(other)
    last = max(layer.values()) + 1
    for loc in mission.locations:
        layer.setdefault(loc.id, last)
    return layer


def build_level(mission: Mission, puzzle_rooms: tuple[str, ...], enemy_count: int) -> Level:
    """The level for one mission. `puzzle_rooms` get a terminal; `enemy_count` infected patrol it."""
    layer = _layers(mission)
    columns: dict[int, list[str]] = {}
    for loc in mission.locations:  # file order keeps the layout the same every time
        columns.setdefault(layer[loc.id], []).append(loc.id)
    origin: dict[str, tuple[int, int]] = {}
    for col, ids in columns.items():
        for row, room in enumerate(ids):
            origin[room] = (1 + col * (ROOM_W + GAP), 1 + row * (ROOM_H + 3))
    width = max(x for x, _ in origin.values()) + ROOM_W + 2
    height = max(y for _, y in origin.values()) + ROOM_H + 2
    grid = [["#"] * width for _ in range(height)]

    def centre(room: str) -> tuple[int, int]:
        x, y = origin[room]
        return x + ROOM_W // 2, y + ROOM_H // 2

    for room, (x, y) in origin.items():
        for j in range(y, y + ROOM_H):
            for i in range(x, x + ROOM_W):
                grid[j][i] = "."
    for c in mission.connections:  # a corridor: along the row of A to the column of B, then along that column
        (ax, ay), (bx, by) = centre(c.a), centre(c.b)
        for i in range(min(ax, bx), max(ax, bx) + 1):
            grid[ay][i] = "."
        for j in range(min(ay, by), max(ay, by) + 1):
            grid[j][bx] = "."

    # automatic doors: a corridor tile that touches a room's edge from outside, with wall on both sides, is a doorway
    inside = {(i, j) for (x, y) in origin.values() for j in range(y, y + ROOM_H) for i in range(x, x + ROOM_W)}
    for (x, y) in origin.values():
        edge = [(i, y - 1, 0) for i in range(x, x + ROOM_W)] + [(i, y + ROOM_H, 0) for i in range(x, x + ROOM_W)] \
            + [(x - 1, j, 1) for j in range(y, y + ROOM_H)] + [(x + ROOM_W, j, 1) for j in range(y, y + ROOM_H)]
        for i, j, vertical in edge:
            if not (0 <= j < height and 0 <= i < width) or grid[j][i] != "." or (i, j) in inside:
                continue
            sides = ((i - 1, j), (i + 1, j)) if vertical == 0 else ((i, j - 1), (i, j + 1))
            if all(0 <= a < width and 0 <= b < height and grid[b][a] == "#" for a, b in sides):
                grid[j][i] = "D"

    terminals = []
    for room in puzzle_rooms:
        if room in origin:
            tx, ty = origin[room][0] + 1, origin[room][1] + 1  # a corner: off the corridors, which run through the centre
            grid[ty][tx] = "T"
            terminals.append(((tx, ty), room))
    sx, sy = centre(mission.start)
    gx, gy = centre(mission.goal)
    grid[sy][sx] = "S"
    exit_tile = (gx + 2, gy) if mission.goal != mission.start else (gx - 2, gy)
    grid[exit_tile[1]][exit_tile[0]] = "X"

    near: dict[str, list[str]] = {loc.id: [] for loc in mission.locations}
    for c in mission.connections:
        near[c.a].append(c.b)
        near[c.b].append(c.a)
    far_first = sorted((r for r in origin if r != mission.start), key=lambda r: (-layer[r], r))
    patrols = []
    for room in far_first[:enemy_count]:
        partner = next((n for n in near[room] if n != mission.start), room)
        a, b = centre(room), centre(partner)
        route = [(a[0] + 1, a[1] + 1), (b[0] + 1, b[1] + 1)] if partner != room else [(a[0] + 1, a[1] + 1), (a[0] - 1, a[1])]
        patrols.append(tuple(route))
    rooms = tuple((room, (x, y, ROOM_W, ROOM_H)) for room, (x, y) in origin.items())
    return Level(mission.title, tuple("".join(row) for row in grid), (sx, sy), exit_tile, tuple(terminals), rooms, tuple(patrols))
