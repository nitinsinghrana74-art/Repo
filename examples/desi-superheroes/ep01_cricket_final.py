"""Desi Superheroes - Episode 1: "Power cut... 2 minutes before the cricket final?!"

A 32-second vertical Short (1080x1920, 30 fps) drawn entirely in code.
Run from the repo root:  python examples/desi-superheroes/ep01_cricket_final.py [out.mp4]
"""

from __future__ import annotations

import math
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from ideavid import sfx  # noqa: E402
from ideavid.audio import write_wav  # noqa: E402
from ideavid.toons import (H, W, bust, caption, confetti, font, gadget, hook_box, lightning,  # noqa: E402
                           living_room, paste_center, rgb, speed_lines, steam_blast, sunburst,
                           villain_lair, Pen, burst)

FPS = 30
DURATION = 32.0
HOOK = "Power cut... final ke last ball pe?!"

# (start, end, text, speaker) - Roman Hinglish, each readable in under 2 seconds
CAPTIONS = [
    (0.15, 1.45, "Last ball. 6 runs chahiye!", None),
    (1.65, 3.40, "NOOO! Bijli gayi!", None),
    (3.70, 5.30, "Lights out, heroes!", "prof"),
    (5.40, 6.95, "Aaj final koi nahi dekhega!", "prof"),
    (7.20, 8.55, "Pehle chai...", "chai"),
    (8.65, 10.40, "...phir fight!", "chai"),
    (10.60, 12.20, "5 minute ki super speed!", "chai"),
    (12.30, 13.95, "Generator kahan hai?!", "chai"),
    (14.20, 15.80, "Problem? Jugaad hai na!", "jugaad"),
    (15.90, 17.45, "Scooter + balti = generator!", "jugaad"),
    (17.60, 19.00, "Steam blast!", "chai"),
    (19.20, 20.95, "Generator?! NAHIII!", "prof"),
    (21.50, 23.00, "SIXXX!", None),
    (23.10, 24.90, "Final jeet gaye!", None),
    (25.20, 26.40, "Uh oh...", "chai"),
    (26.50, 28.90, "Chai thandi ho gayi.", "chai"),
    (29.10, 30.40, "Agli baar...", "prof"),
    (30.50, 32.00, "...main Wi-Fi kaat dunga!", "prof"),
]

SHOTS = [0.0, 3.5, 7.0, 10.5, 14.0, 17.5, 21.0, 25.0, 29.0, 32.0]


def ease_out_back(x: float) -> float:
    x = min(max(x, 0.0), 1.0)
    c = 1.70158
    return 1 + (c + 1) * (x - 1) ** 3 + c * (x - 1) ** 2


def talking(t: float, who: str) -> bool:
    return any(a <= t <= b and s == who for a, b, _, s in CAPTIONS) and int(t * 9) % 2 == 0


def blinking(t: float, seed: float) -> bool:
    return (t + seed) % 2.9 < 0.11


def name_tag(frame: Image.Image, text: str, color, t_local: float, y: int = 560):
    """Character name banner that slides in from the left."""
    if t_local < 0 or t_local > 2.6:
        return
    x = -700 + 760 * ease_out_back(t_local / 0.35)
    if t_local > 2.3:
        x -= (t_local - 2.3) / 0.3 * 800
    d = ImageDraw.Draw(frame)
    f = font(54)
    tw = d.textlength(text, font=f)
    d.rounded_rectangle([x, y, x + tw + 70, y + 92], radius=18, fill=color, outline=(0, 0, 0), width=6)
    d.text((x + 35, y + 46), text, font=f, fill="white", anchor="lm", stroke_width=3, stroke_fill=(0, 0, 0))


def glow(frame: Image.Image, cx, cy, r, color, strength: float):
    layer = Image.new("RGBA", (int(r * 3), int(r * 3)), (0, 0, 0, 0))
    ImageDraw.Draw(layer).ellipse([r * 0.5, r * 0.5, r * 2.5, r * 2.5], fill=color + (int(200 * strength),))
    layer = layer.filter(ImageFilter.GaussianBlur(r * 0.25))
    frame.paste(layer, (int(cx - r * 1.5), int(cy - r * 1.5)), layer)


def comic_word(frame: Image.Image, text: str, cx, cy, size, t_local: float, fill=(255, 214, 10)):
    if t_local < 0 or t_local > 1.0:
        return
    s = ease_out_back(t_local / 0.2) * (1 + 0.05 * math.sin(t_local * 30))
    layer = Image.new("RGBA", (900, 600), (0, 0, 0, 0))
    p = Pen(layer, 1)
    burst(p, 450, 300, 400, 260, fill, n=12, w=8)
    ImageDraw.Draw(layer).text((450, 300), text, font=font(size), fill=(220, 30, 40), anchor="mm",
                               stroke_width=8, stroke_fill=(255, 255, 255))
    paste_center(frame, layer, cx, cy, max(0.01, s * 0.8), opacity=min(1.0, (1.0 - t_local) / 0.2))


def cold_cup(frame: Image.Image, cx, cy):
    d = ImageDraw.Draw(frame)
    d.rounded_rectangle([cx - 90, cy - 100, cx + 90, cy + 110], radius=22, fill=(235, 245, 255), outline=(0, 0, 0), width=8)
    d.rectangle([cx - 86, cy - 10, cx + 86, cy + 20], fill=(255, 140, 26))
    d.arc([cx + 60, cy - 60, cx + 150, cy + 40], -90, 90, fill=(0, 0, 0), width=12)
    for k in range(3):  # frost snowflake
        a = k * math.pi / 3
        d.line([(cx + 50 * math.cos(a), cy - 200 + 50 * math.sin(a)),
                (cx - 50 * math.cos(a), cy - 200 - 50 * math.sin(a))], fill=(120, 200, 255), width=12)


def render_frame(t: float) -> Image.Image:
    shot = max(i for i, s in enumerate(SHOTS[:-1]) if t >= s)
    tl = t - SHOTS[shot]
    shake = (0, 0)

    if shot == 0:  # the crisis
        cut = t >= 1.5
        frame = living_room("off" if cut else "score", dark=cut).copy()
        if 1.5 <= t < 1.6:
            frame = Image.new("RGB", (W, H), (255, 255, 255))
        if 1.5 <= t < 2.0:
            shake = (int(18 * math.sin(t * 90)), int(12 * math.cos(t * 70)))
    elif shot == 1:  # villain reveal
        frame = villain_lair().copy()
        if int(t * 30) % 14 in (0, 1):
            lightning(frame, int(t * 2))
        glow(frame, W / 2, 980, 460, (150, 60, 220), 0.6)
        y = 1250 + 700 * (1 - ease_out_back(tl / 0.35))
        paste_center(frame, bust("prof", "evil", talking(t, "prof"), False, "staff"), W / 2, y, 1.25)
        name_tag(frame, "PROFESSOR LOAD-SHEDDING", rgb("#5b2a86"), tl - 0.3, 520)
        if tl < 0.4:
            shake = (int(14 * math.sin(t * 80)), 0)
    elif shot == 2:  # Captain Chai powers up
        frame = sunburst(rgb("#ff8c1a"), rgb("#ffa94d")).copy()
        powered = t >= 8.6
        if powered:
            glow(frame, W / 2, 1150, 520 + 30 * math.sin(t * 12), (255, 230, 120), 0.9)
        b = bust("chai", "determined" if powered else "neutral", talking(t, "chai"), blinking(t, 0.3),
                 "" if powered else "sip")
        y = 1240 + 700 * (1 - ease_out_back(tl / 0.35))
        paste_center(frame, b, W / 2, y, 1.25 + (0.04 * math.sin(t * 20) if powered else 0))
        name_tag(frame, "CAPTAIN CHAI", rgb("#e06d00"), tl - 0.3, 520)
    elif shot == 3:  # super speed
        frame = sunburst(rgb("#ff8c1a"), rgb("#ff9f40"), 0.5).copy()
        speed_lines(frame, t)
        b = bust("chai", "shock" if t >= 12.3 else "determined", talking(t, "chai"), False)
        b = b.rotate(-7 if t < 12.3 else 4, resample=Image.BICUBIC, expand=False)
        jitter = 10 * math.sin(t * 50)
        paste_center(frame, b, W / 2 + jitter, 1230, 1.2)
    elif shot == 4:  # Jugaad Girl builds a generator
        frame = sunburst(rgb("#0e7f7a"), rgb("#12a6a0"), 0.45, grid=True).copy()
        paste_center(frame, bust("jugaad", "happy" if t < 15.9 else "determined", talking(t, "jugaad"),
                                 blinking(t, 1.1)), W * 0.36, 1260, 1.15)
        if t >= 15.0:
            g = gadget()
            s = ease_out_back((t - 15.0) / 0.3)
            if t >= 16.2:
                glow(frame, W * 0.8 + 52, 1350 - 157, 160, (255, 240, 140), 0.8 + 0.2 * math.sin(t * 25))
            paste_center(frame, g, W * 0.8, 1350, 0.75 * s)
        for k, at in enumerate((14.4, 14.7, 15.0)):
            if at <= t < at + 0.15:
                shake = (int(10 * (-1) ** k), 0)
        name_tag(frame, "JUGAAD GIRL", rgb("#0e8a85"), tl - 0.3, 520)
    elif shot == 5:  # showdown
        frame = Image.new("RGB", (W, H))
        d = ImageDraw.Draw(frame)
        d.polygon([(0, 0), (W, 0), (W, H * 0.42), (0, H * 0.62)], fill=rgb("#4a1f70"))
        d.polygon([(0, H * 0.62), (W, H * 0.42), (W, H), (0, H)], fill=rgb("#ff8c1a"))
        d.line([(0, H * 0.62), (W, H * 0.42)], fill=(0, 0, 0), width=14)
        scared = t >= 19.1
        paste_center(frame, bust("prof", "shock" if scared else "evil", talking(t, "prof"), False, "staff",
                                 -1 if scared else 0), 720 + (8 * math.sin(t * 60) if scared else 0), 640, 0.85)
        paste_center(frame, bust("chai", "determined", talking(t, "chai"), False, "kettle"), 360, 1460, 0.9)
        if 17.8 <= t < 19.0:
            steam_blast(frame, (720, 1560), (720, 560),
                        (t - 17.8) / 0.9, seed=3)
        comic_word(frame, "PSSHH!", 640, 900, 150, t - 18.6)
        if t >= 19.1:
            glow(frame, 938, 1305, 150, (255, 240, 140), 0.9)
            paste_center(frame, gadget(), 900, 1420, 0.55)
        if 18.6 <= t < 19.0:
            shake = (int(20 * math.sin(t * 90)), int(10 * math.cos(t * 80)))
    elif shot == 6:  # lights back on, SIX!
        frame = living_room("six", cheer=True).copy()
        confetti(frame, tl)
        if tl < 0.1:
            frame = Image.new("RGB", (W, H), (255, 255, 255))
        comic_word(frame, "SIX!", W / 2, 420, 170, tl - 0.4)
    elif shot == 7:  # the funny limit: chai went cold
        frame = sunburst(rgb("#8fa6b8"), rgb("#a3b8c8")).copy()
        sag = min(1.0, tl / 3.0)
        paste_center(frame, bust("chai", "sad", talking(t, "chai"), blinking(t, 0.5)), W / 2,
                     1240 + 60 * sag, 1.2 - 0.06 * sag)
        cold_cup(frame, 880, 1290)
    else:  # villain teases the next episode (loops back to the power cut)
        frame = villain_lair().copy()
        if int(t * 30) % 11 in (0, 1):
            lightning(frame, int(t * 3), (200, 160, 255))
        b = bust("prof", "evil", talking(t, "prof"), False, "staff")
        paste_center(frame, b, W / 2, 1250, 1.1 + 0.05 * tl)
        a = np.asarray(frame, np.float32)
        a *= max(0.35, 1 - 0.22 * tl)
        frame = Image.fromarray(a.astype(np.uint8))

    # captions + hook
    for a, b, text, who in CAPTIONS:
        if a <= t <= b:
            pop = 0.85 + 0.15 * ease_out_back((t - a) / 0.15)
            col = {"prof": (215, 170, 255), "chai": (255, 214, 120), "jugaad": (140, 240, 230)}.get(who, (255, 255, 255))
            cy = 1180 if shot == 5 else 1460
            paste_center(frame, caption(text, col), W / 2, cy, pop)
    if t < 3.5:
        hb = hook_box(HOOK)
        s = ease_out_back(t / 0.25)
        paste_center(frame, hb, W / 2, 300, max(0.01, s))

    # punch-in zoom at each cut, plus shake
    zoom = 1.0 + 0.07 * max(0.0, 1 - tl / 0.25)
    if shake != (0, 0):
        zoom = max(zoom, 1.05)  # leave margin so the shake never reveals an edge
    if zoom > 1.0 or shake != (0, 0):
        cw, ch = W / zoom, H / zoom
        x0 = min(max((W - cw) / 2 - shake[0], 0), W - cw)
        y0 = min(max((H - ch) / 2 - shake[1], 0), H - ch)
        frame = frame.resize((W, H), Image.BILINEAR, box=(x0, y0, x0 + cw, y0 + ch))
    # fade the last 0.4 s to black so the loop restarts cleanly
    if t > DURATION - 0.4:
        a = np.asarray(frame, np.float32) * max(0.0, (DURATION - t) / 0.4)
        frame = Image.fromarray(a.astype(np.uint8))
    return frame


def soundtrack() -> np.ndarray:
    m = sfx.Mixer(DURATION)
    music = sfx.music_loop(DURATION)
    env = np.ones(len(music)) * 0.55
    tt = np.arange(len(music)) / sfx.SR
    env[(tt >= 1.5) & (tt < 7.0)] = 0.0      # silence for the power cut + villain
    env[(tt >= 25.0) & (tt < 29.0)] = 0.12   # sad beat
    env[tt >= 29.0] = 0.0
    m.add(music * env, 0, 1.0)
    cues = [
        (0.0, sfx.boom(), 0.9), (0.0, sfx.cheer(1.4) * 0.35, 1.0),
        (1.5, sfx.power_down(), 1.0),
        (3.5, sfx.thunder(), 0.9), (3.5, sfx.zap(), 0.7), (3.6, sfx.stinger([50, 53, 56, 59], 1.4), 1.0),
        (7.0, sfx.riser(0.6), 0.8), (7.3, sfx.sip(), 1.0), (8.1, sfx.ahh(), 0.8),
        (8.6, sfx.stinger([62, 66, 69, 74], 1.0), 1.0), (8.6, sfx.boom(0.6), 0.6),
        (10.5, sfx.whoosh(0.7), 1.0), (11.4, sfx.whoosh(0.5), 0.7), (12.3, sfx.pop(), 0.8),
        (14.0, sfx.riser(0.4), 0.6), (14.4, sfx.clank(f=880), 1.0), (14.7, sfx.clank(f=660), 1.0),
        (15.0, sfx.clank(f=990), 1.0), (15.0, sfx.pop(), 1.0), (16.2, sfx.engine(1.3), 0.9),
        (16.2, sfx.ding(), 0.5),
        (17.5, sfx.whoosh(0.4), 0.6), (17.8, sfx.hiss(1.2), 1.0), (18.6, sfx.boom(), 1.0),
        (19.1, sfx.slide_whistle(), 1.0),
        (21.0, sfx.ding(), 0.8), (21.0, sfx.boom(), 0.9), (21.3, sfx.cheer(), 1.0),
        (25.2, sfx.sad_trombone(), 1.0),
        (29.0, sfx.thunder(2.2), 0.9), (29.0, sfx.zap(0.9), 0.6), (30.5, sfx.stinger([50, 53, 56], 1.4), 0.9),
    ]
    for at, clip, g in cues:
        m.add(clip, at, g)
    return m.stereo()


def main(out: Path):
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        wav = Path(tmp) / "audio.wav"
        write_wav(wav, soundtrack())
        enc = subprocess.Popen(
            ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
             "-r", str(FPS), "-i", "-", "-i", str(wav), "-c:v", "libx264", "-preset", "medium",
             "-crf", "18", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-shortest",
             "-movflags", "+faststart", str(out)], stdin=subprocess.PIPE)
        n = int(DURATION * FPS)
        for k in range(n):
            enc.stdin.write(render_frame(k / FPS).tobytes())
            if k % FPS == 0:
                print(f"\r  {k / FPS:4.0f}s / {DURATION:.0f}s", end="", flush=True)
        enc.stdin.close()
        enc.wait()
    print(f"\nDone -> {out}")


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else Path("output/desi-superheroes/ep01_cricket_final.mp4"))
