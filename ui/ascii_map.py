"""A plain ASCII picture of a mission map, drawn from the rooms' x, y, z positions.

Why: a first-time player cannot tell where rooms are from a list of names. This draws
the building as a small diagram: rooms in a grid, paths between them with their
travel minutes, and a marker on the room the team is in.

How it works (all plain ASCII, so any Windows console can show it):
  * Columns come from the distinct x values, rows from the distinct (z, y) values.
    Rooms on an upper floor (z > 0) get their own rows above the ground floor AND
    their own column beside the room below, so they never look like they sit
    directly above an unrelated ground-floor room.
  * Names longer than two lines are cut, and a word wider than its column wraps
    mid-word: only crowded layouts with many columns do this (the real missions do not).
  * Each room is a small block of text: a status line (">> YOU <<", "(visited)",
    "(upper floor)"), the name wrapped to at most two lines, and a tag line
    ([START], [CHECKPOINT], [GOAL]).
  * Paths are drawn with "-" and "|" and "+" on a character canvas. A path is
    drawn straight if the two rooms share a row or column, otherwise as an "L".
    A one-way path ends in an arrow (> < v ^). If a path cannot be drawn without
    crossing a room, it is returned in `listed` so the screen can print it as text.
  * Nothing is guessed: if the mission has no positions, or two rooms land in the
    same cell, `render_ascii_map` returns None and the caller prints a plain list.

This module only reads the mission and the graph. It knows no engine and changes nothing.
Cost: O(E * (W + H)) for E paths on a canvas W wide and H tall (maps are tiny).
"""

from __future__ import annotations

import textwrap
from dataclasses import dataclass

from mission.mission_graph import MissionGraph
from mission.models import Mission

_BLOCK_HEIGHT = 4  # status line, two name lines, tag line
_ROW_HEIGHT = _BLOCK_HEIGHT + 1  # plus one line for vertical paths to cross
_MIN_COLUMN_WIDTH = 9  # narrower than this and the names cannot be read
_LABEL_CELLS = frozenset("0123456789.")


@dataclass(frozen=True)
class Path:
    """One connection between two rooms, in the direction it can be walked."""

    origin: str
    target: str
    minutes: float
    one_way: bool
    is_open: bool = True


@dataclass(frozen=True)
class AsciiMap:
    """The drawing plus the paths that could not be drawn."""

    lines: tuple[str, ...]
    drawn: tuple[Path, ...]
    listed: tuple[Path, ...]  # paths to print as text: not drawn, or drawn with no room for the minutes
    one_way: tuple[Path, ...]  # every one-way path, drawn or not (the screen names them)


class _Block:
    """One room's text block and where it sits on the canvas.

    `base` is the first of the block's four canvas lines (it identifies the row).
    `top` and `bottom` are the first and last lines that actually hold text, so a
    vertical path ends right next to the words instead of next to blank lines.
    """

    def __init__(self, room: str, centre: int, base: int, lines: list[str]) -> None:
        self.room = room
        self.centre = centre
        self.base = base
        self.lines = lines
        used = [index for index, text in enumerate(lines) if text]
        self.top = base + (used[0] if used else 0)
        self.bottom = base + (used[-1] if used else 0)
        width = max((len(line) for line in lines), default=1)
        self.left = centre - width // 2
        self.right = self.left + width - 1
        name_width = len(lines[1]) if len(lines) > 1 else 1
        self.name_left = centre - name_width // 2  # the first name line's own extent: where side paths attach
        self.name_right = self.name_left + name_width - 1

    @property
    def name_line(self) -> int:
        """The canvas line paths attach to (the first line of the name)."""
        return self.base + 1


class _Canvas:
    def __init__(self, width: int, height: int) -> None:
        self.width = width
        self.height = height
        self.cells = [[" "] * width for _ in range(height)]
        self.reserved = [[False] * width for _ in range(height)]  # room blocks and labels

    def inside(self, x: int, y: int) -> bool:
        return 0 <= x < self.width and 0 <= y < self.height

    def can_draw(self, x: int, y: int, mark: str) -> bool:
        """A path cell is free if it is empty, or it crosses a path going the other way."""
        if not self.inside(x, y) or self.reserved[y][x]:
            return False
        current = self.cells[y][x]
        return current == " " or (current in "-|" and current != mark)

    def put(self, x: int, y: int, char: str) -> None:
        current = self.cells[y][x]
        self.cells[y][x] = "+" if current in "-|+" and char in "-|" and current != char else char

    def write(self, x: int, y: int, text: str, reserve: bool) -> None:
        for offset, char in enumerate(text):
            self.cells[y][x + offset] = char
            self.reserved[y][x + offset] = reserve

    def text_lines(self) -> list[str]:
        return ["".join(row).rstrip() for row in self.cells]


def render_ascii_map(mission: Mission, graph: MissionGraph, current: str, visited: set[str],
                     width: int) -> AsciiMap | None:
    """Draw the map `width` characters wide, or return None if it cannot be drawn clearly."""
    if not graph.has_positions():
        return None
    positions = {room: graph.position(room) for room in graph.locations()}
    column_keys = sorted({(pos[0], pos[2] > 0) for pos in positions.values()})
    row_keys = sorted({(-pos[2], pos[1]) for pos in positions.values()})  # upper floors first
    column_width = width // len(column_keys)
    if column_width < _MIN_COLUMN_WIDTH:
        return None
    cell_of = {room: (column_keys.index((pos[0], pos[2] > 0)), row_keys.index((-pos[2], pos[1])))
               for room, pos in positions.items()}
    if len(set(cell_of.values())) != len(cell_of):
        return None  # two rooms in one cell: do not guess

    longest_word = max((len(word) for room in positions for word in mission.name_of(room).split()), default=6)
    wrap_width = min(column_width - 2, max(6, column_width - 3, longest_word))
    blocks = {room: _make_block(mission, room, cell_of[room], column_width, wrap_width, current, visited,
                                positions[room][2] > 0) for room in positions}
    canvas = _Canvas(width, len(row_keys) * _ROW_HEIGHT - 1)
    for block in blocks.values():
        if block.left < 0 or block.right >= width:
            return None
        for offset, text in enumerate(block.lines):
            if text:
                canvas.write(block.centre - len(text) // 2, block.base + offset, text, reserve=False)
        for y in range(block.top, block.bottom + 1):
            # The name line reserves only the words, so side paths can touch them; other lines
            # reserve the whole block width, so no path can slip between a room's lines.
            first, last = (block.name_left, block.name_right) if y == block.name_line else (block.left, block.right)
            for x in range(first, last + 1):
                canvas.reserved[y][x] = True

    paths = _all_paths(graph)
    drawn: list[Path] = []
    listed: list[Path] = []
    ordered = sorted(paths, key=lambda p: _span(blocks, p))  # short, straight paths first
    for path in ordered:
        was_drawn, has_minutes = _route(canvas, blocks, path)
        if was_drawn:
            drawn.append(path)
        if not (was_drawn and has_minutes):
            listed.append(path)  # printed as text: not drawn, or drawn with no room for its minutes
    lines = canvas.text_lines()
    while lines and not lines[-1]:
        lines.pop()
    return AsciiMap(tuple(lines), tuple(drawn), tuple(listed), tuple(p for p in paths if p.one_way))


# --- Rooms ------------------------------------------------------------------------------------
def _make_block(mission: Mission, room: str, cell: tuple[int, int], column_width: int, wrap_width: int,
                current: str, visited: set[str], upper: bool) -> _Block:
    column, row = cell
    name = textwrap.wrap(mission.name_of(room), wrap_width, break_long_words=True) or [room]
    if len(name) > 2:
        name = [name[0], name[1]]
    name += [""] * (2 - len(name))
    if room == current:
        status = ">> YOU <<"
    elif room in visited:
        status = "(visited)"
    else:
        status = "(upper floor)" if upper else ""
    if room == mission.start:
        tag = "[START]"
    elif room == mission.goal:
        tag = "[GOAL]"
    elif room in mission.checkpoints:
        tag = "[CHECKPOINT]"
    else:
        tag = ""
    return _Block(room, column * column_width + column_width // 2, row * _ROW_HEIGHT, [status, *name, tag])


# --- Paths ------------------------------------------------------------------------------------
def _all_paths(graph: MissionGraph) -> list[Path]:
    """Each connection once. A two-way connection is one Path; a one-way one keeps its direction."""
    seen: set[frozenset[str]] = set()
    paths: list[Path] = []
    for room in graph.locations():
        for target, minutes, is_open in graph.connections_from(room):
            two_way = graph.is_step_open(target, room) or any(t == room for t, _, _ in graph.connections_from(target))
            key = frozenset((room, target))
            if two_way:
                if key in seen:
                    continue
                seen.add(key)
            paths.append(Path(room, target, minutes, not two_way, is_open))
    return paths


def _span(blocks: dict[str, _Block], path: Path) -> int:
    a, b = blocks[path.origin], blocks[path.target]
    straight = a.centre == b.centre or a.base == b.base
    return abs(a.centre - b.centre) + abs(a.base - b.base) + (0 if straight else 1000)


def _route(canvas: _Canvas, blocks: dict[str, _Block], path: Path) -> tuple[bool, bool]:
    """(drawn, minutes written on it)."""
    a, b = blocks[path.origin], blocks[path.target]
    attempts = []
    if a.base == b.base:
        attempts.append(_horizontal(a, b))
    elif a.centre == b.centre:
        attempts.append(_vertical(a, b))
    else:
        attempts += [_horizontal_then_vertical(a, b), _vertical_then_horizontal(a, b)]
    for runs in attempts:
        if runs is not None and _fits(canvas, runs):
            return True, _commit(canvas, runs, path)
    return False, False


# A "run" is a straight stretch: (kind, [(x, y), ...]) with kind "-" or "|", in walking order.
Run = tuple[str, list[tuple[int, int]]]


def _horizontal(a: _Block, b: _Block) -> list[Run] | None:
    y = a.name_line
    if a.centre < b.centre:
        xs = list(range(a.name_right + 1, b.name_left))
    else:
        xs = list(range(a.name_left - 1, b.name_right, -1))
    return [("-", [(x, y) for x in xs])] if len(xs) >= 2 else None


def _vertical(a: _Block, b: _Block) -> list[Run] | None:
    x = a.centre
    ys = list(range(a.bottom + 1, b.top)) if a.base < b.base else list(range(a.top - 1, b.bottom, -1))
    return [("|", [(x, y) for y in ys])] if ys else None


def _horizontal_then_vertical(a: _Block, b: _Block) -> list[Run] | None:
    y, x = a.name_line, b.centre
    xs = list(range(a.name_right + 1, x + 1)) if x > a.right else list(range(a.name_left - 1, x - 1, -1))
    ys = list(range(y + 1, b.top)) if b.base > a.base else list(range(y - 1, b.bottom, -1))
    if len(xs) < 2 or not ys:
        return None
    return [("-", [(px, y) for px in xs[:-1]]), ("+", [(x, y)]), ("|", [(x, py) for py in ys])]


def _vertical_then_horizontal(a: _Block, b: _Block) -> list[Run] | None:
    x, y = a.centre, b.name_line
    ys = list(range(a.bottom + 1, y)) if b.base > a.base else list(range(a.top - 1, y, -1))
    xs = list(range(x + 1, b.name_left)) if b.centre > x else list(range(x - 1, b.name_right, -1))
    if not ys or not xs:
        return None
    return [("|", [(x, py) for py in ys]), ("+", [(x, y)]), ("-", [(px, y) for px in xs])]


def _fits(canvas: _Canvas, runs: list[Run]) -> bool:
    for kind, cells in runs:
        mark = kind if kind in "-|" else "+"
        for x, y in cells:
            if kind == "+":
                if not canvas.inside(x, y) or canvas.reserved[y][x] or canvas.cells[y][x] != " ":
                    return False
            elif not canvas.can_draw(x, y, mark):
                return False
    return True


def _commit(canvas: _Canvas, runs: list[Run], path: Path) -> bool:
    """Draw the path. True if its minutes could be written on it too."""
    for kind, cells in runs:
        for x, y in cells:
            canvas.put(x, y, kind)
    cells = [cell for _, run in runs for cell in run]
    if path.one_way and len(cells) >= 2:
        (px, py), (x, y) = cells[-2], cells[-1]
        canvas.cells[y][x] = ">" if x > px else "<" if x < px else "v" if y > py else "^"
    label = "X" if not path.is_open else f"{path.minutes:g}"
    return _place_label(canvas, runs, label)


def _place_label(canvas: _Canvas, runs: list[Run], label: str) -> bool:
    """Put the minutes on the longest straight stretch, if there is clear room. False if there is none."""
    straight = [run for run in runs if run[0] in "-|"]
    for kind, cells in sorted(straight, key=lambda run: -len(run[1])):
        middle = len(cells) // 2
        x, y = cells[middle]
        if kind == "-" and len(cells) >= len(label) + 2:
            start = x - len(label) // 2
            if all(canvas.cells[y][start + i] == "-" for i in range(len(label))):
                canvas.write(start, y, label, reserve=True)
                return True
        if kind == "|":
            if all(canvas.inside(x + 1 + i, y) and canvas.cells[y][x + 1 + i] == " "
                   and not canvas.reserved[y][x + 1 + i] for i in range(len(label))):
                canvas.write(x + 1, y, label, reserve=True)
                return True
    return False
