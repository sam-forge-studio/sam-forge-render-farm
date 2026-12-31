"""One function per shot. Each returns a picture; captions and emblem are added afterwards."""
import math
import numpy as np
from PIL import Image, ImageDraw, ImageChops
from art import *

def zoom(im, z, cx=W / 2, cy=H / 2):
    """the cinema camera: a slow push toward one point"""
    w, h = W / z, H / z
    x = min(max(cx - w / 2, 0), W - w); y = min(max(cy - h / 2, 0), H - h)
    return im.resize((W * K, H * K), Image.BICUBIC, box=(x * K, y * K, (x + w) * K, (y + h) * K))

def stage(now, warm=False): return bokeh(backdrop(warm), now)
def road(d, y):
    d.line((0, y, W, y), fill=(52, 92, 74), width=4)
def bars(im, h=150):
    d = D(im); d.rectangle((0, 0, W, h), fill=(0, 0, 0)); d.line((0, h, W, h), fill=(60, 48, 20), width=3)

def face(now, kind="buyer", mood="calm", look=0, step=0, seed=0.0):
    return person(kind, mood, (now + seed) % 3.1 < 0.13, look, step)

def city(im, shift, y=1180):
    """far lights that slide slower than the road, for depth"""
    d = D(im)
    for i in range(16):
        x = (i * 110 - shift) % 1500 - 200; h = 90 + (i * 73) % 190
        d.rectangle((x, y - h, x + 78, y), fill=(9, 24, 20))
        for j in range(int(h // 45)): d.rectangle((x + 16 + (i + j) % 3 * 16, y - h + 18 + j * 42, x + 28 + (i + j) % 3 * 16, y - h + 30 + j * 42), fill=(120, 96, 44))

def closeup(now, kind, mood, k, look=0):
    im = stage(now, True); place(im, face(now, kind, mood, look), 540, 2560, 2050)
    return zoom(im, 1.0 + 0.07 * k, 540, 760)

def hook(now, k):
    on = S(now / 0.5); im = stage(now)
    car(im, 500 + 20 * k, 1270, 1040, spin=now * 160, lit=0.85 + 0.15 * S(now), sheen=now * 0.55)
    lx, ly = 500 + 20 * k + 462, 1067
    im = light(im, [(lx, ly), (W + 200, ly - 170), (W + 200, ly + 210)], (255, 214, 130), 0.75 * on, 46)
    im = light(im, [(lx - 40, ly - 25), (lx + 40, ly - 25), (lx + 40, ly + 25), (lx - 40, ly + 25)], (255, 240, 200), on, 34)
    im = zoom(im, 1.0 + 0.16 * k, 680, 1050); d = D(im)
    text(d, (W / 2, 330), "THEY SHOWED YOU", 74); text(d, (W / 2, 440), "THE CAR.", 132, GOLD)
    a = S((k - 0.3) * 6)
    if a > 0.02:
        text(d, (W / 2, 610), "NOT THE DEBT.", int(70 + 56 * pop(a)), RED)
    return im

def dream(now, k):
    im = stage(now, True); im = light(im, [(120 + 700 * k, 0), (330 + 700 * k, 0), (-60 + 700 * k, 1300), (-270 + 700 * k, 1300)], (120, 90, 40), 0.5, 60)
    city(im, 260 * k, 1120); d = D(im); road(d, 1360)
    for i in range(10):
        x = (i * 230 - now * 420) % 1600 - 250; d.line((x, 1450, x - 90, 1520), fill=(70, 62, 34), width=12)
    car(im, 760 - 420 * k, 1360, 1750, spin=now * 260, sheen=now * 0.45)
    im = zoom(im, 1.02 + 0.1 * k, 540, 1000); bars(im); d = D(im)
    for at, s in ((0.02, "BLACK PAINT."), (0.2, "WARM LIGHTS."), (0.38, "THAT NEW SMELL.")):
        if at <= k < at + 0.18 or (at == 0.38 and k >= at): text(d, (W / 2, 370), s, 86, PALE)
    return im

def perfect(now, k):
    im = stage(now, True)
    for i in range(14):                                                     # rays of the perfect moment
        a = i * math.pi / 7 + now * 0.12
        im = light(im, [(540, 900), (540 + 1500 * math.cos(a), 900 + 1500 * math.sin(a)), (540 + 1500 * math.cos(a + .14), 900 + 1500 * math.sin(a + .14))], (90, 66, 20), 0.35, 20) if i % 2 == 0 else im
    road(D(im), 1340)
    car(im, 610, 1340, 940, sheen=now * 0.4); place(im, face(now, mood="wow" if k < 0.4 else "smile", look=1), 215, 1350, 760)
    im = zoom(im, 1.0 + 0.12 * k, 420, 900); d = D(im)
    text(d, (W / 2, 340), "YOU MADE IT.", 108, GOLD)
    return im

def price_tag(im, now, cx, top, q):
    tag = Image.new("RGBA", (1320, 800), (0, 0, 0, 0)); d = D(tag)
    d.rounded_rectangle((10, 40, 650, 390), 56, fill=(246, 214, 130), outline=(255, 244, 210), width=8)
    d.text((330, 170), "$400", font=font(160), fill=INK, anchor="mm"); d.text((330, 310), "a month*", font=font(66), fill=(60, 46, 16), anchor="mm")
    d.ellipse((306, 56, 354, 92), fill=INK)
    tag = tag.rotate(5 * math.sin(now * 2.6), Image.BICUBIC, center=(660, 148))
    tag = tag.resize((max(int(1320 * q), 2), max(int(800 * q), 2)), Image.LANCZOS)
    im.paste(tag, (int(cx * K - tag.width / 2), int(top * K)), tag)

def offer(now, k):
    """wide, salesman close, the tag slides over, buyer close"""
    if 0.2 <= k < 0.36:
        return closeup(now, "seller", "smile", (k - 0.2) / 0.16, -1)
    if k >= 0.76:
        j = (k - 0.76) / 0.24; im = closeup(now, "buyer", "smile" if j < 0.5 else "calm", j, 1)
        price_tag(im, now, 800, 1150, 0.55); text(D(im), (W / 2, 190), "SOUNDS SMALL.", 92, PALE)
        return im
    im = stage(now, True); road(D(im), 1340)
    walk = S(k / 0.18)
    place(im, face(now, mood="calm", look=1), 250, 1350, 660)
    place(im, face(now, "seller", "smile", -1, math.sin(now * 9) if walk < 1 else 0, 1.4), 1180 - 350 * walk, 1350, 700)
    if k >= 0.36:
        a = S((k - 0.36) / 0.2); price_tag(im, now, 830 - 290 * a, 640 - 360 * a, 0.35 + 0.65 * pop(a))
    return zoom(im, 1.0 + 0.1 * k, 540, 900)

def months(now, k, deposit, filled):
    """sixty tiles, one for every payment"""
    im = stage(now); d = D(im)
    text(d, (W / 2, 250), "AN EXAMPLE", 84, GOLD)
    a = pop(deposit * 2.5)
    if a > 0.01:
        d.rounded_rectangle((540 - 330 * a, 420 - 70 * a, 540 + 330 * a, 420 + 70 * a), 44, fill=DEEP, outline=GREEN, width=6)
        text(d, (W / 2, 420), "DOWN  $2,000", int(68 * a), WHITE)
    n = int(round(60 * min(max(filled, 0), 1)))
    for i in range(60):
        x, y = 122 + (i % 6) * 142, 545 + (i // 6) * 64
        on = i < n
        d.rounded_rectangle((x, y, x + 126, y + 50), 14, fill=GOLD if on else (14, 32, 27), outline=PALE if on else (40, 76, 62), width=3)
        if on: d.text((x + 63, y + 25), "$400", font=font(26), fill=INK, anchor="mm")
    if n:
        text(d, (W / 2, 1245), "MONTH %d" % n, 74, WHITE); text(d, (W / 2, 1350), "${:,} paid".format(2000 + 400 * n), 88, GREEN)
    return zoom(im, 1.0 + 0.04 * k, 540, 900)

def question(now, k):
    """the signing: the point of no return"""
    im = stage(now); d = D(im)
    d.rounded_rectangle((150, 560, 930, 1380), 26, fill=(236, 230, 212), outline=PALE, width=6)
    d.text((540, 645), "AUTO LOAN AGREEMENT", font=font(44), fill=INK, anchor="mm")
    for i in range(6): d.rounded_rectangle((220, 725 + i * 62, 860 - (i % 3) * 70, 743 + i * 62), 9, fill=(176, 170, 152))
    d.text((220, 1140), "$400 × 60 months", font=font(46), fill=(120, 80, 10), anchor="lm")
    d.line((220, 1290, 860, 1290), fill=INK, width=5); d.text((220, 1325), "SIGN HERE", font=font(30), fill=(110, 104, 90), anchor="lm")
    p = min(max((k - 0.25) / 0.65, 0), 1)
    sig = [(250 + 520 * t, 1250 - 46 * math.sin(t * 23) * (1 - 0.5 * t) - 18 * math.sin(t * 9)) for t in (i / 120 for i in range(121))]
    n = int(p * 120)
    if n > 1: d.line(sig[:n + 1], fill=(20, 42, 110), width=9, joint="curve")
    x, y = sig[n]; y -= 0 if 0 < p < 1 else 40 + 10 * math.sin(now * 4)
    d.polygon([(x, y), (x + 14, y - 44), (x + 44, y - 14)], fill=(215, 190, 130))
    d.line((x + 28, y - 28, x + 250, y - 250), fill=(30, 36, 40), width=48); d.line((x + 28, y - 28, x + 250, y - 250), fill=GOLD, width=8)
    d.ellipse((x + 55, y - 110, x + 205, y + 20), fill=SKIN, outline=(176, 116, 84), width=5)
    d.line((x + 160, y - 20, x + 620, y + 330), fill=(70, 58, 36) , width=10)
    d.line((x + 150, y - 30, x + 90, y - 80), fill=SKIN, width=44)
    im = zoom(im, 1.0 + 0.12 * k, 540, 1000); d = D(im)
    text(d, (W / 2, 250), "THE MATH", 120, WHITE); text(d, (W / 2, 390), "HE DIDN’T SAY", 92, GOLD)
    return im

def total_(now, k, age, price, interest=0.0):
    """26 blocks of $1,000: deposit, borrowed, interest"""
    im = stage(now)
    if age >= 0: im = light(im, [(90, 280), (990, 280), (990, 560), (90, 560)], (150, 30, 20), 0.75 * math.exp(-1.6 * age) + 0.2, 110)
    d = D(im); sx = 34 * math.exp(-7 * max(age, 0)) * math.sin(max(age, 0) * 80)
    if age >= 0:
        v = int(26000 * min(S(age / 0.45), 1))
        text(d, (W / 2 + sx, 240), "YOU PAY", 64, GREY)
        text(d, (W / 2 + sx, 390), "${:,}".format(v), int(140 + 60 * pop(age / 0.35)), WHITE)
        if price > 0: text(d, (W / 2, 535), "PRICE TAG  $20,000", 60, GOLD)
        split = price > 0.25
        for i in range(26):
            a = S((age - 0.15 - i * 0.055) / 0.25)
            if a <= 0: continue
            col = ((GREEN if i < 2 else GOLD if i < 20 else RED) if split else GOLD)
            x = 100 + (i % 4) * 225; y = 1110 - (i // 4) * 78 - 260 * (1 - a)
            if i >= 20 and interest > 0: y -= 14 * pop(interest * 2)
            d.rounded_rectangle((x, y, x + 205, y + 64), 12, fill=col, outline=INK, width=4)
            d.text((x + 102, y + 32), "$1,000", font=font(34), fill=INK, anchor="mm")
        if split:
            text(d, (W / 2, 1220), "$2,000 DEPOSIT", 46, GREEN); text(d, (W / 2, 1285), "$18,000 BORROWED", 46, GOLD)
            text(d, (W / 2, 1360), "$6,000 MOSTLY INTEREST" if interest > 0 else "$6,000 EXTRA", int(56 + 8 * pop(interest * 3)), RED)
    return zoom(im, 1.0 + 0.04 * k, 540, 800)

def worth(now, k, under):
    """an illustration, not data: what you owe against what the car could sell for"""
    im = stage(now); d = D(im)
    text(d, (W / 2, 260), "WHILE YOU PAY", 84); text(d, (W / 2, 1345), "ILLUSTRATION, NOT REAL DATA", 34, GREY)
    X = lambda t: 110 + 860 * t
    owe = lambda t: 620 + 560 * t ** 1.25
    val = lambda t: 520 + 520 * (1 - math.exp(-3.6 * t)) / (1 - math.exp(-3.6)) * 0.93
    d.line((110, 440, 110, 1250), fill=(70, 100, 88), width=5); d.line((110, 1250, 990, 1250), fill=(70, 100, 88), width=5)
    n = max(int(80 * S(k * 1.4)), 2); ts = [i / 80 for i in range(n)]
    if under > 0:
        low = [t for t in ts if val(t) > owe(t)]
        if len(low) > 2:
            d.polygon([(X(t), owe(t)) for t in low] + [(X(t), val(t)) for t in reversed(low)], fill=(int(30 + 80 * S(under * 3)), 22, 20))
    d.line([(X(t), owe(t)) for t in ts], fill=GOLD, width=14, joint="curve"); d.line([(X(t), val(t)) for t in ts], fill=GREEN, width=14, joint="curve")
    for fun, col in ((owe, GOLD), (val, GREEN)):
        t = ts[-1]; d.ellipse((X(t) - 16, fun(t) - 16, X(t) + 16, fun(t) + 16), fill=col)
    for x, col, label in ((300, GOLD, "YOU OWE"), (760, GREEN, "CAR’S VALUE")):
        d.ellipse((x - 205, 358, x - 177, 386), fill=col); text(d, (x + 15, 372), label, 46, col)
    if under > 0.3: text(d, (W / 2, 465), "YOU OWE MORE THAN IT’S WORTH", 54, RED)
    return zoom(im, 1.0 + 0.03 * k, 540, 800)

def follow(now, k):
    im = stage(now); d = D(im); road(d, 1200)
    for i in range(14):
        x = (i * 170 - now * 620) % 1400 - 150; d.line((x, 1250, x - 60, 1300), fill=(40, 70, 58), width=8)
    x = 560 + 330 * S(k); car(im, x, 1200, 620, spin=now * 500)
    d = D(im); links = 7; tail = x - 320
    bx = tail - 270 + 30 * math.sin(now * 3)
    for i in range(links):
        lx = tail + (bx + 100 - tail) * i / links; ly = 1095 + 60 * (i / links) ** 2
        d.ellipse((lx - 34, ly - 17, lx + 10, ly + 17), outline=(190, 150, 90), width=9)
    d.ellipse((bx - 120, 960, bx + 120, 1200), fill=(52, 14, 12), outline=RED, width=10)
    text(d, (bx, 1080), "DEBT", 68, WHITE)
    im = light(im, [(bx - 150, 930), (bx + 150, 930), (bx + 150, 1230), (bx - 150, 1230)], (120, 20, 14), 0.35, 70)
    d = D(im); text(d, (W / 2, 330), "IT CAN FOLLOW YOU", 72, RED)
    return zoom(im, 1.0 + 0.08 * k, 480, 1000)

def formula(now, k, step):
    """step 0..4 reveals one line at a time"""
    im = stage(now, True); d = D(im)
    text(d, (W / 2, 250), "BEFORE YOU SIGN", 88, GOLD)
    rows = (("MONTHLY PAYMENT", "$400", WHITE), ("×  NUMBER OF MONTHS", "60", WHITE), ("+  DEPOSIT", "$2,000", WHITE), ("+  ANY FEES", "add yours", GREY), ("=  TRUE TOTAL", "$26,000 + fees", GREEN))
    for i, (a, b, col) in enumerate(rows):
        q = S(step - i + 1) if i else S(step * 2 + 0.2)
        if q <= 0.01: continue
        y = 450 + i * 185; x = -40 * (1 - q)
        d.rounded_rectangle((90 + x, y - 78, 990 + x, y + 78), 38, fill=(10, 30, 24) if i < 4 else (14, 54, 38), outline=GOLD if i < 4 else GREEN, width=4 if i < 4 else 8)
        text(d, (540 + x, y - 32), a, 40, GREY if i < 4 else WHITE); text(d, (540 + x, y + 28), b, 66, col)
    i = min(int(math.ceil(step - 0.001)), 4); part = step - (i - 1) if i else 1.0
    punch = math.sin(math.pi * min(max(part, 0), 1)) if i else 0.0
    y = 450 + i * 185; press = 1 - abs(math.sin(now * 5)) * punch
    if punch > 0.05:
        fx, fy = 880 + 30 * (1 - press), y + 20 + 30 * (1 - press)
        d.line((fx, fy, fx + 190, fy + 200), fill=SKIN, width=58); d.ellipse((fx - 29, fy - 29, fx + 29, fy + 29), fill=SKIN)
        d.line((fx + 170, fy + 180, fx + 330, fy + 350), fill=(34, 54, 48), width=110)
    return zoom(im, 1.0 + 0.12 * punch, 540, y)

def motive(now, k, honest):
    """three shots: looking at the car, close on his face, walking away"""
    if 0.36 <= k < 0.62:
        im = closeup(now, "buyer", "calm" if k < 0.5 else "smile", (k - 0.36) / 0.26)
    else:
        im = stage(now, True)
        im = light(im, [(540 + 560 * math.cos(t / 20 * 6.283), 1250 + 340 * math.sin(t / 20 * 6.283)) for t in range(20)], (180, 120, 34), 0.45, 160)
        d = D(im); d.rectangle((0, 1290, W, H), fill=(3, 8, 6)); road(d, 1290)
        if k < 0.36:
            car(im, 760, 1290, 620, sheen=now * 0.4); place(im, face(now, look=1), 250, 1300, 700)
            im = zoom(im, 1.0 + 0.2 * k, 480, 1000)
        else:
            j = (k - 0.62) / 0.38
            place(im, face(now, "seller", "worry", 1, 0, 1.4), 200, 1300, 560)
            place(im, face(now, mood="smile", step=math.sin(now * 8)), 470 + 430 * j, 1300, 660 + 140 * j)
    d = D(im)
    if not honest:
        text(d, (W / 2, 300), "WANT NICE THINGS.", 80)
        if k > 0.25: text(d, (W / 2, 420), "DON’T BUY BLIND.", 88, GOLD)
    else:
        text(d, (W / 2, 300), "NO PROMISES", 92, GOLD); text(d, (W / 2, 420), "JUST FEWER BLIND SPOTS", 56)
    return im

def loop(now, k):
    """another shiny thing, then the lights of the first frame"""
    j = S((k - 0.45) / 0.55); im = stage(now)
    car(im, 1500 - 1030 * S(k * 1.3), 1220, 920, spin=-now * 300 * (1 - S(k * 1.3)), lit=1 - 0.55 * j, sheen=now * 0.5)
    d = D(im)
    if k < 0.8: text(d, (W / 2, 360), "NEXT TIME IT SHINES", 74, PALE)
    return zoom(im, 1.0 + 0.04 * (1 - j), 680, 1050)

def guess(now, k):
    """the challenge: three answers and a running timer"""
    im = stage(now); d = D(im)
    text(d, (W / 2, 260), "GUESS THE", 100); text(d, (W / 2, 390), "REAL TOTAL", 120, GOLD)
    text(d, (W / 2, 520), "$2,000 DOWN + $400 × 60", 56, PALE)
    for i, (letter, v) in enumerate((("A", "$22,000"), ("B", "$24,000"), ("C", "$26,000"))):
        q = pop(min(max(k * 4 - i * 0.5, 0), 1))
        if q <= 0.01: continue
        y = 690 + i * 210; w = 340 * q
        d.rounded_rectangle((540 - w, y - 80, 540 + w, y + 80), 50, fill=(8, 44, 32), outline=BRAND, width=8)
        text(d, (540, y), letter + "   " + v, int(80 * min(q, 1)) or 8)
    d.rounded_rectangle((190, 1300, 190 + 700 * max(1 - k, 0.02), 1322), 11, fill=GOLD)
    return im
