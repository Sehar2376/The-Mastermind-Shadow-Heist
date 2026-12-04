"""Dev tool: check the voice-over set. Every spoken line has a file; length fits the text; each voice keeps one pitch.
Writes assets/audio/voice/voices.json (key -> voice, speaker, line, seconds). Needs ffmpeg + numpy (developer machine)."""
from __future__ import annotations

import json
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from story.campaign import load_campaign  # noqa: E402
from tools.gen_voice import VOICES  # noqa: E402
from tools.voice_lines import spoken_lines  # noqa: E402

VOICE_DIR = Path(__file__).resolve().parents[1] / "assets" / "audio" / "voice"


def decode(path: Path) -> np.ndarray:
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-f", "s16le", "-ac", "1", "-ar", "16000", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.int16).astype(np.float32) / 32768


def f0(x: np.ndarray, sr: int = 16000) -> float:
    frame, hop, out = int(0.04 * sr), int(0.01 * sr), []
    for i in range(0, len(x) - frame, hop * 3):
        seg = x[i:i + frame] * np.hanning(frame)
        if np.sqrt((seg ** 2).mean()) < 0.02:
            continue
        ac = np.correlate(seg, seg, "full")[frame - 1:]
        lo, hi = int(sr / 350), int(sr / 70)
        k = lo + int(np.argmax(ac[lo:hi]))
        if ac[k] > 0.35 * ac[0]:
            out.append(sr / k)
    return float(np.median(out)) if out else 0.0


def main() -> int:
    rows = spoken_lines(load_campaign())
    manifest, problems, pitch = {}, [], defaultdict(list)
    for key, voice, who, text in rows:
        path = VOICE_DIR / f"{key}.ogg"
        if not path.is_file():
            problems.append(f"MISSING {key} {voice} {text[:40]}")
            continue
        x = decode(path)
        secs = len(x) / 16000
        words = len(text.split())
        if (words > 2 and (secs < 0.4 or secs < words * 0.18)) or secs < 0.2 or secs > words * 0.9 + 3:
            problems.append(f"LENGTH {key} {voice} {secs:.1f}s for {words} words: {text[:50]}")
        p = f0(x)
        pitch[voice].append(p)
        manifest[key] = {"voice": voice, "speaker": VOICES[voice][0], "who": who, "text": text, "seconds": round(secs, 2)}
    for voice, ps in sorted(pitch.items()):
        arr = np.array([p for p in ps if p > 0])
        print(f"{voice:16s} lines {len(ps):4d}  pitch median {np.median(arr):6.1f} Hz  10-90% {np.percentile(arr, 10):6.1f}-{np.percentile(arr, 90):6.1f}")
    (VOICE_DIR / "voices.json").write_text(json.dumps({"about": "Voice-over: one file per spoken line. See CREDITS.md (LibriTTS, CC BY 4.0).",
                                                         "lines": manifest}, indent=1), encoding="ascii")
    print("files", len(manifest), "of", len(rows), "problems", len(problems))
    for p in problems:
        print(p)
    return 0 if not problems else 1


if __name__ == "__main__":
    raise SystemExit(main())
