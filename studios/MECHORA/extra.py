"""Cinematic layers: glow, glass, inflator cutaway, belt split screen, baby seat."""
import math, numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageChops
from scenes import *
import driver
from depth import solid, orb, stage

def glow(im, amount=0.55):
    small = im.resize((W // 8, H // 8), Image.BOX).point(lambda v: max(v - 110, 0) * 2)
    halo = small.filter(ImageFilter.GaussianBlur(5)).resize((W, H), Image.BILINEAR)
    return Image.blend(im, ImageChops.screen(im, halo), amount)

def shards(d, x, y, age, n=60):
    if not 0 < age < 1.6: return
    r = np.random.default_rng(5)
    for _ in range(n):
        a = r.uniform(1.6, 4.7); v = r.uniform(150, 800); s = r.uniform(5, 22); spin = r.uniform(-9, 9) * age
        px = x + math.cos(a) * v * age; py = y + math.sin(a) * v * age + 420 * age * age
        q = [(px + math.cos(spin + k * 2.1) * s, py + math.sin(spin + k * 2.1) * s) for k in range(3)]
        d.polygon(q, outline=(217, 251, 255), fill=(60, 120, 140) if s > 14 else None)

def inflator(now, fire, gas):
    """fire 0..1: pulse travels in and lights the charge. gas 0..1: gas fills the folded bag."""
    im = stage(now, 0, 1420); d = ImageDraw.Draw(im); cy = 1000
    can = [(300, cy - 230), (780, cy - 230), (858, cy - 198), (890, cy - 120), (890, cy + 120), (858, cy + 198), (780, cy + 230), (300, cy + 230), (222, cy + 198), (190, cy + 120), (190, cy - 120), (222, cy - 198)]
    solid(im, can, (52, 70, 84)); solid(im, [(540 + (x - 540) * 0.86, cy + (y - cy) * 0.78) for x, y in can], (12, 24, 32), False); d = ImageDraw.Draw(im)
    for i in range(9):                                                       # folded bag above
        y = cy - 270 - i * 17 - gas * i * 14; w = 250 + gas * 190
        d.line([(540 - w + k * w / 6, y + (k % 2) * (26 - 14 * gas)) for k in range(13)], fill=(214, 224, 234), width=9, joint="curve")
    end = 190 + 270 * min(fire * 2, 1)
    d.line((0, cy, 190, cy), fill=(52, 80, 96), width=18); d.line((190, cy, end, cy), fill=CYAN, width=10)
    d.ellipse((end - 20, cy - 20, end + 20, cy + 20), fill=ICE)
    lit = S(fire * 2 - 1); r = np.random.default_rng(3)
    for _ in range(46):                                                      # chemical pellets
        x = 540 + r.uniform(-130, 130); y = cy + r.uniform(-130, 130); hot = lit > r.uniform(0, 1)
        col = (255, int(r.uniform(110, 210)), 40) if hot else (96, 108, 126)
        d.ellipse((x - 22, y - 22, x + 22, y + 22), fill=tuple(v // 2 for v in col)); d.ellipse((x - 19, y - 21, x + 15, y + 13), fill=col); d.ellipse((x - 11, y - 15, x - 1, y - 5), fill=tuple(min(v + 90, 255) for v in col))
    for n in range(3):
        q = (90 + n * 70) * lit
        if lit > 0: d.ellipse((540 - q, cy - q, 540 + q, cy + q), outline=(255, 180 - n * 40, 60), width=8)
    for i in range(int(150 * gas)):
        u = (now * 1.6 + i * 0.137) % 1; x = 540 + math.sin(i * 12.9) * (120 + 300 * u); y = cy - 120 - u * 290; q = 6 + u * 16
        d.ellipse((x - q, y - q, x + q, y + q), outline=(150, 220, 235), width=4)
    text(d, (W / 2, 1300), "INFLATOR, CUT OPEN", 56, ICE)
    return im

def split(now, k):
    """Same crash twice, slowly. The dotted line is the path of the head."""
    out = stage(now)
    for x0, belt, title in ((0, True, "BELT + BAG"), (540, False, "BAG ONLY")):
        move = S((k - 0.15) * 1.3)
        start, far = 0.0, (0.15 if belt else 0.95)
        lean = start + (far - start) * move
        im, d, c = side(now, (-80, -40, 1.9, 0), bag=S(k * 4), crush=1.0, belt=belt, barrier=False, lean=lean)
        out.paste(im.crop((270, 0, 810, H)), (x0, 0))
        d = ImageDraw.Draw(out); col = CYAN if belt else RED
        path = []
        for i in range(15):
            hx, hy = driver.pose(start + (lean - start) * i / 14)[0]
            px, py = c.p(hx, hy - 48); path.append((px - 270 + x0, py))
        for px, py in path[::2]: d.ellipse((px - 7, py - 7, px + 7, py + 7), fill=col)
        ex, ey = path[-1]
        d.ellipse((ex - 14, ey - 14, ex + 14, ey + 14), outline=col, width=6)
        d.text((x0 + 270, 1270), title, font=font(58), fill=col, anchor="mm", stroke_width=5, stroke_fill=INK)
        d.text((x0 + 270, 1340), "held in place" if belt else "slides too far", font=font(38), fill=ICE, anchor="mm", stroke_width=4, stroke_fill=INK)
    ImageDraw.Draw(out).line((540, 520, 540, 1400), fill=(178, 196, 214), width=6)
    return out

def baby(now, k):
    """Front seat seen from the side. Car front is on the left, so the rear-facing baby looks to the right."""
    im = stage(now, 0, 1300); d = ImageDraw.Draw(im); rim = (150, 166, 188); seat = (52, 64, 86)
    d.line((60, 1300, 1020, 1300), fill=(52, 66, 84), width=8)
    solid(im, [(60, 850), (300, 870), (390, 960), (370, 1060), (240, 1100), (60, 1150)], (40, 58, 76))   # dashboard
    d.rounded_rectangle((180, 882, 330, 930), 20, fill=(16, 40, 52), outline=CYAN, width=6)                                       # airbag panel
    d.text((255, 965), "AIRBAG", font=font(34), fill=CYAN, anchor="mm", stroke_width=4, stroke_fill=INK)
    solid(im, [(835, 645), (905, 645), (925, 690), (925, 1180), (815, 1180), (815, 690)], seat)
    solid(im, [(520, 1170), (925, 1170), (925, 1260), (520, 1260), (500, 1215)], seat)
    shell = [(430, 790), (492, 772), (545, 880), (590, 1010), (700, 1050), (800, 1010), (815, 1070), (735, 1160), (600, 1175), (500, 1120), (445, 990)]
    solid(im, shell, (104, 140, 158))
    d.line([(470, 805), (522, 900), (568, 1035), (690, 1080), (792, 1045)], fill=(34, 46, 68), width=40, joint="curve")
    d.line([(566, 960), (610, 1056)], fill=CYAN, width=70); d.line([(610, 1056), (700, 1040)], fill=CYAN, width=52); d.line([(700, 1040), (752, 990)], fill=CYAN, width=40)
    for x, y, q in ((610, 1056, 35), (700, 1040, 24), (752, 990, 20), (566, 960, 35)): d.ellipse((x - q, y - q, x + q, y + q), fill=CYAN)
    d.ellipse((490, 855, 596, 961), fill=(232, 168, 124), outline=INK, width=5)
    d.line([(556, 955), (598, 1030)], fill=(30, 40, 60), width=12)
    d.arc((450, 700, 830, 1100), 215, 345, fill=(190, 206, 228), width=18)
    r = int(95 + 12 * math.sin(now * 7)); cx, cy = 255, 905
    a = min(k * 4, 1.0); q = int(r * (1.8 - 0.8 * a))
    d.ellipse((cx - q, cy - q, cx + q, cy + q), outline=RED, width=18)
    d.line((cx - q * .7, cy + q * .7, cx + q * .7, cy - q * .7), fill=RED, width=18)
    text(d, (W / 2, 620), "REAR-FACING SEAT: NEVER HERE", 48, ICE, True)
    return im
