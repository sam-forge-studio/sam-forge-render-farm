"""UNFOLDED look v2: case file with silhouette characters. Everything is drawn here."""
import os, math, functools
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
W, H = 1080, 1920
INK = (10, 8, 10); WHITE = (240, 236, 232); STEEL = (188, 192, 200); WINE = (138, 42, 60)
ROSE = (224, 98, 118); CHAR = (34, 30, 34); PAPER = (226, 218, 204); FLOOR = 1340
AMBER = (255, 178, 52); NOW = [0.0]; REVEAL = [0.57]   # amber is reserved for Peruggia

@functools.lru_cache(maxsize=None)
def font(n):
    for p in ("fonts/Montserrat-Black.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"):
        if os.path.exists(p): return ImageFont.truetype(p, int(n))

def text(d, xy, s, n, fill=WHITE):
    while d.textlength(s, font=font(n)) > W - 100: n -= 3
    d.text(xy, s, font=font(n), fill=fill, anchor="mm")

def S(t):
    t = min(max(t, 0.0), 1.0); return t * t * (3 - 2 * t)

def part(k, a, b): return S((k - a) / (b - a))

@functools.lru_cache(maxsize=None)
def backdrop():
    y, x = np.mgrid[0:H // 4, 0:W // 4] * 4.0
    base = np.array((12, 10, 13.)) + np.exp(-np.hypot((x - 540) / 1.1, y - 920) / 440)[..., None] * np.array((80, 20, 36.))
    return Image.fromarray(np.clip(base, 0, 255).astype(np.uint8)).resize((W, H), Image.BILINEAR)

@functools.lru_cache(maxsize=None)
def spotlight():
    a = Image.new("L", (W // 4, H // 4), 0)
    ImageDraw.Draw(a).polygon([(115, 0), (155, 0), (250, 335), (20, 335)], fill=34)
    return a.filter(ImageFilter.GaussianBlur(9)).resize((W, H), Image.BILINEAR)

def stage(now, floor=True):
    im = backdrop().copy(); d = ImageDraw.Draw(im)
    for i in range(-1, 5):                      # far layer: slow drifting columns
        x = i * 330 + (now * 9) % 330
        d.rectangle((x, 560, x + 54, FLOOR), fill=(27, 16, 22)); d.rectangle((x - 16, 540, x + 70, 570), fill=(36, 22, 29))
    im.paste((255, 214, 190), (0, 0), spotlight()); d = ImageDraw.Draw(im)
    if floor:
        d.rectangle((0, FLOOR, W, H), fill=(19, 12, 16))
        for x in range(-1200, 2400, 240): d.line((540 + (x - 540) * 0.45, FLOOR, x, H), fill=(34, 22, 28), width=3)
        d.line((0, FLOOR, W, FLOOR), fill=(120, 70, 84), width=4)
    return im, d

def dust(d, now):
    """near layer: motes moving faster than the scene"""
    for i in range(26):
        x = (i * 197 + now * (22 + i % 5 * 9)) % (W + 40) - 20; y = 560 + (i * 331 - now * (12 + i % 3 * 8)) % 900
        r = 2 + i % 3; d.ellipse((x - r, y - r, x + r, y + r), fill=(150, 116, 118))

def person(d, x, s=1.0, hat=None, walk=None, arm=None, face=1, coat=(18, 14, 18), feet=FLOOR):
    """a faceless silhouette with knees and elbows; hat "cap" marks Peruggia"""
    s *= 1.14; now = NOW[0]
    hero = hat == "cap"; rim = AMBER if hero else (176, 126, 140)
    ph = walk * 9 if walk is not None else 0; swing = math.sin(ph) if walk is not None else 0
    bob = abs(math.cos(ph)) * 12 if walk is not None else math.sin(now * 2.4 + x * 0.01) * 4
    P = lambda dx, dy: (x + dx * s * face, feet + dy * s)
    U = lambda dx, dy: P(dx, dy - bob)
    def limb(pts, w):
        d.line(pts, fill=rim, width=int(w * s), joint="curve"); d.line(pts, fill=coat, width=int((w - 10) * s), joint="curve")
    d.ellipse((x - 105 * s, feet - 12 * s, x + 105 * s, feet + 14 * s), fill=(8, 5, 7))
    for side in (-1, 1):
        lift = max(0.0, math.cos(ph) * side) * 34 if walk is not None else 0
        foot = P(side * 32 + side * swing * 55, -10 - lift)
        limb([U(side * 26, -200), P(side * 34 + side * swing * 26 + 14 + lift * 0.6, -105 - lift * 0.5), foot], 46)
        limb([foot, (foot[0] + 26 * s * face, foot[1])], 30)
    d.polygon([U(-62, -390), U(62, -390), U(92, -170), U(-92, -170)], fill=coat, outline=rim, width=5)
    sh = U(45, -360); hand = arm if arm else U(105 - swing * 30, -215)
    elbow = ((sh[0] + hand[0]) / 2 - 8 * s * face, (sh[1] + hand[1]) / 2 + 36 * s)
    limb([sh, elbow, hand], 38)
    d.ellipse((hand[0] - 17 * s, hand[1] - 17 * s, hand[0] + 17 * s, hand[1] + 17 * s), fill=rim)
    turn = math.sin(now * 1.3 + x * 0.02) * 7
    hx, hy = U(turn, -460); r = 58 * s
    d.ellipse((hx - r, hy - r, hx + r, hy + r), fill=coat, outline=rim, width=5)
    def poly(pts, fill): d.polygon([U(a + turn, b) for a, b in pts], fill=fill, outline=rim, width=4)
    if hero: poly([(-62, -488), (-44, -532), (44, -532), (60, -496), (100, -486), (-62, -486)], AMBER)
    if hat == "police":
        poly([(-56, -495), (-50, -548), (50, -548), (56, -495)], CHAR); poly([(-70, -495), (80, -495), (80, -480), (-70, -480)], STEEL)
    if hat == "top":
        poly([(-45, -505), (-45, -600), (45, -600), (45, -505)], CHAR); poly([(-75, -505), (75, -505), (75, -492), (-75, -492)], CHAR)
    if hat == "beret": poly([(-70, -500), (-58, -535), (0, -548), (58, -535), (70, -500)], WINE)

def tag(d, x, y, s, on=1.0):
    if on <= 0: return
    w = d.textlength(s, font=font(40)) / 2 + 28
    d.rounded_rectangle((x - w, y - 38, x + w, y + 38), 12, fill=PAPER)
    d.text((x, y), s, font=font(40), fill=INK, anchor="mm")

def head(d, kicker, title, sub=None, slam=1.0):
    if slam <= 0: return
    d.rectangle((500, 205, 580, 213), fill=ROSE)
    text(d, (540, 270), kicker, 48, STEEL); text(d, (540, 375), title, int(108 + 70 * (1 - S(slam))))
    if sub: text(d, (540, 485), sub, 50, ROSE)

def frame(d, k, hooks=False, x=540, y=900, s=1.0):
    d.rectangle((x - 230 * s, y - 320 * s, x + 230 * s, y + 320 * s), outline=STEEL, width=int(18 * s))
    d.rectangle((x - 198 * s, y - 288 * s, x + 198 * s, y + 288 * s), outline=(100, 92, 104), width=4)
    if hooks:
        for dx in (-140, 140):
            for dy in (-200, 200):
                a, b = x + dx * s, y + dy * s; d.arc((a - 30 * s, b - 30 * s, a + 30 * s, b + 30 * s), 0, 270, fill=WHITE, width=int(11 * s))

def painting(d, x, y, s=1.0):
    """a plain wooden panel with a label: it stands for the painting, it does not copy it"""
    w, h = 180 * s, 260 * s
    d.rectangle((x - w, y - h, x + w, y + h), fill=(92, 62, 40), outline=(176, 132, 86), width=max(int(10 * s), 3))
    for i in range(-3, 4): d.line((x + i * 44 * s, y - h + 14 * s, x + i * 44 * s, y + h - 14 * s), fill=(108, 74, 48), width=3)
    d.rectangle((x - 155 * s, y - 40 * s, x + 155 * s, y + 40 * s), fill=PAPER)
    d.text((x, y), "MONA LISA", font=font(max(38 * s, 10)), fill=INK, anchor="mm")

def card(d, x, y, name, note, mark="", on=1.0, w=470):
    if on <= 0: return
    y = y - int((1 - S(on)) * 90)
    d.rounded_rectangle((x - w / 2, y - 125, x + w / 2, y + 125), 18, fill=PAPER)
    n = 52
    while d.textlength(name, font=font(n)) > w - 40: n -= 2
    d.text((x, y - 55), name, font=font(n), fill=INK, anchor="mm")
    m = 38
    while d.textlength(note, font=font(m)) > w - 36: m -= 2
    d.text((x, y + 12), note, font=font(m), fill=(84, 70, 74), anchor="mm")
    if mark: d.text((x, y + 74), mark, font=font(46), fill=WINE, anchor="mm")
    d.ellipse((x - 20, y - 145, x + 20, y - 105), fill=ROSE, outline=INK, width=4)

def thread(d, a, b, on):
    if on > 0: d.line((a, (a[0] + (b[0] - a[0]) * S(on), a[1] + (b[1] - a[1]) * S(on))), fill=ROSE, width=8)

def stamp_mark(d, y, s, k, x=540):
    if k <= 0: return
    n = 104 + int((1 - S(k * 5)) * 90); w = d.textlength(s, font=font(n)) / 2 + 36
    d.rounded_rectangle((x - w, y - 90, x + w, y + 90), 16, fill=INK, outline=ROSE, width=11)
    d.text((x, y), s, font=font(n), fill=ROSE, anchor="mm")

def shot_hook(now, k):
    im, d = stage(now); frame(d, k, True)
    lift = part(k, 0.0, 0.3); go = part(k, 0.38, 0.95)
    x = 540 + go * 720; y = 900 - 70 * lift * (1 - go) + 90 * go; size = 1.05 - 0.45 * go
    person(d, x - 270, 1.15, "cap", now if go > 0 else None, (x - 165 * size, y + 40))
    painting(d, x, y, size)
    head(d, "PARIS, 1911", "STOLEN", "THE MONA LISA")
    return im

def shot_date(now, k):
    im, d = stage(now)
    d.rectangle((110, 640, 560, 1340), outline=STEEL, width=10)
    for x in range(160, 560, 90): d.line((x, 650, x, 1340), fill=(120, 112, 124), width=8)
    d.rounded_rectangle((190, 900, 490, 1000), 14, fill=WINE); text(d, (340, 950), "CLOSED", 56)
    drop = (1 - part(k, 0.05, 0.25)) * -500
    d.rounded_rectangle((620, 700 + drop, 1000, 1120 + drop), 26, fill=PAPER); d.rounded_rectangle((620, 700 + drop, 1000, 820 + drop), 26, fill=WINE)
    for y, s, n, c in ((760, "AUG 1911", 56, WHITE), (940, "21", 190, INK), (1060, "MONDAY", 56, WINE)):
        d.text((810, y + drop), s, font=font(n), fill=c, anchor="mm")
    person(d, 1250 - part(k, 0.35, 1.0) * 600, 0.75, "cap", now)
    return im

def shot_take(now, k):
    im, d = stage(now); frame(d, k, k > 0.5, 380)
    if k < 0.28:
        x = -120 + part(k, 0, 0.28) * 400; painting(d, 380, 900); person(d, x, 1.15, "cap", now)
    elif k < 0.6:
        t = part(k, 0.32, 0.6); px = 380 + 150 * t
        person(d, 280 + 260 * t, 1.15, "cap", None, (px, 930)); painting(d, px, 900 + 120 * t, 1 - 0.55 * t)
    else:
        t = part(k, 0.6, 1.0); x = 540 + 700 * t
        person(d, x, 1.15, "cap", now)
        d.polygon([(x - 80, 940), (x + 85, 950), (x + 100, 1130), (x - 95, 1125)], fill=(18, 14, 18), outline=(196, 118, 134), width=5)
    return im

def shot_found(now, k):
    im, d = stage(now); frame(d, k, True, 680)
    x = -100 + part(k, 0, 0.3) * 390
    d.line((100, 1340, 160, 960), fill=STEEL, width=9); d.line((230, 1340, 160, 960), fill=STEEL, width=9)
    d.rectangle((60, 1000, 250, 1140), fill=PAPER, outline=WINE, width=8)
    person(d, x, 1.05, "beret", now if k < 0.3 else None, (480, 820) if k > 0.35 else None)
    if k > 0.35: text(d, (x + 30, 660), "?!", 130, ROSE)
    stamp_mark(d, 1230, "MISSING", k - 0.68, 680)
    return im

A, B, P_ = (300, 730), (780, 730), (540, 1070)

def board(d, one, two, three, lines, mark3=""):
    thread(d, (A[0], A[1] - 125), (B[0], B[1] - 125), lines); thread(d, (A[0], A[1] - 125), (P_[0], P_[1] - 125), lines - 0.4)
    card(d, *A, "APOLLINAIRE", "Poet, arrested", "CLEARED", one); card(d, *B, "PICASSO", "Painter, questioned", "CLEARED", two)
    card(d, *P_, "?" if three < 1 else "PERUGGIA", "Unknown" if three < 1 else "Former Louvre worker", mark3, 1)

def shot_hunt(now, k):
    im, d = stage(now, False)
    board(d, k * 7, (k - 0.55) * 7, 0, k * 1.5)
    for x, face in ((110, 1), (970, -1)):
        tx = 540 + math.sin(now * 2.2 + face) * 330
        d.line((x + face * 90, 1190, tx, 900 + 120 * math.cos(now * 1.7 + face)), fill=(150, 120, 110), width=5)
        person(d, x + face * 20, 0.62, "police", None, (x + face * 90, 1190), face, feet=1360)
    return im

def shot_man(now, k):
    im, d = stage(now, False)
    board(d, 1, 1, 1 if k > 0.3 else 0, 1.5, "QUESTIONED" if k > 0.45 else "")
    person(d, 150 - part(k, 0.75, 1.0) * 320, 0.7, "cap", now if k > 0.75 else None, face=-1 if k > 0.75 else 1, feet=1360)
    person(d, 940, 0.7, "police", face=-1, feet=1360)
    stamp_mark(d, 1290, "LET GO", k - 0.72)
    return im

def shot_hidden(now, k):
    im, d = stage(now)
    d.rectangle((110, 620, 400, 900), outline=STEEL, width=10); d.line((255, 620, 255, 900), fill=STEEL, width=8); d.line((110, 760, 400, 760), fill=STEEL, width=8)
    d.ellipse((150, 650, 230, 730), fill=PAPER if (now % 2.4) < 1.2 else STEEL)
    d.arc((600, 940, 800, 1100), 180, 360, fill=STEEL, width=20)
    d.rounded_rectangle((470, 1030, 930, 1340), 30, fill=CHAR, outline=STEEL, width=8)
    lid = 1 - part(k, 0.1, 0.45)
    if lid > 0:
        painting(d, 700, 1185 - 330 * lid, 0.55)
    for x in (540, 860): d.rectangle((x - 16, 1030, x + 16, 1340), fill=WINE)
    swing = math.sin(now * 3) * 0.35 * part(k, 0.45, 0.6)
    lx, ly = 700 + math.sin(swing) * 90, 1110 + math.cos(swing) * 90
    d.line((700, 1100, lx, ly), fill=STEEL, width=8); d.rounded_rectangle((lx - 36, ly - 10, lx + 36, ly + 55), 10, fill=ROSE)
    person(d, 250, 0.9, "cap", None, (470, 1100) if k < 0.45 else None)
    return im

def shot_letter(now, k):
    im, d = stage(now, False)
    if k < 0.55:
        o = part(k, 0.15, 0.32); up = part(k, 0.28, 0.45) * 330
        d.rectangle((170, 850, 910, 1300), fill=(198, 188, 172))
        d.rectangle((230, 870 - up, 850, 1230 - up), fill=PAPER, outline=WINE, width=5)
        if up > 250: text(d, (540, 990 - up), "“I HAVE HER”", 78, WINE)
        d.polygon([(170, 850), (540, 1110), (910, 850), (910, 1300), (170, 1300)], fill=(214, 204, 188), outline=(150, 140, 126), width=5)
        tip = 1110 - o * 520
        d.line((170, 850, 540, tip, 910, 850), fill=(150, 140, 126), width=7)
        d.ellipse((485, tip - 55, 595, tip + 55), fill=WINE)
    else:
        a, b = (250, 720), (810, 1190); t = part(k, 0.6, 0.93)
        d.rounded_rectangle((90, 600, 990, 1330), 30, fill=(30, 22, 30), outline=STEEL, width=5)
        for i in range(24):
            u = i / 23
            if u <= t:
                x = a[0] + (b[0] - a[0]) * u; y = a[1] + (b[1] - a[1]) * u - math.sin(u * math.pi) * 110
                d.ellipse((x - 11, y - 11, x + 11, y + 11), fill=ROSE)
        for (x, y), s in ((a, "PARIS"), (b, "FLORENCE")):
            d.ellipse((x - 24, y - 24, x + 24, y + 24), fill=WHITE); tag(d, x, y + 82, s)
        x = a[0] + (b[0] - a[0]) * t; y = a[1] + (b[1] - a[1]) * t - math.sin(t * math.pi) * 110
        painting(d, x, y - 90, 0.28)
        d.text((880, 650), "NOT TO SCALE", font=font(30), fill=STEEL, anchor="rm")
    return im

def shot_arrest(now, k):
    im, d = stage(now)
    r = REVEAL[0]; c = r + 0.19                    # r: "the painting is real", c: police
    if k < c:                                     # the examination
        d.rectangle((370, 1150, 710, 1180), fill=STEEL); d.line((420, 1180, 390, 1340), fill=STEEL, width=14); d.line((660, 1180, 690, 1340), fill=STEEL, width=14)
        painting(d, 540, 950, 0.75)
        lean = part(k, 0.02, 0.2)
        person(d, 60 + 170 * lean, 0.95, "top", arm=(410, 1010)); person(d, 1020 - 170 * lean, 0.95, None, arm=(670, 1010), face=-1)
        tag(d, 240, 640, "DEALER", lean); tag(d, 840, 640, "DIRECTOR", lean)
        if 0.22 < k < 0.48:
            x = 420 + 240 * part(k, 0.22, 0.48); d.ellipse((x - 70, 850, x + 70, 990), outline=WHITE, width=12); d.line((x + 48, 975, x + 100, 1060), fill=WHITE, width=16)
        stamp_mark(d, 1260, "REAL", k - r)
    else:                                         # police close in on Peruggia
        go = part(k, c, c + 0.1); walk = now if go < 1 else None
        person(d, 540, 1.1, "cap")
        person(d, -120 + 390 * go, 1.05, "police", walk, (430, 1060) if go >= 1 else None)
        person(d, 1200 - 390 * go, 1.05, "police", walk, (650, 1060) if go >= 1 else None, -1)
        tag(d, 540, 640, "PERUGGIA")
        stamp_mark(d, 1260, "ARRESTED", k - c - 0.1)
    return im

def shot_motive(now, k):
    im, d = stage(now)
    card(d, 300, 750, "HIS CLAIM", "“Napoleon took it”", "", k * 7)
    card(d, 780, 750, "THE RECORD", "Leonardo brought it", "", (k - 0.5) * 7)
    thread(d, (300, 625), (780, 625), (k - 0.55) * 4)
    person(d, 300, 0.85, "cap", arm=(440 + 20 * math.sin(now * 4), 1010))
    person(d, 800, 0.85, None, face=-1)
    stamp_mark(d, 1260, "FALSE", k - 0.78, 700)
    return im

def shot_verdict(now, k):
    im, d = stage(now)
    person(d, 540, 1.0, "cap")
    drop = part(k, 0, 0.15); open_ = part(k, 0.55, 0.75)
    for i in range(7):
        x = 300 + i * 80 - (1 if i < 4 else -1) * open_ * 420
        d.rectangle((x - 9, 640, x + 9, 640 + 700 * drop), fill=STEEL)
    for i in range(7):
        on = k * 14 > i; x = 165 + i * 125
        d.rounded_rectangle((x - 48, 560, x + 48, 640), 12, fill=WINE if on else CHAR, outline=STEEL, width=4)
        text(d, (x, 600), str(i + 1), 40)
    return im

def shot_loop(now, k):
    im, d = stage(now); frame(d, k, k < 0.4)
    if k > 0.15: painting(d, 540, 900, 0.3 + 0.7 * part(k, 0.15, 0.45))
    person(d, 180, 0.95, "beret"); person(d, 900, 0.95, "top", face=-1)
    stamp_mark(d, 1280, "CASE 002 NEXT", k - 0.6)
    return im

HEADS = {"date": ("CASE FILE 001", "THE LOUVRE", "CLOSED TO THE PUBLIC"), "take": ("THE THEFT", "IN PLAIN SIGHT"),
         "found": ("THE NEXT DAY", "GONE", "ONLY FOUR HOOKS LEFT"), "hunt": ("THE MANHUNT", "SUSPECTS"),
         "man": ("OVERLOOKED", "ONE MORE NAME"), "hidden": ("HIS PARIS APARTMENT", "HIDDEN", "OVER 2 YEARS"),
         "letter": ("LATE 1913", "A LETTER", "TO A DEALER IN FLORENCE"), "arrest": ("FLORENCE, DECEMBER 1913", "IT’S REAL"),
         "motive": ("HIS DEFENCE", "PATRIOTISM?"), "verdict": ("THE VERDICT", "ABOUT 7", "MONTHS SERVED"), "loop": ("REMEMBER", "THE DAY")}

# camera: (when in the shot, zoom, centre x, centre y); kept gentle so nothing is cut off
CAM = {"hook": [(0, 1.06, 540, 960), (1, 1.0, 540, 960)], "found": [(0.3, 1, 540, 960), (0.55, 1.07, 570, 920), (0.68, 1.02, 540, 960)],
       "man": [(0.2, 1, 540, 960), (0.45, 1.07, 540, 1000), (0.72, 1.01, 540, 960)], "letter": [(0.25, 1, 540, 960), (0.45, 1.07, 540, 930), (0.55, 1, 540, 960)],
       "hidden": [(0.4, 1, 540, 960), (0.9, 1.07, 590, 1020)]}

# sound effects: (when in the shot, kind)
CUES = {"hook": [(0.0, "thud"), (0.04, "lift"), (0.4, "steps")], "date": [(0.2, "thud"), (0.4, "steps")],
        "take": [(0.02, "steps"), (0.34, "lift"), (0.65, "steps")], "found": [(0.02, "steps"), (0.68, "thud")],
        "hunt": [(0.02, "paper"), (0.55, "paper")], "man": [(0.45, "paper"), (0.72, "thud"), (0.77, "steps")],
        "hidden": [(0.4, "lift"), (0.47, "click")], "letter": [(0.15, "paper"), (0.3, "paper"), (0.6, "click")],
        "arrest": [(0.05, "steps"), (0.76, "steps"), (0.87, "thud")], "motive": [(0.02, "paper"), (0.5, "paper"), (0.78, "thud")],
        "verdict": [(0.1, "thud"), (0.55, "lift")], "loop": [(0.3, "lift"), (0.6, "thud")]}
