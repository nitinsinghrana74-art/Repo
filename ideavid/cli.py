"""Command line: python -m ideavid "your idea" [options]"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sys
from pathlib import Path

from . import audio
from .models import Storyboard
from .render import build_timeline, render_video
from .storyboard import offline_storyboard, write_storyboard
from .visuals import make_scene_source

ASPECTS = {"16:9": (1280, 720), "9:16": (1080, 1920), "1:1": (1080, 1080)}
XFADE, LEAD = 0.7, 0.4


def slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:48] or "video"


def parse_args(argv=None):
    p = argparse.ArgumentParser(prog="ideavid", description="Turn an idea into a narrated AI video.")
    p.add_argument("idea", nargs="?", help="Your idea, in plain words (or use --storyboard).")
    p.add_argument("--scenes", type=int, default=6)
    p.add_argument("--seconds", type=int, default=30, help="Target total length.")
    p.add_argument("--style", help='Visual style, e.g. "Studio Ghibli watercolor", "neon noir".')
    p.add_argument("--aspect", choices=ASPECTS, default="16:9")
    p.add_argument("--fps", type=int, default=24)
    p.add_argument("--visuals", choices=["procedural", "image", "video"], default=None,
                   help="procedural = offline art; image/video = AI via Replicate "
                        "(default: image if REPLICATE_API_TOKEN is set, else procedural).")
    p.add_argument("--image-model", default="black-forest-labs/flux-schnell")
    p.add_argument("--video-model", default="minimax/video-01")
    p.add_argument("--tts", choices=["espeak", "none"], default="espeak")
    p.add_argument("--voice", default="en-us")
    p.add_argument("--no-music", action="store_true")
    p.add_argument("--no-captions", action="store_true")
    p.add_argument("--offline", action="store_true", help="Skip Claude; use a template storyboard.")
    p.add_argument("--storyboard", type=Path, help="Render an existing storyboard.json.")
    p.add_argument("--storyboard-only", action="store_true", help="Write the storyboard and stop.")
    p.add_argument("-o", "--out", type=Path, default=Path("output"))
    a = p.parse_args(argv)
    if not a.idea and not a.storyboard:
        p.error("give an idea or --storyboard FILE")
    return a


def main(argv=None) -> int:
    a = parse_args(argv)
    if not shutil.which("ffmpeg"):
        print("ffmpeg is required (https://ffmpeg.org/download.html)", file=sys.stderr)
        return 1
    w, h = ASPECTS[a.aspect]
    visuals = a.visuals or ("image" if os.environ.get("REPLICATE_API_TOKEN") else "procedural")

    # 1. storyboard -------------------------------------------------------------------------
    if a.storyboard:
        sb = Storyboard.model_validate_json(a.storyboard.read_text())
        print(f"Loaded storyboard: {sb.title}")
    elif a.offline:
        sb = offline_storyboard(a.idea, a.scenes, a.seconds)
        print("Using offline template storyboard.")
    else:
        print("Writing storyboard with Claude...")
        try:
            sb = write_storyboard(a.idea, a.scenes, a.style, a.seconds)
        except Exception as e:  # noqa: BLE001 - keep the tool usable without credentials
            print(f"  ! Claude unavailable ({type(e).__name__}: {e}); falling back to offline template")
            sb = offline_storyboard(a.idea, a.scenes, a.seconds)

    work = a.out / slug(sb.title)
    work.mkdir(parents=True, exist_ok=True)
    (work / "storyboard.json").write_text(sb.model_dump_json(indent=2))
    print(f'  "{sb.title}" - {len(sb.scenes)} scenes, mood: {sb.mood}')
    for i, s in enumerate(sb.scenes, 1):
        print(f"  {i}. [{s.motif}/{s.camera}] {s.narration}")
    if a.storyboard_only:
        print(f"Storyboard saved to {work / 'storyboard.json'}")
        return 0

    # 2. narration ----------------------------------------------------------------------------
    if a.tts != "none" and not audio.tts_available(a.tts):
        print("  ! espeak-ng not found - continuing without voice-over (captions still shown)")
    clips, lengths = [], []
    for i, s in enumerate(sb.scenes):
        clip = audio.synthesize_speech(s.narration, work / f"voice_{i:02d}.wav", a.tts, a.voice)
        clips.append(clip)
        lengths.append(len(clip) / audio.SR if clip is not None else 0.0)

    # 3. visuals ------------------------------------------------------------------------------
    print(f"Generating visuals ({visuals})...")
    sources = []
    for i, s in enumerate(sb.scenes):
        print(f"  scene {i + 1}/{len(sb.scenes)}")
        sources.append(make_scene_source(s, i, work, w, h, visuals, a.image_model, a.video_model))

    # 4. audio mix ----------------------------------------------------------------------------
    timeline, total = build_timeline(sb.scenes, sources, lengths, XFADE, LEAD)
    music = None if a.no_music else audio.ambient_music(total, sb.mood, seed=len(sb.title))
    placed = [(ts.start + LEAD, c) for ts, c in zip(timeline, clips) if c is not None]
    wav = None
    if placed or music is not None:
        wav = work / "soundtrack.wav"
        audio.write_wav(wav, audio.mix(total, placed, music))

    # 5. render -------------------------------------------------------------------------------
    out_file = work / f"{slug(sb.title)}.mp4"
    print(f"Rendering {total:.1f}s at {w}x{h}...")
    render_video(timeline, total, sb.title, wav, out_file, w, h, a.fps, XFADE, LEAD,
                 captions=not a.no_captions)
    print(f"Done -> {out_file}")
    print(json.dumps({"video": str(out_file), "storyboard": str(work / "storyboard.json")}))
    return 0
