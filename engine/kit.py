"""The visual kit. Every scene is drawn from the beat's data and animates over the beat."""
import math, os, random
from PIL import Image, ImageDraw, ImageFont, ImageFilter
W, H = 1080, 1920
FONT = os.path.join(os.path.dirname(__file__), "..", "fonts", "Montserrat-Black.ttf")
WHITE = (244, 247, 252)
K = 2                                   # drawing units are 1080x1920, pixels are 2160x3840
import illus as art
import premium

class Draw:
    """ImageDraw in layout units, painting natively in 4K."""
    def __init__(s, im): s.d = ImageDraw.Draw(im)
    def _s(s, v): return tuple(s._s(x) for x in v) if isinstance(v, (tuple, list)) else v * K
    def _kw(s, kw):
        if "width" in kw: kw["width"] = int(kw["width"] * K)
        return kw
    def line(s, xy, **kw): s.d.line(s._s(xy), **s._kw(kw))
    def ellipse(s, xy, **kw): s.d.ellipse(s._s(xy), **s._kw(kw))
    def rectangle(s, xy, **kw): s.d.rectangle(s._s(xy), **s._kw(kw))
    def rounded_rectangle(s, xy, radius=0, **kw): s.d.rounded_rectangle(s._s(xy), radius * K, **s._kw(kw))
    def arc(s, xy, start, end, **kw): s.d.arc(s._s(xy), start, end, **s._kw(kw))
    def textlength(s, t, font): return s.d.textlength(t, font=fonts(font.size * K)) / K
    def text(s, xy, t, font, **kw): s.d.text(s._s(xy), t, font=fonts(font.size * K), **kw)
_fonts = {}

def fonts(n):
    if n not in _fonts: _fonts[n] = ImageFont.truetype(FONT, n)
    return _fonts[n]

font = fonts

def S(t): t = min(max(t, 0.0), 1.0); return t * t * (3 - 2 * t)
def mix(a, b, k): return tuple(int(x + (y - x) * k) for x, y in zip(a, b))

def text(d, x, y, s, size, fill=WHITE, width=920, lines=2):
    """Centred text that wraps and shrinks until it fits, so nothing is ever clipped."""
    s = str(s).upper()
    while True:
        f, out = font(size), [""]
        for w in s.split():
            trial = (out[-1] + " " + w).strip()
            if d.textlength(trial, font=f) <= width or not out[-1]: out[-1] = trial
            else: out.append(w)
        if size <= 20 or (len(out) <= lines and all(d.textlength(l, font=f) <= width for l in out)): break
        size -= 4
    for i, l in enumerate(out):
        d.text((x, y + (i - (len(out) - 1) / 2) * size * 1.12), l, font=f, fill=fill, anchor="mm")

def _late():
    global extras
    import extras

class Stage:
    def __init__(s, brand, name, studio=None):
        _late(); s.back, s.props = studio or (None, {})
        s.name, s.a, s.bg = name, tuple(brand["accent"]), tuple(brand["bg"])
        g = Image.new("L", (W, H), 0); ImageDraw.Draw(g).ellipse((-200, 300, W + 200, 1500), fill=120)
        s.base = Image.composite(Image.new("RGB", (W, H), mix(s.bg, s.a, .28)), Image.new("RGB", (W, H), s.bg), g.filter(ImageFilter.GaussianBlur(220))).resize((W * K, H * K), Image.BICUBIC)
        r = random.Random(brand["seed"])
        s.dust = [(r.random() * W, r.random() * H, r.random() * 3 + 1, r.random() * 30 + 10) for _ in range(90)]

    def card(s, d, x, y, w, h, label, k, size=54):
        if k <= 0: return
        e = S(k); w2, h2 = w * (.7 + .3 * e) / 2, h * (.7 + .3 * e) / 2
        d.rounded_rectangle((x - w2, y - h2, x + w2, y + h2), 34, fill=mix(s.bg, s.a, .2), outline=mix(s.bg, s.a, e), width=5)
        if k > .3: text(d, x, y, label, size, width=int(w - 60))

    def frame(s, b, t, dur, now, total):
        im = s.back(now).copy() if s.back else s.base.copy()
        z0 = 1.04 + .03 * math.sin(now * .35); w0, h0 = im.size     # backdrop drifts on its own for depth
        dx = math.sin(now * .22) * w0 * .004
        im = im.resize((w0, h0), Image.BILINEAR, box=(w0 / 2 - w0 / 2 / z0 + dx, h0 / 2 - h0 / 2 / z0, w0 / 2 + w0 / 2 / z0 + dx, h0 / 2 + h0 / 2 / z0))
        premium.light(s.name, im, now, s.a)
        for c in b.get("cast") or []:
            at = c.get("at", 0.0)
            if t < at: continue
            q = S((t - at) / .7)                                     # the action lands just after its word
            x, y, k = (c[n] + (c[n + "2"] - c[n]) * q for n in ("x", "y", "s"))
            y += math.sin(now * 2.2 + x) * 5
            s.props[c["prop"]](im, x, y, k, now)
        d = Draw(im)
        d.rectangle((0, 0, W * now / total, 10), fill=s.a)
        premium.badge(d, b.get("badge"), s.a, s.bg, s.name)
        text(d, 840, 99, s.name, 38, s.a, width=400, lines=1)
        kind, p = b.get("kind", "points"), t / max(dur, .1)
        items = list(b.get("items") or [])[:4]; n = len(items)
        build = lambda i: (p - i * .7 / max(n, 1)) / .18          # items arrive one by one with the voice
        if b.get("title") and kind != "hook": text(d, W / 2, 300, b["title"], 76)
        if b.get("image"):
            extras.show_photo(im, b["image"], p)
            d = Draw(im)
        elif b.get("art") or b.get("cast"):
            anchors = art.paint(im, b.get("art") or [], t, dur, now, (W * K - 2040) // 2, (380 if kind != "hook" else 620) * K)
            d = Draw(im)
            for x, y, label in anchors:                              # callouts beside the part they name
                x, y = x / K, y / K; side = 215 if x < 540 else 865
                d.line((x, y, side, y - 90), fill=WHITE, width=4); d.ellipse((x - 10, y - 10, x + 10, y + 10), fill=s.a)
                d.rounded_rectangle((side - 190, y - 135, side + 190, y - 55), 22, fill=s.bg, outline=s.a, width=4)
                text(d, side, y - 95, label, 38, width=350, lines=1)
            if kind == "hook": text(d, W / 2, 360, b.get("title", ""), 104, width=960, lines=3)
        elif kind == "hook":
            for i in range(4):
                r = ((now * .45 + i / 4) % 1) * 620; d.ellipse((540 - r, 850 - r, 540 + r, 850 + r), outline=mix(s.a, s.bg, r / 620), width=8)
            text(d, W / 2, 850, b.get("title", ""), int(100 + 16 * S(t / .35)), width=940, lines=4)
        elif kind == "stat":
            num = str(b.get("number", ""))
            try:
                v = float(num.replace(",", "")); dec = len(num.split(".")[1]) if "." in num else 0
                if "," in num or v < 1000: num = format(v * S(p / .5), (",." if "," in num else ".") + "%df" % dec)
            except ValueError: pass
            d.ellipse((190, 500, 890, 1200), fill=s.bg)
            d.arc((190, 500, 890, 1200), -90, -90 + 360 * S(p / .7), fill=s.a, width=26)
            text(d, W / 2, 810, num, 230, width=600, lines=1); text(d, W / 2, 990, b.get("unit", ""), 58, s.a, width=560)
            text(d, W / 2, 1300, b.get("label", ""), 62)
        elif kind == "flow":
            step = 860 / n
            for i, it in enumerate(items):
                y = 470 + step * i + step / 2
                if i and build(i) > 0:
                    d.line((540, y - step + 80, 540, y - 80), fill=s.a, width=10)
                    dy = y - step + 80 + ((now * 1.6) % 1) * (step - 160); d.ellipse((524, dy - 16, 556, dy + 16), fill=WHITE)
                s.card(d, 540, y, 820, min(170, step - 60), it, build(i))
        elif kind in ("layers", "zoom"):
            for i, it in enumerate(items):
                k = S(build(i))
                if k <= 0: continue
                col = mix(s.bg, s.a, .18 + .5 * i / n)
                if kind == "layers":
                    half = 440 - i * 90; top = 470 + i * 215 * k
                    d.rounded_rectangle((540 - half, top, 540 + half, 1360), 46, fill=col, outline=s.a, width=5)
                    text(d, 540, top + 90, it, 54, width=half * 2 - 60)
                else:
                    r = (440 - i * 135) * k; cy = 850 + i * 100
                    d.ellipse((540 - r, cy - r, 540 + r, cy + r), fill=col, outline=s.a, width=7)
                    text(d, 540, cy - r + 70 if i < n - 1 else cy, it, 48, width=max(int(r * 1.3), 160))
        elif kind == "cycle":
            d.ellipse((230, 530, 850, 1150), outline=mix(s.bg, s.a, .6), width=12)
            a = now * 2.2; x, y = 540 + 310 * math.cos(a), 840 + 310 * math.sin(a); d.ellipse((x - 28, y - 28, x + 28, y + 28), fill=WHITE)
            for i, it in enumerate(items):
                a = -math.pi / 2 + i * 2 * math.pi / n
                s.card(d, 540 + 300 * math.cos(a), 840 + 330 * math.sin(a), 380, 150, it, build(i), 42)
        elif kind == "scale":
            def num(it):
                try: return abs(float(str(it.get("value", 0)).replace(",", "")))
                except (ValueError, AttributeError): return 0.0
            top = max([num(i) for i in items] + [1e-9]); step = 880 / n
            for i, it in enumerate(items):
                y = 480 + step * i; k = S(build(i)); it = it if isinstance(it, dict) else {"name": it}
                if k <= 0: continue
                text(d, 540, y + 35, it.get("name", ""), 48, lines=1)
                d.rounded_rectangle((100, y + 75, 100 + max(24, 880 * num(it) / top * k), y + 135), 24, fill=s.a)
                text(d, 540, y + 175, "%s %s" % (it.get("value", ""), it.get("unit", "")), 42, s.a, lines=1)
        else:
            for i, it in enumerate(items):
                s.card(d, 540, 540 + i * 220, 880, 180, it, build(i))
        z = 1 + .05 * S(p) + .08 * (1 - S(t / .25))                # slow push in, punch on every cut
        for h in b.get("hits", []):
            if 0 <= t - h < .35: z += .09 * (1 - (t - h) / .35)     # the camera feels the impact
        return im.resize((W * K, H * K), Image.BILINEAR, box=tuple(v * K for v in (W / 2 - W / 2 / z, 850 - 850 / z, W / 2 + W / 2 / z, 850 + (H - 850) / z)))
