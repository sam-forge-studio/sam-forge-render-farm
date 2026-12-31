"""ENIGMORA scenes. Everything is drawn here as shapes, straight at 2160x3840.
Coordinates are written for a 1080x1920 page; Canvas multiplies them, so camera moves stay sharp."""
import os, math, functools
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
W, H, K = 1080, 1920, 2
HERE = os.path.dirname(os.path.abspath(__file__))
INK = (2, 6, 14); CYAN = (64, 214, 255); PALE = (200, 236, 255); WHITE = (244, 248, 252); GREY = (110, 142, 166)
GREEN = (46, 242, 154); NAVY = (6, 24, 48); ICE = (206, 236, 250); DEEP = (3, 14, 30)
AUDIO = {}          # name -> (samples, rate): the real NOAA recordings, filled by make.py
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


# ---------------- ocean, light, sound ----------------
@functools.lru_cache(maxsize=None)
def sea():
    t = np.linspace(0, 1, 480)[:, None, None]
    a = np.array((9, 56, 94.)) * (1 - t) ** 1.4 + np.array((1, 4, 11.)) * (1 - (1 - t) ** 1.4)
    a = np.repeat(a, 270, 1) + np.random.default_rng(5).uniform(-1.2, 1.2, (480, 270, 3))
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).resize((W * K, H * K), Image.BICUBIC)

@functools.lru_cache(maxsize=None)
def dot(r, blur):
    m = Image.new("L", (r * 4, r * 4), 0); ImageDraw.Draw(m).ellipse((r, r, r * 3, r * 3), fill=110)
    return m.filter(ImageFilter.GaussianBlur(r * blur))

def snow(im, now, n, r0, spread, speed, blur):
    for i in range(n):
        r = r0 + (i * 7) % spread
        x = (i * 397 + 60 * math.sin(now * 0.4 + i)) % (W * K + 100) - 50
        y = (i * 661 - now * (speed + i % 5 * 9)) % (H * K + 100) - 50
        im.paste((130, 205, 232), (int(x), int(y)), dot(r, blur))

def motes(im, now): snow(im, now, 14, 10, 24, 80, 0.4)

def stage(now, z=1.0, rays=True):
    im = sea().copy()
    if rays:
        m = Image.new("L", (270, 480), 0); d = ImageDraw.Draw(m)
        for i in range(5):
            x = 30 + i * 55 + 14 * math.sin(now * 0.5 + i * 1.7)
            d.polygon([(x, -10), (x + 16, -10), (x - 30, 330), (x - 70, 330)], fill=40)
        im.paste((70, 180, 220), (0, 0), m.filter(ImageFilter.GaussianBlur(5)).resize((W * K, H * K), Image.BILINEAR))
    snow(im, now, 90, 3, 5, 26, 0.25)
    return im, Canvas(im, z)

def glow(c, x, y, r, colour, strength=1.0):
    r *= c.z; px, py = c.p(x, y); size = int(r * 2 * K)
    if size < 4 or strength <= 0: return
    m = Image.radial_gradient("L").resize((size, size)).point(lambda v: int(max(0, 200 - v) * strength))
    c.im.paste(colour, (int(px - size / 2), int(py - size / 2)), m)

def sonar(c, x, y, now, reach=620, col=CYAN, count=4):
    for i in range(count):
        p = (now * 0.45 + i / count) % 1
        c.oval(x, y, 20 + reach * p, outline=mix(col, DEEP, p), width=6 * (1 - p) + 1)

def level(name, at):
    """loudness 0..1 of a real recording at a moment"""
    if name not in AUDIO: return 0.0
    a, sr = AUDIO[name]; i = int(at * sr)
    if not 0 <= i < len(a): return 0.0
    return float(min(1.0, np.abs(a[i:i + sr // 20]).mean() * 3.5))

def ripple(c, y, now, amp, col=CYAN, width=8):
    pts = []
    for x in range(60, 1021, 8):
        e = math.sin(math.pi * (x - 60) / 960)
        pts.append((x, y + amp * e * (math.sin(x * 0.047 + now * 9) * 0.65 + math.sin(x * 0.113 - now * 13) * 0.35)))
    c.line(pts, col, width)

@functools.lru_cache(maxsize=None)
def spectrogram(name):
    """the picture of the sound, computed from the recording itself"""
    a, sr = AUDIO[name]; n = 1024; hop = max((len(a) - n) // 700, 1); win = np.hanning(n)
    cols = [np.abs(np.fft.rfft(a[i:i + n] * win)) for i in range(0, max(len(a) - n, 1), hop) if len(a[i:i + n]) == n]
    s = np.log10(np.array(cols).T + 1e-4)
    top = 8                                                   # show the band that holds the energy
    energy = np.cumsum((10 ** s).sum(1)); top = max(int(np.searchsorted(energy, energy[-1] * 0.985)), 60)
    s = s[:top][::-1]; lo, hi = np.percentile(s, 35), np.percentile(s, 99.5)
    v = np.clip((s - lo) / max(hi - lo, 1e-6), 0, 1)
    stops = np.array([(2, 10, 24), (14, 60, 120), (40, 170, 220), (46, 242, 154), (244, 252, 255)], float)
    f = v * 4; i = np.minimum(f.astype(int), 3); f = (f - i)[..., None]
    return Image.fromarray((stops[i] * (1 - f) + stops[i + 1] * f).astype(np.uint8))

def sound_picture(c, box, name, played, label):
    x0, y0, x1, y1 = box; c.rect((x0 - 14, y0 - 14, x1 + 14, y1 + 14), (2, 10, 24), CYAN, 5, r=22)
    if name in AUDIO and played > 0:
        src = spectrogram(name); full = (c.w(x1 - x0), c.w(y1 - y0))
        cut = max(int(full[0] * min(played, 1.0)), 1)
        tile = src.resize(full, Image.BICUBIC).crop((0, 0, cut, full[1]))
        c.im.paste(tile, tuple(int(v) for v in c.p(x0, y0)))
        x = x0 + (x1 - x0) * min(played, 1.0); c.line(((x, y0 - 6), (x, y1 + 6)), WHITE, 5)
    c.text((x0 + x1) / 2, y1 + 56, label, 36, PALE, fit=x1 - x0)

def played(name, now):
    start, length = T_GAP.get(name, (1e9, 1.0))
    return (now - start) / length

# ---------------- creatures and ice ----------------
def leviathan(c, x, y, s, eye, fade=1.0):
    """a shadow that is only ever a guess"""
    col = mix((8, 40, 70), (0, 3, 9), fade)
    P = lambda pts: c.poly([(x + a * s, y + b * s) for a, b in pts], col, mix(col, CYAN, 0.25 * fade), 4)
    P([(-60, -175), (90, -330), (150, -130)]); P([(-80, 140), (10, 340), (120, 140)])
    P([(-430, 0), (-330, -130), (-120, -190), (130, -150), (380, -60), (600, -20), (720, -130), (690, 0), (740, 150), (590, 50), (330, 90), (80, 170), (-200, 170), (-360, 90)])
    if eye > 0.02:
        ex, ey = x - 280 * s, y - 40 * s
        glow(c, ex, ey, 90 * s, (80, 220, 255), 0.9 * eye)
        c.oval(ex, ey, 24 * s, max(14 * s * eye, 1), fill=(200, 250, 255)); c.oval(ex, ey, 5 * s, max(12 * s * eye, 1), fill=INK)

def whale(c, x, y, s):
    P = lambda pts: c.poly([(x + a * s, y + b * s) for a, b in pts], (60, 118, 160), PALE, 4)
    P([(-205, 4), (-196, -34), (-150, -58), (-60, -66), (40, -52), (120, -24), (185, -12), (215, -30), (262, -58), (246, -10), (222, 0), (246, 12), (262, 56), (215, 28), (185, 14), (80, 40), (-40, 58), (-140, 50), (-190, 30)])
    P([(-60, 30), (10, 98), (10, 40)])
    c.line([(x - 202 * s, y + 12 * s), (x - 130 * s, y + 24 * s), (x - 60 * s, y + 16 * s)], PALE, 3)
    for dx in (-24, 0, 24): c.line([(x - 105 * s, y - 66 * s), (x + (-105 + dx) * s, y - 116 * s)], PALE, 4)
    c.oval(x - 130 * s, y - 8 * s, 9 * s, fill=INK)

def berg(c, x, y, s, crack=0.0, apart=0.0):
    for side, pts in ((-1, [(-330, 0), (-260, -150), (-150, -120), (-70, -260), (10, -190), (-20, 0), (20, 150), (-60, 320), (-190, 250), (-280, 140)]),
                      (1, [(10, -190), (90, -230), (190, -110), (320, -90), (340, 0), (270, 170), (130, 260), (20, 150), (-20, 0)])):
        dx = side * apart * 70
        c.poly([(x + (a * s) + dx, y + b * s) for a, b in pts], mix(ICE, (60, 130, 180), 0.25), WHITE, 6)
    c.rect((x - 420 * s, y - 3, x + 420 * s, y + 3), CYAN)
    if crack > 0:
        pts = [(10, -190), (-16, -90), (22, -10), (-20, 60), (20, 150), (-14, 240)]
        c.line([(x + a * s, y + b * s) for a, b in pts[:max(2, int(crack * len(pts)) + 1)]], INK, 10)

# ---------------- map of the eastern Pacific (simplified) ----------------
def geo(lon, lat): return 130 + (lon + 150) / 110 * 820, 640 + (18 - lat) / 92 * 660
SENSORS = [(-125, 9), (-97, 8), (-112, -2), (-126, -13), (-96, -18)]   # spread only to illustrate
SOUTH_AMERICA = [(-77, 8), (-80, 1), (-81, -6), (-76, -14), (-70, -18), (-71, -30), (-74, -42), (-75, -52), (-68, -55), (-62, -40), (-48, -28), (-40, -12), (-40, 8)]
ANTARCTICA = [(-150, -74), (-135, -73), (-110, -72), (-90, -71), (-76, -70), (-68, -66), (-58, -63), (-60, -67), (-62, -74), (-40, -74)]

def ocean_map(c, now):
    c.rect((110, 600, 970, 1330), (3, 20, 42), CYAN, 4, r=24)
    for lon in range(-140, -40, 20): c.line((geo(lon, 16), geo(lon, -72)), (14, 52, 84), 2)
    for lat in range(0, -80, -20):
        c.line((geo(-148, lat), geo(-42, lat)), (14, 52, 84), 2)
        c.text(geo(-143, lat)[0], geo(-143, lat)[1] - 18, "%d\u00b0S" % -lat if lat else "0\u00b0", 24, GREY)
    c.poly([geo(*p) for p in SOUTH_AMERICA], (24, 62, 70), GREEN, 3)
    c.poly([geo(*p) for p in ANTARCTICA], mix(ICE, NAVY, 0.45), WHITE, 3)
    c.text(*geo(-112, -63), "ANTARCTICA", 34, PALE)

def shot_hook(now, k, t):
    im, c = stage(now, 1.0 + 0.1 * k)
    amp = level("bloop", now)
    leviathan(c, 930 - 150 * k, 1180, 0.92, S((t - 1.6) / 0.7))
    sonar(c, 540, 850, now, 560 + 260 * amp)
    ripple(c, 850, now, 50 + 200 * amp)
    ui = Canvas(im)
    if t < 2.2:
        c2 = 1 + 0.05 * math.sin(t * 10)
        ui.rect((540 - 340 * c2, 1210, 540 + 340 * c2, 1320), (2, 12, 26), GREEN, 6, r=55); ui.text(540, 1265, "TURN SOUND UP", 56, GREEN, fit=600)
    ui.text(540, 300, "SOMETHING", 110, stroke=4); ui.text(540, 435, "ROARED", 160, CYAN, stroke=5)
    if t > 1.8: ui.text(540, 570, "LOUDER THAN ANY WHALE", 56, PALE, stroke=3)
    return im

def head_line(c, small, big, sub=None, on=1.0):
    if on <= 0: return
    c.rect((500, 176, 580, 184), GREEN)
    c.text(540, 240, small, 46, PALE)
    c.text(540, 345, big, 112 + int(60 * (1 - S(on))), stroke=4)
    if sub: c.text(540, 455, sub, 50, CYAN, stroke=3)

def shot_year(now, k, t):
    im, c = stage(now, 1.0 + 0.06 * k)
    c.poly([(-300, 1330), (120, 1240), (300, 1300), (520, 1180), (720, 1290), (930, 1230), (1400, 1320), (1400, 2300), (-300, 2300)], (2, 10, 22), (20, 70, 100), 5)
    x = 540 + 14 * math.sin(now * 0.9); y = 830 + 10 * math.sin(now * 1.3)
    c.line(((540, 1185), (x, y + 120)), GREY, 6)
    sonar(c, x, y, now, 520, count=5)
    c.rect((x - 62, y - 130, x + 62, y + 130), (24, 60, 92), PALE, 6, r=60)
    for i in range(4): c.line(((x - 40, y - 70 + i * 42), (x + 40, y - 70 + i * 42)), CYAN, 7)
    c.oval(x, y - 200, 46, fill=(30, 90, 120), outline=CYAN, width=5)
    head_line(Canvas(im), "PACIFIC OCEAN", "1997", "LISTENING FOR VOLCANOES", part(k, 0, 0.12))
    return im

def shot_rise(now, k, t):
    im, c = stage(now, 1.0 + 0.14 * k, rays=False)
    p = played("nick", now); amp = level("bloop", p * T_GAP.get("nick", (0, 1))[1])
    sonar(c, 540, 870, now * 2, 380 + 420 * amp, count=5)
    glow(c, 540, 870, 260 + 300 * amp, (40, 160, 220), 0.5)
    ripple(c, 870, now, 26 + 180 * amp, width=10)
    ui = Canvas(im)
    head_line(ui, "THE REAL RECORDING", "LISTEN" if p >= 0 else "THEN THIS", "SPED UP 16 TIMES" if p >= 0 else None, 1.0)
    if p >= 0: sound_picture(ui, (130, 1090, 950, 1300), "bloop", p, "NOAA PMEL RECORDING")
    return im

def shot_nick(now, k, t):
    im, c = stage(now, 1.0 + 0.05 * k)
    ui = Canvas(im)
    head_line(ui, "SCIENTISTS CALLED IT", "THE BLOOP", "SPED UP 16 TIMES", part(k, 0, 0.12))
    sound_picture(ui, (130, 700, 950, 1180), "bloop", 1.0, "THE SOUND PICTURE, FROM NOAA'S FILE")
    return im

def shot_map(now, k, t):
    im, c = stage(now, 1.0 + 0.05 * k, rays=False); c.cy = 1000
    ocean_map(c, now)
    on = part(k, 0.12, 0.45)
    for i, s in enumerate(SENSORS):
        if on > i / len(SENSORS):
            x, y = geo(*s); sonar(c, x, y, now + i * 0.2, 110, GREEN, 2); c.oval(x, y, 13, fill=GREEN, outline=WHITE, width=3)
    c.text(400, 1090, "SENSOR SPOTS", 30, GREY, fit=380); c.text(400, 1132, "ARE ILLUSTRATIVE", 30, GREY, fit=380)
    head_line(Canvas(im), "PICKED UP BY SENSORS", "3,000+ KM", "APART", part(k, 0.4, 0.52))
    if k <= 0.4: head_line(Canvas(im), "UNDERWATER SENSORS", "WHO HEARD IT?")
    return im

def shot_guess(now, k, t):
    im, c = stage(now, 1.0 + 0.04 * k)
    head_line(c, "WHAT MADE IT?", "YOUR GUESS", on=part(k, 0, 0.1))
    for i, (name, col) in enumerate((("WHALE", CYAN), ("MONSTER", GREEN), ("ICE", ICE))):
        on = part(k, 0.16 + i * 0.18, 0.28 + i * 0.18)
        if on <= 0: continue
        y = 640 + i * 250; x = 540 + (1 - on) * 700
        c.rect((x - 420, y - 100, x + 420, y + 100), (3, 18, 38), col, 8, r=50)
        c.text(x - 150, y, name, 80, col, fit=420)
        if i == 0: whale(c, x + 230, y, 0.62)
        elif i == 1: leviathan(c, x + 200, y + 6, 0.24, 1.0, 0.2)
        else: berg(c, x + 230, y - 6, 0.27)
    start, gap = T_GAP.get("monster", (1e9, 1.0))
    if now >= start:
        left = max(0.0, 1 - (now - start) / gap)
        c.rect((240, 1310, 840, 1334), (8, 40, 70), r=12); c.rect((240, 1310, 240 + max(600 * left, 26), 1334), GREEN, r=12)
        c.text(540, 1385, str(max(1, math.ceil(left * 3))), 64, GREEN)
    return im

def shot_monster(now, k, t):
    im, c = stage(now, 1.0 + 0.1 * k)
    glow(c, 560, 930, 520, (30, 110, 160), 0.6)
    leviathan(c, 660 - 120 * k, 960, 0.5 + 0.42 * S(k), S(k * 2.5 - 0.4))
    whale(c, 250 + 40 * k, 1270, 0.55)
    c.text(250 + 40 * k, 1345, "BLUE WHALE", 36, PALE)
    head_line(Canvas(im), "PEOPLE IMAGINED", "A LEVIATHAN", "ONLY A GUESS", part(k, 0, 0.12))
    return im

def shot_south(now, k, t):
    im, c = stage(now, 1.0 + 0.15 * S(k), rays=False); c.cy = 960 + 330 * S(k)
    ocean_map(c, now)
    path = [(-102, -8), (-98, -25), (-92, -40), (-80, -52), (-60, -60), (-42, -57)]
    n = part(k, 0.1, 0.8) * (len(path) - 1)
    pts = [geo(*p) for p in path[:int(n) + 1]]
    if int(n) < len(path) - 1:
        a, b = geo(*path[int(n)]), geo(*path[int(n) + 1]); f = n - int(n); pts.append((a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f))
    if len(pts) > 1: c.line(pts, GREEN, 7)
    sonar(c, *pts[-1], now, 90, GREEN, 3); c.oval(*pts[-1], 12, fill=WHITE)
    head_line(Canvas(im), "THE SEARCH", "GO SOUTH", "TOWARD ANTARCTICA", part(k, 0, 0.12))
    return im

def shot_ice(now, k, t):
    im, c = stage(now, 1.0 + 0.12 * k)
    p = played("match", now); amp = level("ice", p * T_GAP.get("match", (0, 1))[1])
    shake = 9 * amp; c.cx += shake * math.sin(now * 70)
    berg(c, 540, 800, 0.95, crack=part(k, 0.35, 1.0))
    sonar(c, 540, 960, now * 1.5, 300 + 360 * amp, ICE, 4)
    ui = Canvas(im)
    head_line(ui, "ANOTHER REAL RECORDING", "THIS IS ICE", "SPED UP 3 TIMES", part(k, 0, 0.1))
    if p >= 0: sound_picture(ui, (130, 1160, 950, 1300), "ice", p, "NOAA PMEL: ICEBERG TREMOR")
    return im

def shot_match(now, k, t):
    im, c = stage(now, 1.0 + 0.04 * k, rays=False)
    head_line(c, "THE MATCH", "ICEQUAKES", "SCOTIA SEA, 2008", part(k, 0, 0.1))
    sound_picture(c, (130, 600, 950, 900), "bloop", 1.0, "THE BLOOP")
    c.text(540, 1035, "\u2248", 110, GREEN)
    y = 1180; on = part(k, 0.35, 0.55)
    if on > 0:
        berg(c, 340, y, 0.4 * on, crack=1.0, apart=part(k, 0.6, 1.0))
        c.text(730, y - 40, "BREAKING", 56, ICE, fit=380); c.text(730, y + 35, "ICEBERG A53A", 48, ICE, fit=380)
    c.text(540, 1370, "VERY SIMILAR SOUND PICTURES", 40, GREEN)
    return im

def shot_reveal(now, k, t):
    im, c = stage(now, 1.0 + 0.08 * k)
    gone = part(k, 0.05, 0.55)
    if gone < 1:
        leviathan(c, 560, 920, 0.85, 1 - gone, 1 - gone)
        for i in range(46):                    # the shadow breaks into ice
            a = i * 2.4; r = 70 + (i * 61) % 420
            x = 540 + math.cos(a) * r * (0.6 + gone); y = 920 + math.sin(a) * r * 0.5 * (0.6 + gone); s = 30 * gone * (1 - gone) * 2
            if s > 2: c.poly([(x, y - s), (x + s * 0.8, y + s * 0.6), (x - s * 0.7, y + s * 0.4)], ICE)
    if gone > 0.45: berg(c, 540, 930, 1.05 * S((gone - 0.45) / 0.55), crack=1.0, apart=part(k, 0.6, 1.0) * 0.6)
    head_line(Canvas(im), "NO CREATURE", "IT WAS ICE", "AN ICEQUAKE" if k > 0.6 else None, part(k, 0.4, 0.55))
    return im

def shot_loop(now, k, t):
    im, c = stage(now, 1.0 + 0.12 * S(k))
    back = part(k, 0.5, 1.0)
    leviathan(c, 1700 - 770 * back, 1180, 0.92, 0.0)
    sonar(c, 540, 850, now, 560)
    ripple(c, 850, now, 30 + 50 * back)
    ui = Canvas(im)
    if k < 0.62: head_line(ui, "DID YOU GUESS RIGHT?", "COMMENT", "WHALE, MONSTER OR ICE", part(k, 0, 0.12))
    else: head_line(ui, "SOMEWHERE", "DOWN THERE")
    return im
