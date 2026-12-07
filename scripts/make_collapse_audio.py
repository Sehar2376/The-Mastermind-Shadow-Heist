"""Dev tool (ending sound update): synthesise the building-collapse sounds of the ending cinematic from scratch
(original; no samples), in the same way as scripts/make_audio.py. Needs numpy and scipy at build time only.

    collapse_rumble.wav  7 s   the structure groaning and giving way: deep rumble, swells and settles
    collapse_debris.wav  2.6 s heavy concrete and rubble falling: a thud, then chunks and gravel, thinning out
    collapse_impact.wav  2.6 s a block hitting the ground: sub-bass thump, crunch, short rumbling tail
    collapse_final.wav   6 s   the last, biggest impact as the city goes: thump, crack, long rumble and settling dust

Run: python scripts/make_collapse_audio.py
"""
import wave
from pathlib import Path

import numpy as np
from scipy import signal

SR = 44100
OUT = Path(__file__).resolve().parents[1] / 'assets' / 'audio' / 'sfx'
rng = np.random.default_rng(2049)


def t_(sec): return np.arange(int(sec * SR)) / SR
def lp(x, f, o=2): b, a = signal.butter(o, min(f / (SR / 2), 0.99), 'low'); return signal.lfilter(b, a, x)
def hp(x, f, o=2): b, a = signal.butter(o, f / (SR / 2), 'high'); return signal.lfilter(b, a, x)
def bp(x, lo, hi, o=2): b, a = signal.butter(o, [lo / (SR / 2), min(hi / (SR / 2), 0.99)], 'band'); return signal.lfilter(b, a, x)


def brown(n):
    x = np.cumsum(rng.standard_normal(n))
    x = hp(x, 15)
    return x / (np.abs(x).max() + 1e-9)


def reverb(x, sec=2.2, wet=0.3, damp=2500):
    n = int(sec * SR)
    ir = rng.standard_normal(n) * np.exp(-np.linspace(0, 6, n))
    ir = lp(ir, damp)
    ir /= np.abs(ir).sum() ** 0.5 * 4
    return x * (1 - wet) + signal.fftconvolve(x, ir)[:len(x)] * wet


def grains(n, count, start, spread, lo=250, hi=3500, decay=(15, 70), gain=(0.2, 1.0), thin=2.0):
    """Falling concrete and gravel: many short filtered noise bursts, denser at the start."""
    out = np.zeros(n)
    for _ in range(count):
        at = start + spread * rng.random() ** thin
        i = int(at * SR)
        if i >= n:
            continue
        length = int(SR * rng.uniform(0.02, 0.15))
        g = rng.standard_normal(length)
        f0 = rng.uniform(lo, hi)
        g = bp(g, f0 * 0.6, f0 * 1.6)
        g *= np.exp(-np.arange(length) / SR * rng.uniform(*decay)) * rng.uniform(*gain)
        g *= np.exp(-at * 0.5)  # later pieces are smaller
        j = min(n, i + length)
        out[i:j] += g[:j - i]
    return out


def thump(n, at, f0=70, f1=28, decay=4.0, gain=1.0):
    t = t_(n / SR)
    s = np.clip(t - at, 0, None)
    freq = f1 + (f0 - f1) * np.exp(-s * 6)
    phase = 2 * np.pi * np.cumsum(freq) / SR
    return np.sin(phase) * np.exp(-s * decay) * (t >= at) * gain


def crunch(n, at, length=0.35, gain=1.0):
    t = t_(n / SR)
    s = np.clip(t - at, 0, None)
    x = lp(rng.standard_normal(n), 2200) * np.exp(-s / length * 4) * (t >= at)
    return x * gain


def rumble(n, swell_in=1.2, hold=3.0, fade=2.5, gain=1.0):
    t = t_(n / SR)
    e = np.clip(t / swell_in, 0, 1) * np.clip((swell_in + hold + fade - t) / fade, 0, 1)
    body = lp(brown(n), 160, 3)
    groan = lp(brown(n), 60, 2) * (0.6 + 0.4 * np.sin(2 * np.pi * 0.7 * t))
    return (body * 0.9 + groan * 0.7) * e * gain


def norm(x, peak):
    x = x - x.mean()
    return x * (peak / (np.abs(x).max() + 1e-9))


def write(name, x, peak):
    x = norm(x, peak)
    fade = int(0.03 * SR)
    x[-fade:] *= np.linspace(1, 0, fade)
    data = (np.clip(x, -1, 1) * 32767).astype('<i2')
    with wave.open(str(OUT / f'{name}.wav'), 'wb') as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(data.tobytes())
    print('sfx', name, round(len(x) / SR, 2), 's')


def collapse_rumble():
    n = int(7.0 * SR)
    x = rumble(n, 1.5, 3.0, 2.5)
    x += grains(n, 120, 0.8, 5.0, lo=150, hi=1200, gain=(0.05, 0.25), thin=1.0)  # the structure cracking inside
    x += thump(n, 1.9, 55, 25, 3.0, 0.5) + thump(n, 3.6, 50, 24, 3.0, 0.4)
    return reverb(x, 2.5, 0.25)


def collapse_debris():
    n = int(2.6 * SR)
    x = thump(n, 0.0, 85, 32, 6.0, 0.8) + crunch(n, 0.0, 0.25, 0.7)
    x += grains(n, 260, 0.03, 2.0, lo=180, hi=2200, gain=(0.1, 0.8))
    x += grains(n, 160, 0.2, 2.2, lo=1800, hi=4500, decay=(40, 120), gain=(0.01, 0.07))  # gravel and dust
    x += rumble(n, 0.05, 0.8, 1.6, 0.5)
    return reverb(x, 1.8, 0.28)


def collapse_impact():
    n = int(2.6 * SR)
    x = thump(n, 0.0, 90, 26, 3.2, 1.0) + crunch(n, 0.0, 0.4, 0.8)
    x += grains(n, 120, 0.02, 1.4, lo=160, hi=1800, gain=(0.1, 0.5))
    x += rumble(n, 0.02, 0.6, 1.8, 0.6)
    return reverb(x, 2.4, 0.35)


def collapse_final():
    n = int(6.0 * SR)
    x = thump(n, 0.0, 95, 22, 1.6, 1.0) + crunch(n, 0.0, 0.7, 0.9) + thump(n, 0.35, 60, 24, 2.2, 0.6)
    x += grains(n, 420, 0.05, 4.5, lo=160, hi=2600, gain=(0.08, 0.6), thin=1.6)
    x += rumble(n, 0.05, 2.0, 3.8, 0.9)
    return reverb(x, 3.2, 0.4)


if __name__ == '__main__':
    write('collapse_rumble', collapse_rumble(), 0.70)
    write('collapse_debris', collapse_debris(), 0.80)
    write('collapse_impact', collapse_impact(), 0.89)
    write('collapse_final', collapse_final(), 0.89)
