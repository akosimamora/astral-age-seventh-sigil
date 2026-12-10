#!/usr/bin/env python3
"""Original 80s New Age synth score for ASTRAL AGE (60 s, 110 BPM).

Synthesized from scratch with numpy only: no samples, no borrowed music,
no loops. Pads (detuned additive harmonics), FM crystal bells, an
arpeggiator, sub-bass, a flute-like lead, a whale-call glissando, a riser
and a final sustained major chord, following the 8-shot storyboard:

  0-15s   atmospheric pads + cosmic wind + crystal bells
  15-38s  crystal arpeggiator + deep sub-bass, bell on each sigil
  38-53s  lead melody + whale call + cymbal riser to the gate
  53-60s  sustained lush major chord, one last star bell at 59s
"""
import math
import wave

import numpy as np

SR = 48000
DUR = 60.0
N = int(SR * DUR)
t = np.arange(N) / SR


def midi(m):
    return 440.0 * 2.0 ** ((m - 69) / 12.0)


def env_adsr(n, attack, release, sustain_level=1.0):
    """Simple attack/release envelope over n samples."""
    e = np.ones(n)
    a = int(attack * SR)
    r = int(release * SR)
    if a > 0:
        e[:a] = np.linspace(0, 1, a) ** 2
    if r > 0:
        e[-r:] = np.linspace(1, 0, r) ** 2
    return e * sustain_level


def tone(freq, start, dur, gain, harmonics=(1.0, 0.5, 0.3, 0.18),
         attack=0.05, release=0.15, detune_cents=0.0, vibrato=None):
    """One note: additive harmonics with optional detune and vibrato."""
    n = int(dur * SR)
    s = int(start * SR)
    if s + n > N:
        n = N - s
    if n <= 0:
        return np.zeros(N)
    tt = np.arange(n) / SR
    f = freq * 2.0 ** (detune_cents / 1200.0)
    phase = 2 * np.pi * f * tt
    if vibrato is not None:
        rate, depth_cents = vibrato
        phase = phase + (depth_cents / 1200.0) * 2 * np.pi * f * (
            np.sin(2 * np.pi * rate * tt) / (2 * np.pi * rate))
    sig = np.zeros(n)
    for i, h in enumerate(harmonics, start=1):
        sig += h * np.sin(i * phase)
    sig *= env_adsr(n, attack, release) * gain
    out = np.zeros(N)
    out[s:s + n] += sig
    return out


def bell(freq, start, gain=0.10, decay=1.6):
    """FM crystal bell: carrier + modulator at 3.01x, fast decay."""
    n = int(decay * 3 * SR)
    s = int(start * SR)
    if s + n > N:
        n = N - s
    if n <= 0:
        return np.zeros(N)
    tt = np.arange(n) / SR
    mod = 3.01 * freq
    idx = 5.0 * np.exp(-tt * 4.0)
    phase = 2 * np.pi * freq * tt + idx * np.sin(2 * np.pi * mod * tt)
    sig = np.sin(phase) * np.exp(-tt * 2.2) * gain
    out = np.zeros(N)
    out[s:s + n] += sig
    return out


def boxcar_lowpass(x, width):
    """Cheap lowpass: two boxcar passes via cumsum (O(n))."""
    if width <= 1:
        return x
    c = np.cumsum(np.concatenate([[0.0], x]))
    y = (c[width:] - c[:-width]) / width
    y = np.concatenate([y, np.full(width - 1, y[-1])])
    c = np.cumsum(np.concatenate([[0.0], y]))
    y = (c[width:] - c[:-width]) / width
    y = np.concatenate([y, np.full(width - 1, y[-1])])
    return y


mix = np.zeros(N)

# --- chord progression: one chord per shot (7.5 s each) -------------------
# Am9, Fmaj7, Cmaj7, G6, Am9, Fmaj7, Cmaj7, C major
CHORDS = [
    [45, 52, 59, 60],
    [41, 45, 48, 52],
    [48, 52, 55, 59],
    [43, 47, 50, 52],
    [45, 52, 59, 60],
    [41, 45, 48, 52],
    [48, 52, 55, 59],
    [48, 52, 55, 60, 64],
]
for i, chord in enumerate(CHORDS):
    start = i * 7.5
    for m in chord:
        f = midi(m)
        # stereo-ish pad: two detuned voices, slow attack/release
        mix += tone(f, start, 8.6, 0.045, attack=2.0, release=2.5,
                    detune_cents=-4.0)
        mix += tone(f, start, 8.6, 0.045, attack=2.0, release=2.5,
                    detune_cents=+4.0)

# --- cosmic wind, 0-15 s ---------------------------------------------------
rng = np.random.default_rng(7)
noise = rng.standard_normal(N)
wind = boxcar_lowpass(noise, 900) * 0.05
wind_env = np.zeros(N)
wind_env[: int(15 * SR)] = np.linspace(0, 1, int(2 * SR)).tolist() + [1.0] * (
    int(15 * SR) - int(2 * SR))
wind_env[int(13 * SR): int(15 * SR)] = np.linspace(1, 0, int(2 * SR))
mix += wind * wind_env

# --- crystal bells on every shot change + final bell -----------------------
bell_notes = [88, 84, 86, 83, 88, 84, 86, 88]
for i, m in enumerate(bell_notes):
    mix += bell(midi(m), i * 7.5, gain=0.09)
mix += bell(midi(96), 59.0, gain=0.12, decay=2.0)

# --- sub-bass roots, 15-53 s ----------------------------------------------
for i, chord in enumerate(CHORDS[2:7], start=2):
    start = i * 7.5
    mix += tone(midi(chord[0] - 12), start, 7.6, 0.075,
                harmonics=(1.0, 0.25), attack=0.4, release=0.8)

# --- crystal arpeggiator, 15-38 s (8th notes at 110 BPM) ------------------
step = 60.0 / 110.0 / 2.0
tt = 15.0
bar = 0
while tt < 38.0:
    chord = CHORDS[2 + (bar // 8) % 4]
    seq = [chord[0] + 24, chord[1] + 24, chord[2] + 24, chord[3] + 24,
           chord[2] + 36, chord[3] + 36, chord[1] + 36, chord[0] + 36]
    m = seq[bar % 8]
    mix += tone(midi(m), tt, 0.55, 0.075, harmonics=(1.0, 0.4, 0.15),
                attack=0.005, release=0.4)
    tt += step
    bar += 1

# --- lead melody (synth flute), 38-53 s ------------------------------------
# (midi note, start, length)
MELODY = [
    (69, 38.0, 1.6), (72, 39.6, 1.6), (76, 41.2, 2.0), (74, 43.2, 1.2),
    (72, 44.4, 1.6), (71, 46.0, 1.6), (69, 47.6, 2.0), (67, 49.6, 1.6),
    (69, 51.2, 1.8),
]
for m, start, ln in MELODY:
    mix += tone(midi(m), start, ln, 0.085, harmonics=(1.0, 0.4, 0.12),
                attack=0.25, release=0.5, vibrato=(5.5, 9.0))
    mix += tone(midi(m), start, ln, 0.05, harmonics=(1.0, 0.3),
                attack=0.25, release=0.5, detune_cents=+6.0,
                vibrato=(5.5, 9.0))

# --- whale call glissando, 40-46 s -----------------------------------------
n = int(6.0 * SR)
s = int(40.0 * SR)
tt = np.arange(n) / SR
f0, f1, f2 = 280.0, 540.0, 330.0
freq_curve = np.concatenate([
    np.linspace(f0, f1, n // 2), np.linspace(f1, f2, n - n // 2)])
phase = 2 * np.pi * np.cumsum(freq_curve) / SR
vib = 1.0 + 0.02 * np.sin(2 * np.pi * 6.0 * tt)
sig = np.sin(phase * vib) * 0.05
sig *= np.sin(np.pi * np.linspace(0, 1, n)) ** 2
mix[s:s + n] += sig

# --- riser into the gate, 45-53 s ------------------------------------------
n = int(8.0 * SR)
s = int(45.0 * SR)
tt = np.arange(n) / SR
rise_noise = boxcar_lowpass(rng.standard_normal(n), 400)
rise_env = np.linspace(0, 1, n) ** 2
mix[s:s + n] += rise_noise * rise_env * 0.045
sweep = np.sin(2 * np.pi * np.cumsum(np.linspace(120, 1400, n)) / SR)
mix[s:s + n] += sweep * rise_env * 0.03

# --- final master: fade out, normalize, soft clip --------------------------
fade = np.ones(N)
fade[-int(1.5 * SR):] = np.linspace(1, 0, int(1.5 * SR)) ** 2
mix *= fade
peak = np.max(np.abs(mix))
mix = np.tanh(mix / peak * 0.9) * 0.85

# gentle stereo: left/right detune decorrelation on the pad bed
left = mix.copy()
right = np.roll(mix, int(0.008 * SR)) * 0.985
stereo = np.stack([left, right], axis=1)
pcm = (np.clip(stereo, -1, 1) * 32767).astype(np.int16)

with wave.open("/home/hatch/workspace/makefun-astral-age/score.wav", "wb") as w:
    w.setnchannels(2)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes(pcm.tobytes())

print(f"score.wav written: {DUR:.1f}s, peak {peak:.3f}")
