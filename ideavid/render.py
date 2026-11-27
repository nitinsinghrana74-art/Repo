"""Compose scenes into the final MP4: camera moves, crossfades, captions, title card, audio."""

from __future__ import annotations

import math
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from .models import Scene

FONT_CANDIDATES = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    "/Library/Fonts/Arial Bold.ttf",
    "C:/Windows/Fonts/arialbd.ttf",
]
VIDEO_EXT = {".mp4", ".mov", ".webm", ".mkv", ".gif"}


def load_font(size: int) -> ImageFont.ImageFont:
    for p in FONT_CANDIDATES:
        if Path(p).exists():
            return ImageFont.truetype(p, size)
    return ImageFont.load_default(size)


def ease(t: float) -> float:
    return 0.5 - 0.5 * math.cos(math.pi * min(max(t, 0.0), 1.0))


# --------------------------------------------------------------------------- frame sources

class StillSource:
    """Ken Burns camera over a still image, with random-access frames."""

    def __init__(self, path: Path, w: int, h: int, camera: str):
        self.w, self.h, self.camera = w, h, camera
        img = Image.open(path).convert("RGB")
        # cover-fit to at least 1.2x frame so moves never reveal an edge
        s = max(w * 1.2 / img.width, h * 1.2 / img.height)
        self.img = img.resize((math.ceil(img.width * s), math.ceil(img.height * s)), Image.LANCZOS)

    def frame(self, t: float) -> np.ndarray:
        e = ease(t)
        W, H = self.img.size
        zoom = {"zoom_in": 1.0 + 0.18 * e, "zoom_out": 1.18 - 0.18 * e}.get(self.camera, 1.08)
        cw, ch = W / 1.2 / zoom, H / 1.2 / zoom  # crop size in source pixels
        cx, cy = W / 2, H / 2
        span_x, span_y = (W - cw) / 2, (H - ch) / 2
        if self.camera == "pan_left":
            cx += span_x * (0.8 - 1.6 * e)
        elif self.camera == "pan_right":
            cx += span_x * (-0.8 + 1.6 * e)
        elif self.camera == "pan_up":
            cy += span_y * (0.8 - 1.6 * e)
        box = (cx - cw / 2, cy - ch / 2, cx + cw / 2, cy + ch / 2)
        return np.asarray(self.img.resize((self.w, self.h), Image.BILINEAR, box=box))


class VideoSource:
    """Sequential frames from a clip, scaled/cropped to the canvas and looped to length."""

    def __init__(self, path: Path, w: int, h: int, fps: int, seconds: float):
        self.w, self.h = w, h
        self.frame_bytes = w * h * 3
        vf = f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},fps={fps}"
        self.proc = subprocess.Popen(
            ["ffmpeg", "-v", "error", "-stream_loop", "-1", "-i", str(path), "-t", f"{seconds + 1:.2f}",
             "-vf", vf, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
            stdout=subprocess.PIPE)
        self.last = np.zeros((h, w, 3), np.uint8)

    def frame(self, t: float) -> np.ndarray:
        buf = self.proc.stdout.read(self.frame_bytes)
        if len(buf) == self.frame_bytes:
            self.last = np.frombuffer(buf, np.uint8).reshape(self.h, self.w, 3)
        return self.last

    def close(self):
        self.proc.kill()


# --------------------------------------------------------------------------- overlays

def caption_chunks(text: str, max_words: int = 7) -> list[str]:
    """Split at sentence/clause punctuation first, then cap chunk length, keeping phrases intact."""
    import re
    chunks = []
    for clause in re.split(r"(?<=[.!?:;,])\s+", text.strip()):
        words = clause.split()
        n = max(1, -(-len(words) // max_words))  # ceil: number of chunks for this clause
        size = -(-len(words) // n)               # balance chunk sizes
        chunks += [" ".join(words[i:i + size]) for i in range(0, len(words), size)]
    # merge tiny leftovers ("Say:") into the next chunk
    merged = []
    for c in chunks:
        if merged and len(merged[-1].split()) == 1 and len(merged[-1].split()) + len(c.split()) <= max_words:
            merged[-1] = f"{merged[-1]} {c}"
        else:
            merged.append(c)
    return merged or [""]


def render_caption(text: str, w: int, h: int) -> Image.Image:
    size = max(22, int(min(w, h) * (0.062 if h > w else 0.045)))
    font = load_font(size)
    draw = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    # wrap to 80% of width
    lines, cur = [], ""
    for word in text.split():
        trial = f"{cur} {word}".strip()
        if draw.textlength(trial, font=font) > w * 0.8 and cur:
            lines.append(cur)
            cur = word
        else:
            cur = trial
    lines.append(cur)
    line_h = int(size * 1.3)
    box_w = int(max(draw.textlength(l, font=font) for l in lines) + size * 1.2)
    box_h = line_h * len(lines) + int(size * 0.6)
    layer = Image.new("RGBA", (w, h))
    d = ImageDraw.Draw(layer)
    x0, y0 = (w - box_w) // 2, int(h * (0.70 if h > w else 0.86)) - box_h
    d.rounded_rectangle([x0, y0, x0 + box_w, y0 + box_h], radius=size // 2, fill=(0, 0, 0, 120))
    for i, line in enumerate(lines):
        tw = d.textlength(line, font=font)
        d.text(((w - tw) / 2, y0 + size * 0.3 + i * line_h), line, font=font,
               fill=(255, 255, 255, 255), stroke_width=max(1, size // 18), stroke_fill=(0, 0, 0, 200))
    return layer


def render_title(title: str, w: int, h: int) -> Image.Image:
    """Big hook headline, wrapped onto up to 3 lines, with a short underline."""
    size = max(36, int(min(w, h) * (0.11 if h > w else 0.1)))
    layer = Image.new("RGBA", (w, h))
    d = ImageDraw.Draw(layer)

    def wrap(font):
        lines, cur = [], ""
        for word in title.split():
            trial = f"{cur} {word}".strip()
            if d.textlength(trial, font=font) > w * 0.86 and cur:
                lines.append(cur)
                cur = word
            else:
                cur = trial
        return lines + [cur]

    font = load_font(size)
    lines = wrap(font)
    while (len(lines) > 3 or max(d.textlength(l, font=font) for l in lines) > w * 0.9) and size > 20:
        size -= 4
        font = load_font(size)
        lines = wrap(font)
    line_h = int(size * 1.15)
    y = h * (0.2 if h > w else 0.42) - line_h * len(lines) / 2
    for i, line in enumerate(lines):
        tw = d.textlength(line, font=font)
        d.text(((w - tw) / 2, y + i * line_h), line, font=font, fill=(255, 255, 255, 255),
               stroke_width=max(2, size // 14), stroke_fill=(0, 0, 0, 200))
    bar = int(min(w, h) * 0.12)
    by = y + line_h * len(lines) + size * 0.2
    d.rectangle([(w - bar) / 2, by, (w + bar) / 2, by + max(4, size // 12)], fill=(255, 200, 60, 240))
    return layer


def alpha_over(frame: np.ndarray, layer: np.ndarray, opacity: float) -> np.ndarray:
    if opacity <= 0:
        return frame
    a = layer[..., 3:4].astype(np.float32) / 255.0 * opacity
    return (frame * (1 - a) + layer[..., :3] * a).astype(np.uint8)


# --------------------------------------------------------------------------- timeline

@dataclass
class TimelineScene:
    scene: Scene
    source_path: Path
    start: float
    duration: float
    narration_seconds: float = 0.0
    captions: list = field(default_factory=list)  # (t0, t1, rgba ndarray) relative to scene start


def build_timeline(scenes: list[Scene], sources: list[Path], narr_lengths: list[float],
                   xfade: float, lead: float) -> tuple[list[TimelineScene], float]:
    out, t = [], 0.0
    for sc, src, nl in zip(scenes, sources, narr_lengths):
        dur = max(sc.duration_seconds, nl + lead + 0.6) if nl else sc.duration_seconds
        out.append(TimelineScene(sc, src, t, dur, nl))
        t += dur - xfade
    return out, t + xfade


def render_video(timeline: list[TimelineScene], total: float, title: str, audio_wav: Path | None,
                 out_path: Path, w: int, h: int, fps: int, xfade: float, lead: float,
                 captions: bool = True) -> None:
    # pre-render caption layers, timed proportionally to word count across the narration
    for ts in timeline:
        if not captions:
            continue
        chunks = caption_chunks(ts.scene.narration, 5 if h > w else 7)
        speak = ts.narration_seconds or max(1.0, ts.duration - lead - 0.8)
        words = [max(1, len(c.split())) for c in chunks]
        t0 = lead
        for c, n in zip(chunks, words):
            span = speak * n / sum(words)
            ts.captions.append((t0, t0 + span, np.asarray(render_caption(c, w, h))))
            t0 += span
    title_layer = np.asarray(render_title(title, w, h))

    cmd = ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}",
           "-r", str(fps), "-i", "-"]
    if audio_wav:
        cmd += ["-i", str(audio_wav), "-c:a", "aac", "-b:a", "192k", "-shortest"]
    cmd += ["-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p",
            "-movflags", "+faststart", str(out_path)]
    enc = subprocess.Popen(cmd, stdin=subprocess.PIPE)

    sources: dict[int, object] = {}

    def source(i: int):
        if i not in sources:
            ts = timeline[i]
            if ts.source_path.suffix.lower() in VIDEO_EXT:
                sources[i] = VideoSource(ts.source_path, w, h, fps, ts.duration)
            else:
                sources[i] = StillSource(ts.source_path, w, h, ts.scene.camera)
        return sources[i]

    def scene_frame(i: int, t_global: float) -> np.ndarray:
        ts = timeline[i]
        local = t_global - ts.start
        f = source(i).frame(local / ts.duration)
        for c0, c1, layer in ts.captions:
            if c0 <= local <= c1:  # fade within the chunk's own span so chunks never overlap
                op = min(1.0, (local - c0) / 0.12, (c1 - local) / 0.12)
                f = alpha_over(f, layer, op)
        return f

    n_frames = int(round(total * fps))
    try:
        for k in range(n_frames):
            t = k / fps
            active = [i for i, ts in enumerate(timeline) if ts.start <= t < ts.start + ts.duration]
            if not active:
                active = [len(timeline) - 1]
            frame = scene_frame(active[0], t).astype(np.float32)
            if len(active) > 1:  # crossfade into the next scene
                nxt = active[1]
                a = ease((t - timeline[nxt].start) / xfade)
                frame = frame * (1 - a) + scene_frame(nxt, t).astype(np.float32) * a
            # free finished video decoders
            for i in list(sources):
                if i < active[0] and hasattr(sources[i], "close"):
                    sources.pop(i).close()
            # title card over the opening, fade to/from black at the ends
            frame = frame.astype(np.uint8)
            if t < 3.2:
                frame = alpha_over(frame, title_layer, min(1.0, t / 0.6, (3.2 - t) / 0.6))
            fade = min(1.0, t / 0.8, (total - t) / 1.0)
            if fade < 1:
                frame = (frame * max(0.0, fade)).astype(np.uint8)
            enc.stdin.write(frame.tobytes())
            if k % fps == 0:
                print(f"\r  rendering {k / fps:5.1f}s / {total:.1f}s", end="", flush=True)
    finally:
        enc.stdin.close()
        enc.wait()
        for s in sources.values():
            if hasattr(s, "close"):
                s.close()
    print(f"\r  rendering {total:.1f}s / {total:.1f}s")
    if enc.returncode != 0:
        raise RuntimeError("ffmpeg failed to encode the video")
