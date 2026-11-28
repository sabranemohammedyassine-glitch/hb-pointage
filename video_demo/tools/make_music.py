"""Original background music, synthesized locally (royalty-free by construction): a slow,
soft chord progression (pads) with a light arpeggio, 420 s, 48 kHz stereo WAV."""
import sys, wave
import numpy as np
from pathlib import Path
import timeline as T

SR = 48000
DUR = T.TOTAL
OUT = Path(__file__).resolve().parents[1] / "assets" / "music_ambient.wav"
rng = np.random.default_rng(7)

def note(m):  # MIDI → Hz
    return 440.0 * 2 ** ((m - 69) / 12)

# C maj7 – A min7 – F maj7 – G6 (sus), 8 s each
CHORDS = [[48, 55, 64, 71], [45, 52, 60, 67], [41, 48, 57, 64], [43, 50, 59, 64]]
CHORD_LEN = 8.0
n = int(SR * DUR)
t = np.arange(n) / SR
L = np.zeros(n); R = np.zeros(n)

def env(length, attack, release):
    e = np.ones(length)
    a, r = int(attack * SR), int(release * SR)
    e[:a] = np.linspace(0, 1, a) ** 2
    e[-r:] *= np.linspace(1, 0, r) ** 2
    return e

k = 0
start = 0.0
while start < DUR:
    chord = CHORDS[k % len(CHORDS)]
    s0, s1 = int(start * SR), min(n, int((start + CHORD_LEN + 2.0) * SR))
    seg = np.arange(s1 - s0) / SR
    e = env(s1 - s0, 2.5, 3.0)
    for j, m in enumerate(chord):
        f = note(m)
        for det, pan in ((-0.12, 0.35), (0.12, 0.65)):  # two detuned voices, panned
            ff = f * 2 ** (det / 12 / 10)
            ph = rng.uniform(0, 2 * np.pi)
            v = (np.sin(2 * np.pi * ff * seg + ph) + 0.18 * np.sin(4 * np.pi * ff * seg + ph)
                 + 0.06 * np.sin(6 * np.pi * ff * seg)) * e * (0.11 if j else 0.15)
            L[s0:s1] += v * (1 - pan); R[s0:s1] += v * pan
    # light arpeggio: soft plucks on chord tones an octave up, every 0.5 s
    for b in range(int(CHORD_LEN / 0.5)):
        m = chord[[1, 2, 3, 2][b % 4]] + 12
        p0 = int((start + b * 0.5) * SR)
        ln = int(1.6 * SR)
        if p0 + ln > n:
            break
        tt = np.arange(ln) / SR
        pl = np.sin(2 * np.pi * note(m) * tt) * np.exp(-tt * 3.2) * 0.035
        pan = 0.3 + 0.4 * ((b % 4) / 3)
        L[p0:p0 + ln] += pl * (1 - pan); R[p0:p0 + ln] += pl * pan
    start += CHORD_LEN; k += 1

# gentle low-pass (one-pole) and a slow swell, fade in/out
def lp(x, fc=2600):
    a = np.exp(-2 * np.pi * fc / SR); y = np.empty_like(x); acc = 0.0
    for i in range(0, len(x), 4096):  # vectorised per block with scipy-free recursion
        blk = x[i:i + 4096]
        out = np.empty_like(blk)
        for j, v in enumerate(blk):
            acc = (1 - a) * v + a * acc; out[j] = acc
        y[i:i + 4096] = out
    return y
try:
    from scipy.signal import lfilter
    a = np.exp(-2 * np.pi * 2600 / SR)
    L = lfilter([1 - a], [1, -a], L); R = lfilter([1 - a], [1, -a], R)
except ImportError:
    L, R = lp(L), lp(R)
swell = 0.85 + 0.15 * np.sin(2 * np.pi * t / 64)
fade = np.minimum(1, t / 3.0) * np.minimum(1, (DUR - t) / 5.0)
L *= swell * fade; R *= swell * fade
peak = max(np.abs(L).max(), np.abs(R).max())
st = (np.stack([L, R], 1) / peak * 0.8 * 32767).astype(np.int16)
with wave.open(str(OUT), "wb") as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(st.tobytes())
print("music", OUT, f"{DUR:.1f}s")
