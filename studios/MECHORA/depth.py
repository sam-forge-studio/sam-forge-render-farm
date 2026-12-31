"""2.5D look: anti-aliased lit fills, extruded sides, glossy airbag, studio backdrop with parallax."""
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageChops
W, H = 1080, 1920
BRAND = (22, 184, 176)                                   # MECHORA teal #16B8B0
VP = (540, 640)                                          # vanishing point for the extruded sides

def _mask(size, polys, origin):
    big = Image.new("L", (size[0] * 2, size[1] * 2), 0); d = ImageDraw.Draw(big)
    for p in polys: d.polygon([((x - origin[0]) * 2, (y - origin[1]) * 2) for x, y in p], fill=255)
    return big.resize(size, Image.BOX)

def _box(im, pts, pad):
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    b = (max(int(min(xs)) - pad, 0), max(int(min(ys)) - pad, 0), min(int(max(xs)) + pad, im.width), min(int(max(ys)) + pad, im.height))
    return b if b[2] > b[0] and b[3] > b[1] else None

def _ramp(box, pts, fill):
    """light from the top left, falling off to the bottom right"""
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    w, h = box[2] - box[0], box[3] - box[1]
    x = (np.arange(w, dtype=np.float32) + box[0] - min(xs)) / max(max(xs) - min(xs), 1)
    y = (np.arange(h, dtype=np.float32) + box[1] - min(ys)) / max(max(ys) - min(ys), 1)
    k = np.clip(0.35 * x[None, :] + 0.65 * y[:, None], 0, 1)[..., None]
    base = np.array(fill[:3], np.float32)
    lit, dark = np.minimum(base * 1.34 + 14, 255), base * 0.56
    return Image.fromarray(np.where(k < 0.5, lit + (base - lit) * (k * 2), base + (dark - base) * (k * 2 - 1)).astype(np.uint8))

def solid(im, pts, fill, depth=True):
    """a filled shape with thickness, a gradient and a teal rim light"""
    box = _box(im, pts, 40)
    if not box: return
    size, o = (box[2] - box[0], box[3] - box[1]), box[:2]
    small = max(p[0] for p in pts) - min(p[0] for p in pts) < 24
    if depth and not small and size[0] * size[1] < 1_500_000:
        cx, cy = sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)
        ox, oy = max(min((VP[0] - cx) * 0.05, 22), -22), max(min((VP[1] - cy) * 0.05, 22), -22)
        sides = [[a, b, (b[0] + ox, b[1] + oy), (a[0] + ox, a[1] + oy)] for a, b in zip(pts, pts[1:] + pts[:1])]
        im.paste(tuple(int(v * 0.36) for v in fill[:3]), box, _mask(size, sides, o))
    m = _mask(size, [pts], o)
    im.paste(_ramp(box, pts, fill), box, m)
    if not small:
        for shift, col, a in (((-4, -4), BRAND, 0.85), ((3, 3), (222, 244, 246), 0.45)):
            edge = ImageChops.subtract(m, ImageChops.offset(m, *shift)).point(lambda v: int(v * a))
            im.paste(col, box, edge)

def orb(im, pts, cx, cy, rx, ry):
    """soft fabric ball: bright upper side, shaded belly, teal bounce light on the rim"""
    box = _box(im, pts, 30)
    if not box: return
    size = (box[2] - box[0], box[3] - box[1])
    im.paste((3, 8, 12), box, ImageChops.offset(_mask(size, [pts], box[:2]), 16, 18).filter(ImageFilter.GaussianBlur(10)).point(lambda v: v // 2))
    x = (np.arange(size[0], dtype=np.float32) + box[0] - cx) / max(rx, 1)
    y = (np.arange(size[1], dtype=np.float32) + box[1] - cy) / max(ry, 1)
    X, Y = np.meshgrid(x, y)
    z = np.sqrt(np.clip(1 - X * X - Y * Y, 0, 1))
    lam = np.clip(-0.45 * X - 0.55 * Y + 0.7 * z, 0, 1)[..., None]
    col = np.array((70, 96, 116), np.float32) + np.array((180, 160, 142), np.float32) * lam
    col += np.clip(1 - z * 1.7, 0, 1)[..., None] * np.clip(Y + X * 0.4, 0, 1)[..., None] * (np.array(BRAND, np.float32) - col) * 0.9
    col += (np.clip(lam, 0, 1) ** 14) * 45
    im.paste(Image.fromarray(np.clip(col, 0, 255).astype(np.uint8)), box, _mask(size, [pts], box[:2]))

def _backdrop():
    y = np.linspace(0, 1, H)[:, None, None]
    a = np.repeat(np.array((14, 30, 36.)) * (1 - y) + np.array((3, 7, 10.)) * y, W, 1)
    yy, xx = np.mgrid[0:H, 0:W]
    a += np.exp(-((xx - 540) ** 2 / 190000 + (yy - 800) ** 2 / 300000))[..., None] * np.array((5, 62, 62.))
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
BG = _backdrop()

def _far():
    """out of focus engineering hall: gears and light strips"""
    im = Image.new("RGB", (W * 2, H), (0, 0, 0)); d = ImageDraw.Draw(im); r = np.random.default_rng(4)
    for gx in (160, 900, 1420, 1980):
        gy, R = r.uniform(380, 1250), r.uniform(150, 280)
        for t in range(18):
            a = t / 18 * 6.283
            d.line((gx + R * np.cos(a), gy + R * np.sin(a), gx + (R + 34) * np.cos(a), gy + (R + 34) * np.sin(a)), fill=(8, 52, 54), width=30)
        for q in (R, R * 0.55, R * 0.18): d.ellipse((gx - q, gy - q, gx + q, gy + q), outline=(9, 58, 60), width=18)
    for x in range(60, W * 2, 310): d.rounded_rectangle((x, 120, x + 150, 140), 10, fill=(70, 210, 200))
    for x in range(0, W * 2, 270): d.line((x, 0, x, H), fill=(7, 30, 34), width=14)
    return im.filter(ImageFilter.GaussianBlur(9))
FAR = _far()

def _bokeh(q):
    s = Image.new("L", (q * 4, q * 4), 0); ImageDraw.Draw(s).ellipse((q, q, q * 3, q * 3), fill=90)
    return s.filter(ImageFilter.GaussianBlur(q * 0.35))
BOKEH = [_bokeh(q) for q in (8, 16, 30)]

def stage(now, shift=0.0, floor_y=1180):
    """backdrop, far layer that moves slowly, floor in perspective, near bokeh that moves fast"""
    off = int(shift * 0.18 + now * 6) % W
    im = ImageChops.screen(BG, FAR.crop((off, 0, off + W, H)))
    d = ImageDraw.Draw(im)
    fy = int(max(min(floor_y, H - 40), 700))
    for i in range(1, 12):
        y = fy + (i / 11) ** 2 * (H - fy); d.line((0, y, W, y), fill=(12, 48, 52), width=2)
    run = (shift * 0.9) % 180
    for i in range(-9, 10):
        x = 540 + i * 180 - run; d.line((540 + (x - 540) * 0.35, fy, 540 + (x - 540) * 2.2, H), fill=(12, 52, 56), width=3)
    r = np.random.default_rng(8)
    for i in range(14):
        m = BOKEH[i % 3]
        x = int((r.uniform(0, W) + now * (10 + i) - shift * (1.1 + i * 0.05)) % (W + 200)) - 100
        y = int((r.uniform(150, 1750) - now * r.uniform(8, 34)) % 1600) + 150
        im.paste((60, 190, 182), (x, y), m)
    return im

def reflect(im, y):
    """glossy floor: mirror what stands above the line y"""
    y = int(y)
    if not 300 < y < H - 30: return
    h = min(300, H - y, y)
    top = im.crop((0, y - h, W, y)).transpose(Image.FLIP_TOP_BOTTOM).filter(ImageFilter.BoxBlur(3))
    fade = Image.fromarray((np.linspace(95, 0, h).astype(np.uint8))[:, None].repeat(W, 1))
    im.paste(top, (0, y), fade)
