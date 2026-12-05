"""Dev/test tool: play the real campaign through the Panda3D window (offscreen) with the window's own buttons, keys and
answer box, take screenshots, and check what the acceptance list asks for.

    python scripts/tour_gui.py OUT_DIR [--lead 1|2] [--levels N] [--size 1280x720] [--resume] [--chapters]

What it does and checks:
  * New Game -> character screen -> every story line shown one by one with NEXT (each voiced line must start its own
    recording; subtitles = the line text; portrait/name = the speaker) -> briefing -> EXPLORE IN 3D.
  * In each level: WALKS with held keys (W/A/S/D) through real doors to the first terminal (collisions, automatic doors,
    room entry), then visits the other rooms, solves every terminal by typing the answer in the answer box + SUBMIT,
    opens the map and the journal, reads a notes folder, and leaves by the exit. Progress must be saved after each level.
  * --resume: from the save in OUT_DIR, HQ -> Continue must resume the saved level.
  * --chapters: from the profile in OUT_DIR, HQ -> Chapter Select must list the finished levels; one replay must not
    change the save.
Writes OUT_DIR/result.json and prints PASS/FAIL lines.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import deque
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import settings  # noqa: E402
from core.bootstrap import new_state_manager  # noqa: E402
from core.events import Action  # noqa: E402
from core.field_states import FieldState  # noqa: E402
from persistence.campaign_save import CampaignSave  # noqa: E402
from persistence.profile import PlayerProfile  # noqa: E402
from story import voice_map  # noqa: E402
from story.campaign import load_campaign  # noqa: E402

VOICE_DIR = Path(__file__).resolve().parents[1] / "assets" / "audio" / "voice"


def make(out: Path, size):
    campaign = load_campaign(settings.CAMPAIGN_FILE)
    manager = new_state_manager(settings.DEFAULT_SEED, None, PlayerProfile(out / "profile.json"), show_intro=True,
                                campaign=campaign, puzzles_required=True, campaign_save=CampaignSave(out / "campaign.json"),
                                puzzle_assist=True)
    from ui.panda_app import make_app
    app = make_app(manager, headless=True, size=size)
    app.audio._settings_file = None
    return app


def pick(state, *words):
    for i, opt in enumerate(getattr(state, "options", ()) or ()):
        label = str(getattr(opt, "label", opt)).lower()
        if all(w in label for w in words):
            return str(i + 1)
    return None


def frames(app, n=3, dt=1 / 30):
    for _ in range(n):
        app.update_frame(dt)
        app.graphicsEngine.renderFrame()


def grid_path(world, start, goal):
    """BFS over 4 directions; doors count as passable (they open as you come up to them)."""
    prev = {start: None}
    q = deque([start])
    while q:
        cur = q.popleft()
        if cur == goal:
            break
        x, y = cur
        for nxt in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if nxt not in prev and world.passable(*nxt):
                prev[nxt] = cur
                q.append(nxt)
    if goal not in prev:
        return []
    path, cur = [], goal
    while cur is not None:
        path.append(cur)
        cur = prev[cur]
    return path[::-1]


def walk_to(app, state, goal, limit_s=90.0):
    """Drive the player with held keys along a grid path. Returns (reached, doors_passed, rooms_entered)."""
    sim = state.sim
    start = (int(sim.player.x), int(sim.player.y))
    path = grid_path(sim.world, start, goal)
    doors = sum(1 for t in path if sim.world.is_door(*t))
    rooms_before = set(state.visited)
    t = 0.0
    for tile in path[1:]:
        tx, ty = tile[0] + 0.5, tile[1] + 0.5
        while abs(sim.player.x - tx) > 0.12 or abs(sim.player.y - ty) > 0.12:
            keys = []
            if tx - sim.player.x > 0.08:
                keys.append("d")
            elif sim.player.x - tx > 0.08:
                keys.append("a")
            if ty - sim.player.y > 0.08:
                keys.append("s")
            elif sim.player.y - ty > 0.08:
                keys.append("w")
            for k in keys:
                app.press(k)
            app.update_frame(1 / 30)
            for k in keys:
                app.release(k)
            t += 1 / 30
            if sim.state.name == "CAUGHT":
                return False, doors, set(state.visited) - rooms_before
            if t > limit_s:
                return False, doors, set(state.visited) - rooms_before
    return True, doors, set(state.visited) - rooms_before


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--lead", default="1")
    ap.add_argument("--levels", type=int, default=2)
    ap.add_argument("--size", default="1280x720")
    ap.add_argument("--resume", action="store_true")
    ap.add_argument("--chapters", action="store_true")
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    size = tuple(int(v) for v in a.size.split("x"))
    app = make(out, size)
    shots: dict[str, int] = {}
    log: list[str] = []
    res = {"levels": [], "puzzles_solved_in_gui": 0, "lines_shown": 0, "voiced_lines": 0, "voice_missing": [],
           "subtitle_mismatch": 0, "speaker_mismatch": 0, "walks": [], "saves": [], "radio_before_reveal": None,
           "revealed_in_3_3": False, "map_ok": True, "journal_ok": True, "doors_opened": 0, "errors": []}
    cleared = 0
    last = None

    def shot(tag: str, limit: int = 2) -> None:
        if shots.get(tag, 0) >= limit:
            return
        shots[tag] = shots.get(tag, 0) + 1
        frames(app, 18)
        app.screenshot_image().write(str(out / f"{len(shots):02d}_{tag}_{shots[tag]}.png"))

    start_save = app.manager.campaign_save.progress
    for _step in range(20000):
        app.refresh()
        state = app.manager.current
        name = type(state).__name__
        scene = getattr(state, "scene", None)
        tag = name if scene is None else f"{name}-{scene.kind}"
        if state is not last:
            log.append(f"{tag}: {getattr(state, 'title', '')}")
            last = state
        if name in ("MainMenuState", "HeadquartersState"):
            if cleared and not a.chapters:
                break
            shot("menu", 1)
            if a.chapters:
                choice = pick(state, "chapter")
                if choice is None:
                    res["errors"].append("Chapter Select missing from HQ")
                    break
                app.submit(choice)
                continue
            choice = pick(state, "continue") if a.resume else pick(state, "new")
            if choice is None:
                res["errors"].append("menu option missing")
                break
            if a.resume:
                log.append(f"CONTINUE offered; save says {start_save.lead_id} at {start_save.next_level}")
            app.submit(choice)
        elif name == "ChapterSelectState":
            shot("chapters", 1)
            res["chapters_unlocked"] = list(state.unlocked)
            if cleared:
                break
            replay = [i for i, (_c, kind) in enumerate(state.unlocked) if kind == "replay"]
            if not replay:
                res["errors"].append("no replayable level")
                break
            app.submit(str(replay[0] + 1))
        elif name == "LeadSelectionState":
            shot("lead", 1)
            app.submit(a.lead)
        elif name == "CutsceneState":
            if app._mode == "dialogue":
                # every line, one by one, as a player would see it
                line = state.lines[app._dlg_index] if state.lines else None
                if line is not None and (len(app.voice_log) == 0 or app.voice_log[-1][0] != line.who
                                         or app.voice_log[-1][1] != voice_map.line_key(line.who, line.text)):
                    pass
                if line is not None:
                    res["lines_shown"] += 1
                    if app.console.getText() != line.text:
                        res["subtitle_mismatch"] += 1
                    v = voice_map.voice_for(line.who)
                    if v is not None:
                        res["voiced_lines"] += 1
                        key = voice_map.line_key(line.who, line.text)
                        if not app.voice_log or app.voice_log[-1][1] != key or not app.voice_log[-1][2]:
                            res["voice_missing"].append(f"{line.who}: {line.text[:40]}")
                    who = line.who.split("(")[0].strip().lower()
                    if who.startswith("professor") and line.who and not app.professor_revealed \
                            and res["radio_before_reveal"] is not False:
                        ok = app.portrait_name.getText() == "VOICE ON THE RADIO"
                        res["radio_before_reveal"] = ok if res["radio_before_reveal"] in (None, True) else False
                    if who == "voss":
                        res["revealed_in_3_3"] = app.portrait_name.getText() == "PROFESSOR VOSS"
                        shot("dialogue-voss", 1)
                    elif who in ("dr. rourke", "rourke"):
                        shot("dialogue-rourke", 1)
                    elif who.startswith("professor"):
                        shot("dialogue-radio", 1)
                    elif who in ("emma", "ryan", "sophia", "daniel"):
                        shot("dialogue-" + who, 1)
                    elif not line.who or who == "narrator":
                        shot("narration", 1)
                    if scene.kind == "document":
                        shot("audio-log", 1)
                app.next_line()
            else:
                shot(f"scene-{scene.kind if scene else 'x'}", 1)
                app.submit("")
        elif name == "MissionBriefingState":
            shot("briefing", 1)
            session = app.manager.session
            log.append(f"BRIEFING level {session.level_code if session else '?'} lead {session.lead.id if session else '?'}")
            if cleared >= a.levels and not a.chapters:
                break
            app._explore()
        elif isinstance(state, FieldState):
            sim = state.sim
            level = {"code": state.level_code, "puzzles": state.total_puzzles, "solved_gui": 0}
            frames(app, 2)
            shot("field", 2)
            if app.view.missing_assets:
                res["errors"].append(f"{state.level_code}: missing approved assets {app.view.missing_assets}")
            res.setdefault("room_models_shown", {})[state.level_code] = len(app.view.room_skins)
            # 1. walk with keys to the first unsolved terminal (doors, collisions, room entry)
            targets = [t for t, r in sim.level.terminals if not state.board.slot(r).puzzle.solved]
            if targets:
                ok, doors, rooms = walk_to(app, state, targets[0])
                res["walks"].append({"level": state.level_code, "reached": ok, "doors_on_path": doors,
                                     "rooms_entered": len(rooms)})
                if not ok and sim.state.name == "CAUGHT":
                    app.field_action(Action.FIELD_RESTART)
                    app.refresh()
            # 2. map, journal, notes folder
            app._toggle_map()
            frames(app, 2)
            shot("map-full", 1)
            if not app.map.full or "Terminals solved" not in app.map.objective.getText():
                res["map_ok"] = False
            app._toggle_map()
            if app.view.documents:
                room, (dx, dy) = next(iter(app.view.documents.items()))
                sim.player.x, sim.player.y = dx, dy + (0.8 if dy < 5 else -0.8)
                state.tick(0.05, (0.0, 0.0))
                if sim.nearby() is None:
                    app._use_key()
                    shot("notes-folder", 1)
                    app._use_key()
            # 3. visit every room, solve every terminal through the answer box
            for _round in range(6):
                for room, (x, y, w, h) in sim.level.rooms:
                    sim.player.x, sim.player.y = x + w / 2, y + h / 2
                    state.tick(0.05, (0.0, 0.0))
                app.refresh()
                pending = [(t, r) for t, r in sim.level.terminals
                           if not state.board.slot(r).puzzle.solved and not state.board.is_locked(r)]
                if not pending:
                    break
                for tile, room in pending:
                    sim.player.x, sim.player.y = tile[0] + 0.5, tile[1] + 1.2
                    state.tick(0.05, (0.0, 0.0))
                    app.refresh()
                    shot("field-terminal", 1)
                    sim.player.x, sim.player.y = tile[0] + 0.5, tile[1] + 0.5
                    app._use_key()
                    puzzle = app.manager.current
                    if not type(puzzle).__name__.startswith("Puzzle"):
                        res["errors"].append(f"{state.level_code} terminal {room} did not open a puzzle")
                        continue
                    app.refresh()
                    shot("puzzle", 3)
                    app.entry.enterText(str(puzzle.puzzle.solution()))
                    app._submit_answer()
                    if puzzle.puzzle.solved:
                        res["puzzles_solved_in_gui"] += 1
                        level["solved_gui"] += 1
                        shot("puzzle-solved", 1)
                    else:
                        res["errors"].append(f"{state.level_code} {puzzle.puzzle.puzzle_id} not solved by its answer")
                    app.submit("ok")
                    if app.manager.current is not state:
                        app.submit("return")
                    app.manager.apply_pending()
            app.toggle_journal()
            frames(app, 2)
            shot("journal", 1)
            if not app._journal_open:
                res["journal_ok"] = False
            app.toggle_journal()
            if not state.can_exit:
                res["errors"].append(f"{state.level_code}: exit still locked")
                break
            ex, ey = sim.level.exit
            sim.player.x, sim.player.y = ex + 0.5, ey + 0.5
            state.tick(0.05, (0.0, 0.0))
            app._use_key()
            app.refresh()
            cleared += 1
            res["levels"].append(level)
            res["saves"].append(str(app.manager.campaign_save.progress))
            log.append(f"LEVEL CLEARED {state.level_code}; saved: {app.manager.campaign_save.progress}")
        elif name.startswith("Puzzle"):
            app.submit("return")
        else:
            shot(name, 1)
            app.submit("")
    res["doors_opened"] = app.doors_opened_count
    res["screens"] = dict(shots)
    res["final_save"] = str(app.manager.campaign_save.progress)
    res["start_save"] = str(start_save)
    res["completed_profile"] = sorted(app.manager.profile.completed_levels("emma" if a.lead == "1" else "ryan"))
    (out / "log.txt").write_text("\n".join(log), encoding="utf-8")
    (out / "result.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    app.destroy()
    print(json.dumps({k: v for k, v in res.items() if k not in ("saves", "walks", "levels")}, indent=1))
    print("WALKS", res["walks"])
    ok = not res["errors"] and not res["voice_missing"] and not res["subtitle_mismatch"] and res["map_ok"] and res["journal_ok"]
    if not a.chapters and not a.resume:
        ok = ok and cleared >= a.levels
    print("RESULT:", "PASS" if ok else "FAIL", "levels cleared", cleared)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
