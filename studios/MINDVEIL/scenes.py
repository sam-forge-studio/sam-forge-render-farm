"""MINDVEIL scenes. Everything is drawn here as shapes, straight at 2160x3840.
Coordinates are written for a 1080x1920 page; Canvas multiplies them, so camera moves stay sharp."""
import os, math, functools
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
W, H, K = 1080, 1920, 2
HERE = os.path.dirname(os.path.abspath(__file__))
INK = (9, 6, 18); VIOLET = (122, 76, 214); DEEP = (44, 24, 82); LAV = (190, 160, 255)
SILVER = (208, 212, 226); WHITE = (244, 242, 250); HOT = (255, 92, 138); GLASS = (178, 238, 255)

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

# ---------------- backgrounds and light ----------------
@functools.lru_cache(maxsize=None)
def sky():
    y, x = np.mgrid[0:480, 0:270] * 4.0
    a = np.array((9, 6, 18.)) + np.exp(-np.hypot((x - 540) / 1.2, y - 930) / 430)[..., None] * np.array((74, 34, 134.))
    a += np.random.default_rng(3).uniform(-1.2, 1.2, a.shape)
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).resize((W * K, H * K), Image.BICUBIC)

def glow(c, x, y, r, colour, strength=1.0):
    r *= c.z; px, py = c.p(x, y); size = int(r * 2 * K)
    if size < 4 or strength <= 0: return
    m = Image.radial_gradient("L").resize((size, size)).point(lambda v: int(max(0, 200 - v) * strength))
    c.im.paste(colour, (int(px - size / 2), int(py - size / 2)), m)

@functools.lru_cache(maxsize=None)
def bokeh(r):
    m = Image.new("L", (r * 4, r * 4), 0); ImageDraw.Draw(m).ellipse((r, r, r * 3, r * 3), fill=70)
    return m.filter(ImageFilter.GaussianBlur(r * 0.35))

def motes(im, now):
    """out-of-focus specks in front of the scene: the near layer"""
    for i in range(16):
        r = 8 + (i * 7) % 30
        x = (i * 397 + now * (30 + i % 5 * 14)) % (W * K + 200) - 100; y = 900 + (i * 661 - now * (20 + i % 3 * 18)) % 1900
        im.paste(LAV, (int(x), int(y)), bokeh(r))

def stage(now, z=1.0, road=True):
    im = sky().copy(); c = Canvas(im, z)
    for layer, (col, speed, base, gap) in enumerate((((28, 17, 56), 6, 1120, 150), ((19, 11, 40), 14, 1180, 210))):
        far = Canvas(im, 1 + (z - 1) * (0.3 + 0.3 * layer))          # parallax: far layers grow less
        for i in range(-2, 10):
            x = i * gap + (now * speed) % gap; n = int(i - (now * speed) // gap)
            h = 170 + (n * 83 + layer * 59) % 260
            far.rect((x, base - h, x + gap - 34, base + 40), col)
            for j in range((n * 7) % 4 + 1):
                far.rect((x + 22 + (j * 37) % (gap - 80), base - h + 30 + j * 46, x + 34 + (j * 37) % (gap - 80), base - h + 52 + j * 46), mix(col, LAV, 0.35))
    if road:
        c.rect((-300, 1200, 1400, 2300), (15, 10, 30)); c.line(((-300, 1200), (1400, 1200)), VIOLET, 5)
        for x in range(-1600, 2800, 300): c.line(((540 + (x - 540) * 0.45, 1202), (x, 2000)), (32, 22, 62), 3)
        glow(c, 540, 1225, 520, (70, 40, 130), 0.45)
    return im, c

# ---------------- the crash ----------------
def car(c, nose, y, face, body, crush, ghost=0.0):
    """side view; nose is the front tip, face=1 drives to the right"""
    P = lambda dx, dy: (nose - dx * face, y + dy)
    n = 46 * crush                       # how far the front folds back
    shell = [P(n, -105), P(n + 40 + 14 * crush, -128 - 34 * crush), P(120, -138 - 10 * crush), P(190, -232), P(330, -236), P(400, -148), P(452, -132), P(456, -50), P(n + 8, -46), P(n + 26 * crush, -74)]
    if ghost:
        col = mix((26, 16, 54), body, ghost); c.poly(shell, col); return
    c.poly(shell, body, WHITE, 4)
    c.poly([P(138, -142), P(196, -218), P(256, -220), P(256, -142)], (38, 30, 74), SILVER, 4)     # windows stay whole
    c.poly([P(272, -220), P(322, -222), P(376, -142), P(272, -142)], (38, 30, 74), SILVER, 4)
    for a, b in ((P(160, -156), P(200, -206)), (P(290, -156), P(312, -190))): c.line((a, b), (120, 108, 180), 5)
    c.line((P(n + 30, -96), P(440, -96)), mix(body, INK, 0.35), 6)
    c.oval(*P(440, -106), 9, 17, fill=HOT)
    if crush > 0.3:
        for dy, dx in ((-112, 70), (-86, 96), (-64, 62)):
            c.line((P(n + 4, dy), P(n + dx * 0.55, dy - 17), P(n + dx, dy + 4)), mix(body, INK, 0.6), 7)
    for wx in (112, 368):
        cx, cy = P(wx, -48)
        c.oval(cx, cy, 52, fill=INK, outline=SILVER, width=5); c.oval(cx, cy, 22, fill=SILVER)

def crash(c, t, glass=0.0):
    """t = seconds from impact (negative = still driving). glass is only ever > 0 inside a memory."""
    y = 1200; gap = max(-t, 0.0) * 620; hit = S((t + 0.01) / 0.16); recoil = 30 * S(t / 0.7)
    for face, body in ((1, (150, 112, 232)), (-1, (182, 188, 208))):
        nose = 540 - face * (gap + 0.3 * recoil - 46 * hit)
        if t < 0.12:
            for i in (3, 2, 1): car(c, nose - face * i * 46, y, face, body, 0, ghost=0.5 / i)    # motion blur
        car(c, nose, y, face, body, hit)
    if t >= 0:
        flash = max(0.0, 1 - t / 0.35)
        glow(c, 540, 1100, 120 + 340 * S(t / 0.3), (255, 214, 240), flash)
        for i in range(18):                                   # dark metal scraps only, never glass
            a = math.pi * (0.05 + 0.9 * ((i * 0.618) % 1)); v = 260 + (i * 97) % 340
            x = 540 + math.cos(a) * v * min(t, 1.1); yy = 1095 - math.sin(a) * v * min(t, 1.1) + 420 * min(t, 1.1) ** 2
            yy = min(yy, 1196); s = 7 + i % 4 * 3
            c.poly([(x - s, yy), (x + s, yy - s * 0.5), (x + s * 0.3, yy + s * 0.6)], (92, 74, 140))
        for i in range(7):                                    # smoke
            r = (24 + i * 6) * S(t / 0.9); x = 540 + (i - 3) * 34; yy = 1040 - S(t / 2.5) * (60 + i * 17)
            glow(c, x, yy, r * 2.1, (130, 112, 170), 0.3)
    if glass > 0:
        for i in range(34):
            x = 540 + ((i * 151) % 420 - 210) * S(glass * 1.4); yy = 1192 - (i * 67) % 46 - (1 - S(glass)) * (90 + i % 7 * 30)
            s = (10 + i % 5 * 5) * S(glass * 2 - i / 40)
            if s > 1: c.poly([(x, yy - s * 1.5), (x + s, yy + s * 0.4), (x - s * 0.7, yy + s * 0.2)], GLASS, WHITE, 2)
        glow(c, 540, 1170, 280, GLASS, 0.3 * glass)

# ---------------- people, head, bubbles ----------------
HEAD_PTS = [(-150, 330), (-135, 190), (-215, 110), (-250, -20), (-232, -150), (-150, -250), (-20, -295), (110, -270), (200, -185), (222, -85),
            (214, -40), (268, 55), (222, 76), (226, 116), (205, 130), (217, 158), (196, 190), (188, 232), (120, 248), (65, 240), (70, 330)]

def smooth(pts, n=8):
    out = []
    for i in range(len(pts)):
        a, b, c_, d = (pts[(i + j - 1) % len(pts)] for j in range(4))
        for s in range(n):
            t = s / n
            out.append(tuple(0.5 * (2 * b[j] + (c_[j] - a[j]) * t + (2 * a[j] - 5 * b[j] + 4 * c_[j] - d[j]) * t * t + (3 * b[j] - a[j] - 3 * c_[j] + d[j]) * t ** 3) for j in (0, 1)))
    return out
HEAD = smooth(HEAD_PTS)

def head_shape(c, x, y, s, pulse=0.0):
    glow(c, x, y - 30, 430 * s, VIOLET, 0.5 + 0.3 * pulse)
    pts = [(x + a * s, y + b * s) for a, b in HEAD]
    c.poly(pts, (24, 13, 50), LAV, 8)

def memory(c, x, y, r, t, glass, warp=0.0):
    """a round window into the remembered crash"""
    big = sky().copy(); m = Canvas(big); m.rect((-200, 1200, 1300, 2200), (15, 10, 30)); m.line(((-200, 1200), (1300, 1200)), VIOLET, 6)
    crash(m, t, glass)
    side = int(2 * r * c.z * K)
    tile = big.crop((60 * K, 620 * K, 1020 * K, 1580 * K)).resize((side, side), Image.LANCZOS)
    if warp > 0:
        a = np.asarray(tile); rows = (np.sin(np.arange(side) / 21 + warp * 25) * warp * 14).astype(int)
        cols = (np.arange(side)[None, :] - rows[:, None]) % side
        tile = Image.fromarray(a[np.arange(side)[:, None], cols])
    mask = Image.new("L", (side, side), 0); ImageDraw.Draw(mask).ellipse((0, 0, side - 1, side - 1), fill=255)
    px, py = c.p(x, y); c.im.paste(tile, (int(px - side / 2), int(py - side / 2)), mask)
    c.oval(x, y, r, outline=SILVER, width=7)

def person(c, x, feet, s, now, face=1, rim=LAV, lean=0.0, arm=0.0):
    bob = math.sin(now * 2.2 + x) * 4
    P = lambda dx, dy: (x + (dx + lean * -dy / 400) * s * face, feet + dy * s - (bob if dy < -200 else 0))
    c.oval(x, feet, 120 * s, 16 * s, fill=(5, 3, 10))
    for dx in (-38, 38):
        for col, w in ((rim, 52), ((20, 12, 40), 40)): c.line((P(dx * 0.6, -210), P(dx, -108), P(dx * 1.05, -10)), col, w * s)
    c.poly(smooth([P(-70, -410), P(0, -432), P(70, -410), P(100, -250), P(88, -170), P(-88, -170), P(-100, -250)], 6), (20, 12, 40), rim, 6)
    hand = P(120 + 40 * arm, -230 - 130 * arm)
    for col, w in ((rim, 42), ((20, 12, 40), 30)): c.line((P(52, -380), P(112, -292), hand), col, w * s)
    c.oval(*P(8, -500), 66 * s, 74 * s, fill=(20, 12, 40), outline=rim, width=6)

def bubble(c, x, y, w, lines, on, tail=-1, hot=(), size=56, fill=SILVER):
    if on <= 0: return
    y += (1 - S(on)) * 70; h = len(lines) * size * 1.3 + 56
    c.rect((x - w / 2, y - h / 2, x + w / 2, y + h / 2), fill, r=36)
    c.poly([(x + tail * w * 0.22 - 34, y + h / 2 - 2), (x + tail * w * 0.22 + 34, y + h / 2 - 2), (x + tail * w * 0.34, y + h / 2 + 68)], fill)
    for i, s in enumerate(lines):
        yy = y - h / 2 + 28 + size * 1.3 * (i + 0.5)
        c.text(x, yy, s, size, (196, 30, 92) if i in hot else INK, fit=w - 50)

# ---------------- the shots: f(now, k, t) with k = 0..1 through the shot, t = seconds into it ----------------
def head_line(c, small, big, sub=None, on=1.0):
    if on <= 0: return
    c.rect((500, 176, 580, 184), HOT)
    c.text(540, 240, small, 46, LAV)
    c.text(540, 345, big, 112 + int(60 * (1 - S(on))), stroke=3)
    if sub: c.text(540, 455, sub, 50, HOT)

def shot_hook(now, k, t):
    it = 0.02 + min(t, 0.5) * 0.3 + max(t - 0.5, 0) * 0.75          # opens mid-impact in slow motion
    im, c = stage(now, 1.16 - 0.14 * S(k * 2) + 0.05 * k)
    shake = 16 * max(0, 1 - t / 0.5); c.cx += shake * math.sin(t * 90); c.cy += shake * math.cos(t * 70)
    crash(c, it)
    head_line(Canvas(im), "YOUR MEMORY", "CAN BE EDITED", "WATCH CLOSELY")
    return im

def shot_trap(now, k, t):
    im, c = stage(now, 1.04 + 0.08 * k); crash(c, 2.0); ui = Canvas(im)
    head_line(ui, "ONE QUESTION", "HOW FAST?", on=part(k, 0, 0.12))
    on = part(k, 0.08, 0.2)
    bubble(ui, 540, 700, 940, ["HOW FAST WERE THEY", "GOING WHEN THEY", "SMASHED?"], on, -1, hot=(2,), size=64)
    return im

def shot_ask(now, k, t):
    im, c = stage(now, 1.0 + 0.05 * k, road=False)
    head_line(c, "BE HONEST", "BROKEN GLASS?", "DID YOU SEE IT?", part(k, 0, 0.14))
    for i, (s, col) in enumerate((("YES", HOT), ("NO", VIOLET))):
        y = 760 + i * 250; grow = 1 + 0.03 * math.sin(now * 8 + i * 3)
        c.rect((540 - 300 * grow, y - 88 * grow, 540 + 300 * grow, y + 88 * grow), (24, 13, 50), col, 10, r=60)
        c.text(540, y, s, 110)
    if T_GAP[0] <= now:
        left = max(0.0, 1 - (now - T_GAP[0]) / T_GAP[1])
        c.rect((240, 1180, 840, 1206), DEEP, r=12); c.rect((240, 1180, 240 + max(600 * left, 26), 1206), LAV, r=12)
        c.text(540, 1270, str(max(1, math.ceil(left * 3))), 90, LAV)
    return im

def shot_rewind(now, k, t):
    if k < 0.3:                                                   # run the crash backwards
        it = 1.6 - 2.3 * S(k / 0.3)
        im, c = stage(now, 1.05); crash(c, it); ui = Canvas(im)
        for i in range(9):
            y = (now * 900 + i * 213) % 1920; ui.line(((0, y), (1080, y)), (110, 90, 170), 3)
        head_line(ui, "<<  REWIND", "LOOK AGAIN")
        return im
    it = -0.7 + (k - 0.3) / 0.7 * 2.6                             # the same crash again, unchanged
    z = 1.0 + 0.3 * part(k, 0.55, 0.8)
    im, c = stage(now, z); c.cy = 1120; crash(c, it); ui = Canvas(im)
    head_line(ui, "THE SAME CRASH", "NO GLASS", "NOT ONE PIECE", part(k, 0.55, 0.66))
    return im

def shot_rewrite(now, k, t):
    im, c = stage(now, 1.0 + 0.09 * k, road=False); c.cy = 860
    beat = max(0.0, math.sin(now * 7.2)) ** 8
    head_shape(c, 520, 900, 1.28, beat)
    glass = part(k, 0.52, 0.95)
    memory(c, 505, 815, 228, 1.6, glass, warp=max(0.0, 1 - abs(k - 0.45) / 0.18))
    fly = part(k, 0.06, 0.42)
    if fly < 1:
        x = 1180 + (505 - 1180) * fly; y = 520 + (815 - 520) * fly - 130 * math.sin(math.pi * fly)
        for i in (3, 2, 1): c.text(x + i * 46 * (1 - fly), y - i * 10, "SMASHED", 92 - 40 * fly, mix(DEEP, HOT, 0.6 / i))
        c.text(x, y, "SMASHED", 92 - 40 * fly, HOT, stroke=4)
    head_line(Canvas(im), "ONE WORD GETS IN", "SMASHED", "THE MEMORY CHANGES" if k > 0.55 else None, part(k, 0, 0.1))
    return im

def shot_study(now, k, t):
    im, c = stage(now, 1.0 + 0.06 * k, road=False)
    head_line(c, "THE EXPERIMENT", "1974", "LOFTUS AND PALMER", part(k, 0, 0.1))
    c.rect((150, 560, 930, 1030), (30, 18, 62), SILVER, 10, r=24)
    inner = sky().copy(); m = Canvas(inner); m.rect((-200, 1200, 1300, 2200), (15, 10, 30)); crash(m, ((t * 0.5) % 2.2) - 0.7)
    tile = inner.crop((0, 700 * K, 1080 * K, 1310 * K)).resize((c.w(760), c.w(430)), Image.LANCZOS)
    im.paste(tile, tuple(int(v) for v in c.p(160, 580)))
    for row in range(2):
        for i in range(6 - row):
            x = 190 + i * 140 + row * 70; y = 1150 + row * 130; on = part(k, 0.15 + i * 0.03, 0.3 + i * 0.03)
            if on > 0:
                c.oval(x, y - 34, 30 * on, 34 * on, fill=(20, 12, 40), outline=LAV, width=5)
                c.rect((x - 46 * on, y + 4, x + 46 * on, y + 74), (20, 12, 40), LAV, 5, r=28)
    if k > 0.72: bubble(Canvas(im), 540, 640, 520, ["HOW FAST?"], part(k, 0.72, 0.84), 1, size=62)
    return im

def shot_numbers(now, k, t):
    im, c = stage(now, 1.0 + 0.05 * k, road=False)
    head_line(c, "ONE WEEK LATER", "WHO SAW GLASS?", "THERE WAS NONE" if k > 0.82 else None, part(k, 0, 0.1))
    for row, (word, count, col, a, b) in enumerate((("SMASHED", 16, HOT, 0.2, 0.52), ("HIT", 7, LAV, 0.62, 0.8))):
        top = 540 + row * 400
        shown = int(round(count * part(k, a, b)))
        c.text(330, top, '"%s"' % word, 66, col, fit=500)
        c.text(815, top, "%d / 50" % shown if k >= a else "? / 50", 72, WHITE, fit=360)
        for i in range(50):
            x = 135 + (i % 10) * 90; y = top + 85 + (i // 10) * 52
            lit = i < shown
            if lit: glow(c, x, y, 40, col, 0.6)
            c.oval(x, y, 19, fill=col if lit else (58, 42, 104))
    return im

def shot_real(now, k, t):
    im, c = stage(now, 1.02 + 0.1 * k, road=False); c.cy = 1000
    c.rect((-300, 1330, 1400, 2300), (15, 10, 30)); c.line(((-300, 1330), (1400, 1330)), VIOLET, 5)
    glow(c, 270, 1050, 380, (150, 40, 100), 0.5 * part(k, 0.2, 0.4))
    person(c, 260, 1330, 1.12, now, 1, HOT, lean=40 * part(k, 0.15, 0.35), arm=part(k, 0.15, 0.35))
    person(c, 830, 1330, 1.05, now, -1, LAV, lean=-30 * part(k, 0.6, 0.8))
    ui = Canvas(im)
    bubble(ui, 430, 600, 760, ["WHY WERE YOU", "YELLING AT ME?"], part(k, 0.14, 0.26), -1, hot=(1,), size=62)
    head_line(ui, "IN REAL LIFE", "THE TRAP", on=part(k, 0, 0.1))
    if k > 0.66:
        c.rect((650, 640 + 120, 1010, 640 + 260), (24, 13, 50), LAV, 6, r=30); c.text(830, 830, "DID I YELL?", 48, fit=320)
    return im

def shot_repeat(now, k, t):
    im, c = stage(now, 1.0 + 0.14 * k, road=False); c.cy = 900
    head_shape(c, 520, 900, 1.15, max(0.0, math.sin(now * 7.2)) ** 8)
    c.text(505, 820, "I YELLED" if k > 0.55 else "I SPOKE", 84, HOT if k > 0.55 else WHITE, fit=420)
    for i in range(7):
        p = (t * 0.55 + i / 7) % 1.0
        side = -1 if i % 2 else 1; x = 540 + side * (620 - 420 * p); y = 560 + (i * 131) % 700
        if p < 0.85: c.text(x, y, "YOU YELLED", 56 - 26 * p, mix(HOT, DEEP, p))
    head_line(Canvas(im), "AGAIN AND AGAIN", "THEIR VERSION", "STARTS TO FEEL LIKE YOURS" if k > 0.5 else None, part(k, 0, 0.1))
    return im

def shot_defense(now, k, t):
    im, c = stage(now, 1.0 + 0.05 * k, road=False)
    head_line(c, "PROTECT IT", "YOUR DEFENSE", on=part(k, 0, 0.08))
    up = part(k, 0.02, 0.12); y0 = 710 + (1 - up) * 900
    c.rect((170, y0, 910, y0 + 640), (232, 228, 244), LAV, 8, r=30)
    for x in range(230, 900, 82): c.oval(x, y0, 13, fill=INK, outline=SILVER, width=4)
    c.text(540, y0 + 90, "WHAT HAPPENED", 56, DEEP)
    for i, s in enumerate(("WHAT I SAW", "WHAT I SAID", "WHEN IT HAPPENED")):
        y = y0 + 210 + i * 140; on = part(k, 0.12 + i * 0.09, 0.22 + i * 0.09)
        c.rect((220, y - 36, 292, y + 36), None, VIOLET, 8, r=14)
        if on > 0:
            c.line(((232, y), (252, y + 22), (252 + 58 * on, y + 22 - 66 * on)), HOT, 12)
            c.text(580, y, s, 46, INK, fit=540)
    if k > 0.62:
        bubble(Canvas(im), 540, 566, 900, ["THAT IS NOT HOW", "I REMEMBER IT."], part(k, 0.62, 0.72), 1, size=68, fill=(255, 255, 255))
    return im

def shot_loop(now, k, t):
    im, c = stage(now, 1.0 + 0.16 * S(k))
    crash(c, 2.0 - 2.72 * part(k, 0.45, 1.0))                     # winds back to just before impact
    head_line(Canvas(im), "STILL SURE?", "GO BACK", "AND LOOK", part(k, 0, 0.12))
    return im

T_GAP = [1e9, 1.0]
