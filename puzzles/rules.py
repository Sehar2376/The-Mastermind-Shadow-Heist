"""Turn a level's clue chain into ROUTE RULES for the planner.

If room B's puzzle needs a clue that comes from room A (A's puzzle gives it, or A hands it out
free on entry), then A must count before B. Free-clue rooms that are not the start and not
already a checkpoint become extra stops, so the planner makes the crew walk through them.

Only for ANY-order levels: a FIXED level already lists its checkpoints in order.
Pure logic: no engine, no screen.
"""

from __future__ import annotations

from puzzles.chain import PuzzleBoard


def route_rules(board: PuzzleBoard, start: str, checkpoints: tuple[str, ...]) -> tuple[tuple[str, ...], tuple[tuple[str, str], ...]]:
    """Return (extra stops, order rules) for a level.

    extra stops: free-clue rooms the crew must enter (not the start, not already checkpoints).
    order rules: (first, second) pairs. A clue with two providers makes no rule (either would do).
    Time O(puzzles * needs * providers).
    """
    providers: dict[str, list[str]] = {}
    for room in board.rooms:
        for clue in board.slot(room).gives:  # type: ignore[union-attr]
            providers.setdefault(clue, []).append(room)
    for room, clues in board._free.items():
        for clue in clues:
            providers.setdefault(clue, []).append(room)

    extras: list[str] = []
    rules: list[tuple[str, str]] = []
    for room in board.rooms:
        for clue in board.slot(room).needs:  # type: ignore[union-attr]
            found = providers.get(clue, [])
            if len(found) != 1 or found[0] in (start, room):
                continue
            first = found[0]
            if first not in checkpoints and first not in extras:
                extras.append(first)
            if (first, room) not in rules:
                rules.append((first, room))
    return tuple(extras), tuple(rules)
