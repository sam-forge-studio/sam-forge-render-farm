"""SF glass emblem, same look as before, drawn at native 4K."""
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageChops
W, H = 2160, 3840

class Glass:
    CY, WIDTH = 3500, 184
    def __init__(self, path, tint=(255, 255, 255)):
        self.tint = tuple(tint)
        a = Image.open(path).convert("RGBA").getchannel("A"); a = a.crop(a.getbbox())
        h = round(self.WIDTH * a.height / a.width)
        big = a.resize((self.WIDTH * 4, h * 4), Image.LANCZOS)
        pad = Image.new("L", (big.width + 320, big.height + 320), 0); pad.paste(big, (160, 160))
        self.size = (pad.width // 4, pad.height // 4)
        down = lambda im: im.resize(self.size, Image.LANCZOS)
        self.mask = down(pad)
        soft = np.asarray(pad.filter(ImageFilter.GaussianBlur(14)), np.float32) / 255
        gy, gx = np.gradient(soft); n = np.asarray(pad, np.float32) / 255
        lit = np.clip((gx + gy) * 32, 0, 1) * n; shade = np.clip(-(gx + gy) * 32, 0, 1) * n
        rim = np.clip(n - np.asarray(pad.filter(ImageFilter.MinFilter(13)), np.float32) / 255, 0, 1)
        L = lambda x: down(Image.fromarray((np.clip(x, 0, 1) * 255).astype(np.uint8)))
        self.lit, self.shade = L(lit + rim * 0.55), L(shade * 0.6)
        self.drop = down(pad.filter(ImageFilter.GaussianBlur(40))).point(lambda v: int(v * 0.55))

    def draw(self, im, now):
        w, h = self.size; x, y = (W - w) // 2, self.CY - h // 2
        box = (x, y, x + w, y + h); back = im.crop(box)
        im.paste((0, 0, 0), (x, y + 12, x + w, y + h + 12), self.drop)
        under = im.crop(box)
        m = 0.13                                              # thick-crystal magnification of what is behind
        lens = back.transform((w, h), Image.EXTENT, (w * m, h * m, w * (1 - m), h * (1 - m)), Image.BICUBIC)
        lens = fringe_small(lens, 4).filter(ImageFilter.GaussianBlur(1.6))
        lens = Image.blend(lens, Image.new("RGB", (w, h), (225, 242, 255)), 0.17)
        tint = back.resize((1, 1), Image.BOX).getpixel((0, 0)); top = max(tint) or 1
        scene = tuple(int(150 + 105 * v / top) for v in tint)  # picks up the colour around it
        g = Image.composite(lens, under, self.mask)
        g.paste((8, 12, 20), (0, 0), self.shade)
        g.paste(scene, (0, 0), self.lit)
        ph = (now % 4.5) / 0.9
        if ph < 1:                                             # light sweep
            s = Image.new("L", (w, h), 0); c = -80 + ph * (w + h + 160)
            ImageDraw.Draw(s).line((c, 0, c - h, h), fill=210, width=32)
            g.paste(self.tint, (0, 0), ImageChops.multiply(s.filter(ImageFilter.GaussianBlur(12)), self.mask))      # channel colour
            core = Image.new("L", (w, h), 0); ImageDraw.Draw(core).line((c, 0, c - h, h), fill=230, width=9)
            g.paste((255, 255, 255), (0, 0), ImageChops.multiply(core.filter(ImageFilter.GaussianBlur(4)), self.mask))   # white core
        g = Image.composite(g.filter(ImageFilter.UnsharpMask(radius=2.4, percent=130, threshold=1)), g, self.mask)   # crisper emblem
        im.paste(g, (x, y))
        return im

def fringe_small(im, px):
    r, g, b = im.split()
    return Image.merge("RGB", (ImageChops.offset(r, px, 0), g, ImageChops.offset(b, -px, 0)))

