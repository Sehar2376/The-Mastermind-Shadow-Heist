"""Audio helpers shared by the two recording scripts (record_tutorial.py, record_autoplay_demo.py).

19 Dec 2026: these three steps were written out in both scripts; now they live here once."""

from __future__ import annotations

import subprocess
import wave
from pathlib import Path

FPS = 30
RATE = 44100


def decode(path: Path):  # noqa: ANN201 - numpy array (numpy is imported lazily)
    """Any audio file -> float32 stereo samples at RATE (through ffmpeg)."""
    import numpy as np
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-f", "s16le", "-ac", "2", "-ar", str(RATE), "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.int16).reshape(-1, 2).astype(np.float32) / 32768.0


def add_sfx(mix, sfx_events, audio_dir: Path, scale: float = 1.0) -> None:  # noqa: ANN001
    """Mix every (frame, name, volume, rate) sound effect into `mix` at its frame; each file is decoded once."""
    import numpy as np
    n = len(mix)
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
        mix[start:end] += clip[: end - start] * min(1.0, volume) * scale


def write_wav(path: Path, mix) -> None:  # noqa: ANN001
    """Normalise (peak 0.95, never louder) and write 16-bit stereo."""
    import numpy as np
    peak = float(np.abs(mix).max()) or 1.0
    mix = np.clip(mix / max(1.0, peak / 0.95), -1, 1)
    with wave.open(str(path), "wb") as f:
        f.setnchannels(2)
        f.setsampwidth(2)
        f.setframerate(RATE)
        f.writeframes((mix * 32767).astype(np.int16).tobytes())
