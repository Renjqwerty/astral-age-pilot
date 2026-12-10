"""Astral Age - frame renderer.

Turns the eight painted shots in assets/art into a moving 1080x1920 pilot:
slow camera moves, twinkling star glints found in each painting, drifting
light motes, lens flares on the brightest light, bloom, dissolves and the
chrome ASTRAL AGE titles with an original sigil emblem.

Frames are yielded as uint8 RGB arrays; build.py pipes them into ffmpeg.
"""
import math
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 1080, 1920
FPS = 30
SHOT = 6.0
N_SHOTS = 8
DUR = SHOT * N_SHOTS
MARGIN = 1.15                       # canvas is 15% larger than the frame
CW, CH = int(W * MARGIN), int(H * MARGIN)
XF = 0.35                           # half-length of a dissolve (s)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ART = os.path.join(ROOT, "assets", "art")
FONT_DIR = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts")

PALETTE = np.array([[0.55, 0.95, 1.00], [1.00, 0.45, 0.90], [1.00, 0.85, 0.50],
                    [0.80, 0.70, 1.00], [1.00, 1.00, 1.00]], np.float32)


def ease(x):
    x = min(max(x, 0.0), 1.0)
    return x * x * (3 - 2 * x)


# Each shot: painting, camera (zoom from/to, centre from/to as canvas fractions),
# how the motes move, and the cut that leads into it.
SHOTS = [
    dict(file="shot1_hook.png", z=(1.00, 1.09), c=((0.50, 0.47), (0.50, 0.45)), motes="drift", cut="open"),
    dict(file="shot2_world.png", z=(1.07, 1.07), c=((0.50, 0.44), (0.50, 0.56)), motes="drift", cut="dissolve"),
    dict(file="shot3_spell.png", z=(1.00, 1.12), c=((0.50, 0.56), (0.50, 0.42)), motes="rise", cut="dissolve"),
    dict(file="shot4_companion.png", z=(1.08, 1.03), c=((0.53, 0.52), (0.47, 0.50)), motes="drift", cut="flash"),
    dict(file="shot5_threat.png", z=(1.14, 1.00), c=((0.50, 0.42), (0.50, 0.50)), motes="storm", cut="dissolve"),
    dict(file="shot6_flight.png", z=(1.00, 1.10), c=((0.46, 0.52), (0.54, 0.50)), motes="speed", cut="dissolve"),
    dict(file="shot7_reveal.png", z=(1.00, 1.12), c=((0.50, 0.55), (0.50, 0.58)), motes="rise", cut="flash"),
    dict(file="shot8_dawn.png", z=(1.10, 1.00), c=((0.50, 0.55), (0.50, 0.50)), motes="drift", cut="dissolve"),
]


# ----------------------------------------------------------------- sprites
def glint_sprite(size=97):
    r = np.arange(size) - size // 2
    x, y = np.meshgrid(r, r)
    d = np.sqrt(x ** 2 + y ** 2) + 1e-6
    core = np.exp(-(d / 2.6) ** 2)
    arms = np.exp(-(np.abs(y) / 1.1) ** 2) * np.exp(-np.abs(x) / 15.0) + \
        np.exp(-(np.abs(x) / 1.1) ** 2) * np.exp(-np.abs(y) / 15.0)
    u, v = (x + y) / math.sqrt(2), (x - y) / math.sqrt(2)
    diag = 0.35 * (np.exp(-(np.abs(v) / 0.9) ** 2) * np.exp(-np.abs(u) / 6.0) +
                   np.exp(-(np.abs(u) / 0.9) ** 2) * np.exp(-np.abs(v) / 6.0))
    halo = 0.25 * np.exp(-(d / 9.0) ** 2)
    return np.clip(core + arms + diag + halo, 0, 1.6).astype(np.float32)


def dot_sprite(radius):
    s = int(radius * 6) | 1
    r = np.arange(s) - s // 2
    x, y = np.meshgrid(r, r)
    return np.exp(-(x ** 2 + y ** 2) / (2 * radius ** 2)).astype(np.float32)


def streak_sprite(length, radius):
    s = int(radius * 6) | 1
    L = int(length) | 1
    ys = np.arange(s) - s // 2
    xs = np.arange(L) - L // 2
    x, y = np.meshgrid(xs, ys)
    return (np.exp(-(y ** 2) / (2 * radius ** 2)) * np.exp(-(x / (L / 3.0)) ** 2)).astype(np.float32)


GLINT = glint_sprite()
DOTS = [dot_sprite(r) for r in (1.6, 2.4, 3.4, 5.0)]
STREAK = streak_sprite(70, 1.8)


def stamp(frame, sprite, cx, cy, color, gain):
    """Add sprite*color*gain to frame (float32 HxWx3) centred on (cx, cy)."""
    sh, sw = sprite.shape
    x0, y0 = int(round(cx)) - sw // 2, int(round(cy)) - sh // 2
    x1, y1 = x0 + sw, y0 + sh
    if x1 <= 0 or y1 <= 0 or x0 >= W or y0 >= H:
        return
    sx0, sy0 = max(0, -x0), max(0, -y0)
    sx1, sy1 = sw - max(0, x1 - W), sh - max(0, y1 - H)
    patch = sprite[sy0:sy1, sx0:sx1, None] * (color * gain)
    frame[max(0, y0):min(H, y1), max(0, x0):min(W, x1)] += patch


# ----------------------------------------------------------------- shot prep
class Shot:
    def __init__(self, idx, spec, rng):
        self.idx = idx
        self.spec = spec
        src = Image.open(os.path.join(ART, spec["file"])).convert("RGB")
        canvas = src.resize((CW, CH), Image.LANCZOS)
        self.canvas = canvas.filter(ImageFilter.UnsharpMask(radius=2.2, percent=90, threshold=2))
        self.glints = self.find_glints(src, rng)
        self.light = self.find_light(src)
        self.motes = self.make_motes(rng)

    def find_glints(self, src, rng, count=26):
        small = src.resize((src.width // 2, src.height // 2), Image.BILINEAR)
        lum = np.asarray(small.convert("L"), np.float32)
        peak = np.asarray(small.convert("L").filter(ImageFilter.MaxFilter(9)), np.float32)
        ys, xs = np.nonzero((lum >= peak) & (lum > 200))
        order = np.argsort(-lum[ys, xs])
        pts = []
        for k in order:
            x, y = xs[k] / small.width, ys[k] / small.height
            if all((x - a) ** 2 + ((y - b) * 1.78) ** 2 > 0.0035 for a, b, *_ in pts):
                pts.append((x, y, rng.uniform(0.25, 0.9), rng.uniform(0, 1), rng.uniform(0.55, 1.15),
                            PALETTE[rng.integers(0, len(PALETTE))]))
            if len(pts) >= count:
                break
        return pts

    def find_light(self, src):
        """The brightest glow in the painting (crystal, sun, portal) for the flare."""
        small = src.resize((src.width // 6, src.height // 6), Image.BILINEAR).filter(ImageFilter.GaussianBlur(3))
        lum = np.asarray(small.convert("L"), np.float32)
        y, x = np.unravel_index(np.argmax(lum), lum.shape)
        return (x + 0.5) / small.width, (y + 0.5) / small.height

    def make_motes(self, rng, count=70):
        kind = self.spec["motes"]
        m = []
        for _ in range(count):
            m.append(dict(x=rng.uniform(0, W), y=rng.uniform(0, H), s=int(rng.integers(0, len(DOTS))),
                          v=rng.uniform(18, 70) * (4.5 if kind == "speed" else 1.0),
                          sway=rng.uniform(4, 18), ph=rng.uniform(0, 6.28),
                          col=PALETTE[rng.integers(0, len(PALETTE))], a=rng.uniform(0.15, 0.55)))
        return m

    # camera: canvas centre (px) and scale (frame px per canvas px) at local time u
    def camera(self, u):
        k = ease((u + XF) / (SHOT + 2 * XF))
        z0, z1 = self.spec["z"]
        (cx0, cy0), (cx1, cy1) = self.spec["c"]
        z = z0 + (z1 - z0) * k
        s = (W / CW) * z
        hw, hh = W / 2 / s, H / 2 / s
        cx = min(max((cx0 + (cx1 - cx0) * k) * CW, hw), CW - hw)
        cy = min(max((cy0 + (cy1 - cy0) * k) * CH, hh), CH - hh)
        return cx, cy, s

    def to_frame(self, fx, fy, cam):
        cx, cy, s = cam
        return (fx * CW - cx) * s + W / 2, (fy * CH - cy) * s + H / 2

    def render(self, u, t):
        cam = self.camera(u)
        cx, cy, s = cam
        a, e = 1 / s, 1 / s
        c = cx - a * W / 2
        f = cy - e * H / 2
        img = self.canvas.transform((W, H), Image.AFFINE, (a, 0, c, 0, e, f), resample=Image.BICUBIC)
        frame = np.asarray(img, np.float32) / 255.0
        frame = frame.copy()
        fx = np.zeros_like(frame)

        # star glints twinkling on the painting's own highlights
        for (gx, gy, base, ph, rate, col) in self.glints:
            tw = max(0.0, math.sin(2 * math.pi * (rate * t * 0.5 + ph))) ** 3
            if tw < 0.02:
                continue
            px, py = self.to_frame(gx, gy, cam)
            stamp(fx, GLINT, px, py, col, base * tw * 0.9)

        # drifting motes of light
        kind = self.spec["motes"]
        for m in self.motes:
            if kind == "speed":
                px = (m["x"] - m["v"] * 1.2 * t) % (W + 200) - 100
                py = (m["y"] + m["v"] * 0.35 * t) % (H + 200) - 100
                stamp(fx, STREAK, px, py, m["col"], m["a"] * 0.8)
                continue
            rise = m["v"] * (1.6 if kind == "rise" else 1.0)
            px = m["x"] + m["sway"] * math.sin(0.7 * t + m["ph"])
            py = (m["y"] - rise * t) % (H + 120) - 60
            flick = 0.6 + 0.4 * math.sin(3.1 * t + m["ph"] * 3)
            stamp(fx, DOTS[m["s"]], px, py, m["col"], m["a"] * flick)

        # breathing anamorphic flare on the brightest light
        lx, ly = self.to_frame(self.light[0], self.light[1], cam)
        pulse = 0.75 + 0.25 * math.sin(2 * math.pi * t / 3.0 + self.idx)
        flare_band(fx, lx, ly, pulse)

        frame += fx
        if kind == "storm":
            frame += lightning(t)
        return frame


def flare_band(fx, lx, ly, gain):
    y0, y1 = int(max(0, ly - 18)), int(min(H, ly + 19))
    if y1 <= y0:
        return
    ys = np.arange(y0, y1, dtype=np.float32)[:, None]
    xs = np.arange(W, dtype=np.float32)[None, :]
    band = np.exp(-((ys - ly) / 3.2) ** 2) * np.exp(-np.abs(xs - lx) / 260.0)
    fx[y0:y1] += band[:, :, None] * np.array([0.55, 0.75, 1.0], np.float32) * (0.55 * gain)
    for k, (dist, rad, col) in enumerate(((0.35, 26, (1.0, 0.5, 0.9)), (0.62, 14, (0.5, 0.9, 1.0)),
                                           (0.85, 40, (0.9, 0.8, 0.5)))):
        gx = lx + (W / 2 - lx) * 2 * dist
        gy = ly + (H / 2 - ly) * 2 * dist
        stamp(fx, DOTS[3] if rad > 20 else DOTS[2], gx, gy, np.array(col, np.float32), 0.10 * gain)


def lightning(t):
    """Brief violet sky flashes in the eclipse shot (kept clear of mid-shot)."""
    u = t - 4 * SHOT
    level = 0.0
    for t0 in (0.55, 1.05, 4.35, 4.6, 5.55):
        d = u - t0
        if 0 <= d < 0.18:
            level = max(level, (1 - d / 0.18) ** 2)
    return np.array([0.30, 0.12, 0.42], np.float32) * level


# ----------------------------------------------------------------- titles
def font(name, size):
    return ImageFont.truetype(os.path.join(FONT_DIR, name), size)


def text_mask(text, fnt, tracking):
    widths = [fnt.getbbox(ch)[2] - fnt.getbbox(ch)[0] if ch != " " else fnt.size * 0.35 for ch in text]
    total = int(sum(widths) + tracking * (len(text) - 1)) + 40
    asc, desc = fnt.getmetrics()
    m = Image.new("L", (total, asc + desc + 40), 0)
    d = ImageDraw.Draw(m)
    x = 20
    for ch, w in zip(text, widths):
        if ch != " ":
            d.text((x - fnt.getbbox(ch)[0], 20), ch, font=fnt, fill=255)
        x += w + tracking
    return m.crop(m.getbbox())


def gradient(h, stops):
    ys = np.linspace(0, 1, h)
    pos = [p for p, _ in stops]
    out = np.stack([np.interp(ys, pos, [c[i] for _, c in stops]) for i in range(3)], -1)
    return out.astype(np.float32) / 255.0


CHROME = [(0.00, (18, 36, 130)), (0.22, (70, 140, 235)), (0.40, (175, 230, 255)), (0.49, (255, 255, 255)),
          (0.505, (28, 8, 52)), (0.60, (105, 25, 110)), (0.78, (240, 80, 175)), (1.00, (255, 226, 160))]


def fitted_mask(text, fname, size, tracking, max_w):
    """Largest rendering of text (down from size) whose width fits max_w pixels."""
    while True:
        mask = text_mask(text, font(fname, size), tracking)
        if mask.width <= max_w or size <= 12:
            return mask
        size = int(size * 0.96)
        tracking = tracking * 0.96


class Layer:
    """Pre-rendered title: premultiplied colour, alpha and an additive glow."""

    def __init__(self, rgb, alpha, glow):
        self.rgb, self.alpha, self.glow = rgb, alpha, glow
        self.h, self.w = alpha.shape

    def composite(self, frame, cx, cy, opacity=1.0, scale=1.0, glow_gain=1.0):
        rgb, alpha, glow = self.rgb, self.alpha, self.glow
        if abs(scale - 1.0) > 1e-3:
            size = (max(1, int(self.w * scale)), max(1, int(self.h * scale)))
            rs = lambda a: np.asarray(Image.fromarray(a).resize(size, Image.BILINEAR))
            rgb = np.stack([rs(rgb[..., i]) for i in range(3)], -1)
            alpha, glow = rs(alpha), np.stack([rs(glow[..., i]) for i in range(3)], -1)
        h, w = alpha.shape
        x0, y0 = int(cx - w / 2), int(cy - h / 2)
        xa, ya, xb, yb = max(0, x0), max(0, y0), min(W, x0 + w), min(H, y0 + h)
        if xb <= xa or yb <= ya:
            return
        sl = (slice(ya - y0, yb - y0), slice(xa - x0, xb - x0))
        a = alpha[sl][..., None] * opacity
        region = frame[ya:yb, xa:xb]
        region *= (1 - a)
        region += rgb[sl] * opacity + glow[sl] * (opacity * glow_gain)


def chrome_title(text, size, tracking, max_w=930):
    mask = fitted_mask(text, "ERASBD.TTF", size, tracking, max_w)
    pad = 60
    big = Image.new("L", (mask.width + 2 * pad, mask.height + 2 * pad), 0)
    big.paste(mask, (pad, pad))
    m = np.asarray(big, np.float32) / 255.0
    inner = np.asarray(big.filter(ImageFilter.MaxFilter(5)), np.float32) / 255.0
    outline = np.asarray(big.filter(ImageFilter.MaxFilter(13)), np.float32) / 255.0
    glow = np.asarray(big.filter(ImageFilter.MaxFilter(13)).filter(ImageFilter.GaussianBlur(18)), np.float32) / 255.0
    h, w = m.shape
    fill = np.zeros((h, w, 3), np.float32)
    fill[pad:pad + mask.height] = gradient(mask.height, CHROME)[:, None, :]
    edge = np.clip(m - np.roll(m, 5, axis=0), 0, 1)[..., None]           # bevel highlight on the top edges
    rgb = fill * m[..., None] * (1 - edge) + edge * 1.0
    stroke = np.clip(inner - m, 0, 1)[..., None] * np.array([0.75, 0.95, 1.0], np.float32)   # thin light rim
    dark = np.clip(outline - inner, 0, 1)[..., None] * np.array([0.04, 0.02, 0.10], np.float32)
    rgb = rgb + stroke + dark
    alpha = np.clip(outline, 0, 1)
    glow_rgb = glow[..., None] * np.array([0.55, 0.25, 0.95], np.float32) * 0.45
    return Layer(rgb.astype(np.float32), alpha.astype(np.float32), glow_rgb.astype(np.float32))


def neon_text(text, size, tracking, color, fname="ERASDEMI.TTF", max_w=900):
    mask = fitted_mask(text, fname, size, tracking, max_w)
    pad = 40
    big = Image.new("L", (mask.width + 2 * pad, mask.height + 2 * pad), 0)
    big.paste(mask, (pad, pad))
    m = np.asarray(big, np.float32) / 255.0
    outline = np.asarray(big.filter(ImageFilter.MaxFilter(7)), np.float32) / 255.0
    glow = np.asarray(big.filter(ImageFilter.GaussianBlur(12)), np.float32) / 255.0
    col = np.array(color, np.float32)
    rgb = (m[..., None] * (0.55 + 0.45 * col)) + (outline - m)[..., None] * np.array([0.03, 0.02, 0.08], np.float32)
    alpha = np.clip(outline, 0, 1)
    return Layer(rgb.astype(np.float32), alpha.astype(np.float32), (glow[..., None] * col * 0.9).astype(np.float32))


def emblem(size, angle):
    """Original series sigil: double ring, ticks, eight-pointed star and Vael's crescent."""
    S = size * 2
    im = Image.new("L", (S, S), 0)
    d = ImageDraw.Draw(im)
    c = S / 2
    for r, wdt in ((0.48, 7), (0.43, 3), (0.30, 3)):
        d.ellipse([c - r * S, c - r * S, c + r * S, c + r * S], outline=255, width=wdt)
    for k in range(48):
        a = math.radians(angle + k * 7.5)
        r0, r1 = (0.43 if k % 6 else 0.38) * S, 0.48 * S
        d.line([c + r0 * math.cos(a), c + r0 * math.sin(a), c + r1 * math.cos(a), c + r1 * math.sin(a)],
               fill=255, width=4 if k % 6 == 0 else 2)
    pts = []
    for k in range(16):
        a = math.radians(-angle * 0.5 + k * 22.5 - 90)
        r = (0.40 if k % 2 == 0 else 0.13) * S
        pts.append((c + r * math.cos(a), c + r * math.sin(a)))
    d.polygon(pts, outline=255, width=5)
    d.ellipse([c - 0.085 * S, c - 0.085 * S, c + 0.085 * S, c + 0.085 * S], fill=255)
    d.ellipse([c - 0.045 * S, c - 0.11 * S, c + 0.115 * S, c + 0.05 * S], fill=0)
    im = im.resize((size, size), Image.LANCZOS)
    m = np.asarray(im, np.float32) / 255.0
    glow = np.asarray(im.filter(ImageFilter.GaussianBlur(10)), np.float32) / 255.0
    gold = np.array([1.0, 0.86, 0.55], np.float32)
    rgb = m[..., None] * gold
    return Layer(rgb, m, glow[..., None] * np.array([0.4, 0.85, 1.0], np.float32) * 1.1)


class Titles:
    def __init__(self):
        self.main = chrome_title("ASTRAL AGE", 200, 14)
        self.main_end = self.main
        self.ep = neon_text("EPISODE 1  \u00b7  THE SEVENTH SIGIL", 54, 6, (0.55, 0.95, 1.0))
        self.tbc = neon_text("TO BE CONTINUED", 44, 10, (1.0, 0.82, 0.45))

    def opening(self, frame, t):
        if t > 5.9:
            return
        appear = ease((t - 0.12) / 0.45)
        leave = 1 - ease((t - 5.35) / 0.5)
        op = appear * leave
        if op <= 0:
            return
        scale = 1.0 + 0.22 * (1 - ease((t - 0.12) / 0.5))
        y = 235
        self.main.composite(frame, W / 2, y, op, scale, glow_gain=1.0 + 1.2 * max(0, 1 - (t - 0.12) / 0.6))
        sweep(frame, self.main, W / 2, y, (t - 1.0) / 1.2, op)

    def ending(self, frame, t):
        u = t - 7 * SHOT
        if u < 0.4:
            return
        op = ease((u - 0.4) / 0.8)
        emblem(300, 20 * u).composite(frame, W / 2, 300, op * 0.95)
        self.main_end.composite(frame, W / 2, 560, op, 1.0 + 0.05 * (1 - op))
        op2 = ease((u - 0.9) / 0.7)
        self.ep.composite(frame, W / 2, 700, op2)
        op3 = ease((u - 1.4) / 0.7)
        self.tbc.composite(frame, W / 2, 780, op3 * 0.95)
        sweep(frame, self.main_end, W / 2, 560, (u - 1.6) / 1.4, op)


def sweep(frame, layer, cx, cy, k, opacity):
    """A diagonal glint running across the chrome letters."""
    if not 0 <= k <= 1:
        return
    h, w = layer.alpha.shape
    x0, y0 = int(cx - w / 2), int(cy - h / 2)
    xs = np.arange(w)[None, :]
    ys = np.arange(h)[:, None]
    pos = -0.3 * w + k * 1.6 * w
    band = np.exp(-(((xs + ys * 0.6) - pos) / 28.0) ** 2) * layer.alpha
    xa, ya, xb, yb = max(0, x0), max(0, y0), min(W, x0 + w), min(H, y0 + h)
    frame[ya:yb, xa:xb] += band[ya - y0:yb - y0, xa - x0:xb - x0, None] * (0.9 * opacity)


# ----------------------------------------------------------------- finishing
def vignette():
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    d = np.sqrt(((x - W / 2) / (W * 0.62)) ** 2 + ((y - H / 2) / (H * 0.62)) ** 2)
    return np.clip(1.0 - 0.32 * np.clip(d - 0.55, 0, 1) ** 1.4, 0, 1)[..., None].astype(np.float32)


VIGNETTE = None


def bloom(frame):
    small = Image.fromarray((np.clip(frame, 0, 1) * 255).astype(np.uint8)).resize((W // 4, H // 4), Image.BILINEAR)
    s = np.asarray(small, np.float32) / 255.0
    s = np.clip(s - 0.62, 0, 1) * 1.8
    b = Image.fromarray((np.clip(s, 0, 1) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(9))
    b = b.resize((W, H), Image.BILINEAR)
    return np.asarray(b, np.float32) / 255.0


def finish(frame):
    global VIGNETTE
    if VIGNETTE is None:
        VIGNETTE = vignette()
    frame = frame + bloom(frame) * 0.38
    frame = frame * VIGNETTE
    # soft highlight roll-off keeps glints from clipping into flat white
    frame = np.where(frame > 0.85, 0.85 + (1 - np.exp(-(frame - 0.85) * 4)) * 0.15, frame)
    return (np.clip(frame, 0, 1) * 255 + 0.5).astype(np.uint8)


# ----------------------------------------------------------------- timeline
TOTAL = int(round(DUR * FPS))


class Film:
    """The whole timeline; frame(n) is pure, so frames can render in any process."""

    def __init__(self, seed=7):
        rng = np.random.default_rng(seed)
        self.shots = [Shot(i, s, rng) for i, s in enumerate(SHOTS)]
        self.titles = Titles()

    def frame(self, n):
        shots, t = self.shots, n / FPS
        i = min(int(t // SHOT), N_SHOTS - 1)
        u = t - i * SHOT
        frame = shots[i].render(u, t)
        # dissolve or flash across each cut
        if i + 1 < N_SHOTS and u > SHOT - XF:
            k = ease((u - (SHOT - XF)) / (2 * XF))
            nxt = shots[i + 1].render(u - SHOT, t)
            frame = frame * (1 - k) + nxt * k
            if shots[i + 1].spec["cut"] == "flash":
                frame += np.float32(0.9 * math.sin(math.pi * k)) * np.array([1.0, 0.8, 1.0], np.float32)
        elif i > 0 and u < XF:
            k = ease((u + XF) / (2 * XF))
            prv = shots[i - 1].render(u + SHOT, t)
            frame = prv * (1 - k) + frame * k
            if shots[i].spec["cut"] == "flash":
                frame += np.float32(0.9 * math.sin(math.pi * k)) * np.array([1.0, 0.8, 1.0], np.float32)
        if i == 0:
            if t < 0.35:   # the opening burst of light
                frame += np.float32(0.8 * (1 - t / 0.35) ** 2)
            self.titles.opening(frame, t)
        if i == N_SHOTS - 1:
            self.titles.ending(frame, t)
            if t > DUR - 0.5:
                frame *= np.float32(max(0.0, (DUR - t) / 0.5))
        return finish(frame)


def frames(seed=7, only=None):
    film = Film(seed)
    for n in range(TOTAL):
        if only is None or n in only:
            yield n, film.frame(n)


_FILM = None


def _init_worker():
    global _FILM
    _FILM = Film()


def _render(n):
    return n, _FILM.frame(n).tobytes()


def parallel_frames(workers=6):
    """Frames in order, rendered by a pool of processes."""
    import multiprocessing as mp
    with mp.Pool(workers, initializer=_init_worker) as pool:
        for n, data in pool.imap(_render, range(TOTAL), chunksize=4):
            yield n, data
