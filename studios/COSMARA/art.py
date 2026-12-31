"""COSMARA engine: real rotating spheres, parallax stars, soft light, film grain."""
import math, os, functools
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops
W, H = 1080, 1920
INK = (3, 5, 12); GOLD = (255, 196, 84); PALE = (255, 234, 190); ICE = (150, 215, 255); RED = (255, 96, 80); WHITE = (242, 246, 255); GREY = (140, 154, 180)

@functools.lru_cache(maxsize=None)
def font(n):
    for p in ("fonts/Montserrat-Black.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"):
        if os.path.exists(p): return ImageFont.truetype(p, int(n))
K = 2
BRAND = (37, 99, 235)                       # COSMARA blue #2563EB
class D:
    """draws the 1080x1920 layout straight onto a 2160x3840 picture"""
    def __init__(self, im): self.d = ImageDraw.Draw(im)
    def _c(self, v): return [tuple(a * K for a in p) for p in v] if isinstance(v[0], (tuple, list)) else [a * K for a in v]
    def ellipse(self, b, fill=None, outline=None, width=1): self.d.ellipse(self._c(b), fill=fill, outline=outline, width=width * K)
    def rectangle(self, b, fill=None, outline=None, width=1): self.d.rectangle(self._c(b), fill=fill, outline=outline, width=width * K)
    def rounded_rectangle(self, b, r=0, fill=None, outline=None, width=1): self.d.rounded_rectangle(self._c(b), r * K, fill=fill, outline=outline, width=width * K)
    def polygon(self, p, fill=None): self.d.polygon(self._c(p), fill=fill)
    def line(self, p, fill=None, width=1, joint=None): self.d.line(self._c(p), fill=fill, width=width * K, joint=joint)
    def arc(self, b, a, z, fill=None, width=1): self.d.arc(self._c(b), a, z, fill=fill, width=width * K)
    def textlength(self, s, font): return font.getlength(s)
    def text(self, xy, s, font, fill, anchor="mm", stroke_width=0, stroke_fill=None):
        self.d.text((xy[0] * K, xy[1] * K), s, font=globals()["font"](font.size * K), fill=fill, anchor=anchor, stroke_width=stroke_width * K, stroke_fill=stroke_fill)

def text(d, xy, s, n, fill=WHITE, max_w=W - 90):
    n = max(int(n), 8)
    while d.textlength(s, font=font(n)) > max_w: n -= 3
    d.text(xy, s, font=font(n), fill=fill, anchor="mm", stroke_width=5, stroke_fill=INK)
def S(t):
    t = min(max(t, 0.0), 1.0); return t * t * (3 - 2 * t)
def pop(t):
    t = min(max(t, 0.0), 1.0); return 1 + 2.7 * (t - 1) ** 3 + 1.7 * (t - 1) ** 2
def title(d, y, s, n, fill, t):
    """a title that rises into place; t is seconds since it should appear"""
    if t > 0: text(d, (W / 2, y + 46 * (1 - S(t / 0.3))), s, n * (0.7 + 0.3 * pop(t / 0.35)), fill)

# ---------- noise and planet textures ----------
def noise(x, y, z, seed):
    r = np.random.default_rng(seed).random(4096).astype(np.float32)
    xi, yi, zi = (np.floor(v).astype(np.int64) for v in (x, y, z))
    fx, fy, fz = (v - np.floor(v) for v in (x, y, z))
    fx, fy, fz = (f * f * (3 - 2 * f) for f in (fx, fy, fz))
    g = lambda i, j, k: r[((xi + i) * 73 + (yi + j) * 179 + (zi + k) * 283) & 4095]
    a = g(0, 0, 0) * (1 - fx) + g(1, 0, 0) * fx; b = g(0, 1, 0) * (1 - fx) + g(1, 1, 0) * fx
    c = g(0, 0, 1) * (1 - fx) + g(1, 0, 1) * fx; e = g(0, 1, 1) * (1 - fx) + g(1, 1, 1) * fx
    return (a * (1 - fy) + b * fy) * (1 - fz) + (c * (1 - fy) + e * fy) * fz
def fbm(p, f, seed, n=5):
    out, amp, tot = 0, 1.0, 0
    for o in range(n):
        out = out + amp * noise(p[0] * f * 2 ** o + 31, p[1] * f * 2 ** o + 17, p[2] * f * 2 ** o + 5, seed + o); tot += amp; amp *= 0.55
    return out / tot
TW, TH = 2048, 1024
def grid():
    lon = np.linspace(0, 2 * np.pi, TW, endpoint=False); lat = np.linspace(-np.pi / 2, np.pi / 2, TH)
    lon, lat = np.meshgrid(lon, lat)
    return (np.cos(lat) * np.cos(lon), np.sin(lat), np.cos(lat) * np.sin(lon)), lat
def mix(a, b, t):
    t = np.clip(t, 0, 1)[..., None]; return a * (1 - t) + np.asarray(b, np.float32) * t

@functools.lru_cache(maxsize=None)
def texture(kind):
    p, lat = grid()
    if kind in ("earth", "ice"):
        land = fbm(p, 1.7, 3, 6); sea = mix(np.zeros(land.shape + (3,), np.float32) + (8, 38, 92), (20, 92, 150), (land - 0.35) * 5)
        ground = mix(np.zeros_like(sea) + (44, 110, 62), (168, 140, 90), (fbm(p, 4, 9) - 0.45) * 5)
        col = mix(sea, (0, 0, 0), 0 * land); col = np.where((land > 0.52)[..., None], ground, col)
        col = mix(col, (235, 242, 250), (np.abs(lat) - 1.15) * 6)
        if kind == "ice":
            crack = np.abs(fbm(p, 6, 41) - 0.5)
            col = mix(np.zeros_like(col) + (205, 228, 246), (130, 170, 205), (0.03 - crack) * 40)
            col = np.where((land > 0.52)[..., None], mix(col, (240, 246, 252), land * 0 + 0.8), col)
        cloud = (fbm(p, 2.6, 21) - 0.52) * 4
        col = mix(col, (250, 250, 255), cloud * (0.35 if kind == "ice" else 0.85))
    elif kind == "moon":
        col = mix(np.zeros(lat.shape + (3,), np.float32) + (150, 148, 145), (82, 82, 86), (fbm(p, 2.2, 5) - 0.45) * 5)
        col = col * (0.82 + 0.36 * fbm(p, 14, 8))[..., None]
    elif kind == "jupiter":
        warp = lat * 9 + 2.6 * (fbm(p, 3, 12) - 0.5)
        col = mix(np.zeros(lat.shape + (3,), np.float32) + (226, 206, 170), (170, 110, 72), 0.5 + 0.9 * np.sin(warp) * np.cos(warp * 0.53))
        col = col * (0.85 + 0.3 * fbm(p, 9, 14))[..., None]
        col = mix(col, (190, 80, 52), (1 - np.hypot((np.arctan2(p[2], p[0]) - 1.6) / 0.28, (lat + 0.36) / 0.13)) * 3)
    else:  # sun
        n1 = fbm(p, 5, 30); n2 = fbm(p, 17, 33)
        col = mix(np.zeros(lat.shape + (3,), np.float32) + (255, 120, 20), (255, 232, 140), (n1 * 0.6 + n2 * 0.4 - 0.33) * 3.2)
    return np.clip(col, 0, 255).astype(np.float32)

def sphere(im, kind, cx, cy, r, spin, sun=(-0.6, 0.35, 0.72), dim=1.0, freeze=0.0, glow=None):
    """draws a lit, rotating globe; only the part on screen is computed"""
    if r < 2: return
    cx, cy, r = cx * K, cy * K, r * K
    x0, x1 = max(int(cx - r - 2), 0), min(int(cx + r + 3), W * K); y0, y1 = max(int(cy - r - 2), 0), min(int(cy + r + 3), H * K)
    if x1 <= x0 or y1 <= y0: return
    yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
    nx = (xx - cx) / r; ny = -(yy - cy) / r; rr = nx * nx + ny * ny
    nz = np.sqrt(np.clip(1 - rr, 0, 1)); alpha = np.clip((1 - np.sqrt(rr)) * r, 0, 1)
    u = ((np.arctan2(nx, nz) + spin) / (2 * np.pi) % 1 * TW).astype(np.int32) % TW
    v = np.clip(((np.arcsin(np.clip(-ny, -1, 1)) / np.pi + 0.5) * (TH - 1)).astype(np.int32), 0, TH - 1)
    col = texture(kind)[v, u]
    if freeze > 0: col = mix(col, 0, 0 * nx) * (1 - freeze) + texture("ice")[v, u] * freeze
    if kind == "sun": col = col * (0.55 + 0.45 * nz)[..., None] + np.array((90, 30, 0)) * ((1 - nz) ** 2)[..., None]
    else:
        L = np.array(sun, np.float32); L /= np.linalg.norm(L)
        day = np.clip(nx * L[0] + ny * L[1] + nz * L[2], 0, 1)
        col = col * (0.05 + 1.05 * day ** 0.9)[..., None]
        if kind in ("earth", "ice"):
            col = col + np.array((60, 140, 255)) * (((1 - nz) ** 2.5) * (0.25 + day))[..., None] * 0.9
    col = np.clip(col * dim, 0, 255).astype(np.uint8)
    im.paste(Image.fromarray(col), (x0, y0), Image.fromarray((alpha * 255).astype(np.uint8)))

def halo(im, cx, cy, r, colour, strength=1.0):
    if strength <= 0 or r < 2: return im
    s = 6
    yy, xx = np.mgrid[0:H // s, 0:W // s].astype(np.float32) * s
    d = np.hypot(xx - cx, yy - cy) / r
    a = np.clip(np.exp(-np.clip(d - 1, 0, None) * 2.4) * 0.85 + np.exp(-d * 0.55) * 0.3, 0, 1) * strength
    g = Image.fromarray((a[..., None] * np.array(colour, np.float32)).clip(0, 255).astype(np.uint8)).resize((W * K, H * K), Image.BILINEAR)
    return ImageChops.screen(im, g)

def sun_(im, cx, cy, r, now, strength=1.0):
    if strength <= 0.01: return im
    im = halo(im, cx, cy, r, (255, 150, 50), strength)
    layer = im.copy(); sphere(layer, "sun", cx, cy, r, now * 0.12)
    return Image.blend(im, layer, min(strength, 1))

# ---------- sky ----------
@functools.lru_cache(maxsize=None)
def stars(seed, n, lo, hi):
    r = np.random.default_rng(seed); im = Image.new("RGB", (W * 4, H * 4)); d = ImageDraw.Draw(im)
    for _ in range(n):
        x, y, q = r.uniform(0, W * 4), r.uniform(0, H * 4), r.uniform(lo, hi) * 2; k = r.uniform(.3, 1)
        tint = [(1, 1, 1), (.75, .85, 1), (1, .88, .7)][r.integers(3)]
        d.ellipse((x - q, y - q, x + q, y + q), fill=tuple(int(255 * k * c) for c in tint))
    return im.resize((W * K, H * K), Image.LANCZOS)
@functools.lru_cache(maxsize=None)
def nebula():
    s = 6; yy, xx = np.mgrid[0:H // s, 0:W // s].astype(np.float32) / (W // s)
    p = (xx, yy, xx * 0)
    a = np.clip((fbm(p, 2.3, 61) - 0.42) * 2.4, 0, 1)[..., None]; b = np.clip((fbm(p, 3.1, 75) - 0.45) * 2.4, 0, 1)[..., None]
    col = np.array((3, 5, 13.)) + a * np.array((12, 26, 62.)) + b * np.array((44, 14, 46.))
    return Image.fromarray(col.clip(0, 255).astype(np.uint8)).resize((W * K, H * K), Image.BICUBIC)
def sky(now, drift=1.0, bright=1.0):
    im = nebula().copy()
    for seed, n, lo, hi, speed in ((1, 2600, .6, 1.3, 5), (2, 650, 1.0, 2.2, 14), (3, 90, 2.0, 3.6, 34)):
        layer = ImageChops.offset(stars(seed, n, lo, hi), -int(now * speed * drift * K) % (W * K), int(now * speed * 0.35 * drift * K) % (H * K))
        if bright < 1: layer = layer.point(lambda v: int(v * bright))
        im = ImageChops.screen(im, layer)
    return im

@functools.lru_cache(maxsize=None)
def grain(i):
    r = np.random.default_rng(100 + i)
    return Image.fromarray((128 + r.normal(0, 7, (H // 2, W // 2))).clip(0, 255).astype(np.uint8)).resize((W * K, H * K), Image.BILINEAR)
def film(im, i):
    g = grain(i % 4); return ImageChops.add(im, Image.merge("RGB", (g, g, g)), 1.0, -128)

def zoom(im, z, cx=W / 2, cy=H / 2):
    w, h = W / z, H / z; x = min(max(cx - w / 2, 0), W - w); y = min(max(cy - h / 2, 0), H - h)
    return im.resize((W * K, H * K), Image.BICUBIC, box=(x * K, y * K, (x + w) * K, (y + h) * K))
