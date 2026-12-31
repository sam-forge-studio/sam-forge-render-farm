"""One function per shot. t = seconds into the shot, k = 0..1 progress, c = seconds since named words."""
import math
import numpy as np
from PIL import Image, ImageDraw, ImageChops
from art import *

def hill(im, now, lit, warm):
    d = D(im)
    ridge = [(x, 1330 + 46 * math.sin(x / 190) + 70 * ((x - 540) / 700) ** 2) for x in range(-20, 1121, 30)]
    d.polygon(ridge + [(1100, H), (-20, H)], fill=(3, 5, 10))
    d.line(ridge, fill=tuple(int(c * lit) for c in warm) if lit > 0 else (24, 34, 60), width=5)
    x, y = 540, 1335
    rim = tuple(int(c * lit) for c in warm) if lit > 0.05 else (40, 56, 92)
    for off, col in ((5, rim), (0, (2, 3, 7))):
        d.ellipse((x - 26 - off / 2, y - 235 - off, x + 26 + off / 2, y - 183), fill=col)
        d.rounded_rectangle((x - 40 - off / 2, y - 180 - off, x + 40 + off / 2, y - 60), 30, fill=col)
        for s in (-1, 1): d.line((x + s * 18, y - 70, x + s * 30, y + 8), fill=col, width=int(24 + off))

def daysky(lit):
    y = np.linspace(0, 1, 240)[:, None]
    a = (np.array((14, 34, 82.)) * (1 - y) + np.array((226, 130, 62.)) * y ** 2 + np.array((60, 60, 90.)) * y * (1 - y))
    return Image.fromarray((a * lit).clip(0, 255).astype(np.uint8)[:, None, :]).resize((W * K, H * K), Image.BILINEAR)

def hook(now, k, c):
    gone = c("vanished"); im = sky(now)
    s = 1.0 if gone < 0 else max(0.0, 1 - S(gone / 0.22))
    ghost = S((c("noidea") - 0.15) / 0.5)
    r = 330 + 30 * k
    if gone >= 0 and gone < 0.3: r = r * (1 - 0.9 * S(gone / 0.22))
    im = sun_(im, 540, 940, r, now, s) if s > 0.01 else im
    if ghost > 0: im = sun_(im, 540, 940, 330 + 30 * k, now, ghost)
    d = D(im)
    if 0 <= gone < 0.9:
        q = 60 + 900 * S(gone / 0.9); col = tuple(int(v * (1 - gone / 0.9)) for v in PALE)
        d.ellipse((540 - q, 940 - q, 540 + q, 940 + q), outline=col, width=8)
    im = zoom(im, 1.0 + 0.1 * k, 540, 900); d = D(im)
    text(d, (W / 2, 300), "THE SUN", 120, WHITE); title(d, 440, "JUST VANISHED.", 100, GOLD, gone + 0.05 if gone > -0.05 else -1)
    title(d, 1330, "AND YOU HAVE NO IDEA.", 68, ICE, c("noidea"))
    return im

def still(now, k, c):
    im = daysky(1.0); y = 640 - 30 * k
    im = sun_(im, 690, y, 130, now); hill(im, now, 1.0, (255, 190, 100))
    im = zoom(im, 1.0 + 0.14 * k, 600, 1000); d = D(im)
    title(d, 300, "YOU STILL SEE IT.", 92, WHITE, c("see"))
    said = [(c(n), w) for n, w in (("warm", "WARM."), ("bright", "BRIGHT."), ("exact", "RIGHT THERE.")) if c(n) >= 0]
    if said:                                                             # only the newest word, never two at once
        t, word = min(said)
        if t < 1.1: text(d, (390, 800), word, 62 + 14 * pop(t / 0.3), PALE, max_w=520)
    return im

def light(now, k, c):
    im = sky(now, 0.5); d = D(im)
    sx, ex, y = 120, 900, 1000
    im = halo(im, sx, y, 170, (120, 70, 20), 0.55); d = D(im)
    for r in range(3): d.ellipse((sx - 170 - r * 2, y - 170 - r * 2, sx + 170 + r * 2, y + 170 + r * 2), outline=(120, 90, 50))
    text(d, (sx + 30, y), "GONE", 56, GREY)
    sphere(im, "earth", ex, y, 130, now * 0.25, sun=(-1, 0.1, 0.35))
    d = D(im); q = S(k * 1.15)
    front = sx + 190 + (ex - 150 - sx - 190) * q
    for i in range(26):                                                  # the last sunlight, still on its way
        x = front - i * 17
        if x > sx + 180: d.line((x, y - 56 + i % 3, x, y + 56 - i % 3), fill=tuple(int(v * (1 - i / 28)) for v in PALE), width=8)
    secs = int(500 * q)
    text(d, (W / 2, 330), "ITS LAST LIGHT", 82, WHITE); text(d, (W / 2, 620), "%d:%02d" % (secs // 60, secs % 60), 190, GOLD)
    text(d, (W / 2, 760), "MINUTES ON THE WAY", 40, GREY)
    title(d, 1300, "ABOUT 8 MIN 20 SEC", 66, ICE, c("eight"))
    return zoom(im, 1.0 + 0.07 * k, 540, 900)

def orbit(im, now, ang, cx=540, cy=1000, rx=410, ry=200, size=96, ghost=True):
    d = D(im)
    for i in range(72):
        if i % 2 == 0: d.arc((cx - rx, cy - ry, cx + rx, cy + ry), i * 5, i * 5 + 4, fill=(96, 124, 176), width=4)
    if ghost:
        for i in range(24): d.arc((cx - 95, cy - 95, cx + 95, cy + 95), i * 15 + now * 20, i * 15 + 8 + now * 20, fill=(150, 116, 66), width=4)
    ex, ey = cx + rx * math.cos(ang), cy + ry * math.sin(ang)
    for i in range(1, 26):
        a = ang - i * 0.045; q = 9 * (1 - i / 26)
        px, py = cx + rx * math.cos(a), cy + ry * math.sin(a); d.ellipse((px - q, py - q, px + q, py + q), fill=(int(150 * (1 - i / 30)), int(215 * (1 - i / 30)), int(255 * (1 - i / 30))))
    sphere(im, "earth", ex, ey, size * (1 + 0.22 * math.sin(ang)), now * 0.8, sun=(-math.cos(ang), 0.2, -math.sin(ang) + 0.3))
    return ex, ey

def gravity(now, k, c):
    im = sky(now, 0.7); orbit(im, now, 2.2 + now * 1.25)
    im = zoom(im, 1.16 - 0.12 * k, 540, 980); d = D(im)
    title(d, 300, "GRAVITY HASN’T LET GO", 72, WHITE, c("grav"))
    title(d, 440, "IT MOVES AT LIGHT SPEED", 54, ICE, c("speed"))
    title(d, 1330, "CIRCLING NOTHING.", 92, GOLD, c("nothing"))
    return im

def dark(now, k, c):
    black = c("black")
    if black < 0:
        im = daysky(1.0); im = sun_(im, 690, 610, 130 + 26 * k, now); hill(im, now, 1.0, (255, 190, 100))
        im = zoom(im, 1.14 + 0.06 * k, 600, 1000)
    else:
        im = sky(now, 0.15, S((black - 0.5) / 1.6)); hill(im, now, 0.0, (0, 0, 0)); im = zoom(im, 1.2, 600, 1000)
    d = D(im)
    title(d, 330, "THEN. ONE INSTANT.", 72, WHITE, c("instant") if black < 0 else -1)
    title(d, 560, "BLACK.", 180, WHITE, black - 0.45)
    return im

def drift(now, k, c):
    im = sky(now, 1.0 + 7 * S(k)); d = D(im)
    cx, cy, rx, ry = 440, 1020, 340, 150; fly = c("flies")
    for i in range(72):
        if i % 2 == 0: d.arc((cx - rx, cy - ry, cx + rx, cy + ry), i * 5, i * 5 + 4, fill=(70, 90, 130), width=4)
    a0 = 0.55 * math.pi
    if fly < 0: x, y = cx + rx * math.cos(a0 - 0.9 * min(-fly, 1.6)), cy + ry * math.sin(a0 - 0.9 * min(-fly, 1.6))
    else:
        x0, y0 = cx + rx * math.cos(a0), cy + ry * math.sin(a0)
        x, y = x0 - 270 * S(fly / 5.0), y0 - 20 * S(fly / 5.0)
        d.line((x0, y0, x, y), fill=GOLD, width=9)
    sphere(im, "earth", x, y, 92 + 50 * S(k), now * 0.9, sun=(0.3, 0.4, -0.2))
    im = zoom(im, 1.0 + 0.1 * k, x, y - 100); d = D(im)
    title(d, 300, "EARTH LETS GO", 96, WHITE, c("stops"))
    title(d, 440, "A NEARLY STRAIGHT LINE", 56, ICE, fly)
    t = c("thirty")
    if t > 0:
        title(d, 1290, "ABOUT 30 KM", 110, GOLD, t); title(d, 1390, "EVERY SECOND", 54, WHITE, t - 0.2)
        text(d, (W / 2, 600), "{:,} km".format(int(30 * t)), 80, PALE)
    return im

def moon(now, k, c):
    im = sky(now, 0.4); gone = c("gone"); lit = 1.0 if gone < 0 else max(0.0, 1 - S(gone / 0.5))
    im = halo(im, 540, 940, 330, (60, 70, 100), 0.6 * lit)
    sphere(im, "moon", 540, 940, 320 + 40 * k, 0.4 + now * 0.04, sun=(-0.5, 0.3, 0.8), dim=0.06 + 0.94 * lit)
    im = zoom(im, 1.0 + 0.08 * k, 540, 940); d = D(im)
    title(d, 310, "LOOK UP.", 100, WHITE, c("look"))
    title(d, 1340, "THE MOON IS GONE TOO", 66, ICE, gone)
    title(d, 450, "IT ONLY BORROWED THE LIGHT", 52, PALE, c("borrowed"))
    return im

def jupiter(now, k, c):
    im = sky(now, 0.6); im = halo(im, 540, 940, 340, (110, 76, 46), 0.55)
    sphere(im, "jupiter", 540, 940, 300 + 90 * S(k), now * 0.3, sun=(-0.35, 0.2, 0.9))
    im = zoom(im, 1.0 + 0.05 * k, 540, 940); d = D(im)
    title(d, 290, "YET JUPITER STILL SHINES", 68, GOLD, c("jupiter"))
    title(d, 1340, "ON OLD LIGHT", 90, WHITE, c("old"))
    title(d, 420, "THAT LEFT BEFORE THE END", 50, PALE, c("left"))
    return im

def cold(now, k, c):
    f = S((now - 0) * 0 + (k - 0.12) / 0.75); im = sky(now, 0.3)
    im = halo(im, 540, 960, 360, (30, 80, 140), 0.45)
    sphere(im, "earth", 540, 960, 360 + 40 * k, now * 0.22, sun=(-0.7, 0.3, 0.55), dim=1.0 - 0.3 * f, freeze=f)
    im = zoom(im, 1.0 + 0.06 * k, 540, 960); d = D(im)
    temp = 15 - 33 * S(c("within") / 4.5)
    title(d, 280, "ABOUT ONE WEEK", 74, WHITE, c("within"))
    if c("within") > 0: text(d, (W / 2, 430), "%+d °C" % round(temp), 170, ICE if temp < 0 else PALE)
    text(d, (W / 2, 545), "AVERAGE SURFACE, ROUGH ESTIMATE", 30, GREY)
    title(d, 1340, "PLANTS CAN’T FEED", 68, RED, c("plants") if c("oceans") < 0 else -1)
    title(d, 1340, "A LID OF ICE", 96, ICE, c("oceans"))
    return im

def vents(now, k, c):
    y = np.linspace(0, 1, 240)[:, None]
    a = np.array((2, 14, 30.)) * (1 - y) + np.array((0, 2, 6.)) * y
    im = Image.fromarray(a.clip(0, 255).astype(np.uint8)[:, None, :]).resize((W * K, H * K), Image.BILINEAR)
    for x, base, hh in ((250, 1500, 460), (600, 1540, 640), (880, 1520, 380)):
        im = halo(im, x, base - hh, 60, (150, 60, 20), 0.55)
    d = D(im); r = np.random.default_rng(8)
    for x, base, hh in ((250, 1500, 460), (600, 1540, 640), (880, 1520, 380)):
        left = [(x - 130 + 95 * i / 6 + r.uniform(-14, 14), base - hh * i / 6) for i in range(7)]
        right = [(x + 130 - 95 * i / 6 + r.uniform(-14, 14), base - hh * i / 6) for i in range(7)]
        d.polygon(left + right[::-1], fill=(20, 17, 22)); d.line(left, fill=(120, 66, 44), width=5)
        d.ellipse((x - 36, base - hh - 12, x + 36, base - hh + 12), fill=(255, 140, 60))
        for i in range(34):                                             # hot water rising
            q = (now * 0.33 + i / 34) % 1; px = x + math.sin(i * 7 + now) * (16 + 90 * q); py = base - hh - 480 * q; s = 8 + 34 * q
            d.ellipse((px - s, py - s, px + s, py + s), outline=(int(90 * (1 - q)), int(70 * (1 - q)), int(72 * (1 - q))), width=3)
    d.rectangle((0, 1540, W, H), fill=(0, 2, 6))
    life = S(c("life") / 0.8)
    for i in range(70):
        px = r.uniform(60, 1020); py = r.uniform(960, 1490); ph = r.uniform(0, 6.3)
        px += 14 * math.sin(now * 1.7 + ph); py += 9 * math.cos(now * 1.3 + ph)
        s = (2 + 5 * life) * (0.7 + 0.3 * math.sin(now * 3 + ph))
        d.ellipse((px - s * 1.8, py - s, px + s * 1.8, py + s), fill=(int(40 + 60 * life), int(120 + 135 * life), int(130 + 100 * life)))
    im = zoom(im, 1.14 - 0.12 * k, 540, 1100); d = D(im)
    title(d, 300, "BUT DEEP DOWN", 92, WHITE, c("deep"))
    title(d, 430, "BESIDE VOLCANIC VENTS", 58, PALE, c("vents"))
    title(d, 570, "LIFE CARRIES ON.", 90, (100, 245, 220), c("life"))
    return im

def truth(now, k, c):
    im = sky(now, 0.6); a = S(k * 3)
    im = sun_(im, 540, 980, 250 + 40 * k, now, a)
    sphere(im, "earth", 540 + 430 * math.cos(1.0 + now * 0.5), 980 + 170 * math.sin(1.0 + now * 0.5), 62, now, sun=(-0.5, 0.2, 0.6))
    d = D(im)
    title(d, 300, "RELAX.", 110, WHITE, c("cant")); title(d, 440, "THE SUN CAN’T JUST VANISH", 56, GOLD, c("cant") - 0.25)
    title(d, 1360, "A THOUGHT EXPERIMENT", 50, ICE, c("really"))
    return zoom(im, 1.0 + 0.05 * k, 540, 980)

def past(now, k, c):
    im = sky(now, 1.5); im = sun_(im, 800, 700, 110, now)
    d = D(im)
    for i in range(6):
        q = (now * 0.45 + i / 6) % 1; r = 120 + 900 * q
        d.arc((800 - r, 700 - r, 800 + r, 700 + r), 100, 170, fill=tuple(int(v * (1 - q)) for v in PALE), width=7)
    hill(im, now, 0.8, (255, 200, 120))
    im = zoom(im, 1.0 + 0.1 * k, 560, 1050); d = D(im)
    title(d, 280, "EVERY TIME YOU LOOK UP", 68, WHITE, c("every"))
    title(d, 420, "YOU SEE THE PAST.", 90, GOLD, c("past"))
    return im

def loop(now, k, c):
    im = sky(now); j = S(k / 0.7)
    im = sun_(im, 540 + 260 * (1 - j), 940 - 240 * (1 - j), 110 + 220 * j, now)
    d = D(im); title(d, 300, "SO RIGHT NOW…", 92, WHITE, c("right"))
    return zoom(im, 1.0, 540, 900)

def guess(now, k, c):
    """the challenge: three answers and a countdown"""
    im = sky(now, 0.6); d = D(im)
    title(d, 330, "HOW LONG UNTIL", 90, WHITE, 1); title(d, 460, "YOU NOTICE?", 120, GOLD, 1)
    for i, s in enumerate(("A   8 SECONDS", "B   8 MINUTES", "C   8 DAYS")):
        q = pop(min(max(k * 4 - i * 0.5, 0), 1))
        if q <= 0.01: continue
        y = 680 + i * 210; w = 360 * q
        d.rounded_rectangle((540 - w, y - 80, 540 + w, y + 80), 50, fill=(8, 18, 48), outline=BRAND, width=8)
        text(d, (540, y), s, 74 * min(q, 1))
    d.rounded_rectangle((190, 1290, 190 + 700 * max(1 - k, 0.02), 1312), 11, fill=BRAND)
    return im
