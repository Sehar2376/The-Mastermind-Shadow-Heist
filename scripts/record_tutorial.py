"""Dev tool: record the animated first-time tutorial (Phase 2) as an MP4 video, with its voice-over and subtitles.

The tutorial is played by the real game offscreen with a fixed 30 frames per second clock, exactly as a new player
sees it (the subtitles, key panel and highlights are the game's own overlay). The sound track is mixed afterwards from
the game's own files at the exact frames the game played them: the narrator's lines, the sound effects, and the music
(lowered while the narrator speaks, as in the game).

It writes two files: OUT_intro.mp4 (the story introduction, about one minute) and OUT_tutorial.mp4 (the gameplay
tutorial, about 1:30, ending on the YOU ARE READY card).

Usage (Linux, OpenGL picture with lights and shadows):
    MASTERMIND_RENDERER=gl python scripts/record_tutorial.py OUT.mp4 [--size 1280x720]
Needs: Panda3D, Pillow, numpy and the ffmpeg program. Nothing in the game is changed by recording.
"""
from __future__ import annotations

import argparse
import subprocess
import sys
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

FPS = 30
RATE = 44100
END_SECONDS = 4.0


def decode(path: Path):
    import numpy as np
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-f", "s16le", "-ac", "2", "-ar", str(RATE), "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.int16).reshape(-1, 2).astype(np.float32) / 32768.0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--size", default="1280x720")
    a = ap.parse_args()
    w, h = (int(v) for v in a.size.split("x"))

    import numpy as np
    from PIL import Image
    from panda3d.core import ClockObject
    from core.bootstrap import new_state_manager
    from persistence.campaign_save import CampaignSave
    from persistence.profile import PlayerProfile
    from story.campaign import load_campaign
    from ui.panda_app import make_app

    manager = new_state_manager(profile=PlayerProfile(), campaign=load_campaign(), puzzles_required=True,
                                campaign_save=CampaignSave())
    app = make_app(manager, headless=True, size=(w, h))
    app.audio._settings_file = None
    clock = ClockObject.getGlobalClock()
    clock.setMode(ClockObject.MForced)
    clock.setFrameRate(FPS)

    frame_no = [0]
    sfx_events: list[tuple[int, str, float, float]] = []
    voice_events: list[tuple[int, str]] = []
    music_track: list[str | None] = []
    real_sfx, real_voice = app.audio.sfx, app.audio.play_voice

    def sfx(name, volume=1.0, rate=1.0):  # noqa: ANN001, ANN202
        real_sfx(name, volume, rate)
        if app.audio.played:
            sfx_events.append((frame_no[0], app.audio.played[-1], volume * app.audio.sfx_volume, rate))

    def voice(key, kind="dialogue"):  # noqa: ANN001, ANN202
        if key:
            voice_events.append((frame_no[0], key))
        return real_voice(key, kind)
    app.audio.sfx, app.audio.play_voice = sfx, voice

    video = Path(a.out).with_suffix(".video.mp4")
    ff = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}",
                           "-r", str(FPS), "-i", "-", "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
                           "-pix_fmt", "yuv420p", str(video)], stdin=subprocess.PIPE)
    app.watch_tutorial()
    tp = app.autoplay
    tail = 0
    split_frame = None
    while app.autoplay is tp and tail < END_SECONDS * FPS:
        if split_frame is None and tp.phase == "tutorial":
            split_frame = frame_no[0]
        app.taskMgr.step()  # one real frame (the game's own frame task on the fixed 1/30 s clock) plus rendering
        tex = app.win.getScreenshot()
        img = Image.frombytes("RGB", (tex.getXSize(), tex.getYSize()), bytes(tex.getRamImageAs("RGB")))
        img = img.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
        if img.size != (w, h):
            img = img.resize((w, h))
        ff.stdin.write(img.tobytes())
        music_track.append(app.audio.cue)
        frame_no[0] += 1
        if tp.finished:
            tail += 1
    ff.stdin.close()
    ff.wait()
    total = frame_no[0]
    print({"frames": total, "seconds": round(total / FPS, 1), "lines": len(voice_events), "sounds": len(sfx_events),
           "chapters": tp.chapters_shown, "shown": tp.shown})

    n = int(total / FPS * RATE) + RATE
    mix = np.zeros((n, 2), dtype=np.float32)
    audio_dir = ROOT / "assets" / "audio"
    speaking = np.zeros(n, dtype=np.float32)
    for frame, key in voice_events:  # the narrator
        clip = decode(audio_dir / "voice" / f"{key}.ogg")
        start = int(frame / FPS * RATE)
        end = min(n, start + len(clip))
        mix[start:end] += clip[: end - start] * app.audio.narration_volume
        speaking[start:end] = 1.0
    duck = np.convolve(speaking, np.ones(RATE // 4) / (RATE // 4), mode="same")  # soft music ducking under the voice
    gain = getattr(app.audio, "music_volume", 0.7) * 0.55
    for cue in sorted({c for c in music_track if c}):
        loop = decode(audio_dir / "music" / f"{cue}.ogg")
        env = np.array([1.0 if c == cue else 0.0 for c in music_track], dtype=np.float32)
        track = np.tile(loop, (n // len(loop) + 1, 1))[:n]
        per_sample = np.interp(np.arange(n) / RATE * FPS, np.arange(total), env, right=0.0).astype(np.float32)
        mix += track * (per_sample * (1.0 - 0.55 * duck))[:, None] * gain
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
        mix[start:end] += clip[: end - start] * min(1.0, volume) * 0.8
    peak = float(np.abs(mix).max()) or 1.0
    mix = np.clip(mix / max(1.0, peak / 0.95), -1, 1)
    wav = Path(a.out).with_suffix(".audio.wav")
    with wave.open(str(wav), "wb") as f:
        f.setnchannels(2)
        f.setsampwidth(2)
        f.setframerate(RATE)
        f.writeframes((mix * 32767).astype(np.int16).tobytes())
    whole = Path(a.out).with_suffix(".whole.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(video), "-i", str(wav), "-c:v", "copy", "-c:a", "aac",
                    "-b:a", "128k", "-shortest", "-movflags", "+faststart", str(whole)], check=True)
    video.unlink()
    wav.unlink()
    cut = (split_frame or 0) / FPS
    stem = Path(a.out).with_suffix("")
    for name, args in (("intro", ["-t", f"{cut:.3f}"]), ("tutorial", ["-ss", f"{cut:.3f}"])):
        target = f"{stem}_{name}.mp4"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(whole), *args, "-c:v", "libx264", "-preset", "veryfast",
                        "-crf", "23", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart",
                        target], check=True)
        print("written", target)
    whole.unlink()
    app.destroy()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
