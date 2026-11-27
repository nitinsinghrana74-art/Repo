"""Narration (TTS) and a generated ambient music bed - all offline, numpy + optional espeak."""

from __future__ import annotations

import shutil
import subprocess
import wave
from pathlib import Path

import numpy as np

SR = 44100

# root-relative semitone chords (i - VI - III - VII style progressions) per mood
PROGRESSIONS = {
    "epic":        (45, [[0, 7, 12, 15], [-4, 3, 8, 12], [3, 10, 15, 19], [-2, 5, 10, 14]]),
    "calm":        (48, [[0, 7, 11, 16], [5, 12, 16, 21], [-3, 4, 9, 12], [2, 9, 14, 17]]),
    "hopeful":     (48, [[0, 7, 12, 16], [7, 14, 19, 23], [-3, 4, 9, 12], [5, 12, 17, 21]]),
    "mysterious":  (45, [[0, 7, 12, 15], [1, 8, 13, 17], [-2, 5, 10, 13], [0, 6, 12, 15]]),
    "energetic":   (50, [[0, 7, 12, 16], [5, 12, 17, 21], [7, 14, 19, 23], [-3, 4, 9, 12]]),
    "melancholic": (45, [[0, 7, 12, 15], [-4, 3, 8, 12], [-7, 0, 5, 8], [-5, 2, 7, 10]]),
}


def tts_available(engine: str) -> bool:
    return engine == "espeak" and bool(shutil.which("espeak-ng") or shutil.which("espeak"))


def synthesize_speech(text: str, out_path: Path, engine: str = "espeak",
                      voice: str = "en-us", rate: int = 155) -> np.ndarray | None:
    """Return mono float32 audio at SR, or None if no TTS engine is available."""
    if engine == "none" or not tts_available(engine):
        return None
    exe = shutil.which("espeak-ng") or shutil.which("espeak")
    subprocess.run([exe, "-v", voice, "-s", str(rate), "-w", str(out_path), text],
                   check=True, capture_output=True)
    return read_wav(out_path)


def read_wav(path: Path) -> np.ndarray:
    with wave.open(str(path), "rb") as wf:
        sr, ch, sw = wf.getframerate(), wf.getnchannels(), wf.getsampwidth()
        raw = wf.readframes(wf.getnframes())
    dtype = {1: np.uint8, 2: np.int16, 4: np.int32}[sw]
    a = np.frombuffer(raw, dtype=dtype).astype(np.float32)
    a = (a - 128) / 128 if sw == 1 else a / float(np.iinfo(dtype).max)
    if ch > 1:
        a = a.reshape(-1, ch).mean(axis=1)
    if sr != SR:
        a = np.interp(np.linspace(0, len(a) - 1, int(len(a) * SR / sr)), np.arange(len(a)), a)
    return a.astype(np.float32)


def write_wav(path: Path, stereo: np.ndarray) -> None:
    pcm = (np.clip(stereo, -1, 1) * 32767).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())


def ambient_music(seconds: float, mood: str, seed: int = 0) -> np.ndarray:
    """A slowly evolving synth pad: detuned saws -> one-pole lowpass, with chord crossfades."""
    root, chords = PROGRESSIONS.get(mood, PROGRESSIONS["hopeful"])
    n = int(seconds * SR)
    t = np.arange(n) / SR
    chord_len = 4.0 if mood != "energetic" else 2.0
    out = np.zeros((n, 2), dtype=np.float32)
    rng = np.random.default_rng(seed)
    idx = 0
    start = 0.0
    while start < seconds:
        chord = chords[idx % len(chords)]
        s0 = int(max(0, start - 1.0) * SR)
        s1 = min(n, int((start + chord_len + 1.0) * SR))
        tt = t[s0:s1]
        env = np.clip(np.minimum((tt - (start - 1.0)) / 1.5, (start + chord_len + 1.0 - tt) / 1.5), 0, 1)
        for note in chord:
            f = 440.0 * 2 ** ((root + note - 69) / 12)
            for detune, pan in ((-0.004, 0.25), (0.004, 0.75)):
                ph = rng.random()
                saw = 2 * ((tt * f * (1 + detune) + ph) % 1.0) - 1
                sine = np.sin(2 * np.pi * f * 0.5 * tt)
                voice = (0.35 * saw + 0.65 * sine) * env * 0.05
                out[s0:s1, 0] += voice * (1 - pan)
                out[s0:s1, 1] += voice * pan
        idx += 1
        start += chord_len
    # gentle lowpass in the frequency domain for a warm, soft pad
    spec = np.fft.rfft(out, axis=0)
    freqs = np.fft.rfftfreq(n, 1 / SR)
    spec *= (1 / (1 + (freqs / 1100.0) ** 4))[:, None]
    out = np.fft.irfft(spec, n=n, axis=0).astype(np.float32)
    if mood == "energetic":  # soft pulse
        out *= (0.75 + 0.25 * (np.sin(2 * np.pi * t * 2.0) > 0))[:, None]
    fade = np.clip(np.minimum(t / 2.0, (seconds - t) / 3.0), 0, 1)[:, None]
    out *= fade
    peak = np.abs(out).max() or 1.0
    return out / peak * 0.35


def mix(total_seconds: float, narration_clips: list[tuple[float, np.ndarray]],
        music: np.ndarray | None) -> np.ndarray:
    """Place narration clips on the timeline and duck the music under them."""
    n = int(total_seconds * SR)
    voice = np.zeros(n, dtype=np.float32)
    for start, clip in narration_clips:
        s = int(start * SR)
        e = min(n, s + len(clip))
        voice[s:e] += clip[: e - s] * 0.95
    stereo = np.repeat(voice[:, None], 2, axis=1)
    if music is not None:
        m = np.zeros((n, 2), dtype=np.float32)
        m[: min(n, len(music))] = music[:n]
        # envelope follower on the voice -> sidechain ducking
        env = np.convolve(np.abs(voice), np.ones(4410) / 4410, mode="same")
        duck = 1 - np.clip(env * 12, 0, 0.65)
        stereo += m * duck[:, None]
    return stereo
