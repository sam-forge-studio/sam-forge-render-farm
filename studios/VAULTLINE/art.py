"""VAULTLINE look: black, deep green and gold. Sprites are drawn once at 2x, then moved by a camera."""
import math, os, functools
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops
W, H = 1080, 1920
INK = (5, 9, 8); GOLD = (240, 190, 72); PALE = (255, 232, 178); GREEN = (46, 204, 135); DEEP = (13, 46, 36); RED = (255, 84, 68); WHITE = (244, 246, 240); GREY = (150, 166, 158); SKIN = (232, 168, 124)

@functools.lru_cache(maxsize=None)
def font(n):
    for p in ("fonts/Montserrat-Black.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"):
        if os.path.exists(p): return ImageFont.truetype(p, int(n))

K = 2
BRAND = (22, 132, 91)                       # VAULTLINE emerald #16845B
class D:
    """draws the 1080x1920 layout straight onto a 2160x3840 picture"""
    def __init__(self, im): self.d = ImageDraw.Draw(im)
    def _c(self, v): return [tuple(a * K for a in p) for p in v] if isinstance(v[0], (tuple, list)) else [a * K for a in v]
    def ellipse(self, b, fill=None, outline=None, width=1): self.d.ellipse(self._c(b), fill=fill, outline=outline, width=width * K)
    def rectangle(self, b, fill=None, outline=None, width=1): self.d.rectangle(self._c(b), fill=fill, outline=outline, width=width * K)
    def rounded_rectangle(self, b, r=0, fill=None, outline=None, width=1): self.d.rounded_rectangle(self._c(b), r * K, fill=fill, outline=outline, width=width * K)
    def polygon(self, p, fill=None): self.d.polygon(self._c(p), fill=fill)
    def line(self, p, fill=None, width=1, joint=None): self.d.line(self._c(p), fill=fill, width=width * K, joint=joint)
    def textlength(self, s, font): return font.getlength(s)
    def text(self, xy, s, font, fill, anchor="mm", stroke_width=0, stroke_fill=None):
        self.d.text((xy[0] * K, xy[1] * K), s, font=globals()["font"](font.size * K), fill=fill, anchor=anchor, stroke_width=stroke_width * K, stroke_fill=stroke_fill)

def text(d, xy, s, n, fill=WHITE, max_w=W - 90):
    while d.textlength(s, font=font(n)) > max_w: n -= 3
    d.text(xy, s, font=font(n), fill=fill, anchor="mm", stroke_width=5, stroke_fill=INK)

def S(t):
    t = min(max(t, 0.0), 1.0); return t * t * (3 - 2 * t)
def pop(t):
    t = min(max(t, 0.0), 1.0); return 1 + 2.7 * (t - 1) ** 3 + 1.7 * (t - 1) ** 2

def gradient(w, h, top, bot):
    t = np.linspace(0, 1, h)[:, None]
    return Image.fromarray((np.array(top, float) * (1 - t) + np.array(bot, float) * t).astype(np.uint8)[:, None, :]).resize((w, h))

@functools.lru_cache(maxsize=None)
def backdrop(warm=False):
    y, x = np.mgrid[0:H // 4, 0:W // 4] * 4.0
    base = np.array((8, 20, 17.)) * (1 - (y / H))[..., None] + np.array((2, 4, 4.)) * (y / H)[..., None]
    glow = np.exp(-np.hypot((x - 540) / 1.25, y - 900) / 360)[..., None]
    base += glow * np.array((110, 78, 22.) if warm else (16, 76, 56.))
    return Image.fromarray(np.clip(base, 0, 255).astype(np.uint8)).resize((W * K, H * K), Image.BICUBIC)

@functools.lru_cache(maxsize=None)
def dots(seed, n, lo, hi, blur):
    r = np.random.default_rng(seed); im = Image.new("RGB", (W * K, H * K), (0, 0, 0)); d = D(im)
    for _ in range(n):
        x, y, q = r.uniform(0, W), r.uniform(0, H), r.uniform(lo, hi); k = r.uniform(.25, .75)
        for o in (0, -H, H): d.ellipse((x - q, y + o - q, x + q, y + o + q), fill=tuple(int(c * k * .55) for c in (GOLD if r.random() < .6 else GREEN)))
    return im.filter(ImageFilter.GaussianBlur(blur * K))

def bokeh(im, now):
    for seed, n, lo, hi, blur, speed in ((3, 70, 2, 6, 1.5, 14), (9, 14, 16, 42, 14, 30)):
        im = ImageChops.screen(im, ImageChops.offset(dots(seed, n, lo, hi, blur), 0, -int(now * speed * K) % (H * K)))
    return im

def light(im, poly, colour, strength, blur=30):
    """soft additive light: headlights, beams, glows"""
    m = Image.new("L", (W // 4, H // 4), 0)
    ImageDraw.Draw(m).polygon([(x / 4, y / 4) for x, y in poly], fill=int(255 * min(max(strength, 0), 1)))
    m = m.filter(ImageFilter.GaussianBlur(blur / 4)).resize((W * K, H * K), Image.BILINEAR)
    return ImageChops.screen(im, Image.composite(Image.new("RGB", im.size, colour), Image.new("RGB", im.size, 0), m))

class Art:
    """an RGBA sprite drawn at 2x with soft shading and rim light"""
    def __init__(s, w, h): s.im = Image.new("RGBA", (w * 2, h * 2), (0, 0, 0, 0))
    def mask(s, pts=None, box=None, r=0):
        m = Image.new("L", s.im.size, 0); d = ImageDraw.Draw(m)
        if pts: d.polygon([(x * 2, y * 2) for x, y in pts], fill=255)
        elif r: d.rounded_rectangle([v * 2 for v in box], r * 2, fill=255)
        else: d.ellipse([v * 2 for v in box], fill=255)
        return m
    def fill(s, m, top, bot, rim=None, width=4):
        x0, y0, x1, y1 = m.getbbox(); g = gradient(x1 - x0, y1 - y0, top, bot).convert("RGBA")
        s.im.paste(g, (x0, y0), m.crop((x0, y0, x1, y1)))
        if rim:
            band = ImageChops.subtract(m, ImageChops.offset(m, -width, width * 2))
            s.im.paste(Image.new("RGBA", s.im.size, rim + (255,)), (0, 0), ImageChops.multiply(band.filter(ImageFilter.GaussianBlur(1.2)), m))
    def poly(s, pts, top, bot=None, rim=None): m = s.mask(pts); s.fill(m, top, bot or top, rim)
    def oval(s, box, top, bot=None, rim=None): m = s.mask(box=box); s.fill(m, top, bot or top, rim)
    def box(s, box, r, top, bot=None, rim=None): m = s.mask(box=box, r=r); s.fill(m, top, bot or top, rim)
    def line(s, pts, colour, w): ImageDraw.Draw(s.im).line([(x * 2, y * 2) for x, y in pts], fill=colour, width=int(w * 2), joint="curve")
    def done(s): return s.im                        # kept at 2x, which is native 4K

def smooth(p, n=10):
    out, L = [], len(p)
    for i in range(L):
        a, b, c, d = (p[(i + k) % L] for k in (-1, 0, 1, 2))
        for j in range(n):
            t = j / n
            out.append(tuple(.5 * (2 * b[k] + (c[k] - a[k]) * t + (2 * a[k] - 5 * b[k] + 4 * c[k] - d[k]) * t * t + (3 * b[k] - a[k] - 3 * c[k] + d[k]) * t ** 3) for k in (0, 1)))
    return out

@functools.lru_cache(maxsize=None)
def car_body():
    a = Art(1100, 440)
    body = smooth([(30, 300), (34, 232), (80, 196), (190, 180), (330, 92), (470, 62), (610, 66), (720, 118), (820, 186), (960, 204), (1056, 240), (1072, 300), (1040, 338), (900, 346), (560, 348), (200, 346), (60, 336)])
    a.poly(body, (46, 62, 58), (3, 6, 6), rim=PALE)
    glass = smooth([(236, 184), (346, 104), (470, 80), (590, 82), (690, 126), (770, 182), (520, 188)])
    a.poly(glass, (26, 66, 56), (6, 16, 14), rim=(120, 190, 160))
    # driver seen through the glass
    a.poly(smooth([(470, 186), (478, 148), (520, 136), (560, 150), (582, 186)]), (30, 38, 40), (14, 18, 20), rim=GOLD)
    a.oval((492, 90, 546, 144), SKIN, (176, 116, 84), rim=PALE)
    a.line([(590, 84), (600, 188)], (4, 8, 8, 255), 12)
    a.line([(70, 226), (300, 212), (620, 214), (900, 222), (1040, 250)], (190, 220, 200, 200), 4)     # paint highlight
    a.line([(140, 300), (420, 290), (700, 292), (960, 298)], (240, 190, 72, 150), 3)
    a.line([(600, 194), (606, 336)], (2, 4, 4, 255), 4); a.line([(330, 196), (352, 336)], (2, 4, 4, 255), 4)
    a.box((520, 236, 580, 250), 7, (190, 205, 196), (90, 100, 95))
    a.poly(smooth([(986, 214), (1050, 240), (1054, 262), (990, 246)]), (255, 252, 225), (255, 205, 100))
    a.poly(smooth([(34, 228), (84, 210), (90, 236), (36, 260)]), (255, 90, 70), (130, 20, 24))
    for x in (240, 850): a.oval((x - 108, 232, x + 108, 448), (2, 3, 3))
    return a.done()

@functools.lru_cache(maxsize=None)
def wheel():
    a = Art(200, 200)
    a.oval((4, 4, 196, 196), (44, 48, 50), (6, 8, 9), rim=(150, 165, 155))
    a.oval((38, 38, 162, 162), (24, 26, 28))
    a.oval((46, 46, 154, 154), (245, 205, 110), (120, 82, 26), rim=PALE)
    a.oval((58, 58, 142, 142), (20, 22, 22))
    for k in range(7):
        t = k * 2 * math.pi / 7
        a.poly([(100 + 46 * math.cos(t + d), 100 + 46 * math.sin(t + d)) for d in (-.13, .13)] + [(100 + 10 * math.cos(t + d), 100 + 10 * math.sin(t + d)) for d in (.9, -.9)], (240, 232, 200), (150, 120, 60))
    a.oval((86, 86, 114, 114), (250, 225, 150), (140, 100, 40), rim=WHITE)
    return a.done()

def car(im, cx, cy, width, spin=0.0, reflect=True, lit=1.0, sheen=None):
    """cx, cy: the middle of the road line under the car"""
    base = car_body().copy(); w = wheel().rotate(-spin, Image.BICUBIC)
    canvas = Image.new("RGBA", (2200, 940), (0, 0, 0, 0)); canvas.paste(base, (0, 0), base)
    for x in (240, 850): canvas.alpha_composite(w, ((x - 100) * K, 480))
    k = width / 1100; sp = canvas.resize((int(width * K), int(470 * k * K)), Image.LANCZOS)
    if lit < 1:
        r, g, b, al = sp.split(); sp = Image.merge("RGBA", tuple(c.point(lambda v: int(v * lit)) for c in (r, g, b)) + (al,))
    x, y = int((cx - width / 2) * K), int((cy - 440 * k) * K)
    if sheen is not None:
        band = Image.new("L", sp.size, 0); c = -0.25 * width + 1.5 * width * (sheen % 1)
        ImageDraw.Draw(band).line(((c + 90 * k) * K, 0, (c - 90 * k) * K, sp.height * 0.7), fill=120, width=max(int(70 * k * K), 2))
        al = sp.getchannel("A"); glow = ImageChops.multiply(band.filter(ImageFilter.GaussianBlur(16 * k * K)), al)
        rgb = Image.composite(Image.new("RGB", sp.size, (255, 236, 196)), sp.convert("RGB"), glow); rgb.putalpha(al); sp = rgb
    if reflect:
        fl = sp.transpose(Image.FLIP_TOP_BOTTOM); al = fl.getchannel("A")
        fade = gradient(fl.width, fl.height, (80, 80, 80), (0, 0, 0)).convert("L")
        im.paste(fl.convert("RGB"), (x, int((cy - 30 * k) * K)), ImageChops.multiply(al, fade))
    D(im).ellipse((cx - width * .52, cy - 14 * k, cx + width * .52, cy + 20 * k), fill=(1, 3, 2))
    im.paste(sp, (x, y), sp)

@functools.lru_cache(maxsize=None)
def person(kind="buyer", mood="calm", blink=False, look=0, step=0):
    """faceless flat character, the same family as the channel's other videos"""
    a = Art(420, 900)
    coat, coat2 = ((34, 54, 48), (16, 28, 26)) if kind == "buyer" else ((70, 58, 36), (32, 26, 18))
    for x0, x1 in ((140, 150 + 34 * step), (228, 262 - 70 * step)):
        a.poly([(x0, 470), (x0 + 58, 470), (x1 + 46, 830), (x1, 832)], (30, 36, 42), (12, 16, 20), rim=(110, 130, 124))
        a.box((x1 - 6, 820, x1 + 70, 862), 18, (60, 66, 70), (20, 24, 28), rim=(150, 165, 155))
    a.box((108, 210, 318, 500), 66, coat, coat2, rim=GOLD)
    a.poly([(178, 214), (248, 214), (232, 420), (196, 420)], (232, 236, 230), (176, 186, 182))
    if kind == "seller": a.poly([(204, 222), (224, 222), (232, 340), (214, 372), (196, 340)], (240, 190, 72), (170, 120, 36))
    for pts in ([(112, 240), (158, 236), (108, 500), (70, 492)], [(268, 236), (312, 242), (356, 492), (314, 502)]):
        a.poly(pts, coat, coat2, rim=GOLD)
    a.oval((68, 484, 112, 530), SKIN, (190, 128, 92)); a.oval((314, 490, 358, 536), SKIN, (190, 128, 92))
    a.box((190, 170, 238, 224), 14, (196, 134, 96), (170, 112, 80))
    a.oval((146, 44, 282, 184), SKIN, (196, 132, 94), rim=PALE)
    a.poly(smooth([(146, 112), (152, 62), (196, 36), (254, 42), (282, 82), (280, 112), (258, 76), (206, 70), (166, 80)]), (48, 30, 24), (20, 13, 11))
    for ex in (190, 240):
        if blink: a.line([(ex - 11, 112), (ex + 11, 112)], (60, 34, 26, 255), 5)
        else:
            a.oval((ex - 12, 102, ex + 12, 122), (250, 248, 240))
            a.oval((ex - 6 + 5 * look, 105, ex + 6 + 5 * look, 119), (30, 18, 14))
        lift = -7 if mood == "wow" else 0
        tilt = (5 if ex < 214 else -5) if mood == "worry" else 0
        a.line([(ex - 13, 93 + lift + tilt), (ex + 13, 93 + lift - tilt)], (48, 30, 24, 255), 6)
    a.line([(216, 116), (222, 136), (212, 138)], (176, 110, 78, 255), 4)
    m = (120, 50, 42, 255)
    if mood == "smile": a.line([(190, 150), (202, 160), (216, 163), (232, 159), (244, 148)], m, 6)
    elif mood == "wow": a.oval((204, 148, 230, 170), (110, 40, 36))
    elif mood == "worry": a.line([(194, 162), (214, 153), (236, 162)], m, 6)
    else: a.line([(196, 156), (236, 156)], m, 6)
    return a.done()

def place(im, sprite, cx, bottom, height):
    k = height * K / sprite.height; sp = sprite.resize((int(sprite.width * k), int(height * K)), Image.LANCZOS)
    im.paste(sp, (int(cx * K - sp.width / 2), int((bottom - height) * K)), sp)
