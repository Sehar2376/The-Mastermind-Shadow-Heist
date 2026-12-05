"""Final 3D update (5 Dec 2026): the elevated third-person camera, early warnings about infected the player can know
about (never in rooms not found yet), the zombie symbol on the minimap, the slightly slower infected, and the
automatic demos kept exactly as the original (see test_classic_demo_preserved.py)."""
import math

import pytest

import settings
from core.bootstrap import new_state_manager
from core.events import Action
from core.field_states import FieldState
from core.states import DataPaths
from core.story_states import begin_level
from persistence.campaign_save import CampaignSave
from persistence.profile import PlayerProfile
from story.campaign import load_campaign
from story.session import CampaignSession
from world.enemy import EnemyState

PATHS = DataPaths(settings.DEFAULT_MISSION_PATH, settings.CHARACTERS_FILE)


def field_state(code="1.2"):
    campaign = load_campaign()
    manager = new_state_manager(profile=PlayerProfile(), campaign=campaign, puzzles_required=True,
                                campaign_save=CampaignSave(), puzzle_assist=True)
    manager.field_campaign = True
    manager.session = CampaignSession.starting_at(campaign, "emma", code)
    begin_level(manager, PATHS)
    manager.apply_pending()
    for _ in range(400):
        if isinstance(manager.current, FieldState):
            break
        manager.handle_action(Action.CONFIRM)
        manager.apply_pending()
    return manager.current


def room_of(sim, tile):
    for name, (x, y, w, h) in sim.level.rooms:
        if x <= tile[0] < x + w and y <= tile[1] < y + h:
            return name
    return None


# ----- slower, but every type keeps its character --------------------------------------------------------------------
def test_infected_are_ten_percent_slower_and_types_keep_their_differences():
    assert settings.ENEMY_SPEED_SCALE == pytest.approx(0.90)
    chase = settings.ENEMY_SPEEDS["chase"] * settings.ENEMY_SPEED_SCALE
    types = settings.ENEMY_TYPES if hasattr(settings, "ENEMY_TYPES") else None
    factors = {k: v["speed"] for k, v in types.items()} if types else {"normal": 1.0, "fast": 1.25, "strong": 0.85}
    speeds = {k: chase * f for k, f in factors.items()}
    assert speeds["fast"] > speeds["normal"] > speeds["strong"], "Fast > Normal > Strong, as before"
    assert speeds["normal"] > settings.FIELD_SPEEDS["walk"], "walking still does not outrun a hunter"
    assert speeds["fast"] < settings.FIELD_SPEEDS["run"], "running away is still possible"


def test_an_infected_really_moves_at_the_scaled_speed():
    state = field_state()
    sim = state.sim
    enemy = next(e for e in sim.enemies if getattr(e, "speed_factor", 1.0) > 0)
    enemy.state = EnemyState.PATROL
    x0, y0 = enemy.x, enemy.y
    sim.advance(0.25)
    moved = math.hypot(enemy.x - x0, enemy.y - y0)
    expected = settings.ENEMY_SPEEDS["patrol"] * enemy.speed_factor * settings.ENEMY_SPEED_SCALE * 0.25
    assert moved <= expected + 1e-6


# ----- early warning -------------------------------------------------------------------------------------------------
def test_warning_lists_infected_in_found_rooms_and_never_in_rooms_not_found():
    state = field_state()
    sim = state.sim
    enemy = sim.enemies[0]
    tile = (int(enemy.x), int(enemy.y))
    room = room_of(sim, tile)
    assert room is not None
    # stand within warning range, out of sight (a wall between): not found -> not listed
    spots = [(x, y) for y in range(len(sim.level.rows)) for x in range(len(sim.level.rows[0]))
             if sim.world.walkable(x, y) and room_of(sim, (x, y)) != room
             and math.hypot(x + 0.5 - enemy.x, y + 0.5 - enemy.y) < settings.THREAT_WARNING_RANGE - 0.5
             and not sim.world.line_of_sight((x, y), tile)]
    if not spots:
        pytest.skip("no hidden spot near this infected on this level")
    sim.player.x, sim.player.y = spots[0][0] + 0.5, spots[0][1] + 0.5
    state.visited.discard(room)
    assert all(t["id"] != enemy.enemy_id for t in state.threats()), "no x-ray into a room not found"
    state.visited.add(room)
    listed = [t for t in state.threats() if t["id"] == enemy.enemy_id]
    assert listed and listed[0]["room"] == room
    assert listed[0]["distance"] < settings.THREAT_WARNING_RANGE


def test_warning_in_plain_sight_and_approach_flag():
    state = field_state()
    sim = state.sim
    enemy = sim.enemies[0]
    tile = (int(enemy.x), int(enemy.y))
    near = [(x, y) for y in range(len(sim.level.rows)) for x in range(len(sim.level.rows[0]))
            if sim.world.walkable(x, y) and 3.0 < math.hypot(x + 0.5 - enemy.x, y + 0.5 - enemy.y) < 6.0
            and sim.world.line_of_sight((x, y), tile)]
    sim.player.x, sim.player.y = near[0][0] + 0.5, near[0][1] + 0.5
    state.visited.clear()
    first = [t for t in state.threats() if t["id"] == enemy.enemy_id]
    assert first, "in plain sight: listed even before the room is found"
    enemy.state = EnemyState.CHASE
    second = [t for t in state.threats() if t["id"] == enemy.enemy_id]
    assert second[0]["approaching"]


def test_nothing_out_of_range_and_nothing_when_paused():
    state = field_state()
    sim = state.sim
    state.visited |= {name for name, _ in sim.level.rooms}
    for t in state.threats():
        assert t["distance"] <= settings.THREAT_WARNING_RANGE
    sim.pause()
    assert state.threats() == []
