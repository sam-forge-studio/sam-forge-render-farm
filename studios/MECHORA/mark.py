"""SF glass emblem, copied unchanged from the tsunami video."""
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageChops
W, H = 1080, 1920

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

