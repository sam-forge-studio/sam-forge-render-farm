"""Premium layer: hook styles, brand signature moves, cuts, reveal cues and retention notes.
Signature moves only ever show words and numbers that are already in the script."""
import math, os, re, csv
from PIL import Image, ImageDraw, ImageFilter

HOOKS = {"COSMARA": "an impossible 'what if' stated as if it just happened", "AEONIS": "overturn a belief most people hold",
         "MECHORA": "point at a hidden part the viewer touches or uses", "VAULTLINE": "a cost the viewer was not shown",
         "MINDVEIL": "a test the viewer can fail right now", "PYRAX": "a warning sign and the little time it leaves",
         "UNFOLDED": "the strangest true detail of the case", "ENIGMORA": "a sound or sight nobody could explain",
         "VITALOR": "something happening inside the viewer this second"}

def number(b):
    m = re.search(r"\d[\d,]*(?:\.\d+)?", str(b.get("number") or ""))
    return float(m.group().replace(",", "")) if m else None

def reveals(script):
    """Beats that land a figure: they get a riser and a hit."""
    return [i for i, b in enumerate(script["beats"]) if i and b.get("kind") in ("stat", "scale")][:3]

def signature(name, im, script, i, t, now, a, bg):
    """Drawn in the free strip under the brand name (y 170-245), plus light full-frame effects."""
    from kit import Draw, text, S, mix, WHITE
    beats = script["beats"]; b = beats[i]; n = len(beats); d = Draw(im); q = S(t / .6)
    dim = mix(bg, a, .45)
    def rail(labels, on):
        step = 760 / max(len(labels) - 1, 1)
        d.line((160, 205, 920, 205), fill=dim, width=4)
        for k, l in enumerate(labels):
            x = 160 + step * k; r = 13 if k == on else 7
            d.ellipse((x - r, 205 - r, x + r, 205 + r), fill=WHITE if k == on else a)
            if l and k == on: text(d, x, 172, l, 28, a, width=240, lines=1)
    if name == "COSMARA":                                   # scale ride: each beat steps one ring further out
        for k in range(14):
            ang = k * 2.4; r = 120 + ((now * 90 + k * 71) % 620) + 500 * (1 - q)
            x, y = 540 + r * math.cos(ang), 850 + r * math.sin(ang)
            d.line((x, y, x + 26 * math.cos(ang), y + 26 * math.sin(ang)), fill=dim, width=3)
        rail([""] * n, i)
    elif name == "AEONIS":                                  # timeline of the years actually spoken
        years, seen = [], -1
        for k, x in enumerate(beats):
            for y in re.findall(r"\b(1[0-9]{3}|20[0-2][0-9]|[1-9][0-9]{1,3} B\.?C\.?)\b", x["say"]):
                if y not in years: years.append(y)
                if k <= i: seen = years.index(y)
        rail(years[:5] if len(years) > 1 else [""] * n, min(seen, 4) if len(years) > 1 else i)
    elif name == "MECHORA":                                 # blueprint scan
        y = 330 + ((now * 260) % 1100)
        d.line((40, y, 90, y), fill=a, width=6); d.line((990, y, 1040, y), fill=a, width=6)
        for x, sx in ((45, 1), (1035, -1)):
            for yy, sy in ((300, 1), (1400, -1)):
                d.line((x, yy, x + 70 * sx, yy), fill=a, width=6); d.line((x, yy, x, yy + 70 * sy), fill=a, width=6)
        rail([""] * n, i)
    elif name == "VAULTLINE":                               # running figure: the last number said, counting up
        said = [k for k in range(i + 1) if number(beats[k]) is not None]
        if said and not (said[-1] == i and b.get("kind") == "stat"):   # never shown twice
            k = said[-1]; v = number(beats[k]); p = q if k == i else 1
            raw = str(beats[k]["number"]); dec = 2 if re.search(r"\.\d", raw) else 0
            shown = raw if 1500 <= v <= 2100 and v == int(v) else format(v * p if p < 1 else v, ",.%df" % dec)
            if p >= 1: shown = raw
            d.rounded_rectangle((250, 170, 830, 245), 36, fill=bg, outline=a, width=4)
            text(d, 540, 208, "%s %s" % (shown, beats[k].get("unit", "")), 40, width=540, lines=1)
    elif name == "UNFOLDED":                                # evidence board: one tag pinned per beat
        step = 800 / n
        d.line((140, 200, 940, 200), fill=(150, 40, 55), width=4)
        for k in range(i + 1):
            x = 140 + step * k; drop = (1 - q) * 30 if k == i else 0
            d.rectangle((x, 180 - drop, x + step - 10, 232 - drop), fill=(226, 214, 188))
            d.ellipse((x + step / 2 - 13, 172 - drop, x + step / 2 - 1, 184 - drop), fill=(170, 30, 45))
    elif name == "PYRAX":                                   # warning radar and a bar that fills toward the end
        for k in range(3):
            r = 20 + ((now * 55 + k * 22) % 66); d.ellipse((110 - r / 2, 205 - r / 2, 110 + r / 2, 205 + r / 2), outline=a, width=4)
        d.rounded_rectangle((180, 190, 940, 220), 15, outline=a, width=4)
        d.rounded_rectangle((184, 194, 184 + max(24, 752 * (i + q) / n), 216), 11, fill=a)
    elif name == "MINDVEIL":                                # spotlight that closes in as the trap tightens
        m = Image.new("L", (270, 480), 0); r = 250 - 70 * i / n
        ImageDraw.Draw(m).ellipse((135 - r, 212 - r * 1.35, 135 + r, 212 + r * 1.35), fill=255)
        m = m.filter(ImageFilter.GaussianBlur(40)).resize(im.size, Image.BILINEAR)
        im.paste(Image.composite(im, Image.blend(im, Image.new("RGB", im.size), .45), m))
        rail([""] * n, i)
    elif name == "ENIGMORA":                                # sonar sweep
        d.ellipse((60, 160, 160, 260), outline=a, width=4); ang = now * 2.6
        d.line((110, 210, 110 + 50 * math.cos(ang), 210 + 50 * math.sin(ang)), fill=a, width=5)
        for k in range(40):
            x = 200 + k * 19; h = 6 + 26 * abs(math.sin(k * .7 + now * 4)) * (1 if k <= 40 * (i + 1) / n else .15)
            d.line((x, 210 - h, x, 210 + h), fill=a, width=6)
    else:                                                   # VITALOR heartbeat
        pts = []
        for x in range(120, 961, 6):
            p = ((x - 120) / 220 - now * 1.2) % 1
            pts.append((x, 208 - (48 * math.sin((p - .45) * math.pi / .1) if .45 < p < .65 else 0)))
        d.line(pts, fill=a, width=5, joint="curve")

def cut(old, new, q, style, accent):
    """Three cuts in place of one: wipe, push-through zoom, flash."""
    w, h = new.size; e = q * q * (3 - 2 * q)
    if style == 1:
        z = 1 + .35 * e
        big = old.resize((w, h), Image.BILINEAR, box=(w / 2 - w / 2 / z, h / 2 - h / 2 / z, w / 2 + w / 2 / z, h / 2 + h / 2 / z))
        return Image.blend(big, new, e)
    if style == 2: return Image.blend(old if q < .5 else new, Image.new("RGB", (w, h), accent), .8 * (1 - abs(2 * q - 1)))
    x = int(w * e); both = Image.new("RGB", (w, h))
    both.paste(old, (-x, 0)); both.paste(new, (w - x, 0)); both.paste(accent, (w - x - 10, 0, w - x + 10, h))
    return both

def retention(root, name, state):
    """state/retention.csv rows: brand,title,drop_second  (read off YouTube Studio's retention graph)."""
    path = root + "/state/retention.csv"
    if not os.path.exists(path): return ""
    out = []
    for r in csv.DictReader(open(path)):
        try:
            if r["brand"].upper() != name: continue
            lines = state["made"][r["title"].strip()]; sec = float(r["drop_second"])
            out.append("viewers left at %ds during: \"%s\"" % (sec, [s for at, s in lines if at <= sec][-1]))
        except (KeyError, ValueError, IndexError, AttributeError): continue
    return ("Retention problems to avoid: " + "; ".join(out[-6:])) if out else ""

BADGE = {"ENIGMORA": "DEEP MYSTERY"}

def badge(d, b, a, bg, name):
    from kit import text
    if not b: return
    d.rounded_rectangle((60, 70, 560, 128), 29, fill=bg, outline=a, width=4)
    text(d, 310, 99, b, 30, width=460, lines=1)

def light(name, im, now, a):
    """Faint moving light in the channel's colour, painted on the backdrop."""
    m = Image.new("L", (135, 240), 0); d = ImageDraw.Draw(m); s = math.sin(now * .5)
    if name in ("AEONIS", "ENIGMORA"):                      # rays from above
        for k in range(4):
            x = 15 + k * 36 + 9 * math.sin(now * .35 + k)
            d.polygon([(x, -5), (x + 9, -5), (x + 34, 200), (x + 8, 200)], fill=55)
    elif name == "MECHORA":                                 # scanning beam
        y = (now * 28) % 300 - 30; d.rectangle((0, y, 135, y + 14), fill=60)
    elif name == "VAULTLINE":                               # gold glints
        for k in range(14):
            x, y = (k * 47) % 135, (k * 89) % 240; r = 3 * max(0, math.sin(now * 1.7 + k))
            d.ellipse((x - r, y - r, x + r, y + r), fill=190)
        a = (235, 200, 110)
    elif name == "PYRAX":                                   # embers rising
        for k in range(24):
            x = (k * 53) % 135 + 4 * math.sin(now + k); y = 240 - (now * (9 + k % 7) + k * 31) % 260
            d.ellipse((x - 2, y - 2, x + 2, y + 2), fill=170)
    else:                                                   # glow: star, spotlight, desk lamp, pulse
        x, y, r, v = {"COSMARA": (68 + 40 * s, 55, 55, 70), "MINDVEIL": (68 + 25 * s, 100, 60, 65),
                      "UNFOLDED": (35, 60, 55, 55 + 8 * math.sin(now * 7)),
                      "VITALOR": (68, 105, 62, 35 + 40 * max(0, math.sin(now * 3.8)) ** 4)}[name]
        d.ellipse((x - r, y - r, x + r, y + r), fill=int(v))
    m = m.filter(ImageFilter.GaussianBlur(2 if name in ("VAULTLINE", "PYRAX") else 9)).resize(im.size, Image.BILINEAR)
    im.paste(a, (0, 0), m)

def history(root, name, number, title, due, status):
    """state/history_BRAND.csv: one row per video, updated in place when its status changes."""
    import datetime as dt
    path = root + "/state/history_%s.csv" % name; head = ["channel", "number", "title", "day", "date", "year", "time_utc", "status"]
    rows = list(csv.reader(open(path)))[1:] if os.path.exists(path) else []
    at = dt.datetime.strptime(due[:16], "%Y-%m-%dT%H:%M")
    rows = [r for r in rows if not (r[0] == name and r[1] == "#%03d" % number)]
    rows.append([name, "#%03d" % number, title, at.strftime("%A"), at.strftime("%d %B"), at.year, at.strftime("%H:%M"), status])
    with open(path, "w", newline="") as f: csv.writer(f).writerows([head] + rows)
