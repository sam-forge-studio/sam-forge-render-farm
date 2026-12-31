#!/usr/bin/env python3
"""MECHORA: how an airbag works. Voice -> word timing -> one-world camera scenes -> captions -> 4K -> Telegram."""
import os, sys, json, math, wave, base64, hashlib, subprocess, urllib.request, urllib.error
import numpy as np
from PIL import Image, ImageDraw
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from lib import *
from scenes import *
from extra import *
from mark import Glass
from depth import solid, stage
FPS, LOOP, INTRO = 30, 0.2, 0.2          # INTRO: a breath before the first word
CFG = json.load(open(HERE + "/script.json"))
MODELS = ("gemini-3.8-flash-tts", "gemini-3.8-flash-lite-tts")      # Flash first, Flash-Lite as fallback

def find_voice(key):
    """Match a saved voice by name. Stops before any speech request if none matches."""
    found, page = [], ""
    while True:
        d = json.loads(get("https://generativelanguage.googleapis.com/v1beta/voices?type=prompted" + page, {"x-goog-api-key": key}))
        found += d.get("voices", [])
        token = d.get("next_page_token") or d.get("nextPageToken")
        if not token: break
        page = "&page_token=" + token
    for name in CFG["voice_names"]:
        hits = [v for v in found if norm(v.get("display_name", "")) == norm(name)]
        if hits:
            best = max(hits, key=lambda v: v.get("create_time") or v.get("created") or "")
            print("[voice] found", best["display_name"], best["id"]); return best["id"]
    raise SystemExit("Voice " + CFG["voice_names"][0] + " not found. Saved voices under this key: " + (", ".join(v.get("display_name", "?") for v in found) or "none"))

def usable(path):
    """True when the saved recording opens and holds real audio."""
    try:
        with wave.open(path) as w: return w.getnframes() > 10 * w.getframerate()
    except (OSError, EOFError, wave.Error): return False

def speak():
    path, tag = "out/voice_raw.wav", hashlib.sha1(json.dumps(CFG).encode()).hexdigest()
    if usable(path) and os.path.exists("out/voice_raw.hash") and open("out/voice_raw.hash").read() == tag:
        print("[voice] using the saved recording"); return path
    key = os.environ.get("GEMINI_API_KEY") or sys.exit("GEMINI_API_KEY is not set")
    content = [{"type": "text", "text": b["text"], "annotations": [{"type": "speech_metadata", "style": CFG["style_base"] + " " + b["style"]}]} for b in CFG["beats"]]
    voice_id, errors = find_voice(key), []
    for model in MODELS:
        body = json.dumps({"model": model, "input": [{"type": "user_input", "content": content}], "response_format": {"type": "audio"},
                           "generation_config": {"speech_config": [{"voice": voice_id}]}}).encode()
        try:
            d = json.loads(get("https://generativelanguage.googleapis.com/v1beta/interactions", {"x-goog-api-key": key, "Content-Type": "application/json"}, body))
            data = base64.b64decode([c["data"] for s in d["steps"] if s.get("type") == "model_output" for c in s.get("content", []) if c.get("type") == "audio"][-1])
        except urllib.error.HTTPError as e:
            errors.append("%s: %s %s" % (model, e.code, e.read()[:300])); continue
        except (KeyError, IndexError, SystemExit) as e:
            errors.append("%s: %s" % (model, e)); continue
        if data[:4] == b"RIFF": open(path, "wb").write(data)
        else:
            with wave.open(path, "wb") as w:
                w.setnchannels(1); w.setsampwidth(2); w.setframerate(24000); w.writeframes(data)
        open("out/voice_raw.hash", "w").write(tag)
        telegram("sendMessage", "text", "MECHORA voice made with " + model); return path
    raise SystemExit("Voice failed. " + " | ".join(errors))

# shot keys: the first words of each shot
KEYS = {"hook": "Theres an", "drive": "You are", "next": "In the", "purpose": "On purpose", "know": "But first", "pot": "And if", "tiny": "So how",
        "chip": "a weight", "signal": "A computer", "decide": "and decides", "fire": "Then fire", "gas": "gas floods", "real": "Here it",
        "slow": "Did you catch", "clever": "Now the", "vent": "leaking gas", "belt": "But can", "buckle": "So buckle", "baby": "and never", "loop": "So would"}
GAPS = {"fire": 0.7, "slow": 1.1}                        # silence cut into the voice: total freeze, and the real-speed shot
T = {}

def plan(words, times, total):
    plain, at = [norm(w) for w in words], 0
    for name, phrase in KEYS.items():
        key = [norm(w) for w in phrase.split()]
        at = next((i for i in range(at, len(plain)) if plain[i:i + len(key)] == key), None)
        if at is None: raise SystemExit("Shot phrase not in script: " + phrase)
        T[name] = 0.0 if name == "hook" else max(0.0, times[at][0] - 0.08); at += 1
    T["end"] = total

def u(now, a, b=None, dur=None):
    end = T[b] if b else T[a] + dur
    return min(max((now - T[a]) / max(end - T[a], 0.1), 0), 1)

def add_gaps(voice, words, times):
    """Adds the two silent moments to the recording and moves later word times along."""
    plain, at, cuts = [norm(w) for w in words], 0, []
    for name, phrase in KEYS.items():
        key = [norm(w) for w in phrase.split()]
        at = next(i for i in range(at, len(plain)) if plain[i:i + len(key)] == key)
        if name in GAPS: cuts.append((name, at, (times[at - 1][1] + times[at][0]) / 2))
        at += 1
    with wave.open(voice) as w: p = w.getparams(); a = np.frombuffer(w.readframes(p.nframes), np.int16)
    h = next(i for i in range(len(plain) - 1) if plain[i] == "you" and plain[i + 1] == "are")
    step = int(0.01 * p.framerate)
    lo, hi = int((times[h - 1][1] + 0.2) * p.framerate), int((times[h][0] - 0.12) * p.framerate)
    quiet = [k for k in range(lo, hi - step, step) if np.abs(a[k:k + step].astype(np.int32)).max() < 700]
    if quiet:
        keep = np.ones(len(a), bool)
        for k in quiet: keep[k:k + step] = False
        a = a[keep]; cut = len(quiet) * step / p.framerate
        times = list(times[:h]) + [(s - cut, e - cut) for s, e in times[h:]]
    parts, last, added = [np.zeros(int(INTRO * p.framerate), np.int16)], 0, INTRO
    times = [(s + INTRO, e + INTRO) for s, e in times]
    for name, i, cut_at in cuts:
        k = int(cut_at * p.framerate); parts += [a[last:k], np.zeros(int(GAPS[name] * p.framerate), np.int16)]; last = k
        T["gap_" + name] = cut_at + added; added += GAPS[name]
        times[i:] = [(s + GAPS[name], e + GAPS[name]) for s, e in times[i:]]
    with wave.open("out/voice_gaps.wav", "wb") as w: w.setparams(p); w.writeframes(np.concatenate(parts + [a[last:]]).tobytes())
    return "out/voice_gaps.wav", times

WIRE = [(379, 70), (300, 100), (65, 96)]; UP = [(10, 75), (45, 20), (14, -50)]
def along(pts, a):
    i = min(int(a * (len(pts) - 1)), len(pts) - 2); f = a * (len(pts) - 1) - i
    return (pts[i][0] + (pts[i + 1][0] - pts[i][0]) * f, pts[i][1] + (pts[i + 1][1] - pts[i][1]) * f)

def signal(now):
    """0..0.5: sensor to computer. 0.5..1: computer to inflator."""
    a = min(max((now - T["signal"]) / max(T["decide"] - T["signal"], 0.3), 0), 1)
    b = min(max((now - T["decide"]) / max(T["gap_fire"] - T["decide"] - 0.2, 0.3), 0), 1)
    return 0.5 * S(a) + 0.5 * S(b)

def xray(now):
    """One unbroken shot: into the sensor chip, then riding the signal all the way to the inflator."""
    if now < T["signal"]:
        ts = [T["tiny"], T["tiny"] + 0.9, T["chip"], T["chip"] + 0.6, T["signal"]]; ts = np.maximum.accumulate(ts)
        K = [(0, -20, 0.98), (357, 70, 3.2), (358, 70, 6), (358, 70, 15), (358, 70, 16)]
        x, y, z = (float(np.interp(now, ts, [k[i] for k in K])) for i in range(3))
    else:
        a = signal(now); p = along(WIRE, min(a * 2, 1)) if a <= 0.5 else along(UP, a * 2 - 1)
        q = S((now - T["signal"]) / 0.7)
        x, y, z = 358 + (p[0] - 358) * q, 70 + (p[1] - 70) * q, 16 + (4.4 - 16) * q
        z += 6 * S((a - 0.9) * 10)
    return (x, y, z, 0.0)

def clock(d, ms):
    text(d, (W / 2, 390), "%03d ms" % ms, 74, CYAN)
    text(d, (W / 2, 465), "APPROXIMATE TIMELINE", 40, (170, 190, 204))

def bounce(t):
    """0 -> 1 with a small overshoot, so the bag has weight"""
    t = min(max(t, 0.0), 1.0); return 1 + 2.4 * (t - 1) ** 3 + 1.4 * (t - 1) ** 2

def jolt(age, amp):
    return (amp * math.exp(-7 * age) * math.sin(age * 75), amp * 0.6 * math.exp(-7 * age) * math.cos(age * 93)) if 0 <= age < 0.8 else (0.0, 0.0)

def whiten(im, a):
    return Image.blend(im, Image.new("RGB", (W, H), (235, 244, 248)), min(a, 1.0)) if a > 0 else im

def deploy(now, bag, zoom=2.7, lean=0.3, vent=0.0, dx=0.0, dy=0.0):
    return side(now, (-55 + dx, -52 + dy, zoom, 0.0), crush=1.0, lean=lean, bag=bag, vent=vent, barrier=False)

def frame(now):
    if now not in SEEN:
        if len(SEEN) > 8: SEEN.clear()
        SEEN[now] = draw_frame(now)
    im, *rest = SEEN[now]
    return (im.copy(), *rest)

SEEN = {}
def draw_frame(now):
    """Returns the picture, its title, its timeline value and a small tag."""
    label, ms, tag = None, None, None
    if now < T["drive"]:                                             # the hook: calm driver, something ticking in the wheel
        k = S(now / T["drive"])
        im, d, c = side(now, (-62 + 12 * k, -52, 3.0 + 0.9 * k, 0.0), lean=0.0, barrier=False)
        beat = (now % 0.8) / 0.8; p = c.p(12, -52)
        for i in range(3):
            r = 40 + i * 34 + beat * 46; f = (1 - beat) * (1 - i * 0.25)
            d.ellipse((p[0] - r, p[1] - r, p[0] + r, p[1] + r), outline=(int(60 + 195 * f), int(30 + 40 * f), int(36 + 24 * f)), width=8)
        d.rounded_rectangle((60, 190, 1020, 520), 36, fill=(10, 14, 20))
        text(d, (W / 2, 260), "THERE\u2019S AN", 74); text(d, (W / 2, 355), "EXPLOSIVE", 140, (255, 82, 66)); text(d, (W / 2, 460), "IN FRONT OF YOUR FACE", 62)
        if now > T["drive"] * 0.62: text(d, (W / 2, 590), "DID YOU KNOW?", 58, CYAN, True)
    elif now < T["know"]:                                            # the wall rushes in, the hit, then into the wheel
        hit = T["next"]; start = T["drive"]; age = now - hit
        near = min(max((now - start) / max(hit - start, 0.1), 0), 1)
        dive = S((now - hit - 0.5) / 1.2); creep = S((now - hit - 1.7) / max(T["know"] - hit - 1.7, 0.1))
        out_ = S((now - start) / 0.6)                                 # pull back fast from the hook shot
        sx, sy = jolt(age, 30)
        x, y, z = -50 + 220 * out_, -52 + 62 * out_, 3.9 - 2.85 * out_
        cam = (x - 156 * dive + sx, y - 60 * dive + sy, z + 3.0 * dive + 1.1 * creep, -0.3 * (1 - dive) * S(age / 0.4))
        away = 140 * (1 - near ** 1.3)                                      # how far the wall still is
        im = stage(now, now * 700 if age < 0 else 0, 880 + (218 - cam[1]) * cam[2]); d = ImageDraw.Draw(im)
        c = Cam(d, cam[0] - away, *cam[1:]); c.im = im; floor(c, now); wall(c)
        if age < 0:                                                  # speed lines
            r = np.random.default_rng(9)
            for _ in range(34):
                lx = (r.uniform(0, 1500) - now * r.uniform(1800, 3200)) % 1500 - 200; ly = r.uniform(560, 1350); ln = r.uniform(90, 260)
                d.line((lx, ly, lx + ln, ly), fill=(70, 116, 136), width=int(r.uniform(2, 6)))
        c2 = Cam(d, *cam); c2.im = im
        car(c2, crush=0.8 * S(age / 0.2), lean=0.35 * S(age / 0.35), now=now, split=0.6 * S((now - T["purpose"]) / 0.8),
            hot=S((now - hit - 1.2) / 0.6) * (0.8 + 0.2 * math.sin(now * 14)))
        shards(d, *c.p(505, 40), age, 120)
        im = whiten(im, 0.75 * (1 - age / 0.14) if age >= 0 else 0)
        label = "ABOUT TO CRASH" if age < 0 else ("ON PURPOSE" if now >= T["purpose"] else "INSIDE THE WHEEL")
        ms = 0 if age >= 0 else None                                 # the clock appears with the crash
    elif now < T["pot"]:                                             # push in on the sensor that has to answer
        k = u(now, "know", "pot")
        im, d, c = side(now, (40 + 300 * S(k), 0 + 45 * S(k), 0.93 + 1.5 * S(k), 0), crush=S((k - 0.75) * 4))
        p = c.p(405, 70)
        for i in range(3):
            q = (now * 1.2 + i / 3) % 1; r = 30 + q * 150
            d.ellipse((p[0] - r, p[1] - r, p[0] + r, p[1] + r), outline=(int(25 + 20 * q), int(211 - 150 * q), int(240 - 170 * q)), width=6)
        label = "IS THIS CRASH REAL?"
    elif now < T["tiny"]:
        im = topdown(now, u(now, "pot", "tiny")); label = "NOT EVERY BUMP"
    elif now < T["gap_fire"] + GAPS["fire"]:                         # one X-ray shot, then a total freeze
        t = min(now, T["gap_fire"])
        cam = xray(t)
        im, d, c = side(t, cam, crush=S((t - T["tiny"] - 0.2) / 0.5), lean=0.25, wires=signal(t), barrier=False)
        if t < T["chip"]: label, ms = "CRASH SENSOR", 1
        elif t < T["signal"]: label, ms = "A TINY WEIGHT", 3
        else: label, ms = "THE DECISION", int(3 + 9 * signal(t))
        if now >= T["gap_fire"]: label = "..."
    elif now < T["real"]:
        q = now - T["gap_fire"] - GAPS["fire"]; gas = u(now, "gas", "real") if now >= T["gas"] else 0.0
        im = inflator(now, min(q / max(T["gas"] - T["fire"], 0.3), 1), gas)
        label, ms = ("FIRE", 15) if now < T["gas"] else ("GAS FLOODS IN", int(17 + 18 * gas))
    elif now < T["slow"]:
        q = now - T["gap_slow"] - 0.45; sx, sy = jolt(q, 12)
        im, d, c = deploy(now, bounce(q / 0.11) if q > 0 else 0.0, 2.7, dx=sx, dy=sy)      # true speed
        label = "REAL SPEED"
        if 0 < q < 0.12: im = whiten(im, 0.6 * (1 - q / 0.12))
    elif now < T["clever"]:                                          # hero shot, part 1: the bag unfolds
        k = u(now, "slow", "clever"); bag = 0.14 * S(k * 3) + 0.86 * bounce((k - 0.3) * 1.5)
        im, d, c = deploy(now, bag, 3.3 - 0.3 * S(k), 0.08 + 0.12 * S((k - 0.4) * 1.7))
        if bag < 0.3:
            for side_ in (-1, 1):
                o = side_ * S(k * 3) * 26
                c.poly([(-2 - 8 * S(k * 3), -52 + o), (14, -52 + o), (12, -52 + o + side_ * 24), (2, -52 + o + side_ * 24)], (232, 238, 244), TEAL, 1.5)
        shards(d, *c.p(8, -55), (k - 0.35) * 2, 36)
        label, ms, tag = "SLOW MOTION", int(45 * min(max((k - 0.05) / 0.9, 0), 1)), "REPLAY"
    elif now < T["belt"]:                                            # hero shot, part 2: sink in, vent, settle
        k = u(now, "clever", "belt"); vent = S((now - T["vent"]) / 1.2); back = S((now - T["vent"] - 1.8) / 1.5)
        lean = 0.2 + 0.22 * S(k * 3) + 0.08 * vent - 0.3 * back
        im, d, c = deploy(now, 1.0, 3.0 + 0.45 * S(k), lean, vent)
        label, ms = ("IT LETS GO" if vent > 0.5 else "THE TWIST"), int(45 + 75 * k)
        if vent > 0.5: text(d, (W / 2, 545), "VENTS RELEASE GAS", 46, ICE, True)
    elif now < T["buckle"]:
        im = split(now, u(now, "belt", "buckle")); label = "BELT + AIRBAG"
    elif now < T["baby"]:
        k = u(now, "buckle", "baby")
        im, d, c = side(now, (-90 + 30 * k, -50, 2.1 - 0.2 * S(k), 0.18 * math.sin(k * 3.14)), lean=0.0, barrier=False)
        label = "BUCKLE UP"; text(d, (W / 2, 505), "SIT BACK FROM THE WHEEL", 46, ICE, True)
    elif now < T["loop"]:
        im = baby(now, u(now, "baby", "loop")); label = "BABY ON BOARD?"
    else:                                                            # ends heading into the opening burst
        k = u(now, "loop", "end"); j = S((k - 0.6) / 0.4)
        im, d, c = side(now, (-200 + 290 * S(k) - 152 * j, 10 - 62 * j, 1.05 - 0.15 * S(k) + 2.1 * j, 0), barrier=j < 0.5)
        label = "WOULD YOU RISK IT?"
    return im, label, ms, tag

def eye(d, cx, cy, shut):
    """Simple eye. shut: 0 open .. 1 closed."""
    w, h = 92, 52
    top = lambda x, k: cy - h * k * (1 - ((x - cx) / w) ** 2)
    xs = [cx - w + i * w / 18 for i in range(37)]
    low = [(x, cy + h * (1 - ((x - cx) / w) ** 2)) for x in xs]
    lid = [(x, top(x, 1 - 2 * shut)) for x in xs]
    d.polygon([(x, top(x, 1)) for x in xs] + low[::-1], fill=(232, 168, 124))       # skin of the closed lid
    if shut < 0.98:
        r = 30
        d.polygon(lid + low[::-1], fill=(240, 244, 248))
        ball = Image.new("L", d._image.size, 0); ImageDraw.Draw(ball).polygon(lid + low[::-1], fill=255)
        iris = d._image.copy(); e = ImageDraw.Draw(iris)
        e.ellipse((cx - r, cy - r, cx + r, cy + r), fill=CYAN); e.ellipse((cx - 14, cy - 14, cx + 14, cy + 14), fill=INK)
        e.ellipse((cx + 5, cy - 14, cx + 15, cy - 4), fill="white")
        d._image.paste(iris, (0, 0), ball)
    d.line(low, fill=(214, 224, 236), width=6, joint="curve")
    d.line(lid, fill="white", width=9, joint="curve")

def blink_bar(d, ms):
    """The crash clock against a human blink: the bag is full while the eye has barely moved."""
    x0, x1, y = 340, 980, 1283
    X = lambda t: x0 + (x1 - x0) * t / 400
    d.rounded_rectangle((60, 1185, 1020, 1385), 34, fill=(14, 20, 28))
    eye(d, 195, 1262, min(ms / 150, 1.0))
    d.text((195, 1350), "YOUR BLINK", font=font(28), fill=(196, 210, 226), anchor="mm")
    d.rounded_rectangle((x0, y, x1, y + 22), 11, fill=(44, 58, 76))
    d.rounded_rectangle((X(100), y, X(400), y + 22), 11, fill=(96, 108, 134))
    d.rounded_rectangle((x0, y, max(X(ms), x0 + 22), y + 22), 11, fill=CYAN)
    d.line((X(45), y - 14, X(45), y + 36), fill="white", width=4)
    full = ms >= 45
    d.text((x0, y - 42), "BAG FULL \u2248 45 ms", font=font(38 if full else 30), fill=CYAN if full else "white", anchor="lm")
    d.text((x1, y + 62), "A BLINK: ABOUT 100\u2013400 ms", font=font(30), fill=(196, 210, 226), anchor="rm")

def progress(d, now):
    if not T["tiny"] <= now < T["belt"]: return
    starts = [T["tiny"], T["signal"], T["gap_fire"] + GAPS["fire"], T["clever"], T["belt"]]
    for i, name in enumerate(("SENSE", "DECIDE", "FIRE", "CUSHION")):
        x = 90 + i * 228; k = min(max((now - starts[i]) / (starts[i + 1] - starts[i]), 0), 1)
        d.rounded_rectangle((x, 150, x + 210, 164), 7, fill=(50, 64, 80))
        if k > 0: d.rounded_rectangle((x, 150, x + max(14, 210 * k), 164), 7, fill=CYAN)
        text_col = CYAN if k > 0 else (120, 138, 156)
        d.text((x + 105, 190), name, font=font(30), fill=text_col, anchor="mm", stroke_width=3, stroke_fill=INK)

SHADE = None
def picture(now):
    """Scene and glow only, so cross-fades never double the titles."""
    im = frame(now)[0]
    if 0 <= now - T["next"] < 0.4 or 0 <= now - T["gap_slow"] - 0.45 < 0.15:          # motion blur on the impacts
        im = Image.blend(im, frame(now - 0.022)[0], 0.4)
    return glow(im)

def overlay(im, now):
    """Caption band, progress bar, one title, clock and blink bar."""
    global SHADE
    if SHADE is None:
        y = np.arange(H); a = np.clip(1 - np.abs(y - 1475) / 130, 0, 1) * 1.6
        SHADE = Image.fromarray((np.clip(a, 0, 0.8) * 255).astype(np.uint8)[:, None].repeat(W, 1))
    _, label, ms, tag = frame(now)
    im.paste(INK, (0, 0), SHADE)
    d = ImageDraw.Draw(im); progress(d, now)
    if label:
        text(d, (W / 2, 270), label, 84)
        d.rounded_rectangle((W / 2 - 90, 330, W / 2 + 90, 338), 4, fill=CYAN)
    if ms is not None: clock(d, ms)
    if tag: text(d, (W / 2, 520), tag, 34, (190, 206, 222))
    if ms is not None and T["slow"] <= now < T["belt"]: blink_bar(d, ms)
    return im

def final(now, total):
    frozen = T["gap_fire"] <= now < T["gap_fire"] + GAPS["fire"]
    at = T["gap_fire"] + 0.001 if frozen else now
    im = picture(at)
    for name in ("drive", "know", "pot", "tiny", "real", "slow", "clever", "belt", "buckle", "baby", "loop"):
        t = (now - T[name]) / 0.25
        if 0 <= t < 1:
            old = picture(T[name] - 0.02); z = 1 + 0.2 * S(t)
            old = old.resize((W, H), Image.BILINEAR, box=(W / 2 - W / 2 / z, H / 2 - H / 2 / z, W / 2 + W / 2 / z, H / 2 + H / 2 / z))
            im = Image.blend(old, im, S(t))
    im = overlay(im, at)
    tail = (now - (total - LOOP)) / (LOOP - 1 / FPS)
    if tail > 0: im = Image.blend(im, overlay(picture(0.0), 0.0), S(tail))         # ends exactly on the first frame
    return im

def ass_colour(rgb): return "&H%02X%02X%02X&" % (rgb[2], rgb[1], rgb[0])

def captions(words, times):
    """One size, one position, solid cyan on the spoken word."""
    head = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 2

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,Montserrat Black,88,&H00FFFFFF,&H00FFFFFF,&H00100B08,&H80000000,0,0,0,0,100,100,0,0,1,8,4,2,40,40,420,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    weak = {"a", "the", "of", "to", "in", "it", "as", "and", "is", "your", "so", "not", "an", "from"}
    groups, g = [], []
    for i, w in enumerate(words):
        g.append(i)
        size = sum(len(words[k]) + 1 for k in g)
        if w[-1] in ".?," or len(g) >= 3 or (size >= 11 and norm(w) not in weak): groups.append(g); g = []
    if g: groups.append(g)
    out, last = [], 0.0
    for gi, g in enumerate(groups):
        if times[g[0]][0] < T.get("drive", 0): continue          # the hook card already shows these words
        stop = times[g[-1]][1] + 0.12
        if gi + 1 < len(groups): stop = min(stop, times[groups[gi + 1][0]][0])
        for n, i in enumerate(g):
            a = max(times[i][0], last)
            b = max(times[g[n + 1]][0] if n + 1 < len(g) else stop, a + 0.04); last = b
            txt = " ".join(("{\\c%s}%s{\\c&HFFFFFF&}" % (ass_colour(CYAN), words[k].upper().strip(".,"))) if k == i else words[k].upper().strip(".,") for k in g)
            out.append("Dialogue: 0,%s,%s,Cap,,0,0,0,,{\\an5\\pos(540,1475)}%s" % (stamp(a), stamp(b), txt))
    open("out/captions.ass", "w").write(head + "\n".join(out) + "\n")

def music(total):
    """Original track: tense pulse, build, silence, drop, warm finish, back to the pulse. Wraps round for the loop."""
    n = int(total * SR); r = np.random.default_rng(11); out = np.zeros(n); beat = 60 / 100
    def tm(d): return np.arange(int(d * SR)) / SR
    def add(at, x): np.add.at(out, (int(at * SR) + np.arange(len(x))) % n, x)
    def hz(m): return 440 * 2 ** ((m - 69) / 12)
    def pad(a, b, notes, amp):
        d = b - a + 0.5; t = tm(d); env = np.minimum(1, t / 0.5) * np.minimum(1, (d - t) / 0.5)
        add(a, sum(np.sin(2 * np.pi * hz(m) * t) + 0.5 * np.sin(2 * np.pi * hz(m) * 1.004 * t) + 0.15 * np.sin(4 * np.pi * hz(m) * t) for m in notes) * env * amp)
    def pluck(at, m, amp, decay=9):
        t = tm(0.45); add(at, (np.sin(2 * np.pi * hz(m) * t) + 0.35 * np.sin(4 * np.pi * hz(m) * t)) * np.exp(-decay * t) * np.minimum(1, t / 0.004) * amp)
    def kick(at, amp):
        t = tm(0.35); add(at, np.sin(2 * np.pi * (48 * t + 3.2 * (1 - np.exp(-30 * t)))) * np.exp(-11 * t) * amp)
    def hat(at, amp):
        t = tm(0.07); add(at, np.diff(r.standard_normal(len(t) + 1)) * np.exp(-70 * t) * amp)
    build, drop, warm, safe = T["tiny"], T["gap_fire"] + GAPS["fire"], T["clever"], T["belt"]
    def every(a, b, step): return np.arange(a, b - 0.05, step)
    pad(0, build, (45, 52, 60), 0.035)                                   # A minor pulse
    for i, a in enumerate(every(0, build, beat / 2)): pluck(a, (45, 45, 57, 45)[i % 4], 0.16)
    for a in every(0, build, beat * 2): kick(a, 0.35)
    pad(build, T["gap_fire"], (41, 48, 57), 0.04)                        # build: rising line, faster hats
    span = max(T["gap_fire"] - build, 1)
    for i, a in enumerate(every(build, T["gap_fire"], beat / 4)):
        k = (a - build) / span
        pluck(a, (57, 60, 64, 69)[i % 4] + (12 if k > 0.75 else 0), 0.05 + 0.09 * k, 16); hat(a, 0.02 + 0.06 * k)
    for a in every(build, T["gap_fire"], beat): kick(a, 0.4)
    pad(drop, warm, (33, 45, 52, 57), 0.05)                              # drop
    for i, a in enumerate(every(drop, warm, beat / 2)):
        hat(a, 0.07); pluck(a, (33, 33, 45, 36)[i % 4], 0.3, 7)
        if i % 2 == 0: kick(a, 0.65)
    pad(warm, (warm + safe) / 2, (48, 55, 64), 0.05); pad((warm + safe) / 2, safe, (41, 53, 57), 0.05)   # warm C and F
    for i, a in enumerate(every(warm, safe, beat / 2)): pluck(a, (72, 76, 79, 76)[i % 4], 0.07, 6)
    pad(safe, total, (45, 52, 60), 0.04)                                 # back to the opening pulse
    for i, a in enumerate(every(safe, total, beat / 2)): pluck(a, (45, 45, 57, 45)[i % 4], 0.13)
    for a in every(safe, total, beat * 2): kick(a, 0.3)
    return out

def sound(voice, total):
    n = int(total * SR); r = np.random.default_rng(7); out = music(total)
    def tm(d): return np.arange(int(d * SR)) / SR
    def add(at, x): np.add.at(out, (int(max(at, 0) * SR) + np.arange(len(x))) % n, x)
    def noise(d, k): return np.convolve(r.standard_normal(int(d * SR)), np.ones(k) / k, "same") * math.sqrt(k)
    def env(x, a, b):
        t = np.arange(len(x)) / SR; return x * np.minimum(1, t / a) * np.minimum(1, t[::-1] / b)
    def hit(f, d, amp):
        t = tm(d); return (np.sin(2 * np.pi * f * t * (1 - 0.2 * t / d)) * np.exp(-3 * t) + noise(d, 90) * np.exp(-10 * t) * 0.5) * np.minimum(1, t / 0.003) * amp
    for name in ("drive", "know", "pot", "tiny", "slow", "clever", "belt", "buckle", "baby", "loop"):
        add(T[name] - 0.15, env(noise(0.4, 10), 0.18, 0.18) * 0.08)
    add(T["next"], hit(48, 1.4, 0.7)); add(T["next"], env(noise(0.9, 2), 0.003, 0.8) * 0.18)            # impact and glass
    drop = T["gap_fire"] + GAPS["fire"]
    add(drop, hit(38, 2.2, 0.95)); add(drop, env(noise(0.6, 4), 0.004, 0.5) * 0.3)                       # fire
    boom = T["gap_slow"] + 0.45
    add(boom, hit(60, 0.5, 0.9)); add(boom, env(noise(0.25, 2), 0.002, 0.2) * 0.45)                      # real speed: one crack
    add(T["slow"] + 0.6, hit(32, 2.4, 0.6))
    add(T["vent"], env(noise(2.4, 3), 0.25, 1.4) * 0.11)
    for at_ in np.arange(0.0, T["drive"] - 0.3, 0.8):                                                     # heartbeat under the hook
        add(at_, hit(52, 0.35, 0.55)); add(at_ + 0.22, hit(46, 0.3, 0.35))
    rush = noise(max(T["next"] - T["drive"], 0.5), 14); add(T["drive"], rush * np.linspace(0, 1, len(rush)) ** 2 * 0.22)   # wall rushing in
    for a in (drop + 0.15, boom + 0.12):                                                                    # ringing ears
        q = tm(1.6); add(a, np.sin(2 * np.pi * 3100 * q) * np.exp(-2.4 * q) * np.minimum(1, q / 0.1) * 0.035)
    q = tm(0.02); tick = np.sin(2 * np.pi * 2200 * q) * np.exp(-260 * q) * 0.12
    for a, b in ((T["signal"], T["gap_fire"] - 0.1), (T["slow"] + 0.4, T["belt"] - 0.3)):                 # clock ticks
        for at_ in np.arange(a, b, 0.3): add(at_, tick)
    x = np.arange(n) / SR
    for a, b in ((T["next"] - 0.32, T["next"] - 0.01), (T["gap_fire"], drop - 0.02), (T["gap_slow"], boom - 0.01)):                            # total silence
        out *= np.interp(x, [0, a - 0.06, a, b, b + 0.01, total], [1, 1, 0, 0, 1, 1])
    np.repeat((np.tanh(out * 0.9) * 30000).astype(np.int16), 2).tofile("out/fx.raw")
    run("ffmpeg", "-v", "error", "-y", "-i", voice, "-f", "s16le", "-ar", str(SR), "-ac", "2", "-i", "out/fx.raw", "-filter_complex",
        "[0:a]acompressor=threshold=0.09:ratio=3:attack=8:release=160,loudnorm=I=-14:TP=-2:LRA=7,aresample=48000,apad,aformat=channel_layouts=stereo,asplit[v][key];[1:a]apad,volume=-10dB,equalizer=f=2200:t=q:w=0.8:g=-4[m];"
        "[m][key]sidechaincompress=threshold=0.04:ratio=3:attack=30:release=350[d];[v][d]amix=inputs=2:duration=longest:normalize=0,loudnorm=I=-14:TP=-2:LRA=11,aresample=48000,alimiter=limit=0.8:level=false[a]",
        "-map", "[a]", "-t", "%.3f" % total, "-c:a", "aac", "-b:a", "192k", "out/mix.m4a")

CREDITS = """PASTE INTO THE VIDEO DESCRIPTION:
All visuals and music are original. Narration uses a synthetic voice (turn on the AI-content label).
Simplified diagram; timings are approximate and vary by car and crash.
Sources: NHTSA (nhtsa.gov/airbags), IIHS (iihs.org/topics/airbags).
Airbags supplement seat belts. Never put a rear-facing child seat in front of an active airbag. Children under 13 should ride in the back seat.

TITLE IDEAS:
1. Your airbag has less than a blink
2. What happens inside your car during a crash
"""

def stills():
    """No voice, no API: pretend timings at 160 wpm, one test picture per shot."""
    os.makedirs("out", exist_ok=True)
    words = " ".join(b["text"] for b in CFG["beats"]).split()
    step = 60 / 160; times = [(i * step, i * step + step * 0.8) for i in range(len(words))]
    with wave.open("out/silent.wav", "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(bytes(2 * int(len(words) * step * SR)))
    voice, times = add_gaps("out/silent.wav", words, times); total = round((duration(voice) + 0.05) * FPS) / FPS
    plan(words, times, total); captions(words, times); sound(voice, total)
    names = list(KEYS); mark = Glass(HERE + "/emblem_white.png"); shots = []
    for i, name in enumerate(names):
        end = T[names[i + 1]] if i + 1 < len(names) else total
        now = T[name] + (end - T[name]) * 0.7
        im = mark.draw(final(now, total), now); im.save("out/still_%02d_%s.jpg" % (i, name), quality=90); shots.append(im.resize((270, 480)))
    sheet = Image.new("RGB", (270 * 5, 480 * ((len(shots) + 4) // 5)))
    for i, im in enumerate(shots): sheet.paste(im, (270 * (i % 5), 480 * (i // 5)))
    sheet.save("out/stills.jpg", quality=90)
    telegram("sendDocument", "document", "out/stills.jpg", "MECHORA v11 test stills")
    print("[stills] total about %.1f s" % total)

def main():
    os.makedirs("out", exist_ok=True)
    words = " ".join(b["text"] for b in CFG["beats"]).split()
    voice = pace(speak(), len(words)); length = duration(voice)
    times = align(words, heard_words(voice), length)
    voice, times = add_gaps(voice, words, times); length = duration(voice)
    total = round((length + 0.05) * FPS) / FPS
    if length - times[-1][1] > 2.0 or not 61 <= total <= 100: raise SystemExit("Timing wrong: %.1f s" % total)
    plan(words, times, total); captions(words, times); sound(voice, total)
    open("out/CREDITS.txt", "w").write(CREDITS)
    thumb = side(0, (-60, -55, 3.0, 0.0), crush=1.0, lean=0.34, bag=1.0, barrier=False)[0]; d = ImageDraw.Draw(thumb)
    d.rectangle((0, 180, W, 760), fill=INK)
    text(d, (W / 2, 370), "LESS THAN", 140); text(d, (W / 2, 560), "A BLINK", 170, CYAN)
    mark = Glass(HERE + "/emblem_white.png")
    mark.draw(thumb, 1.0).save("out/thumbnail.jpg", quality=92)
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "%dx%d" % (W, H), "-r", str(FPS), "-i", "-", "-i", "out/mix.m4a",
        "-vf", "eq=contrast=1.07:saturation=1.08,vignette=PI/5,scale=2160:3840:flags=lanczos,unsharp=5:5:0.5,ass=out/captions.ass:fontsdir=fonts,format=yuv420p",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-maxrate", "24M", "-bufsize", "48M", "-c:a", "copy", "-movflags", "+faststart", "out/full_4k.mp4"], stdin=subprocess.PIPE)
    for f in range(int(round(total * FPS))):
        enc.stdin.write(mark.draw(final(f / FPS, total), f / FPS).tobytes())
        if f % 300 == 0: print("[render]", f, flush=True)
    enc.stdin.close()
    if enc.wait(): raise SystemExit("ffmpeg failed")
    run("ffmpeg", "-v", "error", "-y", "-i", "out/full_4k.mp4", "-vf", "scale=540:960", "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-c:a", "copy", "-movflags", "+faststart", "out/preview.mp4")
    telegram("sendMessage", "text", "MECHORA airbag ready: %.0f seconds. 4K file is in the Actions artifact." % total)
    telegram("sendVideo", "video", "out/preview.mp4", "Preview")
    telegram("sendDocument", "document", "out/thumbnail.jpg", "Thumbnail")
    telegram("sendDocument", "document", "out/CREDITS.txt", "Description credits")

if __name__ == "__main__":
    try: stills() if "--stills" in sys.argv else main()
    except BaseException as e:
        telegram("sendMessage", "text", "Airbag render failed: %s %s" % (type(e).__name__, str(e)[:600])); raise
