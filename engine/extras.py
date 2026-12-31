"""Archive images, the growing art library, covers and series."""
import os, re, io, json, glob, html, urllib.parse
from PIL import Image
from ai import http
from kit import Draw, text, mix
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
FREE = re.compile(r"^(public domain|pd|cc0|cc by(-sa)? [\d.]+)", re.I)
SERIES = {"COSMARA": ["What If", "Cosmic Scale"], "AEONIS": ["The Real Story", "Built To Last"], "MECHORA": ["Inside The Machine", "Why It Doesn't Fail"],
          "VAULTLINE": ["Follow The Money", "Hidden Cost"], "MINDVEIL": ["Mind Trap", "Why You Do That"], "PYRAX": ["Minutes To Act", "Earth Unleashed"],
          "UNFOLDED": ["Case Closed", "The Evidence"], "ENIGMORA": ["Still Unexplained", "Solved At Last"], "VITALOR": ["Body Rescue", "Inside You"]}

def photo(query, work, n):
    """A freely licensed Wikimedia Commons image (NASA and NOAA material is there too), with its credit, or None."""
    q = urllib.parse.urlencode({"action": "query", "format": "json", "generator": "search", "gsrsearch": query + " filetype:bitmap",
                                "gsrnamespace": 6, "gsrlimit": 8, "prop": "imageinfo", "iiprop": "url|extmetadata|size", "iiurlwidth": 1920})
    pages = json.loads(http("https://commons.wikimedia.org/w/api.php?" + q)).get("query", {}).get("pages", {})
    for p in sorted(pages.values(), key=lambda p: p.get("index", 99)):
        i = p["imageinfo"][0]; meta = i.get("extmetadata", {})
        lic = meta.get("LicenseShortName", {}).get("value", "")
        if not FREE.match(lic) or i.get("width", 0) < 1200: continue
        author = html.unescape(re.sub("<[^>]+>", "", meta.get("Artist", {}).get("value", "")) or "Wikimedia Commons").strip()[:60]
        path = "%s/photo%d.jpg" % (work, n)
        Image.open(io.BytesIO(http(i["thumburl"]))).convert("RGB").save(path, quality=95)
        return {"path": path, "credit": "%s / %s" % (author, lic), "page": i.get("descriptionurl", ""), "title": p["title"]}

def photos(script, name, work):
    if name == "UNFOLDED": return                      # real people in criminal cases: drawings only
    used = 0
    for n, b in enumerate(script["beats"]):
        b.pop("image", None)
        if used < 3 and b.get("photo") and b["kind"] != "hook":
            try: found = photo(str(b["photo"]), work, n)
            except Exception as e: print("[photo] skipped:", str(e)[:150]); continue
            if found: b["image"] = found; used += 1

def show_photo(im, image, p):
    """Framed, slowly pushing in, credit on screen. The whole picture is kept, never cropped to a different meaning."""
    src = Image.open(image["path"]); k = min(1900 / src.width, 1900 / src.height) * (1 + .05 * p)
    src = src.resize((int(src.width * k), int(src.height * k)), Image.LANCZOS)
    x, y = (2160 - src.width) // 2, 1750 - src.height // 2
    im.paste((244, 247, 252), (x - 12, y - 12, x + src.width + 12, y + src.height + 12)); im.paste(src, (x, y))
    text(Draw(im), 540, (y + src.height) / 2 + 40, image["credit"], 28, width=900, lines=1)

def library(name):
    files = sorted(glob.glob("%s/studios/%s/core/*.svg" % (ROOT, name))) + sorted(glob.glob("%s/studios/%s/library/*.svg" % (ROOT, name)))[-40:]
    return {"lib:" + os.path.basename(f)[:-4]: open(f).read() for f in files}

def keep(name, script):
    """Drawings from a video that met the bar become studio parts for later ones."""
    d = "%s/studios/%s/library" % (ROOT, name); os.makedirs(d, exist_ok=True)
    for b in script["beats"]:
        svg, what = b.get("svg_source"), b.get("drawing")
        if svg and what and len(glob.glob(d + "/*.svg")) < 200 and len(svg) < 30000:
            slug = re.sub(r"[^a-z0-9]+", "-", what.lower()).strip("-")[:40]
            if slug: open("%s/%s.svg" % (d, slug), "w").write(svg)

def cover(stage, script, series, path):
    b = dict(script["beats"][0], title="", badge=script.get("badge", ""), cast=[dict(c, at=0.0) for c in script["beats"][0].get("cast") or []],
             art=[dict(p, at=0.0) for p in script["beats"][0].get("art") or []], hits=[])
    im = stage.frame(b, 1.6, 3.0, 1.6, 90); d = Draw(im)
    d.rounded_rectangle((60, 1250, 1020, 1620), 40, fill=stage.bg, outline=stage.a, width=8)
    text(d, 540, 1330, series, 54, stage.a, width=880, lines=1)
    text(d, 540, 1490, script["beats"][0].get("title") or script["title"], 96, width=880, lines=2)
    from emblem import Glass
    im = Glass(os.path.join(ROOT, "engine", "emblem_white.png"), stage.a).draw(im, 2.0)
    im.resize((1080, 1920), Image.LANCZOS).save(path, quality=92)
    return path
