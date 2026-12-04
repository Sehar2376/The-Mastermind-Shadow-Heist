"""Dev tool (offline, NOT shipped with the game): generate the voice-over files with Piper.

Model: en-us-libritts-high (Piper GitHub release v0.0.2), 904 LibriTTS speakers. Dataset licence CC BY 4.0.
The generator (piper-tts, GPL-3.0) runs only on the developer's machine; the game ships only the .ogg files.

Usage:  python tools/gen_voice.py MODEL.onnx LINES.json OUT_DIR SHARD NSHARDS
LINES.json is a list of (key, voice, who, text) from tools/voice_lines.spoken_lines().
"""
from __future__ import annotations

import io
import json
import subprocess
import sys
import wave
from pathlib import Path

# approved 29 Nov 2026 (speaker = LibriTTS speaker index in the model, length = speaking pace)
VOICES = {
    "emma": (372, 1.00), "ryan": (204, 1.00), "sophia": (0, 1.05), "daniel": (540, 1.00), "rourke": (864, 1.08),
    "professor": (498, 1.10), "professor_radio": (498, 1.10),
    "narrator": (846, 1.06),  # chosen by Claude: a calm male voice between the Professor and Ryan in pitch; same model and licence
}
CLEAN = "loudnorm=I=-18:TP=-2"
RADIO = "highpass=f=320,lowpass=f=3200,acompressor=threshold=-20dB:ratio=4,aecho=0.6:0.4:12:0.15,loudnorm=I=-18:TP=-2"


def main() -> None:
    from piper import PiperVoice
    from piper.config import SynthesisConfig
    model, lines_file, out_dir, shard, nshards = sys.argv[1], sys.argv[2], Path(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5])
    out_dir.mkdir(parents=True, exist_ok=True)
    voice = PiperVoice.load(model)
    rows = json.loads(Path(lines_file).read_text(encoding="utf-8"))
    for i, (key, vid, _who, text) in enumerate(rows):
        if i % nshards != shard:
            continue
        target = out_dir / f"{key}.ogg"
        if target.exists():
            continue
        speaker, pace = VOICES[vid]
        buf = io.BytesIO()
        with wave.open(buf, "wb") as w:
            voice.synthesize_wav(text, w, syn_config=SynthesisConfig(speaker_id=speaker, length_scale=pace,
                                                                     noise_scale=0.6, noise_w_scale=0.75))
        tmp = out_dir / f"{key}.{shard}.wav"
        tmp.write_bytes(buf.getvalue())
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(tmp), "-af", RADIO if vid == "professor_radio" else CLEAN,
                        "-ar", "22050", "-ac", "1", "-c:a", "libvorbis", "-q:a", "3", str(target)], check=True)
        tmp.unlink()
    print("shard", shard, "done")


if __name__ == "__main__":
    main()
