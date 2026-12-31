"""Topic-specific layered illustrations: the model draws SVG parts, the engine lights, moves and labels them."""
import io, math, json, re
import xml.etree.ElementTree as ET
import cairosvg
from PIL import Image, ImageFilter
from ai import ask

NS = "http://www.w3.org/2000/svg"
ET.register_namespace("", NS)
MOVES = ("spin", "pulse", "bob", "slide", "shake", "still")
ARTED = ("hook", "flow", "layers", "cycle", "zoom", "points")

def prompt(script, brand, props):
    beats = [{"i": i, "say": b["say"], "shows": b.get("items") or b.get("title")} for i, b in enumerate(script["beats"]) if b["kind"] in ARTED]
    return f"""You are a senior motion-graphics illustrator. Draw one detailed, realistic-proportion illustration for EACH beat below.
It must SHOW the object or process being said, as a cutaway or close-up, never boxes with words.
Accent colour rgb{tuple(brand['accent'])}, dark background (do not draw it). Use linearGradient/radialGradient for volume, highlights and shadows.
Each svg is ONE complete document starting <svg xmlns="http://www.w3.org/2000/svg" and ending </svg>, with viewBox="0 0 1000 1000", no text elements, no images, no external links, no CSS, no filters.
Top level holds <defs> then 3 to 8 <g> parts in back-to-front order. Each g has
data-move="{'|'.join(MOVES)}" (spin for gears/orbits, slide for pistons/flow, pulse for heat/hearts), data-cx and data-cy (its pivot),
and on at most 3 key parts data-label="max 16 characters, correctly spelled" naming that part truthfully.
At least 12 shapes per illustration.
You also DIRECT this brand's own studio characters and objects: {props}.
Stage is 1080 wide, 1920 tall; keep subjects between y 450 and 1400 (people: y is their feet). For each beat give "cast": 0-5 of
{{"prop":name,"x":int,"y":int,"s":0.3-2.2,"x2":int,"y2":int,"s2":number,"on":"exact word from say","hit":bool}}.
It appears and starts moving on the word "on", arriving at x2,y2,s2 quickly. "hit" true = impact with sound, for at most 3 moments in the video.
Every beat needs at least one action tied to a word. Names starting "lib:" are earlier drawings: reuse them when they truly fit.
On SVG groups you may set data-on="exact word" and data-hit="1". Name each new drawing in "drawing" (3-5 words).
Use the studio parts whenever they fit the words; set "svg" to "" when they already show it, otherwise draw what is missing.
Return JSON {{"art":[{{"i":int,"cast":[],"svg":str,"drawing":str}}]}}
BEATS: {json.dumps(beats)}"""

def normalize(svg):
    """One complete <svg> document, even when the model sends bare parts, code fences or no namespace."""
    s = re.sub(r"<\?xml.*?\?>|<!DOCTYPE.*?>|```(?:svg|xml)?", "", str(svg), flags=re.S).strip()
    whole = re.match(r"<svg\b[^>]*?(?<!/)>", s)
    if whole and s.endswith("</svg>"):
        if "xmlns=" not in whole.group(): s = s.replace("<svg", '<svg xmlns="%s"' % NS, 1)
        return s
    s = re.sub(r"</?svg\b[^>]*>", "", s)
    return '<svg xmlns="%s" viewBox="0 0 1000 1000">%s</svg>' % (NS, s)

def short(label, n=22):
    """Cut a long label between words, never inside one."""
    label = " ".join(str(label).split())
    return label if len(label) <= n else (label[:n + 1].rsplit(" ", 1)[0] if " " in label[:n + 1] else label[:n])

def parts(svg, size):
    """Rasterise every top-level group on its own, cropped, so it can move independently."""
    root = ET.fromstring(normalize(svg))
    defs = [e for e in root.iter("{%s}defs" % NS)] + [e for e in root if e.tag.split("}")[-1] in ("linearGradient", "radialGradient")]
    out = []
    for g in [e for e in root if e.tag == "{%s}g" % NS]:
        one = ET.Element("{%s}svg" % NS, {"viewBox": "0 0 1000 1000", "width": str(size), "height": str(size)})
        one.extend(defs + [g])
        im = Image.open(io.BytesIO(cairosvg.svg2png(bytestring=ET.tostring(one)))).convert("RGBA")
        box = im.getbbox()
        if not box: continue
        k = size / 1000
        move = g.get("data-move") if g.get("data-move") in MOVES else "still"
        try: pivot = (float(g.get("data-cx")) * k, float(g.get("data-cy")) * k)
        except (TypeError, ValueError): pivot = ((box[0] + box[2]) / 2, (box[1] + box[3]) / 2)
        out.append({"im": im.crop(box), "box": box, "move": move, "pivot": pivot, "label": short(g.get("data-label") or ""),
                    "on": g.get("data-on"), "hit": g.get("data-hit") == "1"})
    return out

def illustrate(key, script, brand, props, lib=None, size=2040, only=None):
    """only = {beat index: what was wrong}: redraw those scenes and keep the rest. Broken scenes get two repairs."""
    lib = lib or {}
    arted = [i for i, b in enumerate(script["beats"]) if b["kind"] in ARTED]
    todo = {int(i): str(v) for i, v in only.items() if int(i) in arted} if only else {i: "" for i in arted}
    for round_ in range(3):
        if not todo: break
        for i in todo:
            for k in ("art", "cast", "svg_source", "drawing"): script["beats"][i].pop(k, None)
        view = dict(script, beats=[b if i in todo else dict(b, kind="done") for i, b in enumerate(script["beats"])])
        notes = {i: v for i, v in todo.items() if v}
        extra = ("\nThe last drawings for these beats were rejected. Fix this: " + json.dumps(notes)) if notes else ""
        for a in ask(key, prompt(view, brand, sorted(props) + sorted(lib)) + extra)["art"]:
            try:
                i = int(a["i"])
                if i not in todo: continue
                beat = script["beats"][i]
                cast = [c for c in a.get("cast") or [] if c.get("prop") in props or c.get("prop") in lib]
                for c in cast:
                    for k in ("x", "y", "s"): c[k] = float(c[k]); c[k + "2"] = float(c.get(k + "2", c[k]))
                    c["s"], c["s2"] = (min(max(c[k], .3), 2.2) for k in ("s", "s2"))
                svg = normalize(a["svg"]) if a.get("svg") else ""
                drawing = parts(svg, size) if svg else []
                if drawing: beat["svg_source"], beat["drawing"] = svg, str(a.get("drawing") or "")
                for c in [c for c in cast if c["prop"] in lib]:          # a saved drawing returns as moving parts
                    drawing = drawing or parts(lib[c["prop"]], size); cast.remove(c)
                if cast or len(drawing) >= 2: beat["cast"], beat["art"] = cast, drawing; todo.pop(i)
                else: todo[i] = "drawing was empty or had fewer than 2 <g> parts"
            except Exception as e:
                print("[art] beat skipped:", str(e)[:200], "| starts:", str(a.get("svg"))[:160] if isinstance(a, dict) else a)
                if isinstance(a, dict) and str(a.get("i")).isdigit() and int(a["i"]) in todo: todo[int(a["i"])] = str(e)[:200]
    made = sum(bool(script["beats"][i].get("art") or script["beats"][i].get("cast")) for i in arted)
    if made < .8 * len(arted): raise RuntimeError("only %d of %d scenes were usable" % (made, len(arted)))

def paint(canvas, art, t, dur, now, left, top):
    """Parts fly in one after another, then keep moving. Returns label anchors in canvas pixels."""
    anchors = []
    for i, p in enumerate(art):
        k = min(max((t - p.get("at", i * min(.12, dur * .05))) / .25, 0), 1); k = 1 - (1 - k) ** 3
        if k <= 0: continue
        im, (x0, y0, x1, y1) = p["im"], p["box"]
        cx, cy, dx, dy = (x0 + x1) / 2, (y0 + y1) / 2, 0.0, (1 - k) * 140
        if p["move"] == "spin":
            a = now * 40; px, py = p["pivot"]
            im = im.rotate(-a, Image.BICUBIC, expand=True)
            r = math.radians(a); ox, oy = cx - px, cy - py
            cx, cy = px + ox * math.cos(r) - oy * math.sin(r), py + ox * math.sin(r) + oy * math.cos(r)
        elif p["move"] == "pulse":
            s = 1 + .045 * math.sin(now * 5); im = im.resize((int(im.width * s), int(im.height * s)), Image.BILINEAR)
        elif p["move"] == "bob": dy += 22 * math.sin(now * 2.4 + i)
        elif p["move"] == "slide": dx = 45 * math.sin(now * 3)
        elif p["move"] == "shake": dx = 7 * math.sin(now * 41); dy += 5 * math.sin(now * 53)
        x, y = int(left + cx + dx - im.width / 2), int(top + cy + dy - im.height / 2)
        alpha = im.getchannel("A")
        if k < 1: alpha = alpha.point(lambda v: int(v * k))
        shadow = alpha.point(lambda v: v * 2 // 5)
        canvas.paste((0, 0, 0), (x + 18, y + 26), shadow)
        canvas.paste(im, (x, y), alpha)
        if p["label"] and k >= 1: anchors.append((left + cx + dx, top + cy + dy, p["label"]))
    return anchors
