"""Synthesised cartoon sound effects and a desi-pop music loop (numpy only, no samples)."""

from __future__ import annotations

import numpy as np

SR = 44100
_rng = np.random.default_rng(1)


def _t(sec):
    return np.arange(int(sec * SR)) / SR


def _env(n, attack=0.005, release=None):
    t = np.arange(n) / SR
    e = np.clip(t / attack, 0, 1)
    if release:
        e *= np.exp(-t / release)
    return e


def _noise(sec):
    return _rng.uniform(-1, 1, int(sec * SR))


def _lp(x, cutoff):
    """Frequency-domain lowpass."""
    s = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    s *= 1 / (1 + (f / cutoff) ** 4)
    return np.fft.irfft(s, n=len(x))


def _hp(x, cutoff):
    return x - _lp(x, cutoff)


def boom(sec=0.9, f0=110, f1=38):
    t = _t(sec)
    f = f1 + (f0 - f1) * np.exp(-t * 12)
    body = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 4)
    click = _lp(_noise(sec), 2500) * np.exp(-t * 40) * 0.6
    return (body + click) * 0.9


def power_down(sec=1.1):
    t = _t(sec)
    f = 520 * np.exp(-t * 2.6) + 40
    tone = np.sign(np.sin(2 * np.pi * np.cumsum(f) / SR)) * 0.35 + np.sin(2 * np.pi * np.cumsum(f) / SR) * 0.5
    clunk = boom(0.4, 90, 40)
    out = _lp(tone, 1800) * np.clip(1 - t / sec, 0, 1) * 0.6
    out[: len(clunk)] += clunk * 0.5
    return out


def zap(sec=0.7):
    t = _t(sec)
    crackle = _noise(sec) * (_rng.random(len(t)) > 0.92)
    buzz = np.sign(np.sin(2 * np.pi * 120 * t)) * 0.3
    return _hp(crackle * 1.2 + buzz, 300) * np.exp(-t * 3) * 0.8


def thunder(sec=1.6):
    t = _t(sec)
    return _lp(_noise(sec), 220) * np.exp(-t * 2) * 1.6


def stinger(notes, sec=0.9, wave="saw", gain=0.35):
    """Chord stab. notes are MIDI numbers."""
    t = _t(sec)
    out = np.zeros_like(t)
    for m in notes:
        f = 440 * 2 ** ((m - 69) / 12)
        ph = t * f
        out += (2 * (ph % 1) - 1) if wave == "saw" else np.sin(2 * np.pi * ph)
    return _lp(out / len(notes), 2400) * _env(len(t), 0.01, 0.45) * gain * 2


def whoosh(sec=0.6, up=True):
    t = _t(sec)
    n = _noise(sec)
    s = np.fft.rfft(n)
    f = np.fft.rfftfreq(len(n), 1 / SR)
    s *= np.exp(-((f - 1500) / 1200) ** 2)
    n = np.fft.irfft(s, n=len(n))
    shape = np.sin(np.pi * t / sec) ** 2
    return n / (np.abs(n).max() + 1e-9) * shape * 0.7


def riser(sec=0.8, f0=200, f1=1200):
    t = _t(sec)
    f = f0 * (f1 / f0) ** (t / sec)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * (t / sec) * 0.3 + whoosh(sec) * 0.4


def sip(sec=0.7):
    t = _t(sec)
    n = _lp(_noise(sec), 3000) * (0.5 + 0.5 * np.sin(2 * np.pi * 9 * t)) ** 2
    return _hp(n, 600) * np.sin(np.pi * t / sec) * 0.8


def ahh(sec=0.5):
    t = _t(sec)
    f = 520 + 160 * t / sec
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * _env(len(t), 0.02, 0.25) * 0.3


def clank(sec=0.35, f=880):
    t = _t(sec)
    partials = sum(np.sin(2 * np.pi * f * r * t) / i for i, r in enumerate((1, 2.76, 5.4, 8.9), 1))
    return partials * np.exp(-t * 14) * 0.35 + _hp(_noise(sec), 2000) * np.exp(-t * 60) * 0.3


def pop(sec=0.18):
    t = _t(sec)
    f = 900 * np.exp(-t * 25) + 200
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 25) * 0.6


def hiss(sec=1.4):
    t = _t(sec)
    return _hp(_noise(sec), 2500) * np.clip(np.minimum(t / 0.05, (sec - t) / 0.6), 0, 1) * 0.55


def engine(sec=1.2):
    """Putt-putt generator starting up, pitch rising."""
    t = _t(sec)
    rate = 8 + 22 * (t / sec)
    pulses = (np.sin(2 * np.pi * np.cumsum(rate) / SR) > 0.6).astype(float)
    return _lp(pulses * _noise(sec) * 0.6 + pulses * 0.4, 600) * 0.9


def slide_whistle(sec=0.7, f0=1600, f1=300):
    t = _t(sec)
    f = f0 * (f1 / f0) ** (t / sec)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * (1 + 0.2 * np.sin(2 * np.pi * 7 * t)) * 0.25


def cheer(sec=2.6):
    t = _t(sec)
    n = _lp(_noise(sec), 2600) - _lp(_noise(sec), 350)
    swell = np.clip(t / 0.25, 0, 1) * np.exp(-np.clip(t - 1.2, 0, None) * 1.5)
    claps = (_rng.random(len(t)) > 0.996) * 1.0
    claps = np.convolve(claps, np.exp(-np.arange(400) / 60), mode="same")
    return (n * 1.4 + _hp(claps * _noise(sec), 1200) * 0.6) * swell


def ding(sec=1.0):
    return stinger([88, 95], sec, wave="sine", gain=0.4)


def sad_trombone(sec=2.6):
    out = np.zeros(int(sec * SR))
    for i, m in enumerate((55, 54, 53, 52)):
        ln = 0.42 if i < 3 else 1.1
        t = _t(ln)
        f = 440 * 2 ** ((m - 69) / 12) * (1 + (0.02 * np.sin(2 * np.pi * 5 * t) if i == 3 else 0))
        ph = np.cumsum(f) / SR
        tone = sum(np.sin(2 * np.pi * ph * k) / k ** 1.2 for k in range(1, 7))
        tone = _lp(tone, 1400) * _env(len(t), 0.03, ln * 0.8) * 0.35
        s = int(i * 0.45 * SR)
        out[s:s + len(t)] += tone[: len(out) - s]
    return out


def music_loop(sec: float, bpm: int = 118) -> np.ndarray:
    """Upbeat desi-pop groove: dhol-style toms, kick, clap, shaker and a phrygian-dominant bass."""
    n = int(sec * SR)
    out = np.zeros(n)
    beat = 60 / bpm
    step = beat / 4
    kick = boom(0.35, 140, 45) * 0.8
    clap = _hp(_noise(0.15), 900) * np.exp(-_t(0.15) * 30) * 0.4
    shaker = _hp(_noise(0.05), 5000) * np.exp(-_t(0.05) * 80) * 0.12
    dhol_lo = np.sin(2 * np.pi * 95 * _t(0.3)) * np.exp(-_t(0.3) * 10) * 0.5
    dhol_hi = (np.sin(2 * np.pi * 300 * _t(0.12)) + _hp(_noise(0.12), 1500) * 0.4) * np.exp(-_t(0.12) * 35) * 0.3
    bassline = [38, 38, 39, 38, 42, 43, 42, 39]  # D, Eb, F# - phrygian dominant flavour
    lead = [74, 75, 78, 79, 78, 75, 74, 71]

    def put(x, at):
        s = int(at * SR)
        if s < n:
            out[s:s + len(x)] += x[: n - s]

    i = 0
    while i * step < sec:
        tt = i * step
        pos = i % 16
        if pos in (0, 8, 10):
            put(kick, tt)
        if pos in (4, 12):
            put(clap, tt)
        put(shaker * (1.4 if pos % 4 == 2 else 1), tt)
        if pos in (3, 6, 11, 14):
            put(dhol_lo, tt)
        if pos in (2, 7, 13, 15):
            put(dhol_hi, tt)
        if pos % 2 == 0:
            m = bassline[(i // 2) % len(bassline)]
            f = 440 * 2 ** ((m - 69) / 12)
            bt = _t(step * 1.8)
            put(np.sin(2 * np.pi * f * bt) * _env(len(bt), 0.005, 0.18) * 0.45, tt)
        if pos in (0, 6, 12) and (i // 16) % 2 == 1:
            m = lead[(i // 3) % len(lead)]
            put(stinger([m], step * 2.5, wave="sine", gain=0.12), tt)
        i += 1
    return out


class Mixer:
    def __init__(self, seconds: float):
        self.buf = np.zeros(int(seconds * SR))

    def add(self, clip: np.ndarray, at: float, gain: float = 1.0):
        s = int(at * SR)
        e = min(len(self.buf), s + len(clip))
        if s < len(self.buf):
            self.buf[s:e] += clip[: e - s] * gain

    def stereo(self) -> np.ndarray:
        x = self.buf / max(1e-9, np.abs(self.buf).max()) * 0.92
        x = np.tanh(x * 1.3) / np.tanh(1.3)  # gentle glue/limiter
        return np.stack([x, x], axis=1)
