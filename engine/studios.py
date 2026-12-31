"""Each brand's studio: the backdrop and characters from its own base video, offered to the director as parts."""
import os, sys, shutil, importlib
from PIL import Image
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
BIG = (2160, 3840)

def load(name):
    """One brand per process: base projects share module names such as scenes and art."""
    d = os.path.join(ROOT, "studios", name); os.makedirs(d + "/fonts", exist_ok=True)
    if not os.path.exists(d + "/fonts/Montserrat-Black.ttf"): shutil.copy(ROOT + "/fonts/Montserrat-Black.ttf", d + "/fonts/")
    sys.path.insert(0, d)
    return globals()["_" + name.lower()]()

def mod(m): return importlib.import_module(m)
def up(im): return im.convert("RGB").resize(BIG, Image.LANCZOS)
def over(im, draw):
    """For bases that draw at 1080x1920: paint on a transparent layer, then lay it over the 4K frame."""
    from PIL import ImageDraw
    layer = Image.new("RGBA", (1080, 1920), (0, 0, 0, 0)); draw(ImageDraw.Draw(layer))
    layer = layer.resize(BIG, Image.LANCZOS); im.paste(layer, (0, 0), layer)

def _aeonis():
    s = mod("scenes"); c = s.Canvas
    return (lambda t: s.stage(t)[0]), {
        "helmet": lambda im, x, y, k, t: s.helmet(c(im), x, y, k), "hoplite": lambda im, x, y, k, t: s.hoplite(c(im), x, y, k),
        "shield": lambda im, x, y, k, t: s.shield(c(im), x, y, 90 * k)}

def _enigmora():
    s = mod("scenes"); c = s.Canvas
    return (lambda t: s.stage(t)[0]), {
        "whale": lambda im, x, y, k, t: s.whale(c(im), x, y, k), "shadow_creature": lambda im, x, y, k, t: s.leviathan(c(im), x, y, .7 * k, 1.0),
        "iceberg": lambda im, x, y, k, t: s.berg(c(im), x, y, k), "sonar_rings": lambda im, x, y, k, t: s.sonar(c(im), x, y, t, 400 * k),
        "sound_wave": lambda im, x, y, k, t: s.ripple(c(im), y, t, 100 * k)}

def _mindveil():
    s = mod("scenes"); c = s.Canvas
    return (lambda t: s.stage(t, road=False)[0]), {
        "person": lambda im, x, y, k, t: s.person(c(im), x, y, k, t), "head_profile": lambda im, x, y, k, t: s.head_shape(c(im), x, y, k),
        "memory_orb": lambda im, x, y, k, t: s.memory(c(im), x, y, 180 * k, t, 0.0)}

def _unfolded():
    s = mod("scenes")
    def person(hat):
        def f(im, x, y, k, t):
            s.NOW[0] = t; over(im, lambda d: s.person(d, x, k, hat=hat, feet=y))
        return f
    return (lambda t: up(s.stage(t)[0])), {
        "man": person(None), "police_officer": person("police"), "gentleman": person("top"),
        "empty_frame": lambda im, x, y, k, t: over(im, lambda d: s.frame(d, 1, True, x, y, k))}

def _vitalor():
    s = mod("scenes"); s.CAM = (540, s.CY0, 1.0) if isinstance(s.CAM, tuple) else [540, s.CY0, 1.0]
    def cell(fn, r):
        return lambda im, x, y, k, t: fn(im, s.D(im), x, y, t, r=r * k)
    return (lambda t: s.backdrop().copy()), {
        "red_cell": lambda im, x, y, k, t: s.rbc(s.D(im), x, y, 80 * k), "platelet": cell(s.platelet, 80),
        "white_cell": cell(s.neutrophil, 110), "macrophage": cell(s.macrophage, 170),
        "germ": lambda im, x, y, k, t: s.germ(s.D(im), x, y, t, 60 * k), "builder_cell": lambda im, x, y, k, t: s.fibroblast(s.D(im), x, y, t)}

def _cosmara():
    a = mod("art")
    def globe(kind):
        return lambda im, x, y, k, t: a.sphere(im, kind, x, y, 200 * k, t * .25)
    return (lambda t: a.sky(t)), {
        "earth": globe("earth"), "moon": globe("moon"), "jupiter": globe("jupiter"), "ice_world": globe("ice"),
        "sun": lambda im, x, y, k, t: im.paste(a.sun_(im.copy(), x, y, 220 * k, t))}

def _vaultline():
    a = mod("art")
    def back(t):
        im = a.backdrop(False).copy(); r = a.bokeh(im, t); return r or im
    return back, {
        "buyer": lambda im, x, y, k, t: a.place(im, a.person("buyer"), x, y, 620 * k),
        "seller": lambda im, x, y, k, t: a.place(im, a.person("seller", "smile"), x, y, 620 * k),
        "worried_person": lambda im, x, y, k, t: a.place(im, a.person("buyer", "worry"), x, y, 620 * k),
        "car": lambda im, x, y, k, t: a.car(im, x, y, 700 * k, t * 6)}

def _pyrax():
    s = mod("scenes")
    def back(t):
        a = s.sky(t, (24, 14, 40), (220, 100, 50)); a = s.sea(a, t, .62, 1.0)
        return up(s.img(a))
    return back, {
        "person": lambda im, x, y, k, t: over(im, lambda d: s.person(d, x, y, 4 * k)),
        "palm_tree": lambda im, x, y, k, t: over(im, lambda d: s.palm(d, x, y, 1.6 * k, t)),
        "ship": lambda im, x, y, k, t: over(im, lambda d: s.ship(d, x, y, 2 * k))}

def _mechora():
    s = mod("scenes"); dep = mod("depth"); drv = mod("driver")
    from PIL import ImageDraw
    def world(fn, wx, wy, zoom):
        def f(im, x, y, k, t):
            layer = Image.new("RGBA", (1080, 1920), (0, 0, 0, 0)); d = ImageDraw.Draw(layer)
            cam = s.Cam(d, wx - (x - 540) / (zoom * k), wy - (y - 880) / (zoom * k), zoom * k); cam.im = layer
            fn(cam, t); layer = layer.resize(BIG, Image.LANCZOS); im.paste(layer, (0, 0), layer)
        return f
    return (lambda t: up(dep.BG)), {
        "car_cutaway": world(lambda c, t: s.car(c, now=t), 0, 0, .95),
        "driver": world(lambda c, t: drv.draw(c), -80, 0, 2.4)}
