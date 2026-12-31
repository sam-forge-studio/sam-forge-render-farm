"""PYRAX graphics drawn natively in 4K (2160x3840) on top of the scenes. Coordinates are on a 1080x1920 page."""
import math, functools, os
from PIL import Image, ImageDraw, ImageFont
K = 2
ORANGE = (228, 91, 40)                      # PYRAX #E45B28
INK = (14, 10, 10); WHITE = (255, 250, 244)

@functools.lru_cache(maxsize=None)
def font(n):
    for p in (os.path.dirname(os.path.abspath(__file__)) + "/fonts/Montserrat-Black.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"):
        if os.path.exists(p): return ImageFont.truetype(p, int(n))

def S(t):
    t = min(max(t, 0.0), 1.0); return t * t * (3 - 2 * t)

class Page:
    def __init__(self, im): self.d = ImageDraw.Draw(im)
    def box(self, b, r, fill, outline=None, width=0):
        self.d.rounded_rectangle([v * K for v in b], r * K, fill=fill, outline=outline, width=width * K)
    def text(self, x, y, s, n, fill=WHITE, max_w=960, stroke=5):
        n = max(int(n), 8)
        while font(n).getlength(s) > max_w and n > 10: n -= 2
        self.d.text((x * K, y * K), s, font=font(n * K), fill=fill, anchor="mm", stroke_width=stroke * K, stroke_fill=INK)

def draw(im, plan, now):
    g = Page(im)
    p = max((q for q in plan if q["start"] <= now + 1e-6), key=lambda q: q["start"])
    pic, age = p["pic"], now - p["start"]
    at = lambda name: next(q["start"] for q in plan if q["label"] == name)
    g.box((50, 70, 300, 140), 35, INK, ORANGE, 5); g.text(175, 105, "PYRAX", 36, stroke=0)
    if p["label"]:
        size = 100 * (1.6 - 0.6 * S(age / 0.2))
        g.text(540, 265, p["label"], size, stroke=7)
        g.box((540 - 130 * S(age / 0.3), 340, 540 + 130 * S(age / 0.3), 354), 7, ORANGE)
    if pic == "guess":
        k = min(age / max(p["end"] - p["start"], 0.1), 1)
        g.text(540, 500, "DEEP OCEAN TSUNAMI:", 62); g.text(540, 595, "HOW FAST?", 110, ORANGE)
        for i, s in enumerate(("A   CAR", "B   TRAIN", "C   JET PLANE")):
            q = S(k * 4 - i * 0.6)
            if q > 0.02:
                y = 770 + i * 165
                g.box((540 - 340 * q, y - 65, 540 + 340 * q, y + 65), 45, INK, ORANGE, 6); g.text(540, y, s, 66 * q, stroke=0)
        g.box((190, 1215, 190 + 700 * max(1 - k, 0.02), 1233), 9, ORANGE)
    deep, up, told = at("500 MPH"), at("UP"), at("SHE SPOKE UP")
    if deep <= now < told:                                         # wave tracker: speed falls, height climbs
        k = S((now - at("IT SLOWS") + 0.8) / max(up - at("IT SLOWS") + 1.0, 0.5))
        g.box((90, 1030, 990, 1260), 34, INK, ORANGE, 4)
        for y, name, v, word in ((1100, "SPEED", 1 - 0.8 * k, "500 MPH" if k < 0.05 else "SLOWING"), (1190, "HEIGHT", 0.06 + 0.94 * k, "ABOUT 1 FT" if k < 0.05 else "RISING")):
            g.text(215, y, name, 36, stroke=0); g.box((320, y - 24, 700, y + 24), 20, (52, 40, 38)); g.box((320, y - 24, 320 + 380 * max(v, 0.05), y + 24), 20, ORANGE)
            g.text(845, y, word, 36, max_w=250, stroke=0)
    start, stop = at("SHAKING?"), next(q["start"] for q in plan if q["pic"] == "ruin")
    if start <= now < stop:                                        # survival card: easy to screenshot
        rows = [("GROUND SHAKES HARD OR LONG", start), ("SEA ROARS", at("ROARING?")), ("SEA PULLS BACK", at("PULLING BACK?"))]
        shown = [r for r, t in rows if now >= t]
        g.box((90, 420, 990, 470 + 92 * len(shown)), 34, INK, ORANGE, 5)
        for i, r in enumerate(shown):
            y = 492 + i * 92; g.box((125, y - 28, 181, y + 28), 14, ORANGE); g.text(153, y, "!", 40, stroke=0); g.text(575, y, r, 42, max_w=750, stroke=0)
        if now >= at("HIGH GROUND"):
            g.box((90, 790, 990, 920), 34, ORANGE); g.text(540, 832, "RUN FOR HIGH GROUND", 58, max_w=860, stroke=0); g.text(540, 889, "DON’T WAIT FOR A SIREN", 34, stroke=0)
