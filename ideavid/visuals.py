"""Scene visuals: AI generation through Replicate, or procedural art rendered locally."""

from __future__ import annotations

import os
import time
from pathlib import Path

import numpy as np
import requests
from PIL import Image, ImageDraw, ImageFilter

from .models import Scene

REPLICATE_API = "https://api.replicate.com/v1"


# --------------------------------------------------------------------------- AI (Replicate)

def replicate_generate(model: str, prompt: str, out_path: Path, extra: dict | None = None,
                       timeout: int = 900) -> Path:
    """Run a Replicate model (e.g. 'black-forest-labs/flux-schnell' or a text-to-video model)
    and download its first output file to out_path."""
    token = os.environ.get("REPLICATE_API_TOKEN")
    if not token:
        raise RuntimeError("Set REPLICATE_API_TOKEN to use AI image/video generation.")
    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json",
               "Prefer": "wait"}
    payload = {"input": {"prompt": prompt, **(extra or {})}}
    r = requests.post(f"{REPLICATE_API}/models/{model}/predictions", json=payload,
                      headers=headers, timeout=120)
    r.raise_for_status()
    pred = r.json()
    deadline = time.time() + timeout
    while pred.get("status") not in ("succeeded", "failed", "canceled"):
        if time.time() > deadline:
            raise TimeoutError(f"Replicate prediction {pred.get('id')} timed out")
        time.sleep(3)
        pred = requests.get(pred["urls"]["get"], headers=headers, timeout=60).json()
    if pred["status"] != "succeeded":
        raise RuntimeError(f"Replicate failed: {pred.get('error')}")
    output = pred["output"]
    url = output[0] if isinstance(output, list) else output
    with requests.get(url, stream=True, timeout=300) as dl:
        dl.raise_for_status()
        with open(out_path, "wb") as f:
            for chunk in dl.iter_content(1 << 16):
                f.write(chunk)
    return out_path


# --------------------------------------------------------------------------- procedural art

def _hex(c: str) -> np.ndarray:
    c = c.lstrip("#")
    return np.array([int(c[i:i + 2], 16) for i in (0, 2, 4)], dtype=np.float32)


def _noise(rng: np.random.Generator, w: int, h: int, scale: int) -> np.ndarray:
    """Cheap smooth value noise in [0,1]: random grid upscaled bicubically."""
    small = (rng.random((max(2, h // scale), max(2, w // scale))) * 255).astype(np.uint8)
    img = Image.fromarray(small).resize((w, h), Image.BICUBIC)
    return np.asarray(img, dtype=np.float32) / 255.0


def _gradient(pal, w, h) -> np.ndarray:
    """Vertical multi-stop gradient, bright at the horizon."""
    stops = [_hex(c) for c in pal]
    y = np.linspace(0, 1, h)[:, None]
    seg = y * (len(stops) - 1)
    idx = np.clip(seg.astype(int), 0, len(stops) - 2)
    t = (seg - idx)[..., None]
    a = np.stack(stops)[idx]
    b = np.stack(stops)[idx + 1]
    col = a * (1 - t) + b * t
    return np.broadcast_to(col, (h, w, 3)).copy()


def _glow(img: np.ndarray, cx, cy, radius, color, strength=1.0):
    h, w, _ = img.shape
    yy, xx = np.mgrid[0:h, 0:w]
    d = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2) / radius
    g = np.exp(-d ** 2)[..., None] * strength
    return img + g * color


def procedural_image(scene: Scene, w: int, h: int, seed: int) -> Image.Image:
    rng = np.random.default_rng(seed)
    pal = scene.palette
    dark, mid, bright = _hex(pal[0]), _hex(pal[len(pal) // 2]), _hex(pal[-1])
    m = scene.motif

    if m == "cosmos":
        img = _gradient([pal[0], pal[0], pal[1]], w, h)
        neb = _noise(rng, w, h, 180) * _noise(rng, w, h, 60)
        img += (neb ** 1.6)[..., None] * (mid * 0.9)
        img += (_noise(rng, w, h, 90) ** 3)[..., None] * bright * 0.6
        stars = rng.random((h, w)) > 0.9985
        img[stars] = 255
        img = _glow(img, w * 0.7, h * 0.35, h * 0.35, bright * 0.35)
    elif m == "aurora":
        img = _gradient([pal[0], pal[0], pal[1]], w, h)
        xx = np.linspace(0, 1, w)[None, :]
        yy = np.linspace(0, 1, h)[:, None]
        for k in range(3):
            phase = rng.random() * 6.28
            center = 0.25 + 0.12 * k + 0.08 * np.sin(xx * (5 + k * 2) + phase)
            band = np.exp(-((yy - center) / (0.04 + 0.02 * k)) ** 2)
            curtain = np.exp(-np.clip(yy - center, 0, None) * 9) * (yy > center - 0.01)
            col = _hex(pal[1 + k % (len(pal) - 1)])
            img += ((band * 0.8 + curtain * 0.5) * (0.6 + 0.4 * _noise(rng, w, h, 40)))[..., None] * col
        stars = rng.random((h, w)) > 0.999
        img[stars] = 230
        _ridge(img, rng, h * 0.82, h * 0.05, dark * 0.3, w)
    elif m == "mountains":
        img = _gradient([pal[1], pal[-1], pal[-1]], w, h)
        img = _glow(img, w * 0.62, h * 0.48, h * 0.18, np.array([255, 240, 220.0]), 0.9)
        for layer in range(5):
            t = layer / 4
            col = mid * (1 - t) * 0.9 + dark * t + bright * (1 - t) * 0.25
            _ridge(img, rng, h * (0.5 + 0.1 * layer), h * (0.18 - 0.02 * layer), col, w)
    elif m == "ocean":
        img = _gradient([pal[1], pal[-1], pal[-1], pal[1]], w, h)
        img = _glow(img, w * 0.5, h * 0.52, h * 0.22, bright * 0.8)
        horizon = int(h * 0.55)
        sh = h - horizon
        depth = np.linspace(0, 1, sh)[:, None]
        # horizontally stretched noise = wave crests; denser near the horizon
        crest = np.asarray(Image.fromarray((rng.random((60, 14)) * 255).astype(np.uint8))
                           .resize((w, sh), Image.BICUBIC), dtype=np.float32) / 255
        xx = np.arange(w)[None, :]
        path = np.exp(-((xx - w / 2) / (w * (0.08 + 0.25 * depth))) ** 2)  # sun glitter path
        sea = dark + mid * (0.35 * (1 - depth[..., None]))
        img[horizon:] = sea + ((crest ** 6) * path * 2.2 + crest * 0.15)[..., None] * bright
    elif m == "city":
        img = _gradient([pal[0], pal[1], pal[-1]], w, h)
        img = _glow(img, w * 0.5, h * 0.75, h * 0.5, bright * 0.4)
        pil = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8))
        d = ImageDraw.Draw(pil)
        for layer in range(3):
            shade = tuple(int(v) for v in (dark * (0.5 + 0.25 * (2 - layer))))
            x = -rng.integers(0, 40)
            while x < w:
                bw = int(rng.integers(w // 40, w // 14))
                bh = int(h * rng.uniform(0.15, 0.55) * (1 - 0.2 * layer))
                top = h - bh
                d.rectangle([x, top, x + bw, h], fill=shade)
                if layer == 2:
                    for wy in range(top + 8, h - 6, 14):
                        for wx in range(x + 5, x + bw - 6, 10):
                            if rng.random() < 0.35:
                                d.rectangle([wx, wy, wx + 4, wy + 6], fill=tuple(int(v) for v in bright))
                x += bw + int(rng.integers(0, 8))
        img = np.asarray(pil, dtype=np.float32)
    elif m == "bokeh":
        img = _gradient([pal[0], pal[1], pal[0]], w, h)
        layer = Image.new("RGB", (w, h))
        d = ImageDraw.Draw(layer)
        for _ in range(70):
            r = int(rng.uniform(h * 0.02, h * 0.12))
            x, y = rng.uniform(0, w), rng.uniform(0, h)
            col = _hex(pal[int(rng.integers(1, len(pal)))]) * rng.uniform(0.3, 0.8)
            d.ellipse([x - r, y - r, x + r, y + r], fill=tuple(int(v) for v in col))
        layer = layer.filter(ImageFilter.GaussianBlur(h * 0.012))
        img = img + np.asarray(layer, dtype=np.float32) * 0.9
    elif m == "office":
        # wall + window with blinds, light shafts, desk with glowing monitor, mug and plant
        img = _gradient([pal[0], pal[1], pal[0]], w, h)
        wx0, wx1, wy0, wy1 = int(w * 0.52), int(w * 0.94), int(h * 0.08), int(h * 0.52)
        sky = _gradient([pal[-1], pal[len(pal) // 2]], wx1 - wx0, wy1 - wy0)
        img[wy0:wy1, wx0:wx1] = sky
        slat = max(4, (wy1 - wy0) // 16)
        rows = np.arange(wy1 - wy0)
        shade = ((rows // slat) % 2 == 0) & ((rows % slat) < slat * 0.55)
        img[wy0:wy1, wx0:wx1][shade] *= 0.35
        img[wy0:wy0 + 6] = dark * 0.6
        img[wy1 - 6:wy1, wx0:wx1] = dark * 0.6
        # diagonal light shafts from the window across the wall
        yy, xx = np.mgrid[0:h, 0:w]
        shaft = (np.sin((xx * 0.6 + yy) / slat * np.pi / 2.2) > 0.2) & (xx < wx0) & (yy > wy0) \
            & (yy < h * 0.78) & ((wx0 - xx) < (yy - wy0) * 1.4)
        img[shaft] += bright * 0.12
        pil = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8))
        d = ImageDraw.Draw(pil)
        desk_y = int(h * 0.72)
        deskc = tuple(int(v) for v in dark * 0.55)
        d.rectangle([0, desk_y, w, h], fill=deskc)
        d.rectangle([0, desk_y - 6, w, desk_y + 4], fill=tuple(int(v) for v in mid * 0.5))
        # monitor
        mx0, mx1 = int(w * 0.12), int(w * 0.5)
        my1 = desk_y - int(h * 0.06)
        my0 = my1 - int((mx1 - mx0) * 0.6)
        d.rectangle([(mx0 + mx1) // 2 - w // 60, my1, (mx0 + mx1) // 2 + w // 60, desk_y], fill=(25, 25, 30))
        d.rectangle([(mx0 + mx1) // 2 - w // 14, desk_y - 10, (mx0 + mx1) // 2 + w // 14, desk_y], fill=(25, 25, 30))
        d.rounded_rectangle([mx0, my0, mx1, my1], radius=8, fill=(20, 20, 24))
        sc = tuple(int(v) for v in np.minimum(bright * 0.9 + 30, 255))
        d.rectangle([mx0 + 10, my0 + 10, mx1 - 10, my1 - 10], fill=sc)
        for k in range(6):  # spreadsheet / chart rows on screen
            yk = my0 + 22 + k * (my1 - my0 - 40) // 6
            d.rectangle([mx0 + 22, yk, mx0 + 22 + int((mx1 - mx0 - 44) * rng.uniform(0.3, 0.9)), yk + 5],
                        fill=tuple(int(v) for v in mid * 0.7))
        # mug with steam, plant
        ux = int(w * 0.6)
        d.rounded_rectangle([ux, desk_y - h // 18, ux + w // 16, desk_y], radius=6, fill=(235, 235, 235))
        d.arc([ux + w // 20, desk_y - h // 22, ux + w // 11, desk_y - h // 70], -90, 90, fill=(235, 235, 235), width=5)
        px = int(w * 0.82)
        d.rectangle([px, desk_y - h // 14, px + w // 12, desk_y], fill=tuple(int(v) for v in mid * 0.6))
        for k in range(7):
            a = -2.6 + k * 0.4
            L = h * rng.uniform(0.08, 0.14)
            cx = px + w // 24
            d.line([cx, desk_y - h // 14, cx + L * np.cos(a), desk_y - h // 14 + L * np.sin(a)],
                   fill=(40, 110, 70), width=max(4, w // 140))
        pil = pil.filter(ImageFilter.GaussianBlur(1.2))
        img = np.asarray(pil, dtype=np.float32)
        img = _glow(img, (mx0 + mx1) / 2, (my0 + my1) / 2, (mx1 - mx0) * 0.6, bright * 0.25)
        img = _glow(img, (wx0 + wx1) / 2, wy0, (wx1 - wx0) * 0.7, _hex(pal[-1]) * 0.25)
    else:  # geometric
        img = _gradient([pal[0], pal[1]], w, h)
        pil = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).convert("RGBA")
        over = Image.new("RGBA", (w, h))
        d = ImageDraw.Draw(over)
        for _ in range(18):
            cx, cy, r = rng.uniform(0, w), rng.uniform(0, h), rng.uniform(h * 0.05, h * 0.4)
            n = int(rng.integers(3, 7))
            ang = rng.random() * 6.28 + np.linspace(0, 6.28, n, endpoint=False)
            pts = [(cx + r * np.cos(a), cy + r * np.sin(a)) for a in ang]
            col = tuple(int(v) for v in _hex(pal[int(rng.integers(1, len(pal)))])) + (int(rng.integers(30, 90)),)
            d.polygon(pts, fill=col, outline=col[:3] + (160,))
        img = np.asarray(Image.alpha_composite(pil, over).convert("RGB"), dtype=np.float32)
        img = _glow(img, w * 0.3, h * 0.3, h * 0.5, bright * 0.3)

    # finishing: soft bloom, vignette, grain
    img = np.clip(img, 0, 255)
    base = Image.fromarray(img.astype(np.uint8))
    bloom = np.asarray(base.filter(ImageFilter.GaussianBlur(h * 0.02)), dtype=np.float32)
    img = img + np.clip(bloom - 140, 0, None) * 0.6
    yy, xx = np.mgrid[0:h, 0:w]
    v = 1 - 0.55 * (((xx - w / 2) / (w * 0.75)) ** 2 + ((yy - h / 2) / (h * 0.75)) ** 2)
    img *= np.clip(v, 0.25, 1)[..., None]
    img += rng.normal(0, 4, (h, w, 1))
    return Image.fromarray(np.clip(img, 0, 255).astype(np.uint8))


def _ridge(img, rng, base_y, amp, color, w):
    """Draw a mountain silhouette (fractal sum of sines) filled to the bottom."""
    h = img.shape[0]
    x = np.arange(w)
    y = np.full(w, base_y, dtype=np.float32)
    for o in range(5):
        f = 2 ** o / w * 6.28 * 1.1
        y -= amp / (1.9 ** o) * np.sin(x * f + rng.random() * 6.28)
    rows = np.arange(h)[:, None]
    mask = rows >= y[None, :]
    img[mask] = color


def make_scene_source(scene: Scene, index: int, workdir: Path, w: int, h: int,
                      mode: str, image_model: str, video_model: str) -> Path:
    """Produce the raw visual for one scene; returns an image or video file path.

    mode: 'procedural' (offline), 'image' (AI still + Ken Burns), 'video' (AI clip).
    Falls back to procedural art if an AI call fails, so one bad scene never kills the render.
    """
    if mode == "video":
        out = workdir / f"scene_{index:02d}.mp4"
        try:
            return replicate_generate(video_model, scene.visual_prompt, out)
        except Exception as e:  # noqa: BLE001 - degrade gracefully per scene
            print(f"  ! scene {index + 1}: video generation failed ({e}); using procedural art")
    elif mode == "image":
        out = workdir / f"scene_{index:02d}.webp"
        aspect = "16:9" if w > h else "9:16" if h > w else "1:1"
        try:
            return replicate_generate(image_model, scene.visual_prompt, out,
                                      {"aspect_ratio": aspect})
        except Exception as e:  # noqa: BLE001
            print(f"  ! scene {index + 1}: image generation failed ({e}); using procedural art")
    out = workdir / f"scene_{index:02d}.png"
    # render larger than the frame so the camera can move without revealing edges
    procedural_image(scene, int(w * 1.3), int(h * 1.3), seed=index * 7919 + 17).save(out)
    return out
