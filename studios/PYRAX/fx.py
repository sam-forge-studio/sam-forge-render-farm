"""COSMARA v3 effects: glass emblem, fireball entry, living clouds, colour journey, HUD, finish, score."""
import math, numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageChops
W, H = 1080, 1920
CYAN = (25, 211, 240)

def smooth(t):
    t = min(max(t, 0.0), 1.0); return t * t * (3 - 2 * t)

def noise(w, h, seed, cell):
    """Tileable soft cloud noise, 0..1."""
    rng = np.random.default_rng(seed); out = np.zeros((h, w), np.float32); amp = 1.0; tot = 0
    for o in range(4):
        gw, gh = max(2, w // (cell >> o)), max(2, h // (cell >> o))
        g = rng.random((gh, gw)).astype(np.float32)
        g = np.pad(g, ((1, 1), (1, 1)), "wrap")
        big = Image.fromarray((g * 255).astype(np.uint8)).resize((round(w * (gw + 2) / gw), round(h * (gh + 2) / gh)), Image.BICUBIC)
        x, y = round(w / gw), round(h / gh)
        out += amp * np.asarray(big.crop((x, y, x + w, y + h)), np.float32) / 255; tot += amp; amp *= 0.5
    return out / tot

# ---------- living clouds ----------
class Clouds:
    def __init__(self):
        a = noise(540, 960, 3, 256); b = noise(540, 960, 9, 128)
        wisp = np.clip((a * 0.7 + b * 0.3 - 0.48) * 3.2, 0, 1)
        self.layer = Image.fromarray((wisp * 255).astype(np.uint8))

    def add(self, im, now, amount, colour):
        if amount <= 0.01: return im
        for speed, zoom, op in ((0.10, 1.0, 0.55), (0.27, 1.7, 0.45), (0.62, 2.8, 0.30)):
            ph = (now * speed) % 1.0                      # each layer rushes toward the camera, then recycles
            z = zoom * (1 + 0.7 * ph)
            cw, ch = 540 / z, 960 / z
            x = (540 - cw) / 2 + 25 * math.sin(now * speed * 3); y = (960 - ch) * (1 - ph) * 0.8
            m = self.layer.transform((270, 480), Image.EXTENT, (x, y, x + cw, y + ch), Image.BILINEAR).resize((W, H), Image.BILINEAR)
            fade = math.sin(math.pi * ph) ** 0.7 * op * amount
            im = Image.composite(Image.new("RGB", (W, H), colour), im, m.point(lambda v: int(v * fade)))
        return im

def lightning(im, now, strength):
    """Flashes inside the cloud: deterministic, so every render matches."""
    slot = int(now / 1.3); rng = np.random.default_rng(slot + 11)
    age = now - slot * 1.3 - rng.random() * 0.8
    if strength <= 0 or not 0 <= age < 0.3 or rng.random() < 0.12: return im
    power = strength * math.exp(-11 * age) * (1 if int(age * 22) % 3 != 1 else 0.3)
    g = Image.new("L", (270, 480), 0); d = ImageDraw.Draw(g)
    x, y = rng.integers(40, 230), rng.integers(120, 330)
    d.ellipse((x - 70, y - 55, x + 70, y + 55), fill=int(200 * power))
    g = g.filter(ImageFilter.GaussianBlur(28))
    pts = [(x, y - 45)]
    for _ in range(7): pts.append((pts[-1][0] + int(rng.integers(-18, 19)), pts[-1][1] + 14))
    ImageDraw.Draw(g).line(pts, fill=int(255 * power), width=1)
    glow = Image.merge("RGB", [g.resize((W, H), Image.BILINEAR).point(lambda v, s=s: int(v * s)) for s in (0.75, 0.82, 1.0)])
    return ImageChops.screen(im, glow)

# ---------- colour journey ----------
def journey(im, now, m):
    keys = [0, m["follow"], m["five"], m["ten"], m["silence"] - 0.4, m["silence"] + 0.4, m["but"], m["hydrogen"], m["deeper"] + 1.2, m["thousands"], m["end_fall"], m["end_fall"] + 1.5]
    cols = [(232, 240, 255), (255, 248, 232), (255, 220, 165), (240, 165, 125), (190, 105, 95), (70, 60, 80),
            (245, 185, 145), (190, 165, 215), (200, 220, 245), (255, 180, 125), (255, 200, 160), (255, 255, 255)]
    c = tuple(int(np.interp(now, keys, [k[i] for k in cols])) for i in range(3))
    return ImageChops.multiply(im, Image.new("RGB", (W, H), c))

# ---------- probe, parachute, fireball ----------
def _capsule():
    s = 800
    yy, xx = np.mgrid[0:s, 0:s].astype(np.float32); u = (xx - s / 2) / (s / 2)
    top, mid, bot = 180, 470, 610
    half = np.where(yy < mid, 0.28 + (yy - top) / (mid - top) * 0.67, 0.95 * np.sqrt(np.clip(1 - ((yy - mid) / (bot - mid)) ** 2, 0, 1)))
    inside = (yy >= top) & (yy <= bot) & (np.abs(u) <= half)
    nx = np.clip(u / np.maximum(half, 0.01), -1, 1); nz = np.sqrt(1 - nx * nx)
    light = 0.14 + 0.86 * np.clip(nz * 0.7 - nx * 0.55, 0, 1)
    grit = noise(s, s, 5, 96)
    rgb = np.where((yy < mid)[..., None], np.array((188, 184, 178.)), np.array((128, 76, 46.))) * (light * (0.72 + 0.55 * grit))[..., None]
    rgb += (np.clip(1 - np.abs(nx + 0.45) * 3.5, 0, 1) ** 2 * 75)[..., None]          # metal highlight
    for line in (262, 368, 462):
        rgb[np.abs(yy - line) < 4] *= 0.5; rgb[np.abs(yy - line - 7) < 2] *= 1.3
    rgb[(np.abs(yy - mid - 12) < 9)] *= 1.45                                          # hot rim of the heat shield
    a = Image.fromarray((inside * 255).astype(np.uint8))
    im = Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8)).convert("RGBA"); im.putalpha(a)
    return im.resize((400, 400), Image.LANCZOS)

def _chute():
    s = 2; im = Image.new("RGBA", (1200 * s, 620 * s), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    for i in range(36):                                   # 12 gores, each shaded in three steps
        a0 = 180 + i * 5
        light = 0.42 + 0.62 * math.sin(math.radians(min(max(a0 - 180 + 25, 8), 172))) - 0.07 * (i % 3 == 2)
        base = (222, 108, 46) if (i // 3) % 2 else (228, 222, 208)
        d.pieslice((20 * s, 20 * s, 1180 * s, 980 * s), a0, a0 + 5.3, fill=tuple(int(min(255, v * light)) for v in base) + (255,))
    for i in range(12):
        x = 20 + i * 96.7
        d.line((600 * s, 20 * s, (x) * s, 500 * s), fill=(70, 45, 35, 150), width=3 * s)
        d.ellipse((x * s, 450 * s, (x + 96.7) * s, 560 * s), fill=(0, 0, 0, 0))
    return im.crop((0, 0, 1200 * s, 505 * s)).resize((1200, 505), Image.LANCZOS)

CAPSULE, CHUTE = _capsule(), _chute()

def _torn(t):
    """One ragged rip that grows from the top and widens."""
    ch = CHUTE.copy(); w = 14 + 150 * smooth(t / 1.1); deep = 140 + 420 * smooth(t / 0.35)
    zig = (0, 38, -16, 46, -8, 34, 4)
    left = [(600 + z - w * (1 - k / 7), -5 + deep * k / 6) for k, z in enumerate(zig)]
    right = [(600 + z + w * (1 - k / 7), -5 + deep * k / 6) for k, z in enumerate(zig)]
    mask = Image.new("L", ch.size, 255); ImageDraw.Draw(mask).polygon(left + right[::-1], fill=0)
    ch.putalpha(ImageChops.multiply(ch.getchannel("A"), mask))
    return ch

def _haze(layer, im, x, y, amount):
    """Tint a part towards the air around it, so it sits inside the scene."""
    air = im.crop((max(int(x) - 200, 0), max(int(y) - 200, 0), min(int(x) + 200, W), min(int(y) + 200, H))).resize((1, 1), Image.BOX).getpixel((0, 0))
    tinted = Image.blend(layer.convert("RGB"), Image.new("RGB", layer.size, air), amount).convert("RGBA")
    tinted.putalpha(layer.getchannel("A")); return tinted

def descent(im, now, opened, torn=0.0):
    """Capsule under parachute; `opened` is seconds since the chute fired."""
    t = max(torn, 0.0)
    x, y = W * 0.67 + 40 * math.sin(now * 1.7) + 30 * min(t, 1) * math.sin(now * 23), 900 + 18 * math.sin(now * 2.9) + 150 * t * t
    o = smooth(opened / 0.45) * (1 + 0.14 * math.exp(-4 * max(opened, 0)) * math.sin(14 * max(opened, 0)))
    haze = 0.1 + 0.2 * smooth(opened / 14)
    if o > 0.03:
        cw, ch = max(8, int(520 * o)), max(6, int(219 * (0.5 + 0.5 * o)))
        cy = y - 190 - ch * 0.6 - 40 * t
        d = ImageDraw.Draw(im)
        for n, f in enumerate((-0.47, -0.28, -0.09, 0.09, 0.28, 0.47)):
            end = (x + f * cw, cy + ch * 0.42)
            if t > 0 and n in (3, 4):                      # snapped lines whip about
                d.line((x, y - 55, x + 60 + 45 * n + 30 * math.sin(now * 19 + n), y - 150 + 40 * math.sin(now * 27 + n)), fill=(215, 215, 215), width=2)
            else:
                d.line((end[0], end[1], x, y - 55), fill=(215, 215, 215), width=2)
        c = (_torn(t) if t > 0 else CHUTE).resize((cw, ch), Image.LANCZOS)
        c = _haze(c, im, x, cy, haze).rotate(3 * math.sin(now * 2.1) + 9 * min(t, 1) * math.sin(now * 14), Image.BICUBIC, expand=True)
        im.paste(c, (int(x - c.width / 2), int(cy - c.height / 2)), c)
        if t > 0:
            d = ImageDraw.Draw(im); rng = np.random.default_rng(4)
            for _ in range(11):                            # shreds blown upward
                vx, vy, ph = rng.uniform(-230, 260), rng.uniform(-520, -180), rng.uniform(0, 6)
                px, py, r = x + vx * t, cy - 40 + vy * t, rng.uniform(12, 30)
                pts = [(px + r * math.cos(ph + now * 13 + k * 2.1) * (1 if k else 1.7), py + r * 0.6 * math.sin(ph + now * 13 + k * 2.1)) for k in range(3)]
                d.polygon(pts, fill=(205, 98, 52) if rng.random() < 0.6 else (205, 198, 184))
    cap = _haze(CAPSULE.resize((300, 300), Image.LANCZOS), im, x, y, haze * 0.8)
    cap = cap.rotate(4 * math.sin(now * 2.3) + 20 * min(t, 1) * math.sin(now * 9), Image.BICUBIC)
    im.paste(cap, (int(x - 150), int(y - 150)), cap)
    return im

def fireball(im, now, power):
    """Heat shield first, plasma trail and sparks, with violent shake."""
    rng = np.random.default_rng(int(now * 30))
    sx, sy = rng.normal(0, 9 * power, 2)
    im = im.transform((W, H), Image.AFFINE, (0.95, 0, 27 + sx, 0, 0.95, 48 + sy), Image.BILINEAR)
    x, y = W / 2 + sx, 1030 + sy
    glow = Image.new("RGB", (270, 480)); d = ImageDraw.Draw(glow); s = 0.25
    def ell(cx, cy, rx, ry, col):
        d.ellipse(((cx - rx) * s, (cy - ry) * s, (cx + rx) * s, (cy + ry) * s), fill=tuple(int(v * power) for v in col))
    for i in range(16, 0, -1):                             # trail streaming upward
        f = i / 16; w = 190 * (1 - f * 0.75) * (1 + 0.18 * math.sin(now * 31 + i * 1.9))
        ell(x + 28 * math.sin(now * 19 + i), y - f * 800, w, 95, (int(200 * (1 - f) + 45), int(110 * (1 - f) ** 1.5), int(40 * (1 - f) ** 3)))
    ell(x, y + 45, 215, 140, (255, 130, 30))
    im = ImageChops.screen(im, glow.filter(ImageFilter.GaussianBlur(9)).resize((W, H), Image.BILINEAR))
    cap = CAPSULE.resize((300, 300), Image.LANCZOS); im.paste(cap, (int(x - 150), int(y - 190)), cap)
    hot = Image.new("RGB", (270, 480)); d = ImageDraw.Draw(hot)
    d.arc(((x - 165) * s, (y - 120) * s, (x + 165) * s, (y + 95) * s), 10, 170, fill=tuple(int(v * power) for v in (255, 225, 160)), width=7)
    im = ImageChops.screen(im, hot.filter(ImageFilter.GaussianBlur(3)).resize((W, H), Image.BILINEAR))
    d = ImageDraw.Draw(im); r = np.random.default_rng(5)
    for px, speed, ph in r.random((90, 3)):
        t = (now * (0.9 + speed * 1.6) + ph) % 1
        qx = x + (px - 0.5) * (300 + 700 * t); qy = y + 60 - t * 1100
        if power > speed * 0.5:
            d.line((qx, qy, qx - (px - 0.5) * 25, qy + 20 + 45 * speed), fill=(255, int(220 - 160 * t), int(110 - 100 * t)), width=3)
    return im

# ---------- deep hydrogen ----------
class Deep:
    def __init__(self):
        self.a = noise(540, 960, 21, 192); self.b = noise(540, 960, 33, 96)
        self.c = noise(270, 480, 21, 192); self.gy, self.gx = np.mgrid[0:480, 0:270].astype(np.float32)

    def frame(self, now, liquid, metal):
        a = np.roll(self.a, int(now * 70), 0)[::2, ::2]; b = np.roll(self.b, (int(now * 150), int(20 * math.sin(now))), (0, 1))[::2, ::2]
        ripple = np.clip(1 - np.abs(a - b) * 5, 0, 1) ** 2          # caustic web
        flat = (a * 0.65 + b * 0.35)[..., None]
        gas = np.array((190, 120, 80.)) * flat
        liq = np.array((80, 40, 55.)) * (0.5 + flat) + np.array((80, 70, 105.)) * ripple[..., None]
        c = np.roll(self.c, int(now * 22), 0)                       # slow, heavy steel bands
        sheen = (0.5 + 0.5 * np.sin(self.gy / 21 + self.gx / 75 + c * 9 - now * 1.6))[..., None]
        met = np.array((30, 40, 54.)) + np.array((80, 105, 130.)) * sheen ** 1.5 + np.array((85, 88, 92.)) * sheen ** 8
        x = gas + (liq - gas) * liquid; x = x + (met - x) * metal
        return Image.fromarray(np.clip(x, 0, 255).astype(np.uint8)).resize((W, H), Image.BICUBIC)

# ---------- finish ----------
def bloom(im, amount=0.55):
    s = im.resize((270, 480), Image.BILINEAR).point([max(0, int((v - 170) * 2.6)) for v in range(256)] * 3)
    s = s.filter(ImageFilter.GaussianBlur(10))
    wide = s.resize((270, 480)).filter(ImageFilter.BoxBlur(1)).resize((9, 480), Image.BOX).resize((270, 480), Image.BILINEAR)   # lens streak
    s = ImageChops.add(s, wide.point(lambda v: int(v * 0.5)))
    return ImageChops.screen(im, s.point(lambda v: int(v * amount)).resize((W, H), Image.BILINEAR))

def fringe(im, px):
    if px < 1: return im
    r, g, b = im.split()
    return Image.merge("RGB", (ImageChops.offset(r, int(px), 0), g, ImageChops.offset(b, -int(px), 0)))

def vertical_blur(im, amount):
    if amount < 0.05: return im
    return Image.blend(im, im.resize((W, 96), Image.BOX).resize((W, H), Image.BICUBIC), min(0.75, amount))

# ---------- glass emblem (no wordmark) ----------
class Glass:
    CY, WIDTH = 1750, 92
    def __init__(self, path):
        a = Image.open(path).convert("RGBA").getchannel("A"); a = a.crop(a.getbbox())
        h = round(self.WIDTH * a.height / a.width)
        big = a.resize((self.WIDTH * 4, h * 4), Image.LANCZOS)
        pad = Image.new("L", (big.width + 160, big.height + 160), 0); pad.paste(big, (80, 80))
        self.size = (pad.width // 4, pad.height // 4)
        down = lambda im: im.resize(self.size, Image.LANCZOS)
        self.mask = down(pad)
        soft = np.asarray(pad.filter(ImageFilter.GaussianBlur(7)), np.float32) / 255
        gy, gx = np.gradient(soft); n = np.asarray(pad, np.float32) / 255
        lit = np.clip((gx + gy) * 16, 0, 1) * n; shade = np.clip(-(gx + gy) * 16, 0, 1) * n
        rim = np.clip(n - np.asarray(pad.filter(ImageFilter.MinFilter(7)), np.float32) / 255, 0, 1)
        L = lambda x: down(Image.fromarray((np.clip(x, 0, 1) * 255).astype(np.uint8)))
        self.lit, self.shade = L(lit + rim * 0.55), L(shade * 0.6)
        self.drop = down(pad.filter(ImageFilter.GaussianBlur(20))).point(lambda v: int(v * 0.55))

    def draw(self, im, now, glitch=0.0):
        w, h = self.size; x, y = (W - w) // 2, self.CY - h // 2
        box = (x, y, x + w, y + h); back = im.crop(box)
        im.paste((0, 0, 0), (x, y + 6, x + w, y + h + 6), self.drop)
        under = im.crop(box)
        m = 0.13                                              # thick-crystal magnification of what is behind
        lens = back.transform((w, h), Image.EXTENT, (w * m, h * m, w * (1 - m), h * (1 - m)), Image.BICUBIC)
        lens = fringe_small(lens, 2).filter(ImageFilter.GaussianBlur(0.8))
        lens = Image.blend(lens, Image.new("RGB", (w, h), (225, 242, 255)), 0.17)
        tint = back.resize((1, 1), Image.BOX).getpixel((0, 0)); top = max(tint) or 1
        scene = tuple(int(150 + 105 * v / top) for v in tint)  # picks up the colour around it
        g = Image.composite(lens, under, self.mask)
        g.paste((8, 12, 20), (0, 0), self.shade)
        g.paste(scene, (0, 0), self.lit)
        ph = (now % 4.5) / 0.9
        if ph < 1:                                             # light sweep
            s = Image.new("L", (w, h), 0); c = -40 + ph * (w + h + 80)
            ImageDraw.Draw(s).line((c, 0, c - h, h), fill=210, width=16)
            g.paste((255, 255, 255), (0, 0), ImageChops.multiply(s.filter(ImageFilter.GaussianBlur(6)), self.mask))
        g = Image.composite(g.filter(ImageFilter.UnsharpMask(radius=1.2, percent=130, threshold=1)), g, self.mask)   # crisper emblem
        im.paste(g, (x, y))
        if glitch > 0:
            rng = np.random.default_rng(int(now * 24)); patch = fringe_small(im.crop((x - 30, y, x + w + 30, y + h)), int(9 * glitch))
            for _ in range(6):
                t = int(rng.integers(0, h - 12)); strip = patch.crop((0, t, patch.width, t + 12))
                patch.paste(ImageChops.offset(strip, int(rng.integers(-26, 27) * glitch), 0), (0, t))
            im.paste(patch, (x - 30, y))
        return im

def fringe_small(im, px):
    r, g, b = im.split()
    return Image.merge("RGB", (ImageChops.offset(r, px, 0), g, ImageChops.offset(b, -px, 0)))

# ---------- mission HUD ----------
def hud(im, now, m, font):
    if not m["follow"] <= now < m["silence"] + 1.0: return im
    lost = now >= m["silence"]
    bar = np.interp(now, [m["follow"], m["five"], m["ten"], m["twenty"], m["silence"]], [1, 5, 10, 20, 22])
    temp = np.interp(now, [m["follow"], m["boiling"], m["silence"]], [-160, 212, 305])
    mins = np.interp(now, [m["follow"], m["silence"]], [0, 58])
    d = ImageDraw.Draw(im); x = 56
    if lost and int(now * 9) % 2: return im
    near = smooth((now - (m["silence"] - 4)) / 4)
    jit = int(np.random.default_rng(int(now * 20)).integers(-5, 6) * max(near - 0.5, 0) * 2)
    def t(y, s, size, col=(255, 255, 255)):
        d.text((x + 26 + jit, y), s, font=font(size), fill=col, anchor="lm", stroke_width=2, stroke_fill=(0, 0, 0))
    d.line((x, 430, x, 930), fill=(120, 140, 160), width=3)
    y = 430 + 500 * smooth_lin((now - m["follow"]) / (m["silence"] - m["follow"]))
    d.line((x, 430, x, y), fill=CYAN, width=7); d.polygon([(x - 13, y), (x, y - 13), (x + 13, y), (x, y + 13)], fill=CYAN)
    t(440, "GALILEO PROBE", 26, CYAN)
    t(495, "%d×" % round(bar), 62); t(540, "PRESSURE", 21, (190, 205, 220))
    t(605, "%d°F" % round(temp), 48); t(645, "TEMPERATURE", 21, (190, 205, 220))
    t(705, "%d min" % round(mins), 40); t(742, "approx. between readings", 18, (170, 180, 190))
    bars = 0 if lost else max(1, int(round(5 * (1 - near * 0.85))))
    for i in range(5):
        d.rectangle((x + 26 + i * 22, 815 - i * 9, x + 40 + i * 22, 825), fill=CYAN if i < bars else (80, 85, 95))
    t(855, "NO SIGNAL" if lost else "SIGNAL", 21, (255, 90, 80) if lost else (190, 205, 220))
    return im

def smooth_lin(t): return min(max(t, 0.0), 1.0)

# ---------- score and sound design, composed in code ----------
def score(total, m, plan, sr=48000):
    n = int(total * sr); t = np.arange(n) / sr; rng = np.random.default_rng(4)
    dry = np.zeros((2, n)); wet = np.zeros((2, n))
    def add(bus, at, x, pan=0.0):
        i = int(at * sr) % n; idx = (i + np.arange(len(x))) % n     # wraps, so the loop is seamless
        for c, g in enumerate((1 - pan, 1 + pan)): np.add.at(bus[c], idx, x * g)
    def note(f, dur, a, r, harm=6, det=0.004):
        u = np.arange(int(dur * sr)) / sr
        env = np.minimum(1, u / a) * np.minimum(1, (dur - u) / r)
        x = sum(np.sin(2 * np.pi * f * k * (1 + d) * u + k + d * 900) / k ** 1.7 for k in range(1, harm + 1) for d in (-det, 0, det))
        return x * env / 3
    def hit(f0, dur=1.8, amp=0.5):
        u = np.arange(int(dur * sr)) / sr
        ph = 2 * np.pi * np.cumsum(f0 * (0.55 + 0.45 * np.exp(-6 * u))) / sr
        nz = np.convolve(rng.standard_normal(len(u)), np.ones(90) / 90, "same")
        return (np.sin(ph) * np.exp(-2.6 * u) + 1.6 * nz * np.exp(-9 * u)) * np.minimum(1, u / 0.004) * amp
    def rise(dur, amp):
        u = np.arange(int(dur * sr)) / sr; k = (u / dur) ** 2.5
        nz = np.diff(rng.standard_normal(len(u) + 1))
        return (np.sin(2 * np.pi * (110 * u + 190 * u ** 3 / dur ** 2)) * 0.5 + nz * 0.35) * k * np.minimum(1, (dur - u) / 0.03) * amp
    D, Bb, F, G, A = (73.42, 110, 174.6), (58.27, 116.5, 146.8), (87.31, 130.8, 220), (98, 146.8, 233.1), (55, 110, 164.8)
    def chords(start, end, seq, each, amp, octave=1):
        at, i = start, 0
        while at < end - 0.3:
            dur = min(each, end - at)
            for j, f in enumerate(seq[i % len(seq)]):
                add(wet, at, note(f * octave, dur + 0.4, min(1.0, dur / 3), 0.4) * amp, (j - 1) * 0.4)
            at += dur; i += 1
    chords(0, m["follow"], [D, Bb], 4.2, 0.05)
    chords(m["follow"], m["silence"] - 0.25, [D, Bb, G, A], 3.0, 0.065, 1)
    chords(m["ten"], m["silence"] - 0.25, [D, Bb, G, A], 3.0, 0.028, 4)        # high strings join
    chords(m["but"], m["thousands"], [Bb, F, D], 3.6, 0.05, 2)
    chords(m["thousands"], total, [Bb, F, G, D], 2.6, 0.085, 1)
    chords(m["thousands"], m["end_fall"], [Bb, F, G, D], 2.6, 0.03, 4)
    at = m["follow"]                                                           # heartbeat speeds up with pressure
    while at < m["silence"] - 0.6:
        for gap, a in ((0, 0.26), (0.19, 0.17)): add(dry, at + gap, hit(62, 0.35, a))
        at += 60 / np.interp(at, [m["follow"], m["silence"]], [62, 132])
    ost = m["follow"]                                                          # driving pulse
    while ost < m["silence"] - 0.4:
        add(wet, ost, note(146.8, 0.18, 0.01, 0.15, 4) * np.interp(ost, [m["follow"], m["silence"]], [0.015, 0.06])); ost += 0.25
    for at in np.arange(m["follow"] + 1, m["silence"] - 0.6, 2.4):
        for d in (0, 0.13): add(dry, at + d, note(1320, 0.08, 0.02, 0.03, 1, 0) * 0.04, 0.5)
    for k in ("entry", "chute", "thousands"):
        add(dry, m[k], hit(70, 2.2, 0.55)); add(wet, m[k], hit(48, 1.5, 0.25))
    u = np.arange(int((m["chute"] - m["entry"]) * sr)) / sr                     # fireball roar
    roar = np.convolve(rng.standard_normal(len(u)), np.ones(60) / 60, "same")
    add(dry, m["entry"], roar * np.minimum(1, u / 0.2) * np.minimum(1, (u[::-1]) / 0.2) * 1.1)
    add(dry, 0.0, hit(75, 1.2, 0.4)); add(dry, 0.0, hit(38, 2.0, 0.6))
    def wind(a, b, g0, g1):                                                    # grows with depth
        u = np.arange(int(max(b - a, 0.1) * sr)) / sr
        x = np.convolve(rng.standard_normal(len(u)), np.ones(40) / 40, "same")
        x *= (0.75 + 0.25 * np.sin(2 * np.pi * 0.37 * u)) * np.linspace(g0, g1, len(u))
        add(dry, a, x * np.minimum(1, u / 0.5) * np.minimum(1, u[::-1] / 0.3))
    wind(m["follow"], m["silence"] - 0.9, 0.15, 0.9); wind(m["but"], m["thousands"], 0.3, 0.7)
    def bed(a, b, smoothing, amp, tone=0.0):                                   # the air at each depth
        u = np.arange(int(max(b - a, 0.5) * sr)) / sr
        x = np.convolve(rng.standard_normal(len(u) + 1), np.ones(smoothing) / smoothing, "same")
        x = np.diff(x) * 6 if smoothing < 10 else x[1:] * math.sqrt(smoothing) / 3
        if tone: x = x * 0.5 + np.sin(2 * np.pi * tone * u) * (0.7 + 0.3 * np.sin(2 * np.pi * 0.23 * u))
        add(dry, a, x * amp * np.minimum(1, u / 0.8) * np.minimum(1, u[::-1] / 0.5))
    bed(m["chute"], m["ten"], 3, 0.05)                                          # thin wind high up
    bed(m["five"], m["silence"] - 0.3, 220, 0.16)                               # deep roar lower down
    bed(m["hydrogen"], m["thousands"], 600, 0.14, 49.0)                         # muffled, heavy hydrogen
    add(dry, 0.0, hit(32, 2.2, 0.45))
    def groan(at, f, amp):                                                     # stressed metal
        u = np.arange(int(1.1 * sr)) / sr
        ph = 2 * np.pi * np.cumsum(f * (1 - 0.3 * u + 0.04 * np.sin(2 * np.pi * 7 * u))) / sr
        add(wet, at, (np.sin(ph) + 0.5 * np.sin(2.76 * ph) + 0.25 * np.sin(5.4 * ph)) * np.sin(np.pi * u / 1.1) ** 2 * amp)
    for k, f, a in (("five", 130, 0.07), ("ten", 112, 0.1), ("twenty", 96, 0.13)): groan(m[k], f, a)
    groan(m["silence"] - 1.2, 82, 0.16)
    crack = np.diff(rng.standard_normal(int(0.5 * sr) + 1)) * np.exp(-9 * np.arange(int(0.5 * sr)) / sr)
    add(dry, m["strike"], crack * 0.45); add(wet, m["strike"] + 0.08, hit(45, 2.0, 0.5))
    tear = np.diff(rng.standard_normal(int(0.7 * sr) + 1)) * (rng.random(int(0.7 * sr)) > 0.6) * np.linspace(1, 0, int(0.7 * sr))
    add(dry, m["rip"], tear * 0.35); add(dry, m["rip"], hit(90, 0.8, 0.3))
    add(dry, m["crushed"], hit(36, 2.4, 0.7))
    for target in (m["entry"], m["bolt"], m["crushed"]): add(dry, target - 2.0, rise(2.0, 0.17))
    for p in plan[1:]:
        if p["label"] and p["pic"] != "dark": add(dry, p["start"], hit(85, 1.0, 0.22))
    def whoosh(dur, amp, kind):                                                 # camera movement, never the same twice
        u = np.arange(int(dur * sr)) / sr; raw = rng.standard_normal(len(u)); x = u / dur
        low = np.convolve(raw, np.ones(140) / 140, "same") * 3.0
        mid = np.convolve(raw, np.ones(28) / 28, "same") * 1.3
        high = np.convolve(raw, np.ones(5) / 5, "same") - np.convolve(raw, np.ones(20) / 20, "same")
        if kind == "dive":
            y = low * (1 - 0.5 * x) + np.sin(2 * np.pi * (90 * u - 22 * u ** 2)) * 0.5; env = np.sin(np.pi * x ** 0.6) ** 2
        elif kind == "in":
            y = mid * (1 - x) + high * x; env = x ** 2.2 * np.minimum(1, (1 - x) / 0.12)
        elif kind == "out":
            y = high * (1 - x) + low * x; env = np.minimum(1, x / 0.08) * (1 - x) ** 1.8
        else:
            y = mid * 0.5 + high * 0.8; env = np.sin(np.pi * x) ** 3
        return y * env * amp
    add(dry, 0.0, whoosh(1.6, 0.45, "dive"))
    for i, p in enumerate(plan[1:]):
        if p["pic"] == "dark" or abs(p["start"] - m["bolt"]) < 1.0 or abs(p["start"] - m["silence"]) < 1.0: continue
        kind = "in" if p["pic"] in ("sink", "entry") else "out" if p["pic"] in ("globe", "scale") else "swipe"
        dur = {"in": 0.8, "out": 0.75, "swipe": (0.3, 0.45, 0.36)[i % 3]}[kind] + float(rng.uniform(-0.04, 0.04))
        lead = {"in": dur * 0.85, "out": 0.08, "swipe": dur / 2}[kind]
        add(dry, p["start"] - lead, whoosh(dur, 0.22, kind), (0.45 if i % 2 else -0.45) if kind == "swipe" else 0.0)
    for at, power in m.get("flashes", []):                                      # thunder on the same frame as each flash
        u = np.arange(int(0.9 * sr)) / sr; raw = rng.standard_normal(len(u))
        rumble = np.convolve(raw, np.ones(200) / 200, "same") * 4.5 * np.exp(-3.5 * u)
        snap = np.diff(rng.standard_normal(len(u) + 1)) * np.exp(-45 * u) * 0.5
        add(dry, at, (rumble + snap) * np.minimum(1, u[::-1] / 0.1) * 0.22 * power, float(rng.uniform(-0.4, 0.4)))
    add(dry, total - 1.6, rise(1.6, 0.13))
    ir_t = np.arange(int(2.6 * sr)) / sr
    out = np.zeros((2, n))
    for c in range(2):                                                         # large-space reverb, circular
        ir = np.random.default_rng(40 + c).standard_normal(len(ir_t)) * np.exp(-2.4 * ir_t)
        ir = np.convolve(ir, np.ones(6) / 6, "same"); ir /= np.sqrt((ir ** 2).sum())
        out[c] = dry[c] + wet[c] * 0.7 + np.fft.irfft(np.fft.rfft(wet[c]) * np.fft.rfft(ir, n), n) * 0.55
    hush = np.interp(t, [0, m["silence"] - 0.25, m["silence"], m["silence"] + 1.3, m["but"] + 0.8, total], [1, 1, 0.0, 0.0, 1, 1])
    lift = np.interp(t, [0, 2.5, 4.0, m["entry"] - 0.5, m["entry"], m["chute"] + 1.5, m["chute"] + 3, m["but"] + 0.8, m["but"] + 2.5, total - 3, total],
                        [1.5, 1.45, 1.0, 1.0, 1.4, 1.35, 1.0, 1.0, 1.45, 1.35, 1.5])
    out *= hush * lift                                                       # big moments swell, silence stays silent
    def thunder(at, length, amp):
        u = np.arange(int(length * sr)) / sr; raw = rng.standard_normal(len(u))
        snap = np.diff(rng.standard_normal(len(u) + 1)) * (np.exp(-22 * u) + 0.5 * np.exp(-30 * np.abs(u - 0.07))) * 0.75
        boom = np.sin(2 * np.pi * np.cumsum(38 + 40 * np.exp(-9 * u)) / sr) * np.exp(-4.5 * u)
        roll = np.convolve(raw, np.ones(120) / 120, "same") * 3.5 * np.exp(-4 * u)
        x = (snap + boom * 0.8 + roll) * np.minimum(1, u[::-1] / min(0.25, length / 3)) * amp
        i = int(round(at * sr)); x = x[:max(n - i, 0)]; out[:, i:i + len(x)] += x
    thunder(m["bolt"], min(max(m["silence"] - m["bolt"] - 0.03, 0.3), 1.3), 0.8)     # gone before the word
    thunder(m["strike"], 0.9, 0.35)
    i = int((m["silence"] + 1.1) * sr); u = np.arange(max(int((m["but"] + 1.0) * sr) - i, 1)) / sr
    rumble = np.convolve(rng.standard_normal(len(u)), np.ones(400) / 400, "same") + 0.12 * np.sin(2 * np.pi * 41 * u)
    out[:, i:i + len(u)] += rumble * 0.5 * np.minimum(1, u / 0.8) * np.minimum(1, u[::-1] / 0.8)
    return np.tanh(out * 1.1).T

def hit_ping(n, sr, at):
    x = np.zeros((2, n)); u = np.arange(int(0.9 * sr)) / sr; i = int(at * sr)
    s = np.sin(2 * np.pi * 880 * u) * np.exp(-5 * u) * np.minimum(1, u / 0.005) * 0.05
    x[:, i:i + len(s)] += s[: n - i]; return x

# ---------- impacts ----------
def strike(im, now, age):
    """A bolt right beside the probe, with a white flash and a camera jolt."""
    if not 0 <= age < 0.55: return im
    power = math.exp(-7 * age)
    g = Image.new("L", (W, H), 0); d = ImageDraw.Draw(g); rng = np.random.default_rng(12 + int(age * 12))
    pts = [(1000, 0)]
    for i in range(1, 10): pts.append((1000 - i * 19 + int(rng.integers(-50, 51)), i * 100))
    d.line(pts, fill=255, width=9)
    d.line([pts[5], (pts[5][0] + 90, pts[5][1] + 130), (pts[5][0] + 60, pts[5][1] + 260)], fill=200, width=4)
    glow = ImageChops.add(g, g.resize((135, 240)).filter(ImageFilter.GaussianBlur(5)).resize((W, H)).point(lambda v: min(255, v * 4)))
    glow = glow.point(lambda v: int(v * min(1, power * 1.6)))
    im = ImageChops.screen(im, Image.merge("RGB", (glow, glow, glow)))
    im = Image.blend(im, Image.new("RGB", (W, H), (210, 225, 255)), 0.45 * math.exp(-18 * age))
    j = np.random.default_rng(int(now * 30)).normal(0, 22 * power, 2)
    return im.transform((W, H), Image.AFFINE, (0.94, 0, 32 + j[0], 0, 0.94, 58 + j[1]), Image.BILINEAR)

def crush(im, age):
    """Pressure: a gentle squeeze with darkening, soft edges. No black box."""
    if not 0 <= age < 1.1: return im
    k = smooth(age / 0.3) * (1 - smooth((age - 0.6) / 0.5))
    if k <= 0.01: return im
    w, h = int(W * (1 - 0.1 * k)), int(H * (1 - 0.05 * k))
    out = im.resize((135, 240), Image.BILINEAR).resize((W, H), Image.BICUBIC)
    mask = Image.new("L", (135, 240), 0); ImageDraw.Draw(mask).rectangle((9, 8, 126, 232), fill=255)
    mask = mask.filter(ImageFilter.GaussianBlur(5)).resize((w, h), Image.BILINEAR)
    out.paste(im.resize((w, h), Image.BILINEAR), ((W - w) // 2, (H - h) // 2), mask)
    yy, xx = np.mgrid[0:240, 0:135].astype(np.float32)
    r = np.hypot(xx / 67 - 1, yy / 120 - 1)
    v = Image.fromarray((255 * (1 - 0.75 * k * np.clip((r - 0.4) / 0.7, 0, 1))).astype(np.uint8)).resize((W, H), Image.BILINEAR)
    return ImageChops.multiply(out, v.convert("RGB"))

_WISP = None
def fall(im, now, m):
    """Haze rushing upward at three depths, and air that darkens with depth."""
    global _WISP
    if _WISP is None:
        _WISP = Image.fromarray((np.clip((noise(270, 480, 17, 96) - 0.52) * 3.2, 0, 1) * 255).astype(np.uint8))
    deep = smooth((now - m["follow"]) / max(m["silence"] - m["follow"], 1))
    edge = smooth((now - m["follow"]) / 1.0) * smooth((m["end_fall"] - now) / 1.0)
    air = Image.new("RGB", (W, H), (238, 205, 175))
    for speed, zoom, op in ((35, 1, 0.07), (110, 2, 0.09), (330, 4, 0.11)):   # far slow, near fast
        tile = ImageChops.offset(_WISP, int(zoom * 37), -int(now * speed) % 480)
        w, h = 270 // zoom, 480 // zoom
        layer = tile.crop((0, 0, w, h)) if zoom > 1 else tile
        im = Image.composite(air, im, layer.resize((W, H), Image.BILINEAR).point(lambda v: int(v * op * edge)))
    g = int(255 * (1 - 0.12 * deep * edge))
    return ImageChops.multiply(im, Image.new("RGB", (W, H), (g, g, g)))

def shake(im, now, m):
    """Still in space, building through winds and pressure, dead still at silence."""
    if m["chute"] <= now < m["silence"]:
        amp = 2 + 9 * smooth((now - m["chute"]) / (m["silence"] - m["chute"]))
    elif m["but"] <= now < m["end_fall"]:
        amp = 3 * smooth((now - m["but"]) / 2) * smooth((m["end_fall"] - now) / 1)
    else:
        return im
    if amp < 0.3: return im
    dx = amp * (math.sin(now * 37) + 0.6 * math.sin(now * 61)); dy = amp * (math.cos(now * 43) + 0.6 * math.sin(now * 71))
    z = 1 / 1.035
    return im.transform((W, H), Image.AFFINE, (z, 0, W * (1 - z) / 2 + dx, 0, z, H * (1 - z) / 2 + dy), Image.BILINEAR)

def big_hud(im, now, m, font):
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0)); hud(layer, now, m, font)
    part = layer.crop((30, 400, 450, 950)).resize((588, 770), Image.LANCZOS)
    im.paste(part, (22, 400), part)
    return im

def bolt(im, age):
    """One clean strike on the probe: a bright forked bolt and a quick flash, gone in under half a second."""
    if not -1e-6 <= age < 0.45: return im
    age = max(age, 0.0)
    power = math.exp(-6 * age) * (0.45 if 0.09 <= age < 0.13 else 1.0)          # one flicker
    g = Image.new("L", (W, H), 0); d = ImageDraw.Draw(g); rng = np.random.default_rng(31)
    pts = [(960, -20)]
    for i in range(1, 13):
        t = i / 12; wob = 0 if i == 12 else rng.uniform(-48, 48)
        pts.append((960 - 195 * t + wob, -20 + 900 * t))
    d.line(pts, fill=255, width=13, joint="curve")
    for start, dx, dy in ((3, 75, 95), (6, -62, 88), (8, 80, 70)):              # small forks
        x, y = pts[start]; fork = [(x, y)]
        for _ in range(3):
            x, y = x + dx * 0.55 + rng.uniform(-18, 18), y + dy * 0.55; fork.append((x, y))
        d.line(fork, fill=200, width=5, joint="curve")
    d.ellipse((pts[-1][0] - 26, pts[-1][1] - 26, pts[-1][0] + 26, pts[-1][1] + 26), fill=255)
    glow = g.resize((270, 480), Image.BILINEAR).filter(ImageFilter.GaussianBlur(7)).resize((W, H), Image.BILINEAR)
    glow = glow.point(lambda v: min(255, int(v * 3.2 * power)))
    im = ImageChops.screen(im, Image.merge("RGB", (glow.point(lambda v: int(v * 0.65)), glow.point(lambda v: int(v * 0.78)), glow)))
    core = g.point(lambda v: int(v * min(1.0, power * 1.4)))
    im = Image.composite(Image.new("RGB", (W, H), (255, 255, 255)), im, core)
    return Image.blend(im, Image.new("RGB", (W, H), (215, 230, 255)), 0.42 * math.exp(-22 * age))

def flash_times(total):
    """When lightning() lights up: the same seeded numbers as the picture."""
    out = []
    for slot in range(int(total / 1.3) + 1):
        rng = np.random.default_rng(slot + 11); t = slot * 1.3 + rng.random() * 0.8
        if rng.random() >= 0.12 and t < total: out.append(t)
    return out

def depth_meter(im, now, m, font):
    """The viewer takes over from the probe. Layers only, no invented numbers."""
    if not m["but"] <= now < m["end_fall"]: return im
    d = ImageDraw.Draw(im); x, top, bot = 70, 550, 1210
    d.line([(x, top), (x, bot)], fill="white", width=9)
    y = np.interp(now, [m["but"], m["hydrogen"], m["deeper"] + 0.8, m["end_fall"]], [top, top + 220, top + 440, bot])
    for yy, s in ((top, "GAS"), (top + 220, "LIQUID H"), (top + 440, "METALLIC H")):
        d.line([(x - 21, yy), (x + 21, yy)], fill="white", width=6)
        d.text((x + 42, yy), s, font=font(45), fill="white", anchor="lm", stroke_width=5, stroke_fill="black")
    d.ellipse([x - 24, y - 24, x + 24, y + 24], fill=CYAN)
    d.text((x - 24, top - 68), "YOU", font=font(60), fill=CYAN, anchor="lm", stroke_width=5, stroke_fill="black")
    return im
