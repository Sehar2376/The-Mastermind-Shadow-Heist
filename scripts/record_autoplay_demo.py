"""Dev tool: record the Auto-Play demo ("Watch the Story") as an MP4 video.

The infected are real in Auto-Play (demo update, 5 Dec 2026): they see, hear and hunt the robot player, and the robot
escapes the way a player would (runs, hides in a locker, holds its breath, treats its one wound). This tool plays the
real game offscreen with a fixed 30 frames per second clock and records ONLY the chosen 3D levels (the story scenes in
between run without being filmed). Every frame gets a caption bar that says, in plain words, what is happening and
which algorithm is behind it. The sound track is mixed from the game's own music and sound effects at the exact
frames the game played them (the run is not real time, so they are mixed afterwards), then ffmpeg makes the MP4.

Usage (Linux, OpenGL picture with lights and shadows):
    MASTERMIND_RENDERER=gl python scripts/record_autoplay_demo.py OUT.mp4 [--lead emma] [--levels 1.1 2.2 3.1]
Needs: Panda3D, Pillow, numpy and the ffmpeg program. Nothing in the game is changed by recording.
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

FPS = 30
RATE = 44100
CAPTION_SECONDS = 4.5
CARD_SECONDS = 3.0
LEVEL_INFO = {
    "1.1": ("The Entrance", "1 Normal infected"), "1.2": ("The Security Room", "1 Normal infected"),
    "1.3": ("The First Discovery", "1 Normal infected"), "2.1": ("The Underground Entrance", "Normal + Fast infected"),
    "2.2": ("The Containment Zone", "Normal + Fast infected"), "2.3": ("The Missing Research Team", "Normal + Fast infected"),
    "3.1": ("The Forgotten Archives", "Normal + Strong + Screamer"), "3.2": ("The Truth Beneath", "Normal + Strong + Screamer"),
    "3.3": ("The Final Vault", "Normal + Strong + Screamer"),
}


def caption_for(line: str, lead: str) -> str | None:
    """Plain words for one Auto-Play log line (None: no caption)."""
    who = lead.capitalize()
    if line.startswith("HUNTED"):
        kinds = [k for k in ("fast", "strong", "normal") if f"({k})" in line]
        kind = (kinds[0].upper() + " ") if kinds else ""
        return f"A {kind}infected has spotted {who}: it HUNTS her (CHASE state, A* path, re-planned every 0.4 s)"
    if line.startswith("HID"):
        room = line.split(" in ", 2)[-1]
        return f"Escape: {who} runs (Shift) to a hiding spot she has found ({room}, BFS walking path) and hides (H)"
    if line.startswith("CAME OUT"):
        return "The infected searched the BFS area, gave up and went back to its patrol loop: she comes out (H)"
    if line.startswith("HELD BREATH"):
        return f"Escape: {who} holds her breath (C): every hunter loses her at once and goes back to PATROL"
    if line.startswith("OUTRAN"):
        return f"Escape: {who} outruns it (5 tiles/s against 3.24) and breaks its line of sight"
    if line.startswith("WOUNDED"):
        return "The infected reached her: a WOUND - she is bleeding (blood falls 1.6 per second)"
    if line.startswith("TREATED"):
        return "She uses the level's ONE treatment (T): the bleeding stops (blood does not refill)"
    if line.startswith("SOLVED"):
        return "Puzzle solved with its control panel"
    if line.startswith("DEMO PACING"):
        return "The hunters lose interest (Auto-Play demo pacing)"
    return None


def decode(path: Path):
    import numpy as np
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-f", "s16le", "-ac", "2", "-ar", str(RATE), "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.int16).reshape(-1, 2).astype(np.float32) / 32768.0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--lead", default="emma", choices=("emma", "ryan"))
    ap.add_argument("--levels", nargs="+", default=["1.1", "2.2", "3.1"])
    ap.add_argument("--size", default="1280x720")
    a = ap.parse_args()
    w, h = (int(v) for v in a.size.split("x"))

    import numpy as np
    from PIL import Image, ImageDraw, ImageFont
    from panda3d.core import ClockObject
    import settings
    from core.bootstrap import new_state_manager
    from persistence.campaign_save import CampaignSave
    from persistence.profile import PlayerProfile
    from story.campaign import load_campaign
    from ui.panda_app import make_app

    fonts = ROOT / "assets" / "fonts"
    f_cap = ImageFont.truetype(str(fonts / "SourceSans3.ttf"), max(18, h // 30))
    try:
        f_cap.set_variation_by_name("SemiBold")
    except Exception:  # noqa: BLE001 - a non-variable font is fine too
        pass
    f_big = ImageFont.truetype(str(fonts / "Anton-Regular.ttf"), h // 12)
    f_mid = ImageFont.truetype(str(fonts / "SourceSans3.ttf"), h // 24)

    manager = new_state_manager(profile=PlayerProfile(), campaign=load_campaign(), puzzles_required=True,
                                campaign_save=CampaignSave())
    app = make_app(manager, headless=True, size=(w, h))
    clock = ClockObject.getGlobalClock()
    clock.setMode(ClockObject.MForced)
    clock.setFrameRate(FPS)

    sfx_events: list[tuple[int, str, float, float]] = []  # (frame, file name, volume, rate)
    music_track: list[str | None] = []                   # the music cue on each recorded frame
    frame_no = [0]
    recording = [False]
    real_sfx = app.audio.sfx

    def sfx(name, volume=1.0, rate=1.0):  # noqa: ANN001, ANN202 - records the sound the game played, then plays it
        real_sfx(name, volume, rate)
        if recording[0]:
            sfx_events.append((frame_no[0], app.audio.played[-1], volume * app.audio.sfx_volume, rate))
    app.audio.sfx = sfx

    ff = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}",
                           "-r", str(FPS), "-i", "-", "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "21",
                           "-pix_fmt", "yuv420p", str(Path(a.out).with_suffix(".video.mp4"))], stdin=subprocess.PIPE)

    def card(title: str, sub: str, frames: int) -> None:
        img = Image.new("RGB", (w, h), (12, 4, 4))
        d = ImageDraw.Draw(img)
        d.text((w // 2, h // 2 - h // 12), title, font=f_big, fill=(200, 30, 30), anchor="mm")
        d.text((w // 2, h // 2 + h // 20), sub, font=f_mid, fill=(235, 225, 220), anchor="mm")
        data = img.tobytes()
        for _ in range(frames):
            ff.stdin.write(data)
            music_track.append(None)
            frame_no[0] += 1

    card("MASTERMIND: SHADOW HEIST", "Auto-Play demo: real infected hunt the player, and she escapes", FPS * 4)
    app.start_autoplay(a.lead, pace=0.02)
    robot = app.autoplay
    current = [None]
    seen = 0
    caption, caption_until = "", -1
    for _ in range(3_000_000):
        if app.autoplay is None:
            break
        for line in robot.log[seen:]:
            if line.startswith("LEVEL ") and not line.startswith("LEVEL CLEARED"):
                current[0] = line.split()[1]
            elif line.startswith("LEVEL CLEARED"):
                if recording[0]:
                    card(f"LEVEL {current[0]} CLEARED", "every puzzle solved, every room visited", FPS * 2)
                current[0] = None
            text = caption_for(line, a.lead)
            if text and recording[0]:
                caption, caption_until = text, frame_no[0] + int(CAPTION_SECONDS * FPS)
        seen = len(robot.log)
        state = app.manager.current
        name = type(state).__name__
        want = current[0] in a.levels and (name == "FieldState" or name.startswith("Puzzle"))
        if want and not recording[0]:
            title, foes = LEVEL_INFO.get(current[0], ("", ""))
            card(f"LEVEL {current[0]}: {title.upper()}", f"{a.lead.capitalize()} and her team  -  {foes}", int(FPS * CARD_SECONDS))
        recording[0] = want
        robot.pace = 1.0 if want else 0.02
        if not want:
            app.update_frame(1 / FPS)
            if current[0] is None and set(robot.levels_cleared) >= set(a.levels):
                break
            continue
        app.taskMgr.step()  # one real frame: the game's own frame task (fixed 1/30 s clock) plus rendering
        tex = app.win.getScreenshot()
        img = Image.frombytes("RGB", (tex.getXSize(), tex.getYSize()), bytes(tex.getRamImageAs("RGB")))
        img = img.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
        if img.size != (w, h):
            img = img.resize((w, h))
        if frame_no[0] < caption_until and caption:
            d = ImageDraw.Draw(img, "RGBA")
            bar = int(h * 0.075)
            d.rectangle([0, h - bar, w, h], fill=(0, 0, 0, 185))
            font = f_cap
            while font.getlength(caption) > w * 0.96 and font.size > 12:
                font = font.font_variant(size=font.size - 1)
            d.text((w // 2, h - bar // 2), caption, font=font, fill=(255, 235, 200), anchor="mm")
        ff.stdin.write(img.tobytes())
        music_track.append(app.audio.cue)
        frame_no[0] += 1
    card("THE DEMO", "Real zombie AI: see, hear, chase (A*), search (BFS)  -  real escapes: run, hide, hold breath", FPS * 4)
    ff.stdin.close()
    ff.wait()
    total = frame_no[0]
    print({"frames": total, "seconds": round(total / FPS, 1), "sounds": len(sfx_events), "escapes": robot.escapes,
           "levels": robot.levels_cleared, "restarts": robot.restarts})
    for line in robot.log:
        if not line.startswith("SOLVED"):
            print("  log:", line)

    # ---- the sound track: the game's own music (with 1.5 s cross-fades) and effects, at their frames ----------------
    n = int(total / FPS * RATE) + RATE
    mix = np.zeros((n, 2), dtype=np.float32)
    audio_dir = ROOT / "assets" / "audio"
    gain = getattr(app.audio, "music_volume", 0.7) * 0.8
    for cue in sorted({c for c in music_track if c}):
        loop = decode(audio_dir / "music" / f"{cue}.ogg")
        env = np.zeros(total, dtype=np.float32)
        level = 0.0
        for i, c in enumerate(music_track):
            level = min(1.0, level + 1 / (1.5 * FPS)) if c == cue else max(0.0, level - 1 / (1.5 * FPS))
            env[i] = level
        if not env.any():
            continue
        reps = n // len(loop) + 1
        track = np.tile(loop, (reps, 1))[:n]
        per_sample = np.interp(np.arange(n) / RATE * FPS, np.arange(total), env, right=0.0).astype(np.float32)
        mix += track * per_sample[:, None] * gain
    cache: dict[str, object] = {}
    for frame, name, volume, rate in sfx_events:
        if name not in cache:
            path = audio_dir / "sfx" / f"{name}.wav"
            cache[name] = decode(path) if path.is_file() else None
        clip = cache[name]
        if clip is None:
            continue
        if abs(rate - 1.0) > 1e-3:
            idx = np.arange(0, len(clip) - 1, rate)
            clip = np.stack([np.interp(idx, np.arange(len(clip)), clip[:, ch]) for ch in (0, 1)], axis=1)
        start = int(frame / FPS * RATE)
        end = min(n, start + len(clip))
        mix[start:end] += clip[: end - start] * min(1.0, volume)
    peak = float(np.abs(mix).max()) or 1.0
    mix = np.clip(mix / max(1.0, peak / 0.95), -1, 1)
    wav = Path(a.out).with_suffix(".audio.wav")
    import wave
    with wave.open(str(wav), "wb") as f:
        f.setnchannels(2)
        f.setsampwidth(2)
        f.setframerate(RATE)
        f.writeframes((mix * 32767).astype(np.int16).tobytes())
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(Path(a.out).with_suffix(".video.mp4")), "-i", str(wav),
                    "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", a.out], check=True)
    Path(a.out).with_suffix(".video.mp4").unlink()
    wav.unlink()
    app.destroy()
    print("written", a.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
