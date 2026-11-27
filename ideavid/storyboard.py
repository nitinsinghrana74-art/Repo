"""Turn a raw idea into a Storyboard - with Claude, or offline with a simple template."""

from __future__ import annotations

import random
import re

from .models import Scene, Storyboard

MODEL = "claude-opus-5-5"

SYSTEM_PROMPT = """You are an award-winning short-form video director and scriptwriter.
Given a raw idea, you design a short, emotionally compelling video: a clear hook in the first
scene, a build, and a memorable closing line. Narration is written to be spoken aloud: plain,
vivid words, short sentences, no stage directions, no emoji. Each visual prompt is written for a
state-of-the-art text-to-image / text-to-video model and describes one striking, coherent shot
(subject, setting, lighting, lens, color grade, style). Keep a consistent visual style across
all scenes so the video feels like one piece. Never ask for text, captions or logos in frame."""


def write_storyboard(idea: str, scenes: int = 6, style: str | None = None,
                     seconds: int = 30) -> Storyboard:
    """Ask Claude to write a storyboard for `idea`."""
    import anthropic

    client = anthropic.Anthropic()
    brief = (
        f"Idea: {idea}\n\n"
        f"Make exactly {scenes} scenes, about {seconds} seconds in total.\n"
        f"Visual style: {style or 'choose the most cinematic style for this idea'}."
    )
    response = client.beta.messages.parse(
        model=MODEL,
        max_tokens=16000,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": brief}],
        output_format=Storyboard,
        output_config={"effort": "medium"},
        # If a safety classifier declines, let the API retry on a fallback model.
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
    )
    if response.stop_reason == "refusal":
        raise RuntimeError("Claude declined to storyboard this idea; try rephrasing it.")
    if response.stop_reason == "max_tokens" or response.parsed_output is None:
        raise RuntimeError(f"Storyboard generation incomplete (stop_reason={response.stop_reason}).")
    return _sanitize(response.parsed_output)


def offline_storyboard(idea: str, scenes: int = 6, seconds: int = 30) -> Storyboard:
    """A no-API fallback: splits the idea into beats so the pipeline still runs end to end."""
    rng = random.Random(idea)
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", idea) if s.strip()]
    beats = [
        "Imagine this: {x}.",
        "It starts small, almost unnoticed.",
        "Then it grows, piece by piece.",
        "Every detail tells part of the story.",
        "And suddenly, everything changes.",
        "And this is only the beginning.",
    ]
    topic = idea.rstrip(".!?") or "something new"
    motifs = ["cosmos", "aurora", "mountains", "ocean", "city", "bokeh", "geometric"]
    palettes = [
        ["#0b1026", "#2b2d6e", "#7f5af0", "#f2c6ff"],
        ["#061a1a", "#0f4c5c", "#2ec4b6", "#cbf3f0"],
        ["#1a0b0b", "#5c1f1f", "#e36414", "#ffd8a8"],
        ["#0d0d0d", "#283044", "#78a1bb", "#ebf5ee"],
    ]
    palette = rng.choice(palettes)
    cams = ["zoom_in", "pan_right", "zoom_out", "pan_left", "pan_up", "zoom_in"]
    out = []
    for i in range(scenes):
        line = sentences[i] if i < len(sentences) and len(sentences) > 1 else beats[i % len(beats)]
        out.append(Scene(
            narration=line.format(x=topic),
            visual_prompt=f"Cinematic shot illustrating: {idea}. Beat {i + 1}. Volumetric light, 35mm, film grain.",
            motif=motifs[(i + rng.randrange(len(motifs))) % len(motifs)],
            palette=palette,
            camera=cams[i % len(cams)],
            duration_seconds=seconds / scenes,
        ))
    title = " ".join(idea.split()[:6]).rstrip(".!?").title()
    return _sanitize(Storyboard(title=title, logline=idea, mood="hopeful", scenes=out))


_HEX = re.compile(r"^#?[0-9a-fA-F]{6}$")


def _sanitize(sb: Storyboard) -> Storyboard:
    """Clamp values the renderer depends on; model output is validated, not trusted."""
    for s in sb.scenes:
        s.duration_seconds = max(3.0, min(8.0, float(s.duration_seconds)))
        pal = [("#" + c.lstrip("#")) for c in s.palette if _HEX.match(c.strip())]
        s.palette = (pal or ["#0b1026", "#2b2d6e", "#7f5af0", "#f2c6ff"])[:4]
        while len(s.palette) < 3:
            s.palette.append(s.palette[-1])
    if not sb.scenes:
        raise ValueError("Storyboard has no scenes.")
    return sb
