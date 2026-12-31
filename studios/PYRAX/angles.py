"""Five extra camera angles, and a matching sound for every camera move."""
import math
import numpy as np
from PIL import Image, ImageDraw
import fx, scenes as sc, real
W, H, S = 1080, 1920, fx.smooth
INK = (9, 10, 16)

def low(now, k):
    """Low angle: the camera tilts up as the wave towers over the roofs."""
    im = Image.new("RGB", (W, H), (96, 84, 100)); d = ImageDraw.Draw(im)
    tilt = 260 * S(k); top = 1050 - 800 * S(k * 1.2) + tilt
    edge = [(x, top + 260 * (x / W) ** 2 + 34 * math.sin(x / 70 - now * 7)) for x in range(-20, W + 40, 20)]
    d.polygon(edge + [(W, H), (0, H)], fill=(20, 62, 70))
    for n in range(1, 9):
        d.line([(x, y + n * 95 + 26 * math.sin(x / 110 - now * 5 + n)) for x, y in edge], fill=(34, 92, 100), width=14)
    r = np.random.default_rng(int(now * 24))
    for x, y in edge:
        for _ in range(7):
            a, b, q = x + r.normal(0, 24), y - abs(r.normal(0, 40)), r.uniform(5, 18)
            d.ellipse((a - q, b - q, a + q, b + q), fill=(226, 238, 240))
    base = 1620 + tilt * 0.5
    d.rectangle((0, base, W, H), fill=INK)
    for x, w, h in ((40, 150, 170), (230, 110, 120), (400, 190, 220), (650, 130, 150), (840, 200, 190)):
        d.rectangle((x, base - h, x + w, base), fill=INK)
        d.polygon([(x - 14, base - h), (x + w / 2, base - h - 60), (x + w + 14, base - h)], fill=INK)
        d.rectangle((x + w * 0.35, base - h * 0.6, x + w * 0.6, base - h * 0.35), fill=(255, 190, 90))
    return im

def top(now, k):
    """Top down: the beach from above, people heading to high ground; the camera pulls out."""
    big = Image.new("RGB", (W, H), (196, 160, 110)); d = ImageDraw.Draw(big)
    shore = 520 + 260 * S(k)
    line = [(x, shore + 40 * math.sin(x / 130 + now * 2)) for x in range(0, W + 30, 30)]
    d.polygon([(0, 0), (W, 0)] + line[::-1], fill=(24, 110, 130))
    d.line(line, fill=(240, 244, 240), width=34)
    for n in range(4):
        d.ellipse((140 - n * 20 + n * 90, 1300 + n * 80, 940 + n * 20 - n * 90, 2150 - n * 80), fill=(52 + n * 16, 92 + n * 14, 58 + n * 8))
    d.line([(540, 900), (470, 1150), (590, 1350), (540, 1600)], fill=(150, 120, 84), width=54, joint="curve")
    r = np.random.default_rng(4)
    for i in range(14):
        u = min(max(k * 1.15 - r.random() * 0.25, 0), 1)
        x = 540 + (r.uniform(-330, 330)) * (1 - u) + r.uniform(-40, 40)
        y = 900 + r.uniform(-60, 120) + u * 660
        d.ellipse((x + 6, y + 10, x + 42, y + 46), fill=(70, 56, 44))
        d.ellipse((x - 18, y - 18, x + 18, y + 18), fill=INK)
    z = 1.3 - 0.3 * S(k)
    bw, bh = W / z, H / z
    return big.resize((W, H), Image.BICUBIC, box=((W - bw) / 2, (H - bh) / 2, (W + bw) / 2, (H + bh) / 2))

def eyes(now, k):
    """Close-up: her eyes catch the light off the sea."""
    im = Image.new("RGB", (W, H), (44, 28, 30)); d = ImageDraw.Draw(im)
    d.ellipse((-200, 420, W + 200, 1900), fill=(150, 98, 76))
    d.polygon([(0, 0), (W, 0), (W, 760), (820, 610), (560, 690), (300, 590), (0, 780)], fill=(36, 22, 20))
    open_ = 1 + 0.35 * S((k - 0.35) * 3)
    for cx in (300, 780):
        d.line([(cx - 140, 800 - 30 * open_), (cx, 770 - 55 * open_), (cx + 140, 800 - 30 * open_)], fill=(46, 28, 24), width=24, joint="curve")
        d.ellipse((cx - 150, 900 - 62 * open_, cx + 150, 900 + 62 * open_), fill=(236, 226, 218))
        d.ellipse((cx - 62, 838, cx + 62, 962), fill=(70, 44, 32))
        d.ellipse((cx - 30, 870, cx + 30, 930), fill=INK)
        d.arc((cx - 54, 846, cx + 54, 954), 20, 160, fill=(40, 170, 190), width=14)
        d.ellipse((cx + 8, 866, cx + 30, 888), fill=(255, 255, 255))
    d.line([(540, 940), (505, 1140), (560, 1155)], fill=(118, 74, 58), width=16, joint="curve")
    z = 1 + 0.12 * S(k)
    return im.resize((W, H), Image.BICUBIC, box=(W / 2 - W / 2 / z, 900 - 900 / z, W / 2 + W / 2 / z, 900 + 1020 / z))

def shoulder(now, k):
    """Over her shoulder, toward the horizon."""
    im = sc.tilly_sea(now, k); d = ImageDraw.Draw(im)
    y = H * 0.462
    d.line([(x, y - 8 - 14 * S(k) + 5 * math.sin(x / 40 + now * 3)) for x in range(0, W + 30, 30)], fill=(245, 248, 248), width=int(5 + 12 * S(k)))
    x = 250 + 60 * S(k)                                     # the camera slides past her
    d.ellipse((x - 190, 1220, x + 190, 1610), fill=INK)
    d.polygon([(x - 190, 1420), (x - 270, 1920), (x - 60, 1920), (x - 80, 1540)], fill=INK)
    d.ellipse((x - 380, 1560, x + 380, 2300), fill=INK)
    return im

def rise(now, k):
    """Underwater: the camera climbs from the seafloor to the surface."""
    y = np.linspace(0, 1, 480)[:, None, None]
    pos = (1 - S(k)) * 1.6 + y * 1.0                       # where each row sits in a 2.6-screen-tall sea
    deep = np.clip((pos - 0.5) / 1.6, 0, 1)
    a = np.array((40, 150, 175.)) * (1 - deep) + np.array((2, 12, 30.)) * deep
    a = np.where(pos < 0.42, np.array((200, 214, 232.)), a)
    a = np.where(pos > 2.3, np.array((54, 40, 38.)), a)
    im = Image.fromarray(np.broadcast_to(a, (480, 270, 3)).astype(np.uint8)).resize((W, H), Image.BICUBIC)
    d = ImageDraw.Draw(im)
    r = np.random.default_rng(9)
    for _ in range(90):
        x = r.uniform(0, W); b = (r.uniform(0, H) + S(k) * 2400 * r.uniform(0.6, 1.2) - now * 120) % H; q = r.uniform(3, 14)
        d.ellipse((x - q, b - q, x + q, b + q), outline=(170, 220, 230), width=3)
    surf = (0.42 - (1 - S(k)) * 1.6) * H
    if surf > -40:
        d.line([(x, surf + 16 * math.sin(x / 60 + now * 4)) for x in range(0, W + 30, 30)], fill=(240, 250, 250), width=12)
    return im

def camera_sounds(plan, total, add, T, noise, fade, hit, r):
    """One sound for each camera move, timed to the same start and length as the picture."""
    def sweep(d, f0, f1, amp):                             # a tone that glides with the camera
        u = T(d); return fade(np.sin(2 * np.pi * (f0 * u + (f1 - f0) * u * u / (2 * d))), d * 0.3, d * 0.3) * amp
    def air(d, k, amp, grow=True):
        x = noise(d, k); u = np.linspace(0, 1, len(x)); return fade(x * (u if grow else 1 - u), 0.08, 0.12) * amp
    for p in plan:
        a, d, pic = p["start"], max(p["end"] - p["start"], 0.6), p["pic"]
        add(a, air(0.4, 6, 0.10, False))                                     # punch zoom on the cut
        add(a, air(min(d, 4.0), 90, 0.05))                                   # slow push-in
        if pic in ("gone", "ruin"):                                          # pan across a photo
            add(a, air(d, 25, 0.09)); add(a, sweep(d, 180, 240, 0.02))
        elif pic == "map":                                                   # sonar ping for each ring
            for n in range(4):
                u = T(0.7); add(a + n * 0.42, np.sin(2 * np.pi * 900 * u) * np.exp(-7 * u) * 0.16)
        elif pic == "low":                                                   # tilt up under the wave
            add(a, sweep(d, 45, 130, 0.22)); add(a, air(d, 30, 0.30))
        elif pic == "top":                                                   # pull out from above
            add(a, sweep(d, 620, 220, 0.04))
        elif pic in ("eyes", "close"):                                       # push in: heartbeat
            t = a
            while t < a + d - 0.3:
                add(t, hit(55, 0.3, 0.3)); add(t + 0.2, hit(48, 0.3, 0.2)); t += 0.85
        elif pic == "shoulder":                                              # slide past: sea wind
            add(a, air(d, 14, 0.09))
        elif pic == "rise":                                                  # climb: bubbles
            add(a, sweep(d, 90, 320, 0.08))
            for _ in range(int(d * 9)):
                f, u = r.uniform(350, 900), T(0.08)
                add(a + r.uniform(0, d - 0.1), np.sin(2 * np.pi * (f * u + 2500 * u * u)) * np.sin(np.pi * u / 0.08) * 0.08)
        if pic in ("quake", "quake2"):                                       # camera shake: rattle
            x = noise(min(d, 2.0), 60); add(a + (1.4 if pic == "quake" else 0), fade(x * (np.sin(2 * np.pi * 13 * T(min(d, 2.0))) > 0), 0.05, 0.5) * 0.18)
        if pic in ("escape", "top"):                                         # running feet and breathing
            t = a
            while t < a + d - 0.2:
                add(t, fade(noise(0.09, 30), 0.004, 0.06) * 0.22); t += 0.29
            t = a
            while t < a + d - 0.7:
                add(t, fade(noise(0.55, 5), 0.2, 0.2) * 0.07); t += 0.8
    shoal = [p for p in plan if p["label"] == "IT SLOWS"]                          # the roar grows with the wave
    up = next(p["start"] for p in plan if p["label"] == "UP")
    d = max(up - 0.6 - shoal[0]["start"], 1.0)
    add(shoal[0]["start"], fade(noise(d, 45) * (T(d) / d) ** 2, 0.05, 0.05) * 0.5)
