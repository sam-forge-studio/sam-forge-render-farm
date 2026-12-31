"""VITALOR look: one continuous world (a skin cross-section) filmed by one moving camera."""
import os, math, functools
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
W, H = 1080, 1920
BLACK = (12, 6, 10); IVORY = (244, 234, 218); CYAN = (60, 224, 236); CRIMSON = (196, 28, 58)
AMBER = (255, 190, 80); VIOLET = (172, 112, 232); GREEN = (132, 214, 96); PINK = (236, 140, 132)
CY0 = 930                                   # screen row the camera centre lands on
CAM = [540.0, 930.0, 1.0]                   # x, y, zoom for the frame being drawn

@functools.lru_cache(maxsize=None)
def font(n):
    for p in ("fonts/Montserrat-Black.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"):
        if os.path.exists(p): return ImageFont.truetype(p, int(n))

K = 2
class D:
    def __init__(self, im): self.d = ImageDraw.Draw(im)
    def _c(self, v): return [tuple(a * K for a in p) for p in v] if isinstance(v[0], (tuple, list)) else [a * K for a in v]
    def ellipse(self, b, fill=None, outline=None, width=1): self.d.ellipse(self._c(b), fill=fill, outline=outline, width=width * K)
    def polygon(self, p, fill=None): self.d.polygon(self._c(p), fill=fill)
    def line(self, p, fill=None, width=1, joint=None): self.d.line(self._c(p), fill=fill, width=width * K, joint=joint)
    def arc(self, b, a, z, fill=None, width=1): self.d.arc(self._c(b), a, z, fill=fill, width=width * K)
    def rounded_rectangle(self, b, r=0, fill=None, outline=None, width=1): self.d.rounded_rectangle(self._c(b), r * K, fill=fill, outline=outline, width=width * K)
    def textlength(self, s, font): return font.getlength(s)
    def text(self, xy, s, font, fill, anchor="mm", stroke_width=0, stroke_fill=None):
        self.d.text((xy[0] * K, xy[1] * K), s, font=globals()["font"](font.size * K), fill=fill, anchor=anchor, stroke_width=stroke_width * K, stroke_fill=stroke_fill)

def S(t):
    t = min(max(t, 0.0), 1.0); return t * t * (3 - 2 * t)
def part(k, a, b): return S((k - a) / (b - a))
def mix(a, b, t): return tuple(int(x + (y - x) * t) for x, y in zip(a, b))

def P(x, y):
    cx, cy, z = CAM; return ((x - cx) * z + W / 2, (y - cy) * z + CY0)

def poly(d, pts, fill, outline=None, width=0):
    q = [P(*p) for p in pts]; d.polygon(q, fill=fill)
    if outline: d.line(q + q[:2], fill=outline, width=max(int(width * CAM[2]), 1), joint="curve")

def oval(d, x, y, rx, ry, fill, outline=None, width=0):
    a, b = P(x - rx, y - ry), P(x + rx, y + ry)
    if b[0] < 0 or a[0] > W or b[1] < 0 or a[1] > H: return
    d.ellipse((*a, *b), fill=fill, outline=outline, width=max(int(width * CAM[2]), 1) if outline else 0)

def line(d, pts, fill, width):
    d.line([P(*p) for p in pts], fill=fill, width=max(int(width * CAM[2]), 1), joint="curve")

@functools.lru_cache(maxsize=None)
def halo(colour):
    y, x = np.mgrid[-64:64, -64:64] / 64.0
    a = (np.clip(1 - np.hypot(x, y), 0, 1) ** 2 * 120).astype(np.uint8)
    return Image.new("RGB", (128, 128), colour), Image.fromarray(a)

def glow(im, x, y, r, colour):
    sx, sy = P(x, y); n = int(r * CAM[2] * 2)
    if n < 4 or n > 1600 or sx + n / 2 < 0 or sx - n / 2 > W or sy + n / 2 < 0 or sy - n / 2 > H: return
    c, a = halo(colour); im.paste(c.resize((n * K, n * K)), (int((sx - n / 2) * K), int((sy - n / 2) * K)), a.resize((n * K, n * K), Image.BILINEAR))

# ---------- depth layers ----------
@functools.lru_cache(maxsize=None)
def backdrop():
    y, x = np.mgrid[0:480, 0:270] * 4.0
    base = np.array((14, 5, 10.)) + np.exp(-np.hypot(x - 540, y - 900) / 620)[..., None] * np.array((96, 8, 34.))
    return Image.fromarray(np.clip(base, 0, 255).astype(np.uint8)).resize((W * K, H * K), Image.BICUBIC)

@functools.lru_cache(maxsize=None)
def blur_cell(size, soft, alpha):
    a = Image.new("L", (size * 2, size * 2), 0); d = ImageDraw.Draw(a)
    d.ellipse((size * 0.4, size * 0.55, size * 1.6, size * 1.45), fill=alpha)
    d.ellipse((size * 0.75, size * 0.82, size * 1.25, size * 1.18), fill=alpha // 2)
    a = a.filter(ImageFilter.GaussianBlur(soft)).resize((size * 2 * K, size * 2 * K), Image.BILINEAR)
    return Image.new("RGB", a.size, (170, 22, 52)), a

def drift(im, now, count, size, soft, alpha, speed):
    c, a = blur_cell(size, soft, alpha)
    for i in range(count):
        x = (i * 431 + now * speed * (1 + i % 3 * 0.2)) % (W + size * 4) - size * 2
        y = (i * 617 + 140 * math.sin(now * 0.5 + i)) % H
        im.paste(c, (int((x - size) * K), int((y - size) * K)), a)

# ---------- characters ----------
def eyes(d, x, y, r, look=1):
    oval(d, x - r * 0.42, y - r * 0.5, r * 0.2, r * 0.11, (255, 250, 240))
    for s in (-1, 1):
        oval(d, x + s * r * 0.3, y - r * 0.08, r * 0.19, r * 0.22, IVORY)
        oval(d, x + s * r * 0.3 + look * r * 0.06, y - r * 0.06, r * 0.09, r * 0.11, BLACK)

def rbc(d, x, y, r=34, squash=0.62):
    oval(d, x, y, r, r * squash, CRIMSON, (255, 108, 118), 4); oval(d, x, y, r * 0.48, r * squash * 0.44, (140, 12, 40))
    oval(d, x - r * 0.45, y - r * squash * 0.42, r * 0.24, r * 0.1, (255, 150, 150))

def platelet(im, d, x, y, now, r=30, i=0):
    glow(im, x, y, r * 2.2, AMBER); d = D(im)
    pts = [(x + math.cos(a) * r * (1 + 0.25 * (j % 2)), y + math.sin(a) * r * (0.8 + 0.2 * (j % 2)))
           for j in range(14) for a in [j / 14 * 6.283 + 0.12 * math.sin(now * 3 + i)]]
    poly(d, pts, AMBER, IVORY, 3); eyes(d, x, y, r)
    return d

def neutrophil(im, d, x, y, now, r=62, i=0):
    glow(im, x, y, r * 2.1, CYAN); d = D(im)
    oval(d, x, y, r * (1 + 0.08 * math.sin(now * 5 + i)), r * (1 - 0.08 * math.sin(now * 5 + i)), (34, 146, 166), CYAN, 6)
    for dx, dy in ((-0.34, 0.28), (0.05, 0.45), (0.4, 0.26)): oval(d, x + dx * r, y + dy * r, r * 0.22, r * 0.18, (20, 74, 110))
    eyes(d, x, y - r * 0.15, r)
    return d

def macrophage(im, d, x, y, now, r=110, i=0):
    glow(im, x, y, r * 1.9, VIOLET); d = D(im)
    pts = [(x + math.cos(a) * r * w, y + math.sin(a) * r * w) for j in range(36) for a in [j / 36 * 6.283]
           for w in [1 + 0.16 * math.sin(a * 5 + now * 3 + i) + 0.07 * math.sin(a * 3 - now * 2)]]
    poly(d, pts, (106, 62, 160), VIOLET, 7); eyes(d, x, y - r * 0.12, r * 0.8)
    oval(d, x, y + r * 0.36, r * 0.24, r * 0.13, BLACK)
    return d

def germ(d, x, y, now, r=24):
    for j in range(8):
        a = j / 8 * 6.283 + now * 2
        line(d, [(x, y), (x + math.cos(a) * r * 1.7, y + math.sin(a) * r * 1.7)], GREEN, 5)
    oval(d, x, y, r, r, (82, 150, 60), GREEN, 4)

def fibroblast(d, x, y, now, i=0):
    s = math.sin(now * 3 + i) * 8
    poly(d, [(x - 85, y + s), (x - 22, y - 20), (x + 85, y - s), (x + 22, y + 22)], PINK, IVORY, 3); eyes(d, x, y, 34)

def tag(d, x, y, s, colour, on=1.0):
    """name tag, kept a readable size whatever the zoom"""
    if on <= 0: return
    sx, sy = P(x, y); w = d.textlength(s, font=font(40)) / 2 + 26
    sx = min(max(sx, w + 30), W - w - 30); sy = min(max(sy - (1 - S(on)) * 60, 560), 1330)
    d.rounded_rectangle((sx - w, sy - 36, sx + w, sy + 36), 36, fill=BLACK, outline=colour, width=5)
    d.text((sx, sy), s, font=font(40), fill=IVORY, anchor="mm")

# ---------- the world ----------
# y 0 = skin surface, 0..120 epidermis, vessel centred on y 430; the cut is at x 540
VY = 430
def wound_half(y, gap): return max(0.0, 135 * gap * (1 - y / 520.0))

def tissue(im, d, now, gap=1.0, squeeze=0.0):
    poly(d, [(-900, 0), (1980, 0), (1980, 1300), (-900, 1300)], (92, 30, 48))
    for i in range(150):                                    # collagen of the dermis
        x = (i * 263) % 2500 - 700; y = 150 + (i * 179) % 900
        line(d, [(x, y), (x + 60, y - 14), (x + 130, y + 8)], (126, 48, 66), 9)
    for row, (y, c) in enumerate(((20, (226, 160, 146)), (58, (208, 130, 126)), (96, (184, 100, 108)))):
        for i in range(-12, 26):
            oval(d, i * 88 + row * 40, y, 48, 24, c, (150, 72, 88), 3)
    half = 92 - 30 * squeeze                                # vessel
    poly(d, [(-900, VY - half), (1980, VY - half), (1980, VY + half), (-900, VY + half)], (78, 6, 26))
    for side in (-1, 1): line(d, [(-900, VY + side * half), (1980, VY + side * half)], (232, 80, 98), 16)
    speed = 330 - 230 * squeeze
    for i in range(34):
        x = (i * 137 + now * speed * (1 + i % 4 * 0.06)) % 2400 - 660
        rbc(d, x, VY + ((i * 71) % 100 - 50) * half / 92, 30)
    if gap > 0.01:
        g = 135 * gap
        poly(d, [(540 - g, -6), (540 - g * 0.55, 180), (540 - g * 0.3, VY - half + 6), (540 + g * 0.3, VY - half + 6),
                 (540 + g * 0.55, 200), (540 + g, -6)], (34, 2, 14), (255, 96, 110), 7)

def spill(d, now, amount):
    """red cells escaping up the cut"""
    for i in range(int(22 * amount)):
        u = (now * 0.9 + i * 0.137) % 1.0
        x = 540 + math.sin(i * 2.4 + u * 4) * (20 + 100 * u); y = VY - 60 - u * 620
        rbc(d, x, y, 22 + i % 3 * 6, 0.7)

def net(d, on):
    for i in range(20):
        y = 45 + i * 17; w = wound_half(y, 1.0) * 0.98; t = part(on, i / 30, i / 30 + 0.3)
        y2 = 45 + ((i * 7 + 5) % 20) * 17; w2 = wound_half(y2, 1.0) * 0.98
        a, c = (540 - w, y), (540 + w2, y2); mid = ((a[0] + c[0]) / 2, (y + y2) / 2 + 22)
        pts = [tuple((1 - u) ** 2 * a[j] + 2 * u * (1 - u) * mid[j] + u * u * c[j] for j in (0, 1)) for u in [n / 10 * t for n in range(11)]]
        if t > 0: line(d, pts, IVORY, 4)

def plug(d, on, scab=0.0):
    for i in range(46):
        if i / 46 > on: break
        y = 20 + (i * 61) % 320; w = wound_half(y, 1.0)
        rbc(d, 540 + ((i * 97) % 100 - 50) / 50 * w * 0.72, y + (i * 29) % 23 - 11, 24 + i % 4 * 3, 0.6 + i % 3 * 0.09)
    if scab > 0:
        h = 46 * scab
        poly(d, [(385, 8), (430, -h), (500, -h * 0.7), (545, -h * 1.15), (610, -h * 0.75), (650, -h * 0.9), (696, 8), (600, 44), (480, 44)],
             (94, 26, 24), (168, 66, 48), 7)

# ---------- outside view ----------
def fingertip(now, scar=0.0, cut=0.0, zoom=1.0):
    im = backdrop().copy(); drift(im, now, 7, 90, 26, 90, 30)
    big = Image.new("L", (540, 960), 0); m = ImageDraw.Draw(big)
    m.rounded_rectangle((150, 250, 390, 1100), 120, fill=255)
    skin = Image.new("RGB", (540, 960), (206, 132, 112)); d = ImageDraw.Draw(skin)
    for i in range(9): d.arc((190 - i * 12, 330 - i * 16, 350 + i * 12, 470 + i * 16), 200, 340, fill=(182, 108, 96), width=3)
    if cut > 0: d.line((222, 472, 318, 452), fill=(150, 8, 34), width=int(4 + 12 * cut))
    if scar > 0: d.line((226, 470, 314, 453), fill=mix((206, 132, 112), (240, 196, 180), scar), width=6)
    lit = skin.filter(ImageFilter.GaussianBlur(1)); im.paste(lit.resize((W * K, H * K), Image.BICUBIC), (0, 0), big.resize((W * K, H * K), Image.BICUBIC))
    if zoom != 1:
        w, h = W / zoom, H / zoom
        im = im.resize((W * K, H * K), Image.BICUBIC, box=tuple(v * K for v in (540 - w / 2, 924 - h * 924 / H, 540 + w / 2, 924 + h * (H - 924) / H)))
    return im

# ---------- shots: camera (x, y, zoom) each one flies to, then the action ----------
CAMS = {"hook": (540, 170, 2.6), "squeeze": (540, 360, 1.55), "guess": (540, 300, 1.5), "platelets": (540, 300, 2.0), "fibrin": (540, 210, 2.3),
        "scab": (540, 130, 1.75), "hunters": (540, 270, 1.6), "cleaners": (540, 270, 1.45), "builders": (540, 300, 1.35),
        "skin": (540, 90, 1.9), "scar": (540, 250, 1.3), "loop": (540, 170, 2.6)}

def shot_hook(im, d, now, k):
    tissue(im, d, now); spill(d, now, 1.0)
    for i in range(5): platelet(im, d, -40 + part(k, 0.45, 1) * 420 - i * 70, VY - 30 + i * 9, now, 24, i)
def shot_squeeze(im, d, now, k):
    sq = part(k, 0.12, 0.55); tissue(im, d, now, 1, sq); d = D(im); spill(d, now, 1 - 0.55 * sq)
    for side in (-1, 1):
        y = VY + side * (210 - 90 * sq)
        for x in (330, 750): poly(d, [(x - 34, y), (x + 34, y), (x, y - side * 55)], CYAN)
    tag(d, 540, 640, "VESSEL NARROWS", CYAN, sq)
def shot_guess(im, d, now, k):
    tissue(im, d, now, 1, 0.8); d = D(im); spill(d, now, 0.35)
    d.rounded_rectangle((110, 620, 970, 1140), 46, fill=BLACK, outline=CYAN, width=6)
    d.text((540, 720), "WILL IT EVER BE", font=font(56), fill=IVORY)
    d.text((540, 795), "AS STRONG AGAIN?", font=font(56), fill=IVORY)
    for x, s, c in ((330, "YES", (34, 146, 166)), (750, "NO", CRIMSON)):
        r = 1 + 0.04 * math.sin(now * 9 + x)
        d.rounded_rectangle((x - 150 * r, 970 - 90 * r, x + 150 * r, 970 + 90 * r), 40, fill=c, outline=IVORY, width=5)
        d.text((x, 970), s, font=font(80), fill=IVORY)
    d.rounded_rectangle((190, 1095, 190 + 700 * max(1 - k, 0.02), 1110), 7, fill=AMBER)

def shot_platelets(im, d, now, k):
    tissue(im, d, now, 1, 0.8); d = D(im); spill(d, now, 0.4 * (1 - k))
    for i in range(18):
        t = part(k, i * 0.035, i * 0.035 + 0.35); side = -1 if i % 2 else 1
        y = 110 + (i * 47) % 260; tx = 540 + side * wound_half(y, 1.0) * 0.7
        x = 540 + side * 520 * (1 - t) + (tx - 540) * t
        if t > 0: d = platelet(im, d, x, VY + (y - VY) * t, now, 28, i)
    tag(d, 540, 500, "PLATELETS: THE REPAIR CREW", AMBER, part(k, 0.25, 0.4))
def shot_fibrin(im, d, now, k):
    tissue(im, d, now, 1, 0.6); d = D(im); plug(d, k * 0.9); net(d, k * 1.2)
    for i in range(10): d = platelet(im, d, 540 + (-1) ** i * wound_half(110 + i * 26, 1) * 0.75, 110 + i * 26, now, 24, i)
    tag(d, 540, 430, "FIBRIN NET", IVORY, part(k, 0.2, 0.35))
def shot_scab(im, d, now, k):
    tissue(im, d, now, 1, 0.3 * (1 - k)); d = D(im); plug(d, 1); net(d, 1); plug(d, 0, part(k, 0.45, 0.8))
    ring = part(k, 0.0, 0.35)
    if ring < 1: x, y = P(540, 160); r = 40 + 700 * ring; d.ellipse((x - r, y - r, x + r, y + r), outline=CYAN, width=int(14 * (1 - ring)) + 1)
    tag(d, 540, 330, "LEAK SEALED", CYAN, part(k, 0.15, 0.3)); tag(d, 540, -90, "SCAB", IVORY, part(k, 0.7, 0.85))
def healing(im, d, now, gap=1.0):
    tissue(im, d, now, gap); d = D(im)
    if gap > 0.3: plug(d, 1); net(d, 1)
    plug(d, 0, 1); return d
def shot_hunters(im, d, now, k):
    d = healing(im, d, now)
    for i in range(7):
        gx, gy = 440 + (i * 73) % 210, 120 + (i * 89) % 240; t = part(k, 0.3 + i * 0.07, 0.55 + i * 0.07)
        if t < 0.95: germ(d, gx + 12 * math.sin(now * 6 + i), gy, now, 22 * (1 - t * 0.6))
        sx = 540 + (-1) ** i * 560
        d = neutrophil(im, d, sx + (gx - sx) * t, VY + (gy - VY) * t + 40 * (1 - t), now, 48, i)
    tag(d, 540, 520, "NEUTROPHILS: THE HUNTERS", CYAN, part(k, 0.45, 0.58))
def shot_cleaners(im, d, now, k):
    d = healing(im, d, now)
    x = 180 + 620 * S(k)
    for i in range(14):
        bx, by = 420 + (i * 67) % 250, 150 + (i * 43) % 190
        if bx > x: oval(d, bx, by, 13, 10, (170, 150, 140))
    d = macrophage(im, d, x, 250 + 30 * math.sin(now * 2), now, 100)
    tag(d, x, 450, "MACROPHAGE: THE CLEANER", VIOLET, part(k, 0.15, 0.3))
def shot_builders(im, d, now, k):
    d = healing(im, d, now, 1 - 0.5 * S(k))
    for i in range(16):
        t = part(k, i * 0.04, i * 0.04 + 0.3); y = 140 + (i * 41) % 200
        if t > 0: line(d, [(430, y), (430 + 220 * t, y + (-1) ** i * 34 * t)], IVORY, 7)
    for i in range(4): fibroblast(d, 300 + i * 160 + 40 * math.sin(now + i), 190 + (i % 2) * 150, now, i)
    for side in (-1, 1):
        t = part(k, 0.3, 0.95); pts = [(540 + side * 230, VY - 80), (540 + side * 190, 330), (540 + side * 100, 270), (540 + side * 30, 250)]
        n = 1 + int(t * 3)
        if t > 0: line(d, pts[:n + 1], (232, 62, 90), 18)
    tag(d, 540, 520, "BUILDERS: FRESH COLLAGEN", PINK, part(k, 0.15, 0.3))
def shot_skin(im, d, now, k):
    gap = 0.5 * (1 - part(k, 0.1, 0.85)); tissue(im, d, now, gap); d = D(im)
    plug(d, 0, 1 - part(k, 0.8, 1.0))
    reach = part(k, 0.05, 0.85)
    for side in (-1, 1):
        for i in range(5):
            x = 540 + side * (250 - 232 * reach + i * 46)
            oval(d, x, 34 + 4 * math.sin(now * 8 + i), 30, 24, (240, 178, 160), IVORY, 4)
            if i == 0: eyes(d, x, 34, 28, -side)
    tag(d, 540, 210, "SKIN CELLS CLOSE THE GAP", IVORY, part(k, 0.15, 0.3))

def shot_scar(im, d, now, k):
    tissue(im, d, now, 0); d = D(im)
    for i in range(22):
        y = 130 + i * 11; line(d, [(505 + (i % 3) * 8, y), (575 - (i % 2) * 10, y + 16 - 32 * part(k, 0, 0.4) * (i % 2))], mix((244, 234, 218), (220, 150, 140), k), 7)
    if k < 0.42: tag(d, 540, 560, "REMODELING", PINK, part(k, 0.05, 0.2))

def meter(d, on):
    if on <= 0: return
    d.rounded_rectangle((170, 1180, 910, 1300), 24, fill=BLACK, outline=IVORY, width=4)
    d.rounded_rectangle((190, 1200, 190 + 700 * 0.8 * S(on), 1280), 14, fill=CRIMSON)
    for i in range(1, 10): d.line((190 + i * 70, 1200, 190 + i * 70, 1280), fill=BLACK, width=3)
    d.text((540, 1240), "STRENGTH: ABOUT %d%%" % round(80 * S(on)), font=font(44), fill=IVORY, anchor="mm")

def shot_loop(im, d, now, k):
    shot_hook(im, d, now, 0.0)

# shot name -> (kicker, headline, body clock)
HEADS = {"hook": ("INSIDE YOUR BODY", "YOU’RE CUT", "0 SEC"), "squeeze": ("STEP 1", "SQUEEZE", "SECONDS"),
         "guess": ("QUICK CHALLENGE", "GUESS NOW", "SECONDS"), "platelets": ("STEP 2", "PLUG IT", "SECONDS"), "fibrin": ("STEP 3", "THE NET", "MINUTES"),
         "scab": ("THE SEAL", "CLOTTED", "HOURS"), "hunters": ("DANGER", "GERMS!", "DAY 1"),
         "cleaners": ("CLEAN-UP", "BIG EATERS", "DAYS 2–3"), "builders": ("REBUILD", "NEW TISSUE", "DAY 4+"),
         "skin": ("ALMOST THERE", "SEALED SKIN", "DAYS LATER"), "scar": ("THE CATCH", "THE SCAR", "MONTHS"),
         "loop": ("INSIDE YOUR BODY", "YOU’RE CUT", "0 SEC")}
