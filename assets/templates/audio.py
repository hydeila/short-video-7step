# -*- coding: utf-8 -*-
# TEMPLATE (from short-video-7step): copy to <proj>/scripts/audio.py.
# Generic parts (instruments, ducking, auto balance, two-pass loudnorm) work as-is.
# Replace: PADS (chords per cut), SEC/hats/claps/pluck sections, and the per-shot cue blocks "S1..S6" with times matching your film.html data-in / CUSTOM ramps.
"""Step 6 audio: synth 112 BPM music bed + SFX (cue-locked to film/timeline.json),
assemble dry VO, duck bed under speech, two-pass loudnorm -> assets/audio/mix.wav."""
import json, os, subprocess, wave
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AUD = os.path.join(ROOT, "assets", "audio")
TL = json.load(open(os.path.join(ROOT, "film/timeline.json"), encoding="utf-8"))
TOTAL = TL["total"]
CUTS = TL["cuts"]
SR = 48000
N = int(round(TOTAL * SR))
rng = np.random.default_rng(20261223)
TARGET_I = -15.0
TARGET_TP = -1.0


def tarr(d):
    return np.arange(int(round(d * SR)), dtype=np.float64) / SR


def fftfilt(x, lo=None, hi=None, order=2):
    n = len(x); X = np.fft.rfft(x); f = np.fft.rfftfreq(n, 1 / SR); H = np.ones_like(f)
    if lo: H *= 1 / np.sqrt(1 + (lo / np.maximum(f, 1e-3)) ** (2 * order))
    if hi: H *= 1 / np.sqrt(1 + (f / hi) ** (2 * order))
    return np.fft.irfft(X * H, n)


def stereo():
    return np.zeros((N, 2), dtype=np.float64)


def place(buf, sig, t0, gain=1.0, pan=0.0):
    i = int(round(t0 * SR))
    if i >= N: return
    if i < 0:
        sig = sig[-i:]; i = 0
    n = min(len(sig), N - i)
    if n <= 0: return
    l = np.cos((pan + 1) * np.pi / 4); r = np.sin((pan + 1) * np.pi / 4)
    buf[i:i + n, 0] += sig[:n] * gain * l
    buf[i:i + n, 1] += sig[:n] * gain * r


# ---------------- instruments (shared recipe with ep.1) ----------------
def kick(strength=1.0):
    t = tarr(0.26)
    f = 44 + 100 * np.exp(-t * 34)
    ph = 2 * np.pi * np.cumsum(f) / SR
    body = np.sin(ph) * np.exp(-t * 15) * np.minimum(1, t / 0.0015)
    click = fftfilt(rng.standard_normal(len(t)), 1500, 6000) * np.exp(-t * 900) * 0.18
    return (body + click) * strength


def hat(dur=0.045, bright=1.0):
    t = tarr(dur)
    n = fftfilt(rng.standard_normal(len(t)), 6500, 14000, 3)
    return n * np.exp(-t / (dur * 0.22)) * bright


def clap():
    t = tarr(0.22)
    n = fftfilt(rng.standard_normal(len(t)), 1100, 3600, 3)
    e = np.zeros_like(t)
    for k, off in enumerate((0.0, 0.011, 0.023)):
        m = t >= off
        e[m] += np.exp(-(t[m] - off) / 0.012) * (0.8 if k < 2 else 1.0)
    return n * e * 0.55 + fftfilt(rng.standard_normal(len(t)), 180, 500) * np.exp(-t * 30) * 0.15


def bass_note(f, dur):
    t = tarr(dur)
    s = 0.62 * np.sin(2 * np.pi * f * t) + 0.38 * fftfilt(2 * ((t * f) % 1) - 1, 40, 220, 2)
    e = np.minimum(1, t / 0.006) * np.exp(-t / (dur * 0.9)) * np.minimum(1, (dur - t) / 0.03)
    return s * e


def pad_chord(freqs, dur, attack=0.5, release=0.6):
    t = tarr(dur); out = np.zeros_like(t)
    for k, f in enumerate(freqs):
        for det in (-0.0035, 0.0035):
            ff = f * (1 + det)
            out += (np.sin(2 * np.pi * ff * t + k * 1.3) + 0.28 * np.sin(2 * np.pi * 2 * ff * t + k)) * 0.5
    out = fftfilt(out, 90, 2600, 2)
    env = np.minimum(1, t / attack) * np.minimum(1, np.maximum(0, dur - t) / release)
    trem = 0.86 + 0.14 * np.sin(2 * np.pi * 0.33 * t + 0.7)
    return out * env * trem / max(1, len(freqs))


def pluck(f, dur=0.16):
    t = tarr(dur)
    s = np.sign(np.sin(2 * np.pi * f * t)) * 0.5 + np.sin(2 * np.pi * f * t) * 0.5
    s = fftfilt(s, 200, 3200, 2)
    return s * np.exp(-t / (dur * 0.3)) * np.minimum(1, t / 0.002)


def whoosh(dur=0.55, hi=4200):
    t = tarr(dur)
    n = fftfilt(rng.standard_normal(len(t)), 350, hi, 2)
    env = (t / dur) ** 2.4
    return n * env


def impact(big=False):
    t = tarr(1.1 if big else 0.5)
    f = (34 if big else 42) + 40 * np.exp(-t * 16)
    ph = 2 * np.pi * np.cumsum(f) / SR
    sub = np.sin(ph) * np.exp(-t * (3.2 if big else 7.5))
    nz = fftfilt(rng.standard_normal(len(t)), 90, 900 if big else 1600, 2) * np.exp(-t * (9 if big else 16)) * 0.5
    return (sub + nz) * (1.0 if big else 0.6)


def riser(dur):
    t = tarr(dur)
    f = 150 * (720 / 150) ** (t / dur)
    ph = 2 * np.pi * np.cumsum(f) / SR
    tone = (np.sin(ph) + 0.4 * np.sin(2 * ph)) * 0.35
    nz = fftfilt(rng.standard_normal(len(t)), 400, 5000, 2) * 0.45
    env = (t / dur) ** 2.0
    return (tone + nz) * env


def engine(dur, f0, f1, power=1.6, lp=1300, noise_amt=0.16):
    t = tarr(dur)
    u = t / dur
    f = f0 + (f1 - f0) * (u ** power)
    f = f * (1 + 0.012 * np.sin(2 * np.pi * 7.3 * t) + 0.006 * np.sin(2 * np.pi * 23 * t))
    ph = 2 * np.pi * np.cumsum(f) / SR
    s = 0.5 * np.sin(ph) + 0.30 * np.sin(2 * ph + 0.5) + 0.2 * np.sin(3 * ph + 1.1) + 0.12 * np.sin(4 * ph + 0.2)
    s = s + 0.35 * fftfilt(2 * ((ph / (2 * np.pi)) % 1) - 1, 40, lp, 2)
    s = fftfilt(s, 45, lp, 2)
    nz = fftfilt(rng.standard_normal(len(t)), 180, 1100, 2) * noise_amt
    return (s + nz)


# ---------------- new SFX (ep.2) ----------------
def tick(f=2400.0, dur=0.07, decay=0.014, bright=0.25):
    t = tarr(dur)
    s = np.sin(2 * np.pi * f * t) + 0.45 * np.sin(2 * np.pi * 2.76 * f * t + 0.4) + 0.2 * np.sin(2 * np.pi * 5.4 * f * t)
    env = np.exp(-t / decay) * np.minimum(1, t / 0.0008)
    ck = fftfilt(rng.standard_normal(len(t)), 2000, 8000) * np.exp(-t / 0.003) * bright
    return s * env * 0.5 + ck


def ka(f=520.0):
    """short metallic knock for the three-chip / three-model entrances"""
    t = tarr(0.18)
    body = (np.sin(2 * np.pi * f * t) * np.exp(-t / 0.035)
            + 0.55 * np.sin(2 * np.pi * 2.31 * f * t) * np.exp(-t / 0.022)
            + 0.30 * np.sin(2 * np.pi * 3.72 * f * t) * np.exp(-t / 0.012))
    ck = fftfilt(rng.standard_normal(len(t)), 1800, 7500) * np.exp(-t / 0.004) * 0.35
    return body * 0.5 + ck


def pop(f0=170.0, dur=0.16):
    t = tarr(dur)
    f = 60 + (f0 - 60) * np.exp(-t * 32)
    ph = 2 * np.pi * np.cumsum(f) / SR
    body = np.sin(ph) * np.exp(-t / 0.045) * np.minimum(1, t / 0.0015)
    ck = fftfilt(rng.standard_normal(len(t)), 1200, 5000) * np.exp(-t / 0.004) * 0.22
    return body + ck


def ding(f=880.0, dur=1.5, decay=0.75):
    t = tarr(dur)
    s = (np.sin(2 * np.pi * f * t) * np.exp(-t / decay)
         + 0.36 * np.sin(2 * np.pi * 2.005 * f * t) * np.exp(-t / (decay * 0.62))
         + 0.20 * np.sin(2 * np.pi * 2.76 * f * t) * np.exp(-t / (decay * 0.45))
         + 0.09 * np.sin(2 * np.pi * 4.07 * f * t) * np.exp(-t / (decay * 0.3)))
    return s * np.minimum(1, t / 0.003)


def hiss(dur=0.55):
    t = tarr(dur)
    n = fftfilt(rng.standard_normal(len(t)), 2400, 9500, 3)
    env = (1 - np.exp(-t / 0.012)) * np.exp(-t / (dur * 0.42)) * np.minimum(1, (dur - t) / 0.05)
    return n * env


def motor_whine(dur, f0, f1, curve=1.35, am=0.16):
    t = tarr(dur); u = t / dur
    f = f0 * (f1 / f0) ** (u ** curve)
    ph = 2 * np.pi * np.cumsum(f) / SR
    s = 0.56 * np.sin(ph) + 0.27 * np.sin(2 * ph + 0.3) + 0.14 * np.sin(3 * ph + 1.1) + 0.07 * np.sin(5 * ph)
    s *= 1 + am * np.sin(2 * np.pi * 38 * t + 0.6 * np.sin(2 * np.pi * 5 * t))
    env = np.minimum(1, t / 0.12) * np.minimum(1, np.maximum(0, dur - t) / 0.14)
    nz = fftfilt(rng.standard_normal(len(t)), 900, 5200, 2) * 0.08
    return (s + nz) * env


def current_buzz(dur):
    t = tarr(dur)
    saw = 2 * ((t * 100.0) % 1) - 1
    s = fftfilt(saw, 220, 3800, 2) * 0.6 + fftfilt(rng.standard_normal(len(t)), 1800, 6500, 2) * 0.22
    trem = 0.72 + 0.28 * np.sin(2 * np.pi * 24 * t)
    env = np.minimum(1, t / 0.04) * np.minimum(1, np.maximum(0, dur - t) / 0.12)
    return s * trem * env


def charge_hum(dur, f0=90.0, f1=430.0, curve=1.25):
    t = tarr(dur); u = t / dur
    f = f0 * (f1 / f0) ** (u ** curve)
    ph = 2 * np.pi * np.cumsum(f) / SR
    s = 0.62 * np.sin(ph) + 0.22 * np.sin(2 * ph + 0.5) + 0.12 * np.sin(3 * ph + 1.2)
    s *= 0.82 + 0.18 * np.sin(2 * np.pi * 11.5 * t)
    env = np.minimum(1, t / 0.35) * np.minimum(1, np.maximum(0, dur - t) / 0.25)
    nz = fftfilt(rng.standard_normal(len(t)), 1400, 5200, 2) * (u ** 1.5) * 0.11
    return (s + nz) * env


def shimmer(dur=0.9):
    t = tarr(dur)
    n = fftfilt(rng.standard_normal(len(t)), 5200, 12500, 3)
    env = np.sin(np.pi * np.clip(t / dur, 0, 1)) ** 1.6
    return n * env


# ================= music bed =================
bed = stereo()
BPM = 112.0
BEAT = 60.0 / BPM

D2, Bb1, F2, C2 = 73.42, 58.27, 87.31, 65.41
Dm = [146.83, 174.61, 220.00]
Bb = [116.54, 146.83, 174.61]
Fmaj = [130.81, 174.61, 220.00]
Cmaj = [130.81, 164.81, 196.00]
Dmaj = [146.83, 185.00, 220.00, 293.66]

# (t0, dur, bass_f, pad freqs, gain, attack)
PADS = [
    (0.00, 3.90, D2, Dm, 0.92, 1.1),
    (3.90, 2.58, D2, Dm, 1.00, 0.40),
    (6.48, 2.58, Bb1, Bb, 1.00, 0.40),
    (9.06, 2.15, F2, Fmaj, 1.00, 0.35),
    (11.21, 2.15, C2, Cmaj, 1.00, 0.35),
    (13.36, 2.00, D2, Dm, 1.00, 0.35),
    (15.36, 2.00, Bb1, Bb, 1.00, 0.35),
    (17.36, 1.98, C2, Cmaj, 1.02, 0.35),
    (19.34, 2.20, Bb1, Bb, 1.06, 0.30),
    (21.54, 2.20, C2, Cmaj, 1.10, 0.30),
    (23.74, 5.77, D2, Dmaj, 1.22, 0.35),
]
CHORDS = [(t, d, bf, pf) for (t, d, bf, pf, g, a) in PADS if t >= 3.89]

for (t0, d, bf, pf, g, att) in PADS:
    place(bed, pad_chord(pf, d + 0.24, attack=att, release=0.55), t0, 0.30 * g, 0.0)
    place(bed, pad_chord([x * 2 for x in pf], d + 0.22, attack=0.55, release=0.5), t0, 0.085 * g, 0.25 if t0 < 23 else -0.2)

# sub drone (quiet throughout, lifts in S5/S6)
t_all = tarr(TOTAL)
subenv = (0.55 + 0.45 * np.clip((t_all - 19.0) / 0.9, 0, 1)) * np.minimum(1, t_all / 0.8) * np.minimum(1, np.maximum(0, TOTAL - t_all) / 1.2)
drone = (np.sin(2 * np.pi * 36.71 * t_all) * 0.6 + np.sin(2 * np.pi * 73.42 * t_all) * 0.3) * subenv
bed[:, 0] += drone * 0.10; bed[:, 1] += drone * 0.10

# bass 8th pulses per chord (3.90 .. 23.74)
for (t0, d, bf, pf) in CHORDS:
    n8 = int(round(d / (BEAT / 2)))
    for k in range(n8):
        tt = t0 + k * BEAT / 2
        if tt > CUTS[5] - 0.08: break
        acc = 1.0 if k % 2 == 0 else 0.64
        place(bed, bass_note(bf, BEAT / 2 * 0.92), tt, 0.35 * acc)

# kicks: four-on-the-floor per shot section (anchored at each cut), S2..S5
SEC = [(CUTS[1], CUTS[5])]
for (a, b) in SEC:
    k = 0
    while True:
        tt = a + k * BEAT
        if tt > b - 0.09: break
        place(bed, kick([1.0, 0.84, 0.93, 0.86][k % 4]), tt, 0.43)
        k += 1

# hats: offbeat 8ths from S2, 16th ghosts from S3 on
secs = [(CUTS[1], CUTS[5])]
for (a, b) in secs:
    k = 0
    while True:
        tb = a + k * BEAT
        if tb > b - 0.10: break
        to = tb + BEAT / 2
        if to < b - 0.03:
            place(bed, hat(0.05, 0.9), to, 0.125, 0.2 if k % 2 else -0.15)
        if a >= CUTS[2] - 0.01:
            if tb + BEAT / 4 < b - 0.03:
                place(bed, hat(0.028, 0.6), tb + BEAT / 4, 0.055, -0.28)
            if tb + 3 * BEAT / 4 < b - 0.03:
                place(bed, hat(0.028, 0.6), tb + 3 * BEAT / 4, 0.055, 0.28)
        k += 1

# claps on 2 & 4 from S2
for (a, b) in secs:
    k = 0
    while True:
        tt = a + k * BEAT
        if tt > b - 0.08: break
        if k % 2 == 1:
            place(bed, clap(), tt, 0.20, 0.06)
        k += 1

# pluck arpeggio 16ths building through S4 & S5
for (t0, d, bf, pf) in CHORDS:
    if t0 < 13.0: continue
    seq = pf + [x * 2 for x in pf]
    n16 = int(round(d / (BEAT / 4)))
    for i in range(n16):
        tt = t0 + i * BEAT / 4
        if tt < CUTS[3] or tt > CUTS[5] - 0.08: continue
        if tt < CUTS[4]:
            g2 = 0.045 + 0.055 * np.clip((tt - CUTS[3]) / (CUTS[4] - CUTS[3]), 0, 1)
        else:
            g2 = 0.085 + 0.045 * np.clip((tt - CUTS[4]) / (CUTS[5] - CUTS[4]), 0, 1)
        f = seq[(i * 2 + (i // 6)) % len(seq)]
        place(bed, pluck(f * 2, 0.15), tt, g2, 0.38 * np.sin(tt * 0.9))

# ---- cut FX: whoosh in + soft impact on each cut ----
for i, c in enumerate(CUTS[1:6], start=1):
    if i < 5:
        place(bed, whoosh(0.52, 4600), c - 0.52, 0.24, -0.2)
        place(bed, impact(False), c, 0.36)
    else:
        place(bed, whoosh(0.52, 4600), c - 0.52, 0.24, -0.2)

# ================= S1 (0.00–3.90) : hook =================
place(bed, whoosh(1.0, 2800), 0.02, 0.20, 0.0)
e0 = engine(1.5, 58, 140, 1.5, 1100)
e0 *= np.minimum(1, tarr(1.5) / 0.8) * np.exp(-tarr(1.5) / 0.9)
place(bed, e0, 0.06, 0.19, 0.0)
# three chips pop in: metallic ka rising
for i, (tt, f, pan) in enumerate([(2.78, 470, -0.35), (3.06, 590, 0.0), (3.32, 740, 0.35)]):
    place(bed, ka(f), tt, 0.30, pan)
    place(bed, tick(1900 + 300 * i, 0.06, 0.012), tt + 0.035, 0.10, pan)
place(bed, riser(1.15), 2.75, 0.26, 0.0)

# ================= S2 (3.90–9.06) : ENGINE =================
place(bed, engine(1.65, 55, 138, 1.5, 1050), 3.94, 0.21, 0.0)
# hard light strike + 400 strike-through + 420 pop (6.06 / 6.48)
place(bed, tick(1500, 0.06, 0.013), 6.05, 0.12, -0.15)
place(bed, hiss(0.62), 6.44, 0.26, 0.18)           # turbo blow-off
place(bed, pop(190, 0.16), 6.47, 0.16, 0.0)
place(bed, ding(1174.66, 1.0, 0.42), 6.47, 0.07, 0.2)
# ratio 53:47 -> 58:42 roll ticks
for i, tt in enumerate(np.linspace(7.58, 7.90, 6)):
    place(bed, tick(2100 + 90 * i, 0.035, 0.007, 0.12), float(tt), 0.065, 0.1)
place(bed, ding(880.0, 1.0, 0.45), 7.90, 0.08, -0.1)
place(bed, pop(180, 0.14), 7.90, 0.13, 0.0)

# ================= S3 (9.06–13.36) : MGU-K =================
place(bed, motor_whine(1.72, 190, 1080, 1.30, 0.18), 9.10, 0.17, -0.05)
place(bed, motor_whine(0.62, 300, 760, 1.2, 0.12), 11.02, 0.10, 0.1)
place(bed, current_buzz(0.80), 11.48, 0.10, 0.0)
place(bed, pop(160, 0.15), 11.45, 0.20, 0.0)         # badge back-pop
place(bed, tick(1300, 0.07, 0.016), 11.47, 0.12, 0.0)
for i, tt in enumerate(np.linspace(9.45, 10.74, 9)):
    place(bed, tick(2500 + 70 * i, 0.03, 0.006, 0.08), float(tt), 0.040, 0.0)
place(bed, pop(185, 0.15), 10.80, 0.15, 0.0)
place(bed, ding(987.77, 0.9, 0.4), 10.80, 0.06, 0.15)
place(bed, tick(2000, 0.05, 0.012), 12.17, 0.08, 0.2)
place(bed, tick(2350, 0.06, 0.014), 12.49, 0.08, 0.2)

# ================= S4 (13.36–19.34) : BATTERY =================
place(bed, charge_hum(3.7, 88, 430, 1.25), 13.42, 0.19, 0.0)
place(bed, charge_hum(1.6, 300, 660, 1.1), 17.10, 0.10, 0.1)
for i, tt in enumerate(np.linspace(16.82, 17.06, 6)):
    place(bed, tick(2450 + 80 * i, 0.03, 0.006, 0.08), float(tt), 0.042, -0.1)
place(bed, pop(180, 0.15), 16.86, 0.14, 0.0)
place(bed, ding(1318.5, 1.2, 0.55), 17.06, 0.09, -0.15)   # 375 lands
# "收得比放得还猛" lights up: bright double chime
place(bed, ding(880.0, 1.8, 0.8), 18.12, 0.13, 0.1)
place(bed, ding(1318.5, 1.8, 0.75), 18.13, 0.08, -0.1)
place(bed, pop(200, 0.16), 18.12, 0.17, 0.0)
place(bed, shimmer(0.7), 18.05, 0.10, 0.0)

# ================= S5 (19.34–23.74) : trio =================
place(bed, riser(1.18), 18.16, 0.30, 0.0)
place(bed, impact(False), 19.34, 0.46, 0.0)
# three models pop in
for i, (tt, f, pan) in enumerate([(19.40, 420, 0.0), (19.52, 560, -0.45), (19.64, 720, 0.45)]):
    place(bed, ka(f), tt, 0.28, pan)
    place(bed, tick(1700 + 250 * i, 0.05, 0.011, 0.1), tt + 0.03, 0.08, pan)
# 450 roll
for i, tt in enumerate(np.linspace(21.13, 21.43, 8)):
    place(bed, tick(1800 + 95 * i, 0.035, 0.007, 0.1), float(tt), 0.060, 0.0)
place(bed, pop(205, 0.17), 21.45, 0.22, 0.0)
place(bed, ding(1174.66, 1.4, 0.6), 21.45, 0.11, 0.15)
# ratio 58:42 -> 60:40
for i, tt in enumerate(np.linspace(22.37, 22.63, 5)):
    place(bed, tick(2200 + 70 * i, 0.03, 0.006, 0.08), float(tt), 0.050, 0.1)
# 2028 chip pop + blue energy swell
place(bed, pop(215, 0.16), 22.68, 0.22, 0.2)
place(bed, ding(1567.98, 1.2, 0.5), 22.68, 0.075, -0.2)
place(bed, shimmer(1.05), 22.39, 0.20, 0.25)
place(bed, current_buzz(0.95), 22.42, 0.055, -0.1)
place(bed, riser(1.18), 22.56, 0.30, 0.0)

# ================= S6 (23.74–29.51) : outro =================
place(bed, impact(True), 23.74, 0.56, 0.0)
growl = engine(3.3, 62, 50, 1.0, 800, 0.22)
growl *= np.minimum(1, tarr(3.3) / 0.02) * np.exp(-tarr(3.3) / 1.9)
place(bed, growl, 23.76, 0.27, 0.0)
# warm bell arpeggio over the hero car
for i, (tt, f, pan) in enumerate([(23.82, 587.33, -0.3), (24.10, 739.99, 0.2), (24.38, 880.0, -0.15), (24.66, 1174.66, 0.3)]):
    place(bed, ding(f, 2.0, 0.95), tt, 0.085, pan)
# CTA chime (appears 26.96)
place(bed, ding(880.0, 2.0, 0.95), 26.46, 0.075, -0.2)
place(bed, ding(1174.66, 2.2, 1.0), 26.60, 0.08, 0.2)
place(bed, pop(180, 0.16), 26.95, 0.16, 0.0)
place(bed, ding(1479.98, 2.0, 0.9), 26.97, 0.07, 0.1)
place(bed, shimmer(1.2), 27.05, 0.07, 0.0)

# global music tail fade (last 1.0 s)
fade = np.clip((TOTAL - t_all) / 1.0, 0, 1)
bed *= (fade * fade * (3 - 2 * fade))[:, None]

# ================= voice track =================
voice = stereo()
for L in TL["lines"]:
    mp3 = os.path.join(AUD, L["file"])
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", mp3, "-ac", "2", "-ar", str(SR), "-f", "f32le", "-"],
                         capture_output=True).stdout
    x = np.frombuffer(raw, dtype=np.float32).reshape(-1, 2).astype(np.float64)
    a = max(0, int((L["clipStart"] - 0.02) * SR)); b = min(len(x), int((L["clipEnd"] + 0.10) * SR))
    seg = x[a:b].copy()
    f = int(0.012 * SR)
    seg[:f] *= np.linspace(0, 1, f)[:, None]; seg[-f:] *= np.linspace(1, 0, f)[:, None]
    i0 = int(round((L["vs"] - (L["clipStart"] - a / SR)) * SR))
    n = min(len(seg), N - i0)
    voice[i0:i0 + n] += seg[:n]

# ================= ducking from voice energy =================
mono = np.abs(voice).mean(axis=1)
win = int(0.03 * SR)
kern = np.hanning(win); kern /= kern.sum()
env = np.convolve(mono, kern, mode="same")
env = np.clip(env / 0.08, 0, 1)
alpha = np.exp(-1 / (0.12 * SR))
sm = np.empty_like(env); acc = 0.0
for i in range(len(env)):
    v = env[i]
    acc = v if v > acc else acc * alpha + v * (1 - alpha)
    sm[i] = acc
DUCK = 0.42
gain = 1.0 - DUCK * np.clip(sm, 0, 1)
bed *= gain[:, None]


def rms(x):
    return float(np.sqrt(np.mean(x ** 2) + 1e-18))


# balance: ducked bed RMS under speech = 0.44 x voice RMS
sp = sm > 0.55
v_rms = rms(voice[sp]); b_rms = rms(bed[sp])
g_bed = 0.44 * v_rms / max(b_rms, 1e-9)
bed_m = bed * g_bed
bed_m = np.tanh(bed_m / 0.95) * 0.95

premix = voice + bed_m
pk = float(np.abs(premix).max())
if pk > 0.99:
    premix *= 0.99 / pk


def write_wav(path, x):
    x = np.clip(x, -1, 1)
    pcm = (x * 32767.0).astype("<i2")
    with wave.open(path, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())


write_wav(os.path.join(AUD, "bed.wav"), bed_m)
write_wav(os.path.join(AUD, "voice.wav"), voice)
write_wav(os.path.join(AUD, "premix.wav"), premix)
print("premix: peak %.3f | voice rms %.4f | ducked bed rms(speech) %.4f | bed rms all %.4f | g_bed %.3f" % (
    pk, v_rms, rms(bed_m[sp]), rms(bed_m), g_bed))


def loudnorm_measure(path):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", path,
                        "-af", f"loudnorm=I={TARGET_I}:TP={TARGET_TP}:LRA=7:print_format=json", "-f", "null", "-"],
                       capture_output=True, text=True)
    s = r.stderr
    return json.loads(s[s.rindex("{"):s.rindex("}") + 1])


j = loudnorm_measure(os.path.join(AUD, "premix.wav"))
print("premix measured:", j["input_i"], "LUFS", j["input_tp"], "dBTP", j["input_lra"], "LRA")
ln = (f"loudnorm=I={TARGET_I}:TP={TARGET_TP}:LRA=7:measured_I={j['input_i']}:measured_TP={j['input_tp']}:"
      f"measured_LRA={j['input_lra']}:measured_thresh={j['input_thresh']}:offset={j['target_offset']}:"
      f"linear=true:print_format=summary")
subprocess.run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", os.path.join(AUD, "premix.wav"),
                "-af", ln, "-ar", str(SR), "-ac", "2", "-c:a", "pcm_s16le", os.path.join(AUD, "mix.wav")], check=True)
j2 = loudnorm_measure(os.path.join(AUD, "mix.wav"))
print("MIX final: %s LUFS | TP %s dBTP | LRA %s | dur %.2fs" % (j2["input_i"], j2["input_tp"], j2["input_lra"], N / SR))
