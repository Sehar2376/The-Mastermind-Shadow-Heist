"""Dev/test tool: play a scripted run of the REAL game (Panda3D window, offscreen) in real time and record
both the picture (screenshots with timestamps) and the game's own audio output (OpenAL Soft 'wave' backend).
Then mux them into an MP4 with ffmpeg. Proves the audio system and the 3D level work inside the actual game.

Usage (Linux):  python scripts/record_demo.py OUT.mp4
"""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
WORK = Path(tempfile.mkdtemp(prefix="mastermind_rec_"))
conf = WORK / "alsoft.conf"
conf.write_text(f"[general]\ndrivers=wave\n[wave]\nfile={WORK / 'game_audio.wav'}\n")
os.environ["ALSOFT_CONF"] = str(conf)
os.environ["MASTERMIND_AUDIO"] = "openal"

import settings  # noqa: E402
from core.bootstrap import new_state_manager  # noqa: E402
from core.events import Action  # noqa: E402
from core.field_states import FieldState  # noqa: E402
from core.states import DataPaths  # noqa: E402
from persistence.campaign_save import CampaignSave  # noqa: E402
from persistence.profile import PlayerProfile  # noqa: E402
from story.campaign import load_campaign  # noqa: E402

FPS = 12


def main(out: str) -> None:
    from ui.panda_app import make_app
    campaign = load_campaign(settings.CAMPAIGN_FILE)
    paths = DataPaths(settings.DEFAULT_MISSION_PATH, settings.CHARACTERS_FILE)
    manager = new_state_manager(settings.DEFAULT_SEED, paths, PlayerProfile(), show_intro=True, campaign=campaign,
                                puzzles_required=True, campaign_save=CampaignSave(WORK / 'campaign.json'), puzzle_assist=True)
    app = make_app(manager, headless=True, size=(1280, 720))
    app.audio._settings_file = None
    t0 = time.time()
    shots: list[tuple[float, Path]] = []
    next_shot = [0.0]

    def run(seconds: float, keys: tuple[str, ...] = ()) -> None:
        for k in keys:
            app.press(k)
        end = time.time() + seconds
        while time.time() < end:
            app.taskMgr.step()
            now = time.time() - t0
            if now >= next_shot[0]:
                path = WORK / f"f{len(shots):05d}.jpg"
                app.screenshot_image().write(str(path))
                shots.append((now, path))
                next_shot[0] = now + 1.0 / FPS
        for k in keys:
            app.release(k)

    def cmd(text: str, wait: float = 1.2) -> None:
        app.submit(text)
        run(wait)

    def until(test, step, limit=300):
        for _ in range(limit):
            app.refresh()
            if test(manager.current):
                return manager.current
            step(manager.current)
        raise RuntimeError(f"stuck at {type(manager.current).__name__}")

    run(4.0)                                    # title screen: menu music
    until(lambda s: type(s).__name__ == "HeadquartersState", lambda s: cmd("", 1.2))
    run(1.5)
    new = next(str(i + 1) for i, o in enumerate(manager.current.options) if "new" in str(o.label).lower())
    cmd(new, 1.0)                               # New Game
    until(lambda s: type(s).__name__ == "LeadSelectionState", lambda s: cmd("", 1.0))
    run(3.0)                                    # character introduction screen
    cmd("1", 1.0)                               # play as Emma
    story_end = time.time() + 30.0             # the story plays by itself: narrator voice, subtitles
    while type(manager.current).__name__ == "CutsceneState" and time.time() < story_end:
        run(0.5)
    for _ in range(60):                         # skip on to the first page where characters speak
        cs = manager.current
        if type(cs).__name__ != "CutsceneState" or any(l.who and l.who != "Narrator" for l in cs.lines):
            break
        app._skip_page(); run(0.3)
    story_end = time.time() + 40.0             # character voices with portraits and subtitles
    while type(manager.current).__name__ == "CutsceneState" and time.time() < story_end:
        run(0.5)
    while type(manager.current).__name__ == "CutsceneState":   # skip the rest of the opening for the demo
        app._skip_page()
        run(0.3)
    until(lambda s: type(s).__name__ == "MissionBriefingState", lambda s: cmd("", 0.6))
    run(3.0)                                    # briefing: EXPLORE IN 3D / CLASSIC ROUTE PLANNER
    app._explore()
    state = manager.current
    assert isinstance(state, FieldState)
    sys.path.insert(0, str(ROOT / "scripts"))
    from tour_gui import grid_path
    def walk(goal, seconds=25.0):
        path = grid_path(state.sim.world, (int(state.sim.player.x), int(state.sim.player.y)), goal)
        end = time.time() + seconds
        for tile in path[1:]:
            tx, ty = tile[0] + 0.5, tile[1] + 0.5
            while (abs(state.sim.player.x - tx) > 0.12 or abs(state.sim.player.y - ty) > 0.12) and time.time() < end:
                keys = ([("d" if tx > state.sim.player.x else "a")] if abs(tx - state.sim.player.x) > 0.08 else []) + \
                       ([("s" if ty > state.sim.player.y else "w")] if abs(ty - state.sim.player.y) > 0.08 else [])
                run(0.05, tuple(keys))
    first = next(t for t, r in state.sim.level.terminals)
    walk(first)                                 # walk through the automatic doors to the first terminal
    app._toggle_map(); run(3.0); app._toggle_map()   # full map
    app.toggle_journal(); run(2.5); app.toggle_journal()
    tile, room = next((t, r) for t, r in state.sim.level.terminals if not state.board.is_locked(r))
    state.sim.player.x, state.sim.player.y = tile[0] + 0.5, tile[1] + 1.4
    run(1.2, ("w",))
    app._use_key(); run(3.0)                    # puzzle screen: puzzle music
    puzzle = manager.current
    app.entry.enterText("0000"); app._submit_answer(); run(2.0)   # wrong answer: error sound
    cmd("hint", 2.5)
    if hasattr(getattr(puzzle, "puzzle", None), "solution"):
        app.entry.enterText(str(puzzle.puzzle.solution())); app._submit_answer(); run(3.0)  # success
    cmd("ok", 1.0)
    if manager.current is not state:
        cmd("return", 1.0)
    enemy = state.sim.enemies[0]
    state.sim.player.x, state.sim.player.y = enemy.x - 4.0, enemy.y
    run(7.0)                                    # the infected hunts: chase music, growls, breathing, caught
    run(3.0)
    app.destroy()
    del app
    time.sleep(0.5)
    # video: each screenshot shown until the next one's timestamp
    lst = WORK / "frames.txt"
    with lst.open("w") as f:
        for i, (ts, path) in enumerate(shots):
            dur = (shots[i + 1][0] - ts) if i + 1 < len(shots) else 1.0 / FPS
            f.write(f"file '{path}'\nduration {dur:.4f}\n")
        f.write(f"file '{shots[-1][1]}'\n")
    audio = WORK / "game_audio.wav"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-i", str(audio),
                    "-vf", "fps=24,format=yuv420p", "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-c:a", "aac",
                    "-b:a", "160k", "-shortest", out], check=True)
    print("recorded", out, "frames", len(shots), "audio", round(audio.stat().st_size / 1e6, 1), "MB", "work", WORK)


if __name__ == "__main__":
    main(sys.argv[1])
