"""AEONIS scenes. Everything is drawn here as shapes, straight at 2160x3840.
Coordinates are written for a 1080x1920 page; Canvas multiplies them, so camera moves stay sharp."""
import os, math, functools
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
W, H, K = 1080, 1920, 2
HERE = os.path.dirname(os.path.abspath(__file__))
INK = (14, 8, 10); BRONZE = (214, 154, 78); GOLD = (250, 204, 112); IVORY = (246, 238, 222); CRIMSON = (178, 40, 48)
WHITE = IVORY
STEEL = (170, 172, 186); BLUE = (86, 156, 232); SHADE = (30, 16, 24); GREY = (150, 130, 130)
T_GAP = {}          # name -> (start, length) of each silent gap, filled by make.py

@functools.lru_cache(maxsize=None)
def font(n): return ImageFont.truetype(HERE + "/fonts/Montserrat-Black.ttf", max(int(n), 8))

def S(t):
    t = min(max(t, 0.0), 1.0); return t * t * (3 - 2 * t)
def part(k, a, b): return S((k - a) / (b - a))
def mix(a, b, t): return tuple(int(x + (y - x) * t) for x, y in zip(a, b))

class Canvas:
    def __init__(self, im, z=1.0, cx=540, cy=960):
        self.im, self.d, self.z, self.cx, self.cy = im, ImageDraw.Draw(im), z, cx, cy
    def p(self, x, y): return ((x - self.cx) * self.z + self.cx) * K, ((y - self.cy) * self.z + self.cy) * K
    def w(self, v): return max(int(round(v * self.z * K)), 1)
    def box(self, b): return [*self.p(b[0], b[1]), *self.p(b[2], b[3])]
    def poly(self, pts, fill=None, outline=None, width=3):
        q = [self.p(*a) for a in pts]
        if fill: self.d.polygon(q, fill=fill)
        if outline: self.d.line(q + q[:2], fill=outline, width=self.w(width), joint="curve")
    def rect(self, b, fill=None, outline=None, width=3, r=0):
        self.d.rounded_rectangle(self.box(b), radius=self.w(r) if r else 0, fill=fill, outline=outline, width=self.w(width))
    def oval(self, x, y, rx, ry=None, fill=None, outline=None, width=3):
        ry = rx if ry is None else ry
        self.d.ellipse(self.box((x - rx, y - ry, x + rx, y + ry)), fill=fill, outline=outline, width=self.w(width))
    def line(self, pts, fill, width=4):
        self.d.line([self.p(*a) for a in pts], fill=fill, width=self.w(width), joint="curve")
    def text(self, x, y, s, n, fill=WHITE, fit=980, stroke=0):
        while n > 12 and font(n * K).getlength(s) > fit * K: n -= 2
        self.d.text(self.p(x, y), s, font=font(n * K * self.z), fill=fill, anchor="mm", stroke_width=self.w(stroke) if stroke else 0, stroke_fill=INK)


# ---------------- sky, land, light ----------------
@functools.lru_cache(maxsize=None)
def sky():
    y = np.linspace(0, 1, 960)
    stops = [(0, (16, 10, 30)), (0.34, (62, 22, 46)), (0.56, (176, 66, 44)), (0.64, (238, 150, 70)), (0.68, (60, 26, 30)), (1, (12, 7, 10))]
    a = np.stack([np.interp(y, [s[0] for s in stops], [s[1][i] for s in stops]) for i in range(3)], -1)[:, None, :]
    a = np.repeat(a, 540, 1) + np.random.default_rng(2).uniform(-1.3, 1.3, (960, 540, 3))
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).resize((W * K, H * K), Image.BICUBIC)

@functools.lru_cache(maxsize=None)
def dot(r):
    m = Image.new("L", (r * 4, r * 4), 0); ImageDraw.Draw(m).ellipse((r, r, r * 3, r * 3), fill=150)
    return m.filter(ImageFilter.GaussianBlur(r * 0.35))

def motes(im, now):
    """embers rising in front of the scene"""
    for i in range(20):
        r = 3 + (i * 7) % 12
        x = (i * 397 + 90 * math.sin(now * 0.8 + i)) % (W * K); y = (i * 661 - now * (90 + i % 5 * 40)) % (H * K)
        im.paste((255, 176, 90), (int(x), int(y)), dot(r))

def stage(now, z=1.0, land=True, dim=0.0):
    im = sky().copy()
    if land:
        for layer, (col, base, speed) in enumerate((((84, 34, 44), 1190, 3), ((46, 20, 32), 1270, 7), ((24, 11, 19), 1360, 12))):
            c = Canvas(im, 1 + (z - 1) * (0.3 + 0.35 * layer))
            pts = [(-300, 2300)]
            for i in range(-3, 14):
                x = i * 150 + (now * speed) % 150; n = i - int(now * speed // 150)
                pts.append((x, base - ((n * 97 + layer * 41) % 190) * (1 - 0.25 * layer)))
            c.poly(pts + [(1400, 2300)], col)
    if dim: im = Image.blend(im, Image.new("RGB", im.size, INK), dim)
    return im, Canvas(im, z)

def glow(c, x, y, r, colour, strength=1.0):
    r *= c.z; px, py = c.p(x, y); size = int(r * 2 * K)
    if size < 4 or strength <= 0: return
    m = Image.radial_gradient("L").resize((size, size)).point(lambda v: int(max(0, 200 - v) * strength))
    c.im.paste(colour, (int(px - size / 2), int(py - size / 2)), m)

def head_line(c, small, big, sub=None, on=1.0):
    if on <= 0: return
    c.rect((500, 176, 580, 184), GOLD)
    c.text(540, 240, small, 46, GOLD, stroke=3)
    c.text(540, 345, big, 112 + int(60 * (1 - S(on))), IVORY, stroke=5)
    if sub: c.text(540, 455, sub, 48, (255, 122, 110), stroke=4)

# ---------------- warriors and shields ----------------
def shield(c, x, y, r, col=BRONZE, mark="L"):
    c.oval(x, y, r, fill=mix(col, INK, 0.35), outline=col, width=max(r * 0.12, 1.5))
    c.oval(x, y, r * 0.7, outline=mix(col, IVORY, 0.35), width=max(r * 0.05, 1))
    if mark == "L": c.line(((x - r * 0.36, y + r * 0.4), (x, y - r * 0.42), (x + r * 0.36, y + r * 0.4)), CRIMSON, r * 0.17)
    else: c.oval(x, y, r * 0.2, fill=col)

def helmet(c, x, y, s, col=BRONZE):
    """a drawn Corinthian-style helmet, facing the viewer"""
    crest = [(x + math.cos(a) * 250 * s, y - 60 * s + math.sin(a) * 270 * s) for a in np.linspace(math.pi * 1.08, math.pi * 1.92, 24)]
    c.poly(crest + [(x, y - 120 * s)], CRIMSON, (240, 110, 90), 4)
    c.poly([(x - 170 * s, y + 210 * s), (x - 185 * s, y - 60 * s), (x - 120 * s, y - 200 * s), (x, y - 232 * s), (x + 120 * s, y - 200 * s), (x + 185 * s, y - 60 * s), (x + 170 * s, y + 210 * s), (x + 60 * s, y + 190 * s), (x + 24 * s, y + 40 * s), (x - 24 * s, y + 40 * s), (x - 60 * s, y + 190 * s)], col, GOLD, 7)
    for side in (-1, 1): c.poly([(x + side * 28 * s, y - 60 * s), (x + side * 140 * s, y - 76 * s), (x + side * 112 * s, y - 14 * s), (x + side * 38 * s, y - 6 * s)], INK, GOLD, 4)
    c.line(((x, y - 225 * s), (x, y + 30 * s)), mix(col, IVORY, 0.45), 9)

def hoplite(c, x, y, s, col=BRONZE, mark="L", spear=0.0):
    c.line(((x + 40 * s - spear, y + 90 * s), (x + 130 * s + spear, y - 250 * s)), (120, 84, 60), 9 * s)
    c.poly([(x + 130 * s + spear, y - 290 * s), (x + 146 * s + spear, y - 244 * s), (x + 116 * s + spear, y - 244 * s)], STEEL)
    for dx in (-30, 30): c.line(((x + dx * s, y + 40 * s), (x + dx * 1.5 * s, y + 140 * s)), SHADE, 30 * s)
    c.oval(x, y - 100 * s, 44 * s, 52 * s, fill=col, outline=GOLD, width=3)
    c.rect((x - 8 * s, y - 100 * s, x + 8 * s, y - 52 * s), INK)
    c.poly([(x - 62 * s, y - 125 * s), (x - 24 * s, y - 178 * s), (x + 34 * s, y - 176 * s), (x + 66 * s, y - 118 * s), (x + 14 * s, y - 146 * s)], CRIMSON)
    shield(c, x, y, 82 * s, col, mark)

@functools.lru_cache(maxsize=64)
def mini(r, col):
    """a tiny shield, pre-drawn for the crowd of thousands"""
    size = max(r * 2, 2); im = Image.new("RGBA", (size * 4, size * 4), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.ellipse((0, 0, size * 4 - 1, size * 4 - 1), fill=col + (255,)); d.ellipse((size, size, size * 3, size * 3), fill=mix(col, INK, 0.35) + (255,))
    return im.resize((size, size), Image.LANCZOS)

COLS, STEP, TOP = 84, 10.0, 545
def army(im, z, cy, keep=1.0, core=1.0):
    """7,000 shields, one per man. The middle 300 (20 by 15) are red. z zooms in on them."""
    left = 540 - (COLS - 1) * STEP / 2; mid = TOP + 41.5 * STEP
    r = max(int(round(STEP * 0.43 * z * K)), 1); bronze, red = mini(r, BRONZE), mini(r, (226, 66, 60))
    for n in range(7000):
        row, col = divmod(n, COLS)
        px = (540 + (left + col * STEP - 540) * z) * K; py = (cy + (TOP + row * STEP - mid) * z) * K
        if not (-2 * r < px < W * K + 2 * r and 500 * K < py < 1400 * K): continue
        special = 32 <= col < 52 and 34 <= row < 49
        if not special and (n * 0.6180339) % 1 > keep: continue
        s = red if special else bronze
        im.paste(s, (int(px - r), int(py - r)), s)

# ---------------- the map of the pass ----------------
def pass_map(c, now, path=0.0, greeks=1.0):
    c.rect((90, 580, 990, 1340), (70, 52, 44), GOLD, 5, r=24)
    c.poly([(93, 583), (987, 583), (987, 800), (780, 850), (600, 872), (420, 868), (240, 900), (93, 880)], (24, 62, 110), (130, 190, 230), 4)
    for i in range(7):
        x = 150 + (i * 137 + now * 22) % 780; y = 630 + (i * 71) % 190
        c.line(((x, y), (x + 34, y - 8), (x + 68, y)), (110, 170, 215), 4)
    c.text(540, 660, "SEA", 54, IVORY, stroke=3)
    for i in range(13):
        x = 175 + i * 60; y = 1080 + (i * 53) % 90
        c.poly([(x - 80, y + 130), (x, y - 70), (x + 80, y + 130)], (48, 30, 30), (140, 100, 80), 3)
    c.text(280, 1280, "MOUNTAINS", 46, IVORY, stroke=3, fit=380)
    for row in range(5):                                        # Persians press in from the west
        for i in range(5):
            c.oval(130 + i * 36 + 8 * math.sin(now * 3 + row), 912 + row * 26, 10, fill=(190, 120, 220))
    c.text(200, 1056, "PERSIANS", 32, (220, 180, 240), stroke=3, fit=200)
    if greeks > 0:
        for row in range(int(5 * greeks + 0.5)): shield(c, 560, 908 + row * 26, 13, BRONZE, "")
        c.text(690, 960, "GREEKS", 40, GOLD, stroke=3, fit=220)
    if path > 0:
        pts = [(225, 1035), (300, 1150), (430, 1230), (600, 1235), (760, 1160), (770, 1040), (660, 965)]
        dense = []
        for a, b in zip(pts, pts[1:]): dense += [(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t) for t in np.linspace(0, 1, 12)]
        upto = dense[:max(int(len(dense) * path), 1)]
        for i in range(0, len(upto) - 2, 4): c.line(upto[i:i + 3], (255, 90, 80), 11)
        glow(c, *upto[-1], 70, (255, 90, 80), 0.8); c.oval(*upto[-1], 15, fill=(255, 130, 110), outline=IVORY, width=3)
    c.text(540, 1380, "SIMPLIFIED MAP, NOT TO SCALE", 30, GREY)

# ---------------- the shots ----------------
def shot_hook(now, k, t):
    im, c = stage(now, 1.0, land=False, dim=0.55)
    out = part(k, 0.38, 0.92); z = 4.6 ** (1 - out); cy = 1030 + (TOP + 41.5 * STEP - 1030) * out
    army(im, z, cy)
    ui = Canvas(im)
    if out < 0.35: head_line(ui, "YOU WERE TOLD", "300", "OR WAS IT?" if k > 0.25 else None)
    else: head_line(ui, "ZOOM OUT", "7,000", "ABOUT THAT MANY GREEKS", part(out, 0.35, 0.6))
    return im

def shot_year(now, k, t):
    im, c = stage(now, 1.0 + 0.08 * k)
    glow(c, 540, 900, 620, (255, 150, 80), 0.45)
    for row in range(4):                                          # an army without end, far to near
        y = 900 + row * 125; step = 74 + row * 30; k_ = 0.6 + row * 0.22
        body = mix((126, 56, 60), (34, 14, 24), row / 3); rim = mix((214, 120, 90), (255, 178, 110), row / 3)
        for i in range(-2, 20):
            x = i * step + (now * (16 + row * 11)) % step
            if x > 1150: break
            yy = y + 8 * math.sin(now * 5 + i + row)
            c.line(((x + 22 * k_, yy + 40 * k_), (x + 30 * k_, yy - 190 * k_)), body, 7 * k_)
            c.poly([(x + 31 * k_, yy - 225 * k_), (x + 43 * k_, yy - 185 * k_), (x + 18 * k_, yy - 185 * k_)], rim)
            c.poly([(x - 34 * k_, yy + 125 * k_), (x - 26 * k_, yy - 20 * k_), (x + 26 * k_, yy - 20 * k_), (x + 34 * k_, yy + 125 * k_)], body, rim, 2)
            c.oval(x, yy - 48 * k_, 24 * k_, 28 * k_, fill=body, outline=rim, width=3)
    head_line(Canvas(im), "THE YEAR", "480 BC", "XERXES MARCHES ON GREECE", part(k, 0, 0.1))
    return im

def shot_pass(now, k, t):
    im, c = stage(now, 1.0 + 0.04 * k, land=False, dim=0.35)
    pass_map(c, now, greeks=part(k, 0.3, 0.6))
    head_line(Canvas(im), "A NARROW PASS", "THERMOPYLAE", "MOUNTAINS ON ONE SIDE, SEA ON THE OTHER" if k > 0.45 else None, part(k, 0, 0.1))
    return im

def shot_guess(now, k, t):
    im, c = stage(now, 1.0 + 0.05 * k, dim=0.4)
    head_line(c, "YOUR GUESS", "HOW MANY?", "GREEKS IN THE PASS", part(k, 0, 0.1))
    for i, s in enumerate(("300", "1,000", "7,000")):
        on = part(k, 0.3 + i * 0.17, 0.42 + i * 0.17)
        if on <= 0: continue
        y = 700 + i * 220; x = 540 + (1 - on) * 700
        c.rect((x - 360, y - 85, x + 360, y + 85), SHADE, GOLD, 8, r=50)
        shield(c, x - 250, y, 58); c.text(x + 40, y, s, 96, IVORY, fit=440)
    start, gap = T_GAP.get("answer", (1e9, 1.0))
    if now >= start:
        left = max(0.0, 1 - (now - start) / gap)
        c.rect((240, 1270, 840, 1296), (70, 36, 40), r=12); c.rect((240, 1270, 240 + max(600 * left, 26), 1296), GOLD, r=12)
        c.text(540, 1352, str(max(1, math.ceil(left * 3))), 64, GOLD)
    return im

def shot_answer(now, k, t):
    im, c = stage(now, 1.0, land=False, dim=0.55)
    army(im, 1.0 + 0.06 * k, TOP + 41.5 * STEP, keep=part(k, 0.0, 0.35))
    head_line(Canvas(im), "THE ANSWER", "ABOUT 7,000", "THE RED BLOCK IS THE 300" if k > 0.5 else None, part(k, 0, 0.1))
    return im

def shot_hold(now, k, t):
    im, c = stage(now, 1.0 + 0.1 * k)
    for i in range(16):                                           # arrows
        p = (now * 0.9 + i * 0.137) % 1; x = 1150 - p * 800 - (i * 61) % 200; y = 520 + p * 520 + (i * 47) % 160
        c.line(((x, y), (x + 74, y - 46)), (30, 16, 20), 6); c.poly([(x - 10, y + 6), (x + 16, y - 2), (x + 6, y - 18)], STEEL)
    push = 22 * max(0.0, math.sin(now * 4.2)) ** 4
    close = part(k, 0.35, 0.7)
    for row, (y, s, n) in enumerate(((980, 0.8, 7), (1160, 1.05, 6))):
        gap = 200 * s - 62 * s * close
        for i in range(n): hoplite(c, 540 + (i - (n - 1) / 2) * gap - push, y, s, BRONZE, "L", spear=push)
    head_line(Canvas(im), "IN A TIGHT SPACE", "THE LINE HOLDS", "NUMBERS MEAN FAR LESS", part(k, 0, 0.1))
    return im

def shot_path(now, k, t):
    im, c = stage(now, 1.0 + 0.04 * k, land=False, dim=0.6)
    pass_map(c, now, path=part(k, 0.3, 0.92))
    head_line(Canvas(im), "THE BETRAYAL", "A HIDDEN PATH", "SHOWN BY EPHIALTES" if k > 0.25 else None, part(k, 0, 0.1))
    return im

def shot_leave(now, k, t):
    im, c = stage(now, 1.0, land=False, dim=0.6)
    gone = part(k, 0.5, 0.95); army(im, 1.0, TOP + 41.5 * STEP, keep=1 - gone * 0.84)
    ui = Canvas(im)
    left = int(round((7000 - 5600 * gone) / 100.0)) * 100
    head_line(ui, "SURROUNDED", "{:,}".format(left), "MOST ARE SENT AWAY" if k > 0.5 else "THE PATH LEADS BEHIND THEM", part(k, 0, 0.1))
    return im

def shot_seven(now, k, t):
    im, c = stage(now, 1.0 + 0.05 * k, dim=0.5)
    on = part(k, 0.3, 0.52)
    head_line(c, "THEY STAY", "300 + 700" if on > 0.5 else "300", "AND THE THESPIANS" if on > 0.5 else "SPARTANS", part(k, 0, 0.1))
    for i in range(3): shield(c, 390 + i * 150, 640, 62, BRONZE, "L")
    c.text(540, 745, "SPARTANS  300", 46, GOLD, stroke=3)
    if on > 0:
        glow(c, 540, 1040, 520, BLUE, 0.55 * on)
        for i in range(7):
            x = 390 + (i % 4) * 150 - (0 if i < 4 else -75); y = 900 + (i // 4) * 160
            if part(k, 0.3 + i * 0.05, 0.4 + i * 0.05) > 0: shield(c, x - 75 if i < 4 else x - 75, y, 68, BLUE, "")
        c.text(540, 1200, "THESPIANS  700", 64, mix(BLUE, IVORY, 0.45), stroke=4)
    c.text(540, 1310, "ONE SHIELD = 100 MEN", 32, GREY)
    return im

def shot_thebes(now, k, t):
    im, c = stage(now, 1.0 + 0.1 * k, dim=0.3)
    for i in range(5): hoplite(c, 190 + i * 175, 1180 + (i % 2) * 40, 0.95, BLUE if i % 2 else BRONZE, "" if i % 2 else "L")
    ui = Canvas(im)
    if k < 0.55: head_line(ui, "ALSO THERE", "400 THEBANS", "THEIR STORY IS DISPUTED", part(k, 0, 0.1))
    else: head_line(ui, "THE LAST STAND", "TO THE END", "SPARTANS AND THESPIANS", part(k, 0.55, 0.65))
    return im

PHOTO = {}          # filled by make.py with the museum photograph and its caption
def shot_source(now, k, t):
    im, c = stage(now, 1.0 + 0.04 * k, land=False, dim=0.5)
    head_line(c, "HOW WE KNOW", "HERODOTUS", "AND HIS NUMBERS ARE DEBATED", part(k, 0, 0.1))
    c.rect((140, 560, 940, 1290), (22, 14, 18), GOLD, 7, r=20)
    if "image" in PHOTO:
        pic = PHOTO["image"]; z = 1.0 + 0.08 * k; bw, bh = c.w(752), c.w(590)
        s = min(bw / pic.width, bh / pic.height) * z
        big = pic.resize((int(pic.width * s), int(pic.height * s)), Image.LANCZOS)
        big = big.crop((max((big.width - bw) // 2, 0), max((big.height - bh) // 2, 0), max((big.width - bw) // 2, 0) + min(bw, big.width), max((big.height - bh) // 2, 0) + min(bh, big.height)))
        px, py = c.p(540, 888); c.im.paste(big, (int(px - big.width / 2), int(py - big.height / 2)))
        c.text(540, 1218, PHOTO["title"], 34, IVORY, fit=740); c.text(540, 1262, "PHOTO: THE MET, PUBLIC DOMAIN", 28, GREY)
    else:
        helmet(c, 540, 930, 1.0); c.text(540, 1245, "ILLUSTRATION", 32, GREY)
    return im

def shot_legend(now, k, t):
    im, c = stage(now, 1.0 + 0.08 * k, dim=0.35)
    head_line(c, "HISTORY REMEMBERED", "THE 300", on=part(k, 0, 0.1))
    helmet(c, 540, 850, 0.82)
    on = part(k, 0.5, 0.7)
    if on > 0:
        glow(c, 540, 1190, 480, BLUE, 0.7 * on)
        for i in range(7): shield(c, 165 + i * 125, 1170, 54 * on, BLUE, "")
        c.text(540, 1300, "DO NOT FORGET THE 700", 62, mix(BLUE, IVORY, 0.55), stroke=4)
    return im

def shot_loop(now, k, t):
    im, c = stage(now, 1.0, land=False, dim=0.55)
    back = part(k, 0.35, 1.0)
    army(im, 4.6 ** back, TOP + 41.5 * STEP + (1030 - TOP - 41.5 * STEP) * back)
    head_line(Canvas(im), "WHAT DID YOU GUESS?", "COMMENT", "NEXT TIME, REMEMBER", part(k, 0, 0.1))
    return im
