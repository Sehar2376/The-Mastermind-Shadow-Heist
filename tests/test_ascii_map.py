"""Tests for the ASCII map (ui/ascii_map.py): it must show every room, mark where the team is,
account for every path, stay inside the screen width and never crash on odd layouts."""

import copy
import random

import pytest

import settings
from mission.loader import load_mission, parse_mission
from mission.mission_graph import MissionGraph
from tests.mission_helpers import base_data, bundled_mission_paths, make_mission
from ui.ascii_map import render_ascii_map

WIDTH = settings.TEXT_UI_WIDTH - 4
CONNECTIONS = {1: 10, 2: 12, 3: 17}


def drawn(number: int, current: str | None = None, visited: set[str] | None = None):
    mission = load_mission(settings.MISSIONS_DIR / f"mission{number}.json")
    graph = MissionGraph(mission)
    picture = render_ascii_map(mission, graph, current or mission.start, visited or set(), WIDTH)
    assert picture is not None
    return mission, graph, picture


@pytest.mark.parametrize("number", [1, 2, 3])
def test_every_room_and_tag_is_on_the_map(number) -> None:
    mission, _, picture = drawn(number)
    text = "\n".join(picture.lines)
    for location in mission.locations:
        for word in location.name.split():
            assert word in text, f"{location.name!r} is missing"
    assert text.count("[START]") == 1 and text.count("[GOAL]") == 1
    assert text.count("[CHECKPOINT]") == len(mission.checkpoints)


@pytest.mark.parametrize("number", [1, 2, 3])
def test_the_map_is_plain_ascii_and_fits(number) -> None:
    _, _, picture = drawn(number)
    assert all(line.isascii() for line in picture.lines)
    assert max(len(line) for line in picture.lines) <= WIDTH
    assert all(line == line.rstrip() for line in picture.lines)


@pytest.mark.parametrize("number", [1, 2, 3])
def test_every_path_is_either_drawn_with_its_minutes_or_listed_as_text(number) -> None:
    _, graph, picture = drawn(number)
    covered = set(picture.drawn) | set(picture.listed)
    assert len(covered) == CONNECTIONS[number]
    for path in picture.drawn:
        if path not in picture.listed:
            assert f"{path.minutes:g}" in "\n".join(picture.lines)                 # the minutes really are on the picture


def test_almost_everything_is_drawn_not_listed() -> None:
    """Guards the router: a regression would push paths into the text list."""
    assert len(drawn(1)[2].listed) <= 1
    assert len(drawn(2)[2].listed) <= 1
    assert len(drawn(3)[2].listed) == 0


def test_the_you_marker_is_on_the_current_room_only() -> None:
    for room in ("atrium", "lab", "vault", "tower"):
        mission, _, picture = drawn(1, current=room)
        marked = [i for i, line in enumerate(picture.lines) if ">> YOU <<" in line]
        assert len(marked) == 1
        below = " ".join(picture.lines[marked[0] + 1: marked[0] + 3])
        assert mission.name_of(room).split()[0] in below


def test_visited_rooms_are_marked_but_the_current_room_is_not_visited() -> None:
    _, _, picture = drawn(1, current="lab", visited={"atrium", "corridor"})
    text = "\n".join(picture.lines)
    assert text.count("(visited)") == 2 and text.count(">> YOU <<") == 1


def test_rooms_on_an_upper_floor_say_so_and_do_not_sit_above_a_ground_room() -> None:
    _, _, m2 = drawn(2)
    lines = m2.lines
    assert "(upper floor)" in "\n".join(lines)
    centre = lambda word: next(line.index(word) + len(word) // 2 for line in lines if word in line)
    assert abs(centre("Rooftop") - centre("Server")) >= 5                          # not drawn straight above the Server Nook
    assert abs(centre("Rooftop") - centre("Stairwell")) >= 3                      # its own column, beside the Stairwell
    _, _, m1 = drawn(1)
    assert "(upper floor)" in "\n".join(m1.lines)


def test_one_way_paths_are_known_and_a_drawn_one_ends_in_an_arrow() -> None:
    _, _, m3 = drawn(3)
    assert [(p.origin, p.target) for p in m3.one_way] == [("records", "control")]
    assert any(char in "".join(m3.lines) for char in "v^<>")
    _, _, m2 = drawn(2)
    assert [(p.origin, p.target) for p in m2.one_way] == [("balcony", "rooftop")]


def test_the_picture_changes_only_where_the_team_moves() -> None:
    _, _, a = drawn(3, current="dock")
    _, _, b = drawn(3, current="warehouse", visited={"dock"})
    assert len(a.lines) == len(b.lines)
    changed = [i for i, (x, y) in enumerate(zip(a.lines, b.lines)) if x != y]
    assert changed and len(changed) <= 4                                           # only the marker lines


# --- When it cannot draw, it says so instead of drawing something wrong ---------------------------------
def test_no_positions_means_no_picture() -> None:
    mission = make_mission(["a", "b"], [("a", "b", 1, True)], "a", "b")
    assert render_ascii_map(mission, MissionGraph(mission), "a", set(), WIDTH) is None


def test_two_rooms_in_one_place_means_no_picture() -> None:
    data = base_data()
    for location in data["locations"]:
        location["x"], location["y"], location["z"] = 0, 0, 0
    mission = parse_mission(data, "stacked.json")
    assert render_ascii_map(mission, MissionGraph(mission), mission.start, set(), WIDTH) is None


def test_a_screen_too_narrow_means_no_picture() -> None:
    mission = load_mission(settings.MISSIONS_DIR / "mission3.json")
    assert render_ascii_map(mission, MissionGraph(mission), mission.start, set(), 30) is None


def test_the_screen_falls_back_to_a_list_when_the_map_cannot_be_drawn(monkeypatch) -> None:
    import ui.text_ui as text_ui
    monkeypatch.setattr(text_ui, "render_ascii_map", lambda *args, **kwargs: None)
    from tests.test_gameplay_ux import planning
    manager, ui, _ = planning()
    screen = text_ui.render_state(manager.current)
    assert "MAP  (@ you are here, * visited" in screen and "Atrium [START]:" in screen


# --- Random layouts: never crash, never lie ---------------------------------------------------------------------
def random_mission(rng: random.Random):
    columns, rows = rng.randint(3, 4), rng.randint(1, 3)
    cells = [(c, r) for c in range(columns) for r in range(rows)]
    rng.shuffle(cells)
    count = rng.randint(3, len(cells))
    data = copy.deepcopy(base_data())
    data["locations"] = [{"id": f"r{i}", "name": rng.choice(["Hall", "Old Vault Room", "Maintenance Shaft", "X"]) + f" {i}",
                          "x": cells[i][0] * 5, "y": cells[i][1] * 5, "z": 6 if rng.random() < 0.15 else 0}
                         for i in range(count)]
    edges = {(i, i + 1) for i in range(count - 1)}
    for _ in range(rng.randint(0, count)):
        a, b = rng.sample(range(count), 2)
        edges.add((min(a, b), max(a, b)))
    data["connections"] = [{"from": f"r{a}", "to": f"r{b}", "minutes": rng.randint(1, 9)} for a, b in sorted(edges)]
    data.update(start="r0", goal=f"r{count - 1}", checkpoints=[], checkpoint_order="any")
    return parse_mission(data, "random.json"), len(edges)


@pytest.mark.parametrize("seed", range(60))
def test_random_layouts_never_crash_and_every_path_is_accounted_for(seed) -> None:
    rng = random.Random(seed)
    mission, edge_count = random_mission(rng)
    graph = MissionGraph(mission)
    picture = render_ascii_map(mission, graph, mission.start, set(), WIDTH)
    if picture is None:
        return                                                                     # refusing is allowed; lying is not
    assert max((len(line) for line in picture.lines), default=0) <= WIDTH
    assert all(line.isascii() for line in picture.lines)
    assert len(set(picture.drawn) | set(picture.listed)) == edge_count
    text = "\n".join(picture.lines)
    assert text.count(">> YOU <<") == 1
    for location in mission.locations:
        assert location.name.split()[0][:6] in text                                # a long word may wrap in a crowded map
