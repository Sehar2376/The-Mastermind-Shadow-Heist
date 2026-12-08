"""Dev tool (offline, NOT shipped with the game): speak the tutorial narration with Piper.

Same model, speaker and settings as the story's narrator (tools/gen_voice.py: en-us-libritts-high, LibriTTS speaker
846, dataset licence CC BY 4.0). Reads data/tutorial_script.json and data/story_intro.json, writes assets/audio/voice/<key>.ogg for every line
and stores each file's length in seconds back in the JSON (the tutorial times its subtitles with it).

Usage:  python tools/gen_tutorial_voice.py MODEL.onnx [--force]
Needs: piper-tts (developer machine only) and ffmpeg / ffprobe.
"""
from __future__ import annotations

import io
import json
import subprocess
import sys
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "data" / "tutorial_script.json"
INTRO = ROOT / "data" / "story_intro.json"
OUT = ROOT / "assets" / "audio" / "voice"
SPEAKER, PACE = 846, 1.06  # the narrator (see tools/gen_voice.py)
CLEAN = "loudnorm=I=-18:TP=-2"


def seconds(path: Path) -> float:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                         capture_output=True, text=True, check=True).stdout
    return round(float(out.strip()), 2)


def main() -> None:
    from piper import PiperVoice
    from piper.config import SynthesisConfig
    force = "--force" in sys.argv
    voice = PiperVoice.load(sys.argv[1])
    for script in (SCRIPT, INTRO):
        _speak(voice, script, force, SynthesisConfig)


def _speak(voice, script: Path, force: bool, SynthesisConfig) -> None:  # noqa: ANN001, N803
    data = json.loads(script.read_text(encoding="utf-8"))
    lines = [ln for ch in data["chapters"] for ln in ch["lines"]] if "chapters" in data else data["slides"]
    if True:
        for line in lines:
            target = OUT / f"{line['key']}.ogg"
            if force or not target.exists():
                buf = io.BytesIO()
                with wave.open(buf, "wb") as w:
                    voice.synthesize_wav(line["text"], w, syn_config=SynthesisConfig(
                        speaker_id=SPEAKER, length_scale=PACE, noise_scale=0.6, noise_w_scale=0.75))
                tmp = OUT / f"{line['key']}.wav"
                tmp.write_bytes(buf.getvalue())
                subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(tmp), "-af", CLEAN, "-ar", "22050", "-ac", "1",
                                "-c:a", "libvorbis", "-q:a", "4", str(target)], check=True)
                tmp.unlink()
            line["seconds"] = seconds(target)
            print(line["key"], line["seconds"])
    script.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
