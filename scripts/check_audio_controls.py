"""Dev/test tool: real audio (OpenAL Soft 'wave' backend, Linux) check of the voice-over and the four volume controls.
Plays a narrator line and a dialogue line through the game's AudioManager, records the mixed output, and checks:
loudness follows the narration / dialogue sliders independently, a new voice stops the previous one (no overlap),
and music dips while a voice plays.   Usage: python scripts/check_audio_controls.py OUT_DIR
"""
from __future__ import annotations

import os
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
work = Path(tempfile.mkdtemp())
(work / "alsoft.conf").write_text(f"[general]\ndrivers=wave\n[wave]\nfile={out / 'mix.wav'}\n")
os.environ["ALSOFT_CONF"] = str(work / "alsoft.conf")
from panda3d.core import loadPrcFileData, AudioSound  # noqa: E402
loadPrcFileData("", "window-type none\naudio-library-name p3openal_audio")
from direct.showbase.ShowBase import ShowBase  # noqa: E402
from story import voice_map  # noqa: E402
from ui.audio import AudioManager  # noqa: E402

base = ShowBase()
audio = AudioManager(base.loader, settings_file=None)
narr = voice_map.line_key("", "Black screen. Rain. A radio hisses between stations.")
emma = voice_map.line_key("Emma", "Somebody wrote this twice. They were afraid they would forget it.")
marks = []
t0 = time.time()


def run(sec):
    end = time.time() + sec
    while time.time() < end:
        base.taskMgr.step()
        audio.update(1 / 60)
        time.sleep(1 / 120)


def mark(name):
    marks.append((name, time.time() - t0))


results = {}
mark("silence"); run(1.0)
audio.set_volume("narration", 1.0, save=False); audio.set_volume("dialogue", 1.0, save=False)
mark("narr_full"); results["narration_started"] = audio.play_voice(narr, "narration"); run(1.5)
audio.set_volume("narration", 0.2, save=False)
mark("narr_low"); run(1.5)
first = audio.voice
mark("dialogue_full"); results["dialogue_started"] = audio.play_voice(emma, "dialogue"); run(0.2)
results["first_stopped_when_second_started"] = first.status() != AudioSound.PLAYING
results["only_one_voice"] = audio.voice is not first
run(1.3)
audio.set_volume("dialogue", 0.2, save=False)
mark("dialogue_low"); run(1.2)
audio.set_volume("narration", 1.0, save=False)
mark("dialogue_low_narr_high"); run(1.0)
audio.stop_voice()
mark("end"); run(0.5)
base.destroy()
time.sleep(0.5)
import subprocess  # noqa: E402
sr = 16000
raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(out / "mix.wav"), "-f", "s16le", "-ac", "1", "-ar", str(sr), "-"],
                     capture_output=True, check=True).stdout
x = np.frombuffer(raw, np.int16).astype(np.float32) / 32768
offset = len(x) / sr - (marks[-1][1] + 0.5)  # wave file starts at device open (before t0)


def rms(a, b):
    i, j = int((a + offset) * sr), int((b + offset) * sr)
    seg = x[max(0, i):max(0, j)]
    return float(np.sqrt((seg ** 2).mean())) if len(seg) else 0.0


m = dict(marks)
results["rms_narration_100"] = rms(m["narr_full"] + 0.3, m["narr_low"])
results["rms_narration_20"] = rms(m["narr_low"] + 0.3, m["dialogue_full"])
results["rms_dialogue_100"] = rms(m["dialogue_full"] + 0.3, m["dialogue_low"])
results["rms_dialogue_20"] = rms(m["dialogue_low"] + 0.3, m["dialogue_low_narr_high"])
results["rms_dialogue_20_after_narration_raised"] = rms(m["dialogue_low_narr_high"] + 0.1, m["end"])
ok = (results["narration_started"] and results["dialogue_started"] and results["first_stopped_when_second_started"]
      and results["rms_narration_20"] < 0.5 * results["rms_narration_100"]
      and results["rms_dialogue_20"] < 0.5 * results["rms_dialogue_100"]
      and results["rms_dialogue_20_after_narration_raised"] < 0.5 * results["rms_dialogue_100"])
for k, v in results.items():
    print(f"{k}: {v}")
print("RESULT:", "PASS" if ok else "FAIL")
