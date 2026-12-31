"""Every picture is drawn here: no footage, nothing to license."""
import math, numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageChops
import fx
W, H = 1080, 1920
S = fx.smooth
rng = np.random.default_rng(8)
N = fx.noise(540, 960, 41, 192)
F = fx.noise(540, 960, 57, 32)
yy, xx = np.mgrid[0:960, 0:540].astype(np.float32)

def img(a):
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).resize((W, H), Image.BICUBIC)

def sky(now, top, low, sun=(0.7, 0.36), horizon=0.46):
    t = np.clip(yy / (960 * horizon), 0, 1)[..., None]
    a = np.array(top, np.float32) * (1 - t) + np.array(low, np.float32) * t
    cl = np.roll(N, int(now * 6), 1)
    band = np.clip((cl - 0.5) * 3, 0, 1) * np.clip(1 - np.abs(yy / 960 - horizon * 0.6) * 4, 0, 1)
    a += band[..., None] * (np.array(low) * 0.5 + 50 - a) * 0.8
    d = np.hypot(xx - sun[0] * 540, yy - sun[1] * 960)
    a += (np.exp(-d / 90) * 150 + (d < 34) * 120)[..., None] * np.array((1, 0.78, 0.5))
    return a

def sea(a, now, top, bottom, far=(34, 92, 112), near=(6, 34, 52), sun=0.7):
    """Water between two screen heights (fractions), with moving ripples and a sun path."""
    y0, y1 = top * 960, bottom * 960
    d = np.clip((yy - y0) / max(y1 - y0, 1), 0, 1)
    persp = 40 / (d + 0.08)
    rip = np.sin(persp * 2.3 - now * 3.1 + N * 14) * np.sin(xx / (6 + d * 40) + F * 6 + now)
    col = np.array(far) * (1 - d[..., None]) + np.array(near) * d[..., None] + (rip * 20)[..., None]
    path = np.exp(-((xx - sun * 540) / (30 + 120 * d)) ** 2) * np.clip(rip * 2, 0, 1)
    col += path[..., None] * np.array((230, 170, 100))
    m = ((yy >= y0) & (yy < y1))[..., None]
    return np.where(m, col, a)

def person(d, x, y, s, col=(8, 10, 16)):
    d.ellipse((x - 7 * s, y - 62 * s, x + 7 * s, y - 47 * s), fill=col)
    d.line((x, y - 48 * s, x, y - 22 * s), fill=col, width=int(10 * s))
    for k in (-1, 1):
        d.line((x, y - 24 * s, x + k * 11 * s, y), fill=col, width=int(6 * s))
        d.line((x, y - 44 * s, x + k * 15 * s, y - 24 * s), fill=col, width=int(4 * s))

def palm(d, x, y, s, now, col=(8, 14, 16)):
    sway = math.sin(now * 1.7 + x) * 14 * s
    pts = [(x + sway * (i / 10) ** 2 + 40 * s * (i / 10) ** 2, y - 300 * s * i / 10) for i in range(11)]
    d.line(pts, fill=col, width=int(20 * s), joint="curve")
    tx, ty = pts[-1]
    for ang in (-170, -135, -100, -60, -20, 10):
        a = math.radians(ang)
        leaf = [(tx + math.cos(a) * 160 * s * k / 6 + sway * k / 6, ty + math.sin(a) * 120 * s * k / 6 + 100 * s * (k / 6) ** 2) for k in range(7)]
        d.polygon(leaf + [(px, py + 34 * s * math.sin(math.pi * i / 6)) for i, (px, py) in enumerate(leaf)][::-1], fill=col)

def beach(now, out):
    """out: 0 = normal tide, 1 = the sea has pulled far back."""
    shore = 0.72 - 0.21 * out
    a = sky(now, (24, 36, 78), (246, 150, 92))
    t = np.clip((yy / 960 - 0.46) / 0.54, 0, 1)[..., None]
    sand = np.array((92, 66, 58.)) * (1 - t) + np.array((45, 32, 34.)) * t + ((F - 0.5) * 50)[..., None]
    wet = np.clip(1 - np.abs(yy / 960 - shore - 0.07) * 9, 0, 1) * (0.4 + out * 0.6)
    sand += (wet * np.clip(np.sin(yy / 5 + N * 20) , 0, 1))[..., None] * np.array((120, 70, 45))
    a = np.where((yy >= 0.46 * 960)[..., None], sand, a)
    a = sea(a, now, 0.46, shore)
    im = img(a); d = ImageDraw.Draw(im)
    edge = [(x, H * shore + 14 * math.sin(x / 90 + now * 2) + 7 * math.sin(x / 31 - now * 3)) for x in range(0, W + 30, 30)]
    d.line(edge, fill=(235, 220, 210), width=7)
    r = np.random.default_rng(3)
    for _ in range(46):                                  # rocks and stranded fish appear as the water leaves
        x, y = r.uniform(0, W), r.uniform(0.54, 0.71) * H
        if y > H * shore + 20:
            s = r.uniform(5, 22)
            if r.random() < 0.25:
                j = 4 * math.sin(now * 14 + x)
                d.ellipse((x - s, y - s / 3, x + s, y + s / 3), fill=(190, 196, 205))
                d.polygon([(x + s, y), (x + s * 1.7, y - s / 2 + j), (x + s * 1.7, y + s / 2 + j)], fill=(190, 196, 205))
            else:
                d.ellipse((x - s * 1.4, y - s / 2, x + s * 1.4, y + s / 2), fill=(34, 24, 28))
    person(d, 330, H * 0.80, 2.1); person(d, 420, H * 0.81, 1.5)
    palm(d, 60, H * 0.90, 1.5, now); palm(d, 990, H * 0.86, 1.2, now)
    return im

def tilly_sea(now, k):
    """The frothing sea on a drawn beach (illustration only)."""
    im = beach(now, 0.45 + 0.2 * S(k)); d = ImageDraw.Draw(im)
    r = np.random.default_rng(11)
    for i in range(170):
        x, y = r.uniform(0, W), r.uniform(0.49, 0.60) * H
        s = 4 + 9 * abs(math.sin(now * 3 + i))
        d.ellipse((x - s, y - s, x + s, y + s), outline=(245, 240, 232), width=3)
    return im

def water_section(a, now, surface, floor):
    """Side view: surface and floor are arrays of screen heights (half size), one per column."""
    depth = np.clip((yy - surface) / 500, 0, 1)[..., None]
    wat = np.array((36, 140, 165.)) * (1 - depth) + np.array((3, 18, 42.)) * depth
    rays = np.clip(np.sin((xx + yy * 0.35) / 23 + np.roll(N, int(now * 12), 1) * 9), 0, 1) ** 4
    wat += (rays * np.clip(1 - depth[..., 0] * 1.8, 0, 1) * 55)[..., None]
    a = np.where((yy >= surface)[..., None], wat, a)
    a += (np.exp(-np.abs(yy - surface) / 2.2) * 150)[..., None] * np.where((yy >= surface - 4), 1, 0)[..., None]
    rock = np.array((58, 42, 40.)) + ((F - 0.5) * 90 + np.sin(yy / 11 + N * 18) * 12)[..., None]
    rock *= (1 - 0.6 * np.clip((yy - floor) / 300, 0, 1))[..., None]
    a = np.where((yy >= floor)[..., None], rock, a)
    return a

X = xx[0]

def quake(now, age):
    lift = S((age - 1.4) / 0.35)
    a = sky(now, (10, 16, 36), (60, 74, 110), (0.2, 0.2), 0.34)
    bulge = 34 * S((age - 1.55) / 0.5) * np.exp(-((X - 290) / 90) ** 2) * (1 - 0.6 * S((age - 3) / 2))
    spread = 24 * S((age - 2.6) / 1.5) * sum(np.exp(-((X - 290 - k * 170 * S((age - 2.6) / 3)) / 45) ** 2) for k in (-1, 1))
    surface = 330 - bulge - spread + 3 * np.sin(X / 25 + now * 3)
    floor = 660 - 46 * lift * ((X > 250) & (X < 390)) + (N[0] - 0.5) * 50 - (X > 270 + 0) * 16
    a = water_section(a, now, surface, floor)
    glow = math.exp(-2.2 * max(age - 1.4, 0)) * (age > 1.4)
    a += (np.exp(-np.hypot(xx - 265, yy - 700) / 70) * 260 * (0.25 + glow))[..., None] * np.array((1, 0.35, 0.12))
    a[(np.abs(xx - 250 - (yy - 640) * -0.45) < 2.5) & (yy > 640)] = (255, 120, 50)
    im = img(a)
    if 0 <= age - 1.4 < 2:
        d = ImageDraw.Draw(im)
        for k in range(3):
            r = 120 + (age - 1.4 - k * 0.2) * 520
            if r > 120: d.arc((530 - r, 1400 - r, 530 + r, 1400 + r), 200, 340, fill=(255, 170, 110), width=5)
    return im

def ship(d, x, y, s):
    d.polygon([(x - 90 * s, y - 22 * s), (x + 95 * s, y - 22 * s), (x + 65 * s, y + 8 * s), (x - 70 * s, y + 8 * s)], fill=(10, 14, 22))
    d.rectangle((x - 55 * s, y - 52 * s, x - 5 * s, y - 22 * s), fill=(220, 225, 230))
    d.line((x + 30 * s, y - 22 * s, x + 30 * s, y - 90 * s), fill=(10, 14, 22), width=int(5 * s))

def open_ocean(now, k):
    a = sky(now, (28, 66, 130), (190, 214, 232), (0.75, 0.18), 0.4)
    crest = -80 + 700 * k
    hump = lambda x: 390 - 13 * np.exp(-((x - crest) / 150) ** 2) + 2.5 * np.sin(x / 21 + now * 3)
    a = water_section(a, now, hump(X), 900 + (N[0] - 0.5) * 60)
    a += (np.exp(-((xx - crest) / 60) ** 2) * ((yy > 395) & (yy < 890)) * (0.6 + 0.4 * np.sin(yy / 14 - now * 9)) * 45)[..., None]
    im = img(a); d = ImageDraw.Draw(im)
    ship(d, 650, float(hump(np.array(325.))) * 2 + 4, 1.25)
    return im

def shoal(now, k):
    """The floor rises, the wave slows and grows."""
    a = sky(now, (36, 44, 80), (232, 160, 110), (0.8, 0.22), 0.4)
    crest = 40 + 400 * S(k * 0.75 + k * k * 0.25)
    amp = 14 + 150 * S(k) ** 1.6
    sh = np.where(X < crest, np.exp(-((X - crest) / 120) ** 2), np.exp(-((X - crest) / 42) ** 2))
    surface = 500 - amp * sh + 3 * np.sin(X / 19 + now * 4)
    floor = 900 - 390 * np.clip(X / 500, 0, 1) ** 1.7 + (N[0] - 0.5) * 30
    a = water_section(a, now, surface, floor)
    im = img(a); d = ImageDraw.Draw(im)
    palm(d, 1010, float(floor[505]) * 2 + 10, 0.7, now)
    return im

def impact(now, age):
    a = sky(now, (20, 26, 44), (130, 112, 112), (0.5, 0.2), 0.52)
    a = np.where((yy >= 690)[..., None], np.array((30, 24, 28.)), a)
    front = -40 + 620 * S(age / 4.2)
    crest = 690 - (250 * np.clip((front - X) / 90, 0, 1) ** 0.5 + 24 * np.sin(X / 27 - now * 7) + (F[300] - 0.5) * 60)
    body = (X < front) & (yy >= crest) 
    flood = np.array((34, 74, 80.)) + ((np.roll(N, (int(-now * 90), int(-now * 220)), (0, 1)) - 0.5) * 130)[..., None]
    a = np.where(body[..., None], flood, a)
    foam = np.clip((np.roll(F, (int(now * 60), int(-now * 260)), (0, 1)) - 0.45) * 5, 0, 1)
    lip = np.exp(-np.abs(yy - crest) / 22) * (X < front + 14) + np.exp(-np.abs(xx - front) / 26) * (yy > crest - 20) * (yy < 700)
    a += (np.clip(lip, 0, 1) * foam * 220)[..., None]
    im = img(a); d = ImageDraw.Draw(im)
    for x, y, s in ((760, 1420, 1.2), (900, 1400, 0.9), (1020, 1440, 1.4)):
        if x > front * 2: palm(d, x, y, s, now * 3)
    for x in (640, 800, 955):
        if x > front * 2 + 40:
            d.rectangle((x - 55, 1330, x + 55, 1420), fill=(12, 12, 18)); d.polygon([(x - 70, 1332), (x, 1270), (x + 70, 1332)], fill=(12, 12, 18))
    r = np.random.default_rng(int(now * 30))
    for _ in range(220):
        x = front * 2 - abs(r.normal(0, 70)); y = 2 * float(np.interp(min(max(x / 2, 0), 539), X, crest)) - abs(r.normal(0, 60))
        q = r.uniform(2, 7)
        if x > 0: d.ellipse((x - q, y - q, x + q, y + q), fill=(225, 238, 240))
    return im

def waves(now, k):
    """The first wave may not be the biggest: three crests seen side on, arriving one by one."""
    a = sky(now, (14, 20, 46), (86, 96, 138), (0.2, 0.18), 0.42)
    surface = np.full(540, 560.0)
    for i, (x0, h) in enumerate(((420, 70), (250, 150), (80, 105))):
        g = S(k * 3.2 - i * 0.8)
        surface -= h * g * np.exp(-((X - x0 - 20 * k) / 45) ** 2)
    a = water_section(a, now, surface + 4 * np.sin(X / 17 + now * 4), 820 + (N[0] - 0.5) * 40)
    return img(a)

def escape(now, k):
    a = sky(now, (30, 52, 100), (255, 186, 120), (0.22, 0.3), 0.5)
    a = sea(a, now, 0.5, 1.0, sun=0.22)
    im = img(a); d = ImageDraw.Draw(im)
    hill = [(250, H), (480, 1480), (660, 1180), (840, 940), (1080, 820), (1080, H)]
    d.polygon(hill, fill=(22, 40, 36))
    path = [(420, 1760), (700, 1560), (600, 1360), (820, 1160), (780, 1020), (960, 870)]
    d.line(path, fill=(150, 126, 96), width=26, joint="curve")
    def at(u):
        u = min(max(u, 0), 0.999) * (len(path) - 1); i = int(u); f = u - i
        return path[i][0] + (path[i + 1][0] - path[i][0]) * f, path[i][1] + (path[i + 1][1] - path[i][1]) * f
    for n, off in enumerate((0.0, 0.09, 0.17)):
        x, y = at(k * 0.8 + 0.18 - off)
        person(d, x, y - abs(math.sin(now * 8 + n)) * 9, 1.7 - n * 0.15)
    palm(d, 930, 900, 0.6, now)
    d.polygon([(905, 870), (905, 750), (1000, 780), (905, 810)], fill=(25, 211, 240))
    return im
