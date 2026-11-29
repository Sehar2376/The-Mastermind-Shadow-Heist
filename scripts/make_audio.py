"""Dev tool: synthesise ALL game audio from scratch (original; no samples, no outside music).
Music/ambience -> assets/audio/music/*.ogg (seamless loops). Sound effects -> assets/audio/sfx/*.wav.
Needs numpy, scipy and ffmpeg (libvorbis) at build time only. Run: python scripts/make_audio.py"""
import subprocess, wave
from pathlib import Path
import numpy as np
from scipy import signal
SR = 44100
ROOT = Path(__file__).resolve().parents[1] / 'assets' / 'audio'
rng = np.random.default_rng(1977)

# ---------------- building blocks -------------------------------------------------------------------------------
def t_(sec): return np.arange(int(sec * SR)) / SR
def midi(n): return 440.0 * 2 ** ((n - 69) / 12)
def lp(x, f, o=2): b, a = signal.butter(o, min(f / (SR / 2), 0.99), 'low'); return signal.lfilter(b, a, x, axis=0)
def hp(x, f, o=2): b, a = signal.butter(o, f / (SR / 2), 'high'); return signal.lfilter(b, a, x, axis=0)
def bp(x, lo, hi, o=2): b, a = signal.butter(o, [lo / (SR / 2), min(hi / (SR / 2), 0.99)], 'band'); return signal.lfilter(b, a, x, axis=0)
def env(n, a, d, s, r, sus_len=None):
    a, d, r = int(a * SR), int(d * SR), int(r * SR); sl = n - a - d - r if sus_len is None else int(sus_len * SR)
    sl = max(sl, 0)
    e = np.concatenate([np.linspace(0, 1, a, endpoint=False), np.linspace(1, s, d, endpoint=False), np.full(sl, s), np.linspace(s, 0, r)])
    return np.pad(e, (0, max(0, n - len(e))))[:n]
def saw(f, t, ph=0): return 2 * ((f * t + ph) % 1) - 1
def pink(n):
    w = rng.standard_normal(n); b, a = [0.049922035, -0.095993537, 0.050612699, -0.004408786], [1, -2.494956002, 2.017265875, -0.522189400]
    return signal.lfilter(b, a, w)
def reverb(x, sec=2.5, wet=0.35, damp=3000):
    n = int(sec * SR); ir = rng.standard_normal(n) * np.exp(-np.linspace(0, 7, n)); ir = lp(ir, damp); ir /= np.abs(ir).sum() ** 0.5 * 4
    if x.ndim == 1: return x * (1 - wet) + signal.fftconvolve(x, ir)[:len(x)] * wet
    ir2 = np.roll(ir, 331) * 0.97
    return np.stack([x[:, 0] * (1 - wet) + signal.fftconvolve(x[:, 0], ir)[:len(x)] * wet,
                     x[:, 1] * (1 - wet) + signal.fftconvolve(x[:, 1], ir2)[:len(x)] * wet], 1)
def stereo(x, width=0.0):
    d = int(0.011 * SR); r = np.concatenate([np.zeros(d), x[:-d]]) if width else x
    return np.stack([x, x * (1 - width) + r * width], 1)
def norm(x, peak=0.89, rms=None):
    x = x - np.mean(x, axis=0)
    if rms: x = x * (rms / (np.sqrt(np.mean(x ** 2)) + 1e-9))
    p = np.abs(x).max()
    return x * (peak / p) if p > peak else x
def loopify(x, xf=2.0):
    """Render tail past the loop length; fold it onto the head with an equal-power crossfade -> seamless loop."""
    n = int(xf * SR); body, tail = x[:-n].copy(), x[-n:]
    w = np.sqrt(np.linspace(0, 1, n)); w = w[:, None] if x.ndim > 1 else w
    body[:n] = body[:n] * w + tail * w[::-1]
    return body
def write_wav(path, x):
    x = np.clip(x, -1, 1); data = (x * 32767).astype('<i2')
    with wave.open(str(path), 'wb') as w:
        w.setnchannels(1 if x.ndim == 1 else x.shape[1]); w.setsampwidth(2); w.setframerate(SR); w.writeframes(data.tobytes())
def write_ogg(name, x):
    tmp = ROOT / 'music' / (name + '.tmp.wav'); write_wav(tmp, x)
    subprocess.run(['ffmpeg', '-loglevel', 'error', '-y', '-i', str(tmp), '-c:a', 'libvorbis', '-q:a', '4', str(ROOT / 'music' / (name + '.ogg'))], check=True)
    tmp.unlink(); print('music', name, round(len(x) / SR, 1), 's')
def sfx(name, x, peak=0.85):
    write_wav(ROOT / 'sfx' / (name + '.wav'), norm(x, peak) * (peak / max(np.abs(norm(x, peak)).max(), 1e-9))); print('sfx', name)

def pad(notes, dur, t, det=0.004, cutoff=900):
    s = sum(saw(midi(n) * (1 + d), t, rng.random()) for n in notes for d in (-det, 0, det))
    return lp(s / (3 * len(notes)), cutoff, 2)
def pluck(f, dur, bright=4000, decay=2.5):
    t = t_(dur); s = sum(np.sin(2 * np.pi * f * k * t) / k ** 1.6 * np.exp(-t * decay * k ** 0.7) for k in range(1, 8))
    return lp(s, bright) * np.minimum(1, t * 400)
def place(buf, snd, at):
    i = int(at * SR); j = min(len(buf), i + len(snd))
    if j <= i: return
    buf[i:j] += snd[:j - i] if buf.ndim == snd.ndim else snd[:j - i, None]

# ---------------- MUSIC / AMBIENCE (seamless loops) ---------------------------------------------------------------
def music_menu(L=48.0, xf=3.0):
    t = t_(L + xf); n = len(t); out = np.zeros((n, 2))
    lfo = 0.5 + 0.5 * np.sin(2 * np.pi * t / L * 2)
    drone = pad([33, 40], L, t, 0.006, 300) * (0.6 + 0.4 * lfo)  # A1 + E2
    out += stereo(drone, 0.6) * 0.9
    swell = pad([57, 60, 64], L, t, 0.003, 700) * (0.5 - 0.5 * np.cos(2 * np.pi * t / (L / 2)))  # Am pad
    out += stereo(swell, 0.8) * 0.35
    for k, (at, note) in enumerate([(3, 76), (9.5, 72), (15, 77), (21, 71), (27, 76), (33.5, 74), (39, 69), (44, 72)]):
        b = pluck(midi(note), 4.0, 2500, 0.9) * 0.22; place(out, stereo(b, 0.3), at)  # sparse bell tones
    sub = np.sin(2 * np.pi * 55 * t) * (np.sin(2 * np.pi * t / 4) > 0.97) * 0.0
    air = stereo(lp(hp(pink(n), 2000), 6000) * 0.02, 0.9)
    return loopify(norm(reverb(out + air, 3.5, 0.45), rms=0.12), xf)

def music_story(L=48.0, xf=3.0):  # emotional: slow minor progression, piano-like arpeggio + strings
    t = t_(L + xf); n = len(t); out = np.zeros((n, 2))
    prog = [(57, [57, 60, 64]), (53, [53, 57, 60]), (48, [48, 52, 55]), (55, [55, 59, 62])]  # i-VI-III-VII in A minor
    bar = L / 8
    for b in range(9):
        root, ch = prog[b % 4]; t0 = b * bar
        seg = t_(bar + 1.0); strings = pad([root - 12] + ch, bar, seg, 0.003, 1200) * env(len(seg), 1.2, 0.5, 0.8, 1.0)
        place(out, stereo(strings, 0.7) * 0.35, t0)
        for k, note in enumerate([ch[0], ch[1], ch[2], ch[1] + 12, ch[2], ch[1]]):
            place(out, stereo(pluck(midi(note), 2.5, 3000, 1.6), 0.2) * 0.16, t0 + k * bar / 6)
    return loopify(norm(reverb(out, 3.0, 0.4), rms=0.12), xf)

def amb_investigation(L=40.0, xf=3.0):  # ventilation, distant machinery, metallic echoes
    t = t_(L + xf); n = len(t)
    vent = lp(hp(pink(n), 120), 2200) * (0.7 + 0.3 * np.sin(2 * np.pi * t / 7.3)) * 0.5
    hum = sum(np.sin(2 * np.pi * 50 * k * t) / k ** 1.3 for k in range(1, 6)) * 0.08
    mach = lp(saw(23.0, t), 180) * (0.5 + 0.5 * np.sin(2 * np.pi * t / 2.6) ** 8) * 0.25  # slow thumping machine
    out = stereo(vent + hum + mach, 0.8)
    for at in (5.2, 13.7, 22.4, 31.0, 37.5):  # metallic knocks with echo
        k = bp(rng.standard_normal(int(0.25 * SR)) * np.exp(-np.linspace(0, 18, int(0.25 * SR))), 400, 2600) * 0.6
        echo = np.zeros(int(1.6 * SR)); [place(echo, k * 0.55 ** i, i * 0.31) for i in range(5)]
        pan = rng.random(); place(out, np.stack([echo * (1 - pan), echo * pan], 1), at)
    return loopify(norm(reverb(out, 2.8, 0.5, 2000), rms=0.09), xf)

def amb_laboratory(L=40.0, xf=3.0):  # electronic humming, computer beeps, distant alarm
    t = t_(L + xf); n = len(t)
    hum = (np.sin(2 * np.pi * 120 * t) * 0.10 + np.sin(2 * np.pi * 240.7 * t) * 0.05 + np.sin(2 * np.pi * 360 * t) * 0.03) * (0.8 + 0.2 * np.sin(2 * np.pi * t / 5))
    fridge = lp(saw(61.0, t), 400) * 0.06 + bp(pink(n), 3000, 9000) * 0.01
    out = stereo(hum + fridge, 0.5)
    for k in range(int(L / 1.7)):  # little data beeps
        at = k * 1.7 + rng.random() * 1.2; f = rng.choice([1320, 1760, 2093, 2637])
        tb = t_(0.07); place(out, stereo(np.sin(2 * np.pi * f * tb) * env(len(tb), 0.005, 0.02, 0.6, 0.03) * 0.05, 0.9 * rng.random()), at)
    for at in (12.0, 32.0):  # distant two-tone alarm, far behind walls
        ta = t_(4.0); a = np.sign(np.sin(2 * np.pi * np.where((ta * 2) % 1 < 0.5, 660, 520) * ta)) * env(len(ta), 0.3, 0.1, 1, 1.0)
        place(out, stereo(lp(a, 900) * 0.07, 0.7), at)
    return loopify(norm(reverb(out, 2.0, 0.4), rms=0.09), xf)

def music_puzzle(L=32.0, xf=2.0):  # tense ostinato at 96 bpm, 8th notes
    t = t_(L + xf); n = len(t); out = np.zeros((n, 2)); step = 60 / 96 / 2
    pattern = [45, 45, 48, 45, 52, 45, 51, 45]
    for i in range(int((L + xf) / step)):
        note = pattern[i % 8] + (12 if (i // 32) % 2 else 0) * 0
        tn = t_(step * 0.9); s = lp(saw(midi(note), tn), 900 + 500 * ((i % 8) == 4)) * env(len(tn), 0.003, 0.08, 0.3, 0.05)
        place(out, stereo(s * 0.3, 0.3), i * step)
    pulse = np.sin(2 * np.pi * 55 * t) * (np.exp(-((t % (step * 4)) * 14))) * 0.5
    tension = pad([69, 70], L, t, 0.002, 2000) * (t / (L + xf)) * 0.15  # rising minor-second cluster
    out += stereo(pulse + tension, 0.5)
    return loopify(norm(reverb(out, 1.4, 0.25), rms=0.12), xf)

def music_horror(L=40.0, xf=3.0):  # suspense: low clusters, glissando strings, heartbeat bed
    t = t_(L + xf); n = len(t)
    cluster = pad([36, 37, 43], L, t, 0.01, 260) * 0.8
    gl = sum(np.sin(2 * np.pi * np.cumsum(midi(84 + 3 * np.sin(2 * np.pi * t / (11 + k))) / SR) + k) for k in range(3)) * 0.03
    out = stereo(cluster + gl * (0.5 + 0.5 * np.sin(2 * np.pi * t / 13)), 0.7)
    for at in np.arange(0, L + xf, 1.1):  # slow heartbeat (lub-dub)
        th = t_(0.35); lub = np.sin(2 * np.pi * 52 * th) * np.exp(-th * 22)
        place(out, stereo(lub * 0.5, 0), at); place(out, stereo(lub * 0.35, 0), at + 0.22)
    return loopify(norm(reverb(out, 3.5, 0.45, 1500), rms=0.10), xf)

def music_flashback(L=48.0, xf=3.0):  # haunting music box over reversed swells, warped tape
    t = t_(L + xf); n = len(t); out = np.zeros((n, 2))
    mel = [76, 72, 69, 72, 74, 71, 67, 71, 72, 69, 65, 69, 71, 68, 64, 68]
    beat = L / len(mel) / 2
    for i in range(int((L + xf) / beat)):
        f = midi(mel[(i // 2) % len(mel)] + (0 if i % 2 == 0 else -12)) * (1 + 0.004 * np.sin(i))
        place(out, stereo(pluck(f, 3.0, 6000, 2.2) * 0.18, 0.4), i * beat)
    sw = pad([57, 64], L, t, 0.004, 800) * ((t % 6) / 6) ** 3 * 0.35  # reverse-style swells every 6 s
    out += stereo(sw, 0.8)
    wow = 1 + 0.002 * np.sin(2 * np.pi * 0.5 * t)
    out = np.stack([np.interp(np.arange(n) * wow, np.arange(n), out[:, c]) for c in range(2)], 1)
    out = lp(out, 5500)
    return loopify(norm(reverb(out, 4.0, 0.5), rms=0.10), xf)

def music_zombie(L=24.0, xf=2.0):  # chase: driving percussion + low brass stabs
    t = t_(L + xf); n = len(t); out = np.zeros((n, 2)); step = 60 / 140 / 2
    for i in range(int((L + xf) / step)):
        tk = t_(0.2)
        if i % 4 == 0: place(out, stereo(np.sin(2 * np.pi * (60 * np.exp(-tk * 8) + 40) * tk) * np.exp(-tk * 12) * 0.8, 0), i * step)
        if i % 4 == 2: place(out, stereo(hp(rng.standard_normal(len(tk)), 1500) * np.exp(-tk * 25) * 0.3, 0.6), i * step)
        if i % 16 in (0, 3, 6): ts = t_(0.4); place(out, stereo(lp(saw(midi(33 + (i % 32 > 15) * 1), ts) + saw(midi(45), ts), 700) * env(len(ts), 0.01, 0.1, 0.5, 0.2) * 0.25, 0.4), i * step)
    return loopify(norm(reverb(out, 1.2, 0.2), rms=0.13), xf)

# ---------------- SOUND EFFECTS ---------------------------------------------------------------------------------
def ui_click(): t = t_(0.06); return np.sin(2 * np.pi * 1800 * t) * np.exp(-t * 90) + hp(rng.standard_normal(len(t)), 3000) * np.exp(-t * 200) * 0.3
def ui_hover(): t = t_(0.05); return np.sin(2 * np.pi * 2600 * t) * np.exp(-t * 120) * 0.5
def ui_back(): t = t_(0.12); return np.sin(2 * np.pi * (900 - 2500 * t) * t) * np.exp(-t * 30)
def ui_notify():
    t = t_(0.5); a = np.sin(2 * np.pi * 880 * t) * env(len(t), 0.005, 0.1, 0.3, 0.3)
    b = np.zeros_like(t); place(b, np.sin(2 * np.pi * 1318.5 * t[:int(0.3 * SR)]) * np.exp(-t[:int(0.3 * SR)] * 9), 0.12)
    return reverb(a + b, 0.8, 0.25)
def puzzle_interact(): t = t_(0.18); return lp(saw(220, t), 2000) * np.exp(-t * 25) + np.sin(2 * np.pi * 660 * t) * np.exp(-t * 30) * 0.5
def puzzle_success():
    out = np.zeros(int(1.4 * SR))
    for k, n_ in enumerate([69, 73, 76, 81]): place(out, pluck(midi(n_), 1.2, 5000, 2.5), k * 0.09)
    return reverb(out, 1.5, 0.3)
def puzzle_error():
    t = t_(0.45); s = np.sign(np.sin(2 * np.pi * 140 * t)) * 0.6 + saw(146, t) * 0.4
    return lp(s, 1800) * env(len(t), 0.005, 0.05, 0.8, 0.15) * (np.sin(2 * np.pi * 9 * t) > -0.6)
def alarm():
    t = t_(3.0); f = 600 + 300 * np.abs(signal.sawtooth(2 * np.pi * 1.0 * t, 0.5))
    return reverb(lp(np.sign(np.sin(2 * np.pi * np.cumsum(f) / SR)), 2500) * 0.6, 1.2, 0.3)
def terminal_beep(): t = t_(0.25); return np.sin(2 * np.pi * 1046 * t) * (t < 0.08) + np.sin(2 * np.pi * 1568 * t) * ((t > 0.11) & (t < 0.2))
def footstep(k):
    t = t_(0.28); thump = np.sin(2 * np.pi * (90 + 15 * k) * t) * np.exp(-t * 35)
    grit = bp(rng.standard_normal(len(t)), 600 + 150 * k, 4000) * np.exp(-t * (45 + 5 * k)) * 0.6
    return reverb(thump + grit, 0.6, 0.15)
def breathing():
    out = np.zeros(int(4.0 * SR))
    for at, dur, lo, hi_, amp in ((0.0, 1.3, 500, 2200, 0.9), (1.6, 1.6, 300, 1500, 0.7)):  # in, out
        n_ = int(dur * SR); e = np.sin(np.linspace(0, np.pi, n_)) ** 1.5
        place(out, bp(rng.standard_normal(n_), lo, hi_) * e * amp, at)
    return out
def heartbeat():
    out = np.zeros(int(1.0 * SR)); t = t_(0.3)
    lub = np.sin(2 * np.pi * 48 * t) * np.exp(-t * 20); place(out, lub, 0); place(out, lub * 0.7, 0.24); return out
def growl(k, dur=1.6):
    t = t_(dur); f0 = (70 + 12 * k) * (1 + 0.08 * np.sin(2 * np.pi * (5 + k) * t) + 0.05 * rng.standard_normal(len(t)).cumsum() / np.sqrt(len(t)) * 3)
    src = saw(1, np.cumsum(f0) / SR) + rng.standard_normal(len(t)) * 0.6
    form = bp(src, 300, 900) * 1.0 + bp(src, 1100, 1800) * 0.6 + bp(src, 2400, 3200) * 0.25
    e = env(len(t), 0.15, 0.3, 0.7, 0.5) * (0.7 + 0.3 * np.sin(2 * np.pi * 3 * t))
    return reverb(np.tanh(form * e * 3), 1.0, 0.2)
def zombie_attack():
    s = growl(2, 0.9) * 1.2; t = t_(0.9)
    hit = lp(rng.standard_normal(len(t)), 900) * np.exp(-np.clip(t - 0.35, 0, None) * 30) * (t > 0.35) * 1.5
    return s + hit
def zombie_step():
    t = t_(0.4); drag = bp(rng.standard_normal(len(t)), 200, 1500) * np.sin(np.linspace(0, np.pi, len(t))) * 0.5
    return drag + np.sin(2 * np.pi * 70 * t) * np.exp(-t * 25)
def whoosh():
    t = t_(1.2); n_ = rng.standard_normal(len(t)); e = np.sin(np.linspace(0, np.pi, len(t))) ** 2
    sweep = np.array([0.0]); out = np.zeros_like(t)
    for i, f in enumerate(np.linspace(300, 3500, 12)): out += bp(n_, f, f * 1.4) * np.exp(-((t - i / 12 * 1.1) ** 2) / 0.02)
    return stereo_safe(out * e)
def stereo_safe(x): return x
def impact():
    t = t_(3.5); boom = np.sin(2 * np.pi * (35 + 60 * np.exp(-t * 6)) * t) * np.exp(-t * 1.4)
    crack = hp(rng.standard_normal(len(t)), 800) * np.exp(-t * 18) * 0.5
    return reverb(boom + crack, 3.0, 0.4)
def riser():
    t = t_(2.5); f = 200 * 2 ** (t * 1.6); return lp(saw(1, np.cumsum(f) / SR), 3000) * (t / 2.5) ** 2 * 0.6 + bp(rng.standard_normal(len(t)), 2000, 8000) * (t / 2.5) ** 3 * 0.4
def door_open():
    t = t_(1.4); hiss = bp(rng.standard_normal(len(t)), 1500, 7000) * env(len(t), 0.02, 0.2, 0.4, 0.6) * 0.5
    motor = lp(saw(90 + 30 * t, t), 600) * env(len(t), 0.1, 0.1, 0.8, 0.4) * 0.6
    clunk = np.zeros_like(t); place(clunk, np.sin(2 * np.pi * 80 * t[:8000]) * np.exp(-t[:8000] * 30), 1.2)
    return reverb(hiss + motor + clunk, 1.0, 0.25)

if __name__ == '__main__':
    (ROOT / 'music').mkdir(parents=True, exist_ok=True); (ROOT / 'sfx').mkdir(parents=True, exist_ok=True)
    for name, fn in [('menu', music_menu), ('story', music_story), ('investigation', amb_investigation), ('laboratory', amb_laboratory),
                     ('puzzle', music_puzzle), ('horror', music_horror), ('flashback', music_flashback), ('zombie_chase', music_zombie)]:
        write_ogg(name, fn())
    for name, x in [('ui_click', ui_click()), ('ui_hover', ui_hover()), ('ui_back', ui_back()), ('ui_notify', ui_notify()),
                    ('puzzle_interact', puzzle_interact()), ('puzzle_success', puzzle_success()), ('puzzle_error', puzzle_error()),
                    ('alarm', alarm()), ('terminal_beep', terminal_beep()), ('breathing', breathing()), ('heartbeat', heartbeat()),
                    ('zombie_attack', zombie_attack()), ('zombie_step', zombie_step()), ('transition_whoosh', whoosh()),
                    ('transition_impact', impact()), ('transition_riser', riser()), ('door_open', door_open())] + \
                   [(f'footstep_{k}', footstep(k)) for k in range(1, 5)] + [(f'zombie_growl_{k}', growl(k)) for k in range(1, 4)]:
        sfx(name, x)
