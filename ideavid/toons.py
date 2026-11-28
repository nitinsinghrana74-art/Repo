"""Flat 2D cartoon renderer for the Desi superhero cast: busts, backgrounds, effects, text.

Everything is drawn in code with Pillow at 2x and downsampled, so edges stay smooth.
Colours follow the Desi Superhero Directory exactly.
"""

from __future__ import annotations

import math
import random
from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 1080, 1920
K = 2                      # supersampling factor
BW, BH = 800, 900          # bust canvas (1x)
INK = (24, 16, 12)         # outline colour
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"


def rgb(h: str) -> tuple:
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def shade(c, f):
    return tuple(max(0, min(255, int(v * f))) for v in c)


def font(size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(FONT, size)


HEROES = {
    "chai": dict(suit=rgb("#ff8c1a"), cape=rgb("#fff2d6"), skin=rgb("#b9784f"), hair=(25, 20, 18)),
    "jugaad": dict(suit=rgb("#12a6a0"), cape=rgb("#e85d75"), skin=rgb("#a86b46"), hair=(30, 22, 20),
                   belt=rgb("#ffcf3a")),
    "prof": dict(suit=rgb("#5b2a86"), cape=None, skin=rgb("#c99a72"), hair=(245, 245, 240),
                 goggle=rgb("#ffe14d")),
}


class Pen:
    """Draws in 1x bust coordinates onto a Kx canvas."""

    def __init__(self, img: Image.Image, k: int = K):
        self.d = ImageDraw.Draw(img)
        self.k = k

    def _b(self, box):
        return [v * self.k for v in box]

    def ell(self, cx, cy, rx, ry, fill, w=5, outline=INK):
        self.d.ellipse(self._b([cx - rx, cy - ry, cx + rx, cy + ry]), fill=fill,
                       outline=outline if w else None, width=w * self.k)

    def poly(self, pts, fill, w=5, outline=INK):
        p = [(x * self.k, y * self.k) for x, y in pts]
        self.d.polygon(p, fill=fill)
        if w:
            self.d.line(p + [p[0]], fill=outline, width=w * self.k, joint="curve")

    def line(self, pts, fill=INK, w=6):
        self.d.line([(x * self.k, y * self.k) for x, y in pts], fill=fill, width=w * self.k, joint="curve")

    def arc(self, box, a0, a1, fill=INK, w=6):
        self.d.arc(self._b(box), a0, a1, fill=fill, width=w * self.k)

    def chord(self, box, a0, a1, fill, w=5):
        self.d.chord(self._b(box), a0, a1, fill=fill, outline=INK, width=w * self.k)

    def rrect(self, box, r, fill, w=5):
        self.d.rounded_rectangle(self._b(box), radius=r * self.k, fill=fill, outline=INK if w else None,
                                 width=w * self.k)


# --------------------------------------------------------------------------- characters

@lru_cache(maxsize=256)
def bust(hero: str, expr: str = "neutral", talk: bool = False, blink: bool = False,
         pose: str = "", look: int = 0) -> Image.Image:
    """Front-facing bust (800x900 RGBA). expr: neutral|happy|angry|shock|sad|evil|determined.
    pose: '' | 'sip' | 'kettle' | 'staff' | 'cheer'. look: -1 left, 0 centre, 1 right."""
    h = HEROES[hero]
    img = Image.new("RGBA", (BW * K, BH * K), (0, 0, 0, 0))
    p = Pen(img)
    skin, suit = h["skin"], h["suit"]
    mouth_y = 465 if hero == "chai" else 455

    # cape / dupatta behind the body
    if h["cape"]:
        p.poly([(95, 640), (705, 640), (790, 900), (10, 900)], h["cape"])
        p.poly([(240, 545), (560, 545), (640, 660), (160, 660)], shade(h["cape"], 0.9))
    # braid behind the right shoulder
    if hero == "jugaad":
        for i in range(8):
            p.ell(540 + i * 9, 500 + i * 48, 30 - i, 32, h["hair"], w=4)
    # professor's staff behind his shoulder
    if hero == "prof":
        p.rrect([688, 230, 716, 900], 6, (70, 70, 80))
        p.rrect([655, 150, 750, 240], 14, (150, 150, 165))
        p.rrect([672, 95, 690, 155], 4, (210, 210, 220))
        p.rrect([714, 95, 732, 155], 4, (210, 210, 220))

    # torso
    p.poly([(120, 900), (140, 650), (230, 560), (570, 560), (660, 650), (680, 900)], suit)
    if hero == "prof":  # lab-coat lapels over a white shirt
        p.poly([(335, 562), (465, 562), (400, 740)], (240, 240, 245))
        p.poly([(300, 562), (335, 562), (400, 740), (330, 900), (250, 900)], shade(suit, 0.75))
        p.poly([(500, 562), (465, 562), (400, 740), (470, 900), (550, 900)], shade(suit, 0.75))
    if hero == "jugaad":  # yellow tool belt across the chest
        p.poly([(170, 610), (215, 585), (650, 860), (610, 890)], h["belt"])
        for t in range(3):
            x, y = 300 + t * 110, 680 + t * 68
            p.rrect([x - 14, y - 34, x + 14, y + 6], 6, (160, 165, 175), w=4)
    if hero == "chai":  # gold cup emblem with steam
        gold = rgb("#ffcc33")
        p.poly([(355, 700), (445, 700), (435, 780), (365, 780)], gold)
        p.arc([432, 712, 478, 760], -90, 90, w=9)
        p.arc([432, 712, 478, 760], -90, 90, fill=gold, w=4)
        for sx in (378, 400, 422):
            p.line([(sx, 690), (sx - 8, 670), (sx + 4, 652), (sx - 4, 636)], w=5)

    # neck, ears, head
    p.rrect([345, 470, 455, 590], 20, shade(skin, 0.9))
    p.ell(232, 340, 30, 44, skin)
    p.ell(568, 340, 30, 44, skin)
    p.ell(400, 330, 168, 192, skin)

    # hair
    hc = h["hair"]
    if hero == "chai":
        p.chord([226, 150, 574, 400], 180, 360, hc)
        p.poly([(232, 272), (262, 266), (258, 340), (238, 330)], hc, w=3)   # sideburns
        p.poly([(568, 272), (538, 266), (542, 340), (562, 330)], hc, w=3)
        p.poly([(250, 255), (262, 160), (340, 92), (450, 82), (530, 120), (540, 170),
                (470, 140), (380, 150), (310, 200), (285, 262)], hc)       # quiff
        p.arc([330, 100, 470, 200], 200, 300, fill=(70, 60, 55), w=5)       # shine
    elif hero == "jugaad":
        p.chord([224, 128, 576, 420], 180, 360, hc)
        p.poly([(232, 270), (250, 200), (300, 300), (240, 430)], hc)
        p.poly([(568, 270), (550, 200), (500, 300), (560, 430)], hc)
        p.line([(400, 140), (400, 205)], fill=shade(skin, 0.8), w=5)
    else:  # wild white professor hair
        rnd = random.Random(7)
        pts = []
        for i in range(23):
            a = math.pi * (1.02 + i / 22 * 0.96)
            r = 205 + (70 if i % 2 else 0) + rnd.randint(-10, 15)
            pts.append((400 + r * math.cos(a), 330 + r * 1.05 * math.sin(a)))
        p.poly([(225, 380)] + pts + [(575, 380)], hc)
        p.ell(400, 330, 160, 182, skin, w=0)
        p.chord([240, 150, 560, 400], 200, 340, skin, w=0)

    # eyes
    eye_l, eye_r, ey = 330, 470, 330
    if hero == "prof":  # glowing goggles replace the eyes
        p.line([(232, 320), (568, 320)], fill=(40, 40, 45), w=16)
        for ex in (eye_l, eye_r):
            p.ell(ex, ey, 66, 66, (45, 45, 50), w=6)
            p.ell(ex, ey, 52, 52, h["goggle"], w=0)
            pr = 10 if expr != "shock" else 6
            p.ell(ex + look * 14, ey + 4, pr, pr, (120, 60, 0), w=0)
    else:
        for ex in (eye_l, eye_r):
            if blink:
                p.arc([ex - 46, ey - 20, ex + 46, ey + 30], 200, 340, w=7)
                continue
            ry = 64 if expr == "shock" else 56
            p.ell(ex, ey, 46, ry, (255, 255, 255), w=5)
            pr = 18 if expr == "shock" else 24
            p.ell(ex + look * 14, ey + 6, pr, pr, (30, 22, 18), w=0)
            p.ell(ex + look * 14 + 8, ey - 4, 7, 7, (255, 255, 255), w=0)
            if expr in ("angry", "determined", "evil"):  # heavy upper lid
                p.chord([ex - 50, ey - 62, ex + 50, ey + 20], 180, 360, skin, w=0)
                p.line([(ex - 46, ey - 18), (ex + 46, ey - 18)], w=6)
            if expr == "sad":
                p.chord([ex - 50, ey - 60, ex + 50, ey + 40], 180, 360, skin, w=0)
                p.line([(ex - 46, ey - 8), (ex + 46, ey - 8)], w=6)

    # eyebrows
    bw = 14 if hero != "prof" else 16
    bc = hc if hero != "prof" else (230, 230, 230)
    y0 = 238 if hero != "prof" else 228
    brows = {
        "angry": [(285, y0 - 10), (378, y0 + 22)], "determined": [(285, y0 - 6), (378, y0 + 14)],
        "evil": [(285, y0 - 12), (378, y0 + 24)],
        "sad": [(285, y0 + 18), (378, y0 - 8)], "shock": [(285, y0 - 18), (378, y0 - 26)],
        "happy": [(285, y0 - 4), (330, y0 - 18), (378, y0 - 6)],
    }.get(expr, [(285, y0 + 2), (378, y0 - 4)])
    p.line(brows, fill=bc, w=bw)
    p.line([(800 - x, y) for x, y in brows], fill=bc, w=bw)

    # nose
    p.arc([380, 380, 420, 420], 20, 160, fill=shade(skin, 0.6), w=6)

    # mouth
    my = mouth_y
    dark, tongue, teeth = (90, 20, 25), (225, 95, 100), (255, 255, 255)
    if pose == "sip":
        pass  # cup covers the mouth
    elif expr == "shock" or (talk and expr in ("angry", "determined")):
        p.ell(400, my + 12, 34 if expr == "shock" else 40, 44 if expr == "shock" else 32, dark)
        p.ell(400, my + 34, 20, 10, tongue, w=0)
    elif expr in ("happy", "evil") or talk:
        wdt = 82 if expr in ("happy", "evil") else 52
        dep = 70 if talk or expr == "happy" else 48
        p.chord([400 - wdt, my - dep + 30, 400 + wdt, my + dep], 0, 180, dark)
        p.chord([400 - wdt + 10, my - 14, 400 + wdt - 10, my + 22], 0, 180, teeth, w=0)
        if talk or expr == "happy":
            p.ell(400, my + dep - 24, wdt * 0.45, 14, tongue, w=0)
        if expr == "evil":
            for tx in range(400 - wdt + 22, 400 + wdt - 10, 24):
                p.poly([(tx, my + 4), (tx + 12, my + 4), (tx + 6, my + 20)], teeth, w=0)
    elif expr == "sad":
        p.arc([350, my, 450, my + 60], 200, 340, w=8)
    else:
        p.arc([345, my - 40, 455, my + 20], 20, 160, w=8)

    if hero == "chai":  # thick moustache
        p.poly([(398, 430), (330, 448), (300, 476), (345, 458), (398, 448)], hc, w=3)
        p.poly([(402, 430), (470, 448), (500, 476), (455, 458), (402, 448)], hc, w=3)

    if hero == "jugaad":  # welding goggles pushed up on the forehead
        p.line([(234, 212), (566, 212)], fill=(60, 55, 50), w=14)
        for gx in (352, 448):
            p.ell(gx, 205, 42, 38, (90, 95, 105), w=5)
            p.ell(gx, 205, 28, 25, (150, 220, 240), w=0)

    # props
    if pose == "sip":
        p.ell(300, 520, 46, 40, skin)  # hand
        p.rrect([330, 420, 470, 540], 16, (255, 250, 240))
        p.rrect([330, 470, 470, 495], 0, rgb("#ff8c1a"), w=0)
        p.rrect([330, 420, 470, 540], 16, None)
        for sx in (370, 400, 430):
            p.line([(sx, 410), (sx - 10, 385), (sx + 6, 360), (sx - 4, 335)], fill=(255, 255, 255), w=7)
    if pose == "kettle":
        steel = rgb("#8a5a3b")
        p.ell(640, 700, 48, 40, skin)  # hand
        p.ell(690, 640, 85, 75, steel)
        p.poly([(760, 610), (800, 560), (815, 575), (785, 650)], steel)
        p.rrect([650, 560, 730, 585], 10, shade(steel, 1.2))
        p.ell(690, 552, 14, 10, (40, 30, 25), w=3)
    if hero == "prof":  # black-gloved hand on the staff
        p.ell(702, 640, 46, 40, (20, 20, 24))
        if pose == "staff":
            p.ell(702, 120, 40, 40, (255, 230, 80), w=0)
    if pose == "cheer":
        for side in (-1, 1):
            p.poly([(400 + side * 210, 640), (400 + side * 330, 340), (400 + side * 380, 360),
                    (400 + side * 270, 660)], suit)
            p.ell(400 + side * 355, 330, 46, 46, skin)

    out = img.resize((BW, BH), Image.LANCZOS)
    if hero == "prof":  # goggle glow
        glow = Image.new("RGBA", out.size, (0, 0, 0, 0))
        g = ImageDraw.Draw(glow)
        for ex in (330, 470):
            g.ellipse([ex - 70, 330 - 70, ex + 70, 330 + 70], fill=(255, 225, 60, 150))
        glow = glow.filter(ImageFilter.GaussianBlur(22))
        out = Image.alpha_composite(glow, out)
    return out


# --------------------------------------------------------------------------- backgrounds

def _vgrad(c0, c1, w=W, h=H):
    t = np.linspace(0, 1, h)[:, None, None]
    a = np.array(c0, np.float32) * (1 - t) + np.array(c1, np.float32) * t
    return np.broadcast_to(a, (h, w, 3)).astype(np.uint8)


@lru_cache(maxsize=16)
def living_room(tv: str = "score", dark: bool = False, cheer: bool = False) -> Image.Image:
    """Family watching the final on TV. tv: score|off|six."""
    img = Image.fromarray(_vgrad((58, 40, 70), (120, 78, 60), W * K, H * K))
    p = Pen(img)
    # floor
    p.rrect([-10, 1520, W + 10, H + 10], 0, (92, 60, 42), w=0)
    for x in range(-200, W + 200, 140):
        p.line([(x, 1520), (x - 160, H)], fill=(80, 52, 36), w=4)
    # window with night sky
    p.rrect([60, 240, 400, 720], 10, (20, 28, 64), w=10)
    p.ell(300, 360, 46, 46, (250, 245, 210), w=0)
    rnd = random.Random(3)
    for _ in range(25):
        x, y = rnd.uniform(80, 380), rnd.uniform(260, 700)
        p.ell(x, y, 3, 3, (255, 255, 230), w=0)
    p.line([(230, 240), (230, 720)], w=10)
    p.line([(60, 480), (400, 480)], w=10)
    # lamp
    p.poly([(860, 520), (1000, 520), (960, 400), (900, 400)], (250, 215, 150))
    p.line([(930, 520), (930, 1500)], fill=(40, 30, 25), w=10)
    # TV
    p.rrect([140, 760, 940, 1240], 26, (18, 18, 22), w=8)
    scr = [170, 790, 910, 1210]
    if tv == "off":
        p.rrect(scr, 8, (14, 16, 22), w=0)
        p.poly([(560, 790), (680, 790), (500, 1210), (380, 1210)], (26, 30, 40), w=0)
    else:
        img2 = Image.fromarray(_vgrad((40, 150, 70), (20, 100, 45), (scr[2] - scr[0]) * K, (scr[3] - scr[1]) * K))
        img.paste(img2, (scr[0] * K, scr[1] * K))
        p.poly([(500, 830), (580, 830), (680, 1150), (400, 1150)], (205, 180, 120), w=0)
        for sx in (525, 540, 555):
            p.line([(sx, 860), (sx, 925)], fill=(250, 240, 220), w=5)
        if tv == "score":
            p.rrect([190, 1120, 890, 1195], 10, (20, 30, 90), w=0)
            p.rrect([190, 1120, 330, 1195], 10, (215, 30, 45), w=0)
            p.d.text((260 * K, 1158 * K), "FINAL", font=font(30 * K), fill="white", anchor="mm")
            p.d.text((610 * K, 1158 * K), "NEED 6 OFF 1 BALL", font=font(38 * K), fill="white", anchor="mm")
        else:  # six!
            burst(p, 540, 980, 260, 150, (255, 210, 40))
            p.d.text((540 * K, 980 * K), "SIX!", font=font(150 * K), fill=(220, 30, 40), anchor="mm",
                     stroke_width=8 * K, stroke_fill=(255, 255, 255))
    p.rrect([480, 1240, 600, 1300], 6, (25, 25, 30), w=0)
    # sofa and family from behind
    p.rrect([40, 1560, W - 40, H + 40], 60, (130, 35, 45), w=8)
    heads = [(300, 1520, 92), (540, 1495, 100), (780, 1525, 88)]
    for i, (hx, hy, r) in enumerate(heads):
        if cheer:
            for side in (-1, 1):
                p.line([(hx + side * r * 0.7, hy + 60), (hx + side * r * 1.4, hy - r * 1.5)],
                       fill=(60, 40, 35), w=34)
                p.ell(hx + side * r * 1.45, hy - r * 1.6, 30, 30, (150, 100, 70))
        p.ell(hx, hy, r, r * 1.05, (35, 26, 24))
        if i == 1:
            p.ell(hx, hy - r, r * 0.4, r * 0.32, (35, 26, 24))  # hair bun
    out = img.resize((W, H), Image.LANCZOS)
    if dark:
        a = np.asarray(out, np.float32) * np.array([0.16, 0.18, 0.34])
        out = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
    return out


def burst(p: Pen, cx, cy, r_out, r_in, fill, n=14, w=6):
    pts = []
    for i in range(n * 2):
        a = math.pi * i / n
        r = r_out if i % 2 == 0 else r_in
        pts.append((cx + r * math.cos(a), cy + r * 0.8 * math.sin(a)))
    p.poly(pts, fill, w=w)


@lru_cache(maxsize=16)
def sunburst(c1: tuple, c2: tuple, cy: float = 0.42, grid: bool = False) -> Image.Image:
    """Comic-book ray background."""
    img = Image.new("RGB", (W, H), c1)
    d = ImageDraw.Draw(img)
    cx, cyy, R = W / 2, H * cy, 2400
    for i in range(0, 32, 2):
        a0, a1 = 2 * math.pi * i / 32, 2 * math.pi * (i + 1) / 32
        d.polygon([(cx, cyy), (cx + R * math.cos(a0), cyy + R * math.sin(a0)),
                   (cx + R * math.cos(a1), cyy + R * math.sin(a1))], fill=c2)
    if grid:
        for x in range(0, W, 60):
            d.line([(x, 0), (x, H)], fill=shade(c2, 1.15), width=2)
        for y in range(0, H, 60):
            d.line([(0, y), (W, y)], fill=shade(c2, 1.15), width=2)
    # halftone vignette
    yy, xx = np.mgrid[0:H, 0:W]
    v = 1 - 0.5 * (((xx - W / 2) / W) ** 2 + ((yy - H * cy) / H) ** 2) * 2
    a = np.asarray(img, np.float32) * np.clip(v, 0.45, 1)[..., None]
    return Image.fromarray(a.astype(np.uint8))


@lru_cache(maxsize=4)
def villain_lair() -> Image.Image:
    yy, xx = np.mgrid[0:H, 0:W]
    d = np.sqrt((xx - W / 2) ** 2 + (yy - H * 0.4) ** 2) / H
    base = np.array([70, 25, 110.0]) * np.clip(1.2 - d * 1.6, 0.15, 1)[..., None]
    img = Image.fromarray(base.astype(np.uint8))
    p = Pen(img, 1)
    rnd = random.Random(11)
    x = 0
    while x < W:  # dark city skyline, every window off
        bw, bh = rnd.randint(90, 170), rnd.randint(250, 620)
        p.rrect([x, H - bh, x + bw, H + 10], 0, (22, 12, 34), w=0)
        x += bw + rnd.randint(4, 20)
    return img


def lightning(img: Image.Image, seed: int, color=(255, 230, 120)):
    rnd = random.Random(seed)
    d = ImageDraw.Draw(img)
    for _ in range(2):
        x, y = rnd.uniform(80, W - 80), 0
        pts = [(x, y)]
        while y < H * 0.55:
            x += rnd.uniform(-70, 70)
            y += rnd.uniform(50, 120)
            pts.append((x, y))
        d.line(pts, fill=color, width=9)
        d.line(pts, fill=(255, 255, 255), width=3)


def speed_lines(img: Image.Image, t: float, color=(255, 240, 210)):
    rnd = random.Random(5)
    d = ImageDraw.Draw(img)
    for _ in range(40):
        y = rnd.uniform(0, H)
        ln = rnd.uniform(200, 600)
        x = ((rnd.uniform(0, W * 2) - t * 3200) % (W + ln * 2)) - ln
        d.line([(x, y), (x + ln, y)], fill=color, width=rnd.randint(4, 12))


def steam_blast(img: Image.Image, origin, target, prog: float, seed: int = 0):
    """Cream steam puffs travelling from origin towards target (prog 0..1)."""
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    rnd = random.Random(seed)
    for i in range(26):
        f = min(1.0, prog * 1.4 - i * 0.03)
        if f <= 0:
            continue
        x = origin[0] + (target[0] - origin[0]) * f + rnd.uniform(-40, 40)
        y = origin[1] + (target[1] - origin[1]) * f + rnd.uniform(-60, 60) * f
        r = 40 + 90 * f + rnd.uniform(0, 30)
        d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 246, 225, int(210 * (1 - 0.4 * f))))
    img.paste(layer, (0, 0), layer.filter(ImageFilter.GaussianBlur(6)))


def confetti(img: Image.Image, t: float, n: int = 120):
    rnd = random.Random(9)
    d = ImageDraw.Draw(img)
    cols = [(255, 153, 51), (255, 255, 255), (19, 136, 8), (255, 210, 40), (232, 62, 140), (18, 166, 160)]
    for _ in range(n):
        x0, sp, ph = rnd.uniform(0, W), rnd.uniform(500, 1100), rnd.uniform(0, 6)
        y = (rnd.uniform(-H, 0) + t * sp) % (H + 100) - 50
        x = x0 + 40 * math.sin(t * 4 + ph)
        s = rnd.uniform(10, 20)
        a = t * 6 + ph
        d.polygon([(x + s * math.cos(a), y + s * math.sin(a) * 0.5),
                   (x - s * math.sin(a), y + s * math.cos(a) * 0.5),
                   (x - s * math.cos(a), y - s * math.sin(a) * 0.5),
                   (x + s * math.sin(a), y - s * math.cos(a) * 0.5)], fill=rnd.choice(cols))


@lru_cache(maxsize=32)
def gadget() -> Image.Image:
    """Scooter-wheel + bucket generator with a glowing bulb (Jugaad Girl build)."""
    img = Image.new("RGBA", (520 * K, 560 * K), (0, 0, 0, 0))
    p = Pen(img)
    p.ell(150, 440, 95, 95, (40, 40, 45), w=6)
    p.ell(150, 440, 45, 45, (170, 170, 180), w=5)
    p.poly([(230, 260), (450, 260), (420, 520), (260, 520)], (110, 140, 190))
    p.line([(230, 300), (450, 300)], w=6)
    p.line([(150, 440), (300, 360)], fill=(200, 200, 210), w=12)
    p.line([(340, 260), (360, 140), (330, 90)], fill=(220, 40, 40), w=8)
    p.ell(330, 70, 52, 60, (255, 240, 140))
    p.rrect([310, 120, 350, 150], 6, (150, 150, 160), w=4)
    p.d.text((340 * K, 400 * K), "JUGAAD", font=font(30 * K), fill="white", anchor="mm",
             stroke_width=3 * K, stroke_fill=INK)
    return img.resize((520, 560), Image.LANCZOS)


# --------------------------------------------------------------------------- text

@lru_cache(maxsize=128)
def caption(text: str, color=(255, 255, 255), size: int = 86) -> Image.Image:
    """Big Shorts caption: bold white text, thick black stroke, wrapped to 88% width."""
    f = font(size)
    d = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    lines, cur = [], ""
    for word in text.split():
        trial = f"{cur} {word}".strip()
        if d.textlength(trial, font=f) > W * 0.86 and cur:
            lines.append(cur)
            cur = word
        else:
            cur = trial
    lines.append(cur)
    lh = int(size * 1.18)
    img = Image.new("RGBA", (W, lh * len(lines) + 40), (0, 0, 0, 0))
    dd = ImageDraw.Draw(img)
    for i, line in enumerate(lines):
        dd.text((W / 2, 20 + i * lh + lh / 2), line, font=f, fill=color, anchor="mm",
                stroke_width=max(6, size // 9), stroke_fill=(0, 0, 0))
    return img


@lru_cache(maxsize=16)
def hook_box(text: str) -> Image.Image:
    """Yellow hook banner for the top of the frame."""
    f = font(70)
    d = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    words, lines, cur = text.split(), [], ""
    for word in words:
        trial = f"{cur} {word}".strip()
        if d.textlength(trial, font=f) > W * 0.78 and cur:
            lines.append(cur)
            cur = word
        else:
            cur = trial
    lines.append(cur)
    lh = 84
    bh = lh * len(lines) + 50
    img = Image.new("RGBA", (W, bh + 20), (0, 0, 0, 0))
    dd = ImageDraw.Draw(img)
    dd.rounded_rectangle([60, 10, W - 60, 10 + bh], radius=28, fill=(255, 214, 10), outline=(0, 0, 0), width=8)
    for i, line in enumerate(lines):
        dd.text((W / 2, 10 + 25 + i * lh + lh / 2), line, font=f, fill=(0, 0, 0), anchor="mm")
    return img


def paste_center(frame: Image.Image, layer: Image.Image, cx: float, cy: float, scale: float = 1.0,
                 opacity: float = 1.0):
    if scale != 1.0:
        layer = layer.resize((max(1, int(layer.width * scale)), max(1, int(layer.height * scale))),
                             Image.BILINEAR)
    if opacity < 1.0:
        a = layer.getchannel("A").point(lambda v: int(v * opacity))
        layer = layer.copy()
        layer.putalpha(a)
    frame.paste(layer, (int(cx - layer.width / 2), int(cy - layer.height / 2)), layer)
