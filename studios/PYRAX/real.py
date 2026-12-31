"""Real public-domain photos (checked at download time), an animated map, and closer drawn scenes."""
import json, math, os, urllib.parse
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
import fx, scenes as sc
W, H, S = 1080, 1920, fx.smooth
HERE = os.path.dirname(os.path.abspath(__file__))
UA = {"User-Agent": "PYRAXRender/1.0 (https://github.com/sam-forge-studio/sam-forge-render-farm)"}
PHOTOS = {
    "wave": ("File:2004-tsunami.jpg", "AO NANG, THAILAND · 26 DEC 2004", "Photo: David Rydevik (public domain)"),
    "ruin": ("File:US Navy 050102-N-9593M-040 A village near the coast of Sumatra lays in ruin after the Tsunami that struck South East Asia.jpg",
             "SUMATRA, INDONESIA · 2 JAN 2005", "Photo: U.S. Navy, Philip A. McDaniel (public domain)"),
}
loaded = {}

def fetch(get):
    """Download each photo, and stop if Wikimedia no longer marks it public domain."""
    for key, (title, _, _) in PHOTOS.items():
        q = urllib.parse.urlencode({"action": "query", "titles": title, "prop": "imageinfo", "iiprop": "url|extmetadata", "iiurlwidth": 1920, "format": "json"})
        page = next(iter(json.loads(get("https://commons.wikimedia.org/w/api.php?" + q, UA))["query"]["pages"].values()))
        info = page["imageinfo"][0]
        licence = info["extmetadata"].get("LicenseShortName", {}).get("value", "")
        if "public domain" not in licence.lower():
            raise SystemExit("Licence check failed for %s: %r" % (title, licence))
        path = "out/%s.jpg" % key
        open(path, "wb").write(get(info.get("thumburl") or info["url"], UA))
        load(key, path)
        print("[photo]", key, licence, flush=True)
    try:                                                 # optional: USGS public-domain evacuation sign
        path = "out/sign.jpg"
        open(path, "wb").write(get("https://d9-wret.s3.us-west-2.amazonaws.com/assets/palladium/production/s3fs-public/thumbnails/image/Cars%20Sign.jpg", UA))
        PHOTOS["sign"] = ("", "NEHALEM, OREGON · TSUNAMI EVACUATION ROUTE", "USGS")
        load("sign", path)
    except BaseException as e:
        print("[photo] sign skipped:", e, flush=True)

def load(key, path):
    im = Image.open(path).convert("RGB")
    back = im.resize((max(W, round(im.width * H / im.height)), H))
    x = (back.width - W) // 2
    back = back.crop((x, 0, x + W, H)).filter(ImageFilter.GaussianBlur(28)).point(lambda v: int(v * 0.4))
    big = im.resize((round(im.width * 1320 / im.height), 1320), Image.LANCZOS)
    if big.width < W + 160:
        big = big.resize((W + 160, round(big.height * (W + 160) / big.width)), Image.LANCZOS)
    loaded[key] = (back, big)

def photo(key, k, font):
    """A slow push and pan across the real photo, with its true place and date."""
    back, big = loaded[key]
    im = back.copy()
    z = 1 + 0.10 * k
    bw, bh = W / z, min(big.height, 1320) / z
    x = (big.width - bw) * (0.35 + 0.3 * S(k)); y = (big.height - bh) / 2
    part = big.resize((W, 1320), Image.BICUBIC, box=(x, y, x + bw, y + bh))
    im.paste(part, (0, 380))
    ImageDraw.Draw(im).text((W / 2, 1580), PHOTOS[key][1], font=font(40), fill="white", anchor="mm", stroke_width=5, stroke_fill="black")
    return im

LAND = json.load(open(HERE + "/map.json"))

def xy(lon, lat):
    return (lon - 87) * 60, 1000 - (lat - 6) * 60

def map_shot(age, k, font):
    """Real coastlines (Natural Earth). The rings are a simplified picture of the wave spreading."""
    im = Image.new("RGB", (W, H), (7, 30, 52)); d = ImageDraw.Draw(im)
    for ring in LAND:
        d.polygon([xy(a, b) for a, b in ring], fill=(58, 74, 64), outline=(150, 170, 140))
    q, t = xy(95.9, 3.3), xy(98.3, 8.1)
    reach = math.dist(q, t)
    for n in range(4):
        r = reach * min(max(age / 2.6 - n * 0.16, 0), 1.25)
        if r > 8:
            d.ellipse((q[0] - r, q[1] - r, q[0] + r, q[1] + r), outline=(255, 90, 31), width=9 - n * 2)
    d.ellipse((q[0] - 18, q[1] - 18, q[0] + 18, q[1] + 18), fill=(255, 110, 50))
    d.ellipse((t[0] - 14, t[1] - 14, t[0] + 14, t[1] + 14), fill="white")
    for (x, y), s, dy in ((q, "EARTHQUAKE", 55), (t, "PHUKET", -55)):
        d.text((x, y + dy), s, font=font(48), fill="white", anchor="mm", stroke_width=6, stroke_fill="black")
    d.text((W / 2, 1580), "SIMPLIFIED MAP · SUMATRA TO THAILAND", font=font(34), fill=(225, 230, 235), anchor="mm")
    return im

def girl(d, x, y, s, col=(10, 10, 18)):
    """A child seen from behind, pointing out to sea."""
    P = lambda *p: [(x + a * s, y + b * s) for a, b in p]
    d.polygon(P((-20, -118), (20, -118), (34, -52), (-34, -52)), fill=col)          # dress
    for a in (-14, 14):
        d.line(P((a, -55), (a * 1.3, 0)), fill=col, width=int(13 * s))
    d.ellipse((x - 24 * s, y - 170 * s, x + 24 * s, y - 122 * s), fill=col)
    d.polygon(P((-24, -150), (-36, -104), (-14, -122)), fill=col)                    # hair
    d.line(P((14, -110), (52, -140), (88, -158)), fill=col, width=int(10 * s), joint="curve")
    d.line(P((-16, -108), (-34, -66)), fill=col, width=int(10 * s))

def wide(now, k):
    """Tilly with her family on the shore (illustration)."""
    im = sc.tilly_sea(now, k); d = ImageDraw.Draw(im)
    girl(d, 700, H * 0.83, 1.8)
    return im

def close_up(now, k):
    im = sc.tilly_sea(now, k); d = ImageDraw.Draw(im)
    girl(d, 330 - 20 * k, H * 0.86, 3.6)
    return im

def classroom(now, k, font):
    im = Image.new("RGB", (W, H), (34, 28, 30)); d = ImageDraw.Draw(im)
    d.rectangle((50, 420, 1030, 1180), fill=(24, 64, 54), outline=(140, 104, 70), width=24)
    crest = 160 + 560 * S(k)
    d.line([(x, 900 - (50 + 190 * S(k)) * math.exp(-((x - crest) / 100) ** 2) + 8 * math.sin(x / 30 + now * 3)) for x in range(90, 841, 8)], fill=(238, 242, 238), width=10)
    d.line([(560, 1120), (840, 900), (1000, 770)], fill=(235, 220, 170), width=10)
    for n, s in enumerate(("1. SEA ACTS STRANGE", "2. WATER FROTHS OR PULLS BACK", "3. RUN TO HIGH GROUND")):
        if k > n * 0.22:
            d.text((100, 490 + n * 80), s, font=font(44), fill=(245, 240, 200), anchor="lm")
    d.ellipse((900, 1010, 990, 1100), fill=(8, 8, 12)); d.polygon([(880, 1105), (1010, 1105), (1040, 1400), (860, 1400)], fill=(8, 8, 12))
    d.line([(895, 1140), (800, 1040), (735, 990)], fill=(8, 8, 12), width=30, joint="curve")
    for row, (y, s) in enumerate(((1520, 1.0), (1760, 1.35))):
        for i in range(4 - row):
            x = 150 + i * (270 + row * 120)
            d.ellipse((x - 62 * s, y - 150 * s, x + 62 * s, y - 26 * s), fill=(9, 9, 13))
            d.rounded_rectangle((x - 100 * s, y - 40 * s, x + 100 * s, y + 130 * s), int(60 * s), fill=(9, 9, 13))
    return im
