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
    pages = 0
    while type(manager.current).__name__ == "CutsceneState" and pages < 40:   # story, one line at a time
        state = manager.current
        if app._mode == "dialogue":
            show = 2.2 if any(x.who for x in state.lines) else 1.0
            for _ in range(len(state.lines)):
                run(show)
                if manager.current is not state:
                    break
                app.next_line()
        else:
            run(2.5)
            cmd("", 0.6)
        pages += 1
    until(lambda s: type(s).__name__ == "MissionBriefingState", lambda s: cmd("", 0.6))
    run(3.0)                                    # briefing: EXPLORE IN 3D / CLASSIC ROUTE PLANNER
    app._explore()
    state = manager.current
    assert isinstance(state, FieldState)
    run(3.0, ("d",))                            # walk: footsteps, horror ambience
    run(1.5, ("d", "lshift"))                   # run
    room, (dx, dy) = next(iter(app.view.documents.items()))   # read the notes in a room
    state.sim.player.x, state.sim.player.y = dx, dy + (0.8 if dy < 5 else -0.8)
    run(0.8)
    app._use_key(); run(3.5); app._use_key(); run(0.5)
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
