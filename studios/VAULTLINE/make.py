#!/usr/bin/env python3
"""VAULTLINE: the car and the debt. Voice -> word timing -> cinematic shots -> captions -> 4K -> Telegram."""
import os, sys, json, math, wave, base64, hashlib, subprocess, urllib.request, urllib.error, re, multiprocessing
import numpy as np
from PIL import Image, ImageDraw
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from lib import *
from art import *
from scenes import *
from mark import Glass
FPS, LOOP, INTRO = 30, 0.45, 0.35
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
    raise SystemExit("Voice VAULTLINE A not found. Saved voices under this key: " + (", ".join(v.get("display_name", "?") for v in found) or "none"))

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
        telegram("sendMessage", "text", "VAULTLINE voice made with " + model); return path
    raise SystemExit("Voice failed. " + " | ".join(errors))

# shot keys: the first words of each shot
KEYS = {"hook": "They showed", "dream": "Black paint", "perfect": "For one", "offer": "Then the", "guess": "Here is", "example": "Watch it",
        "down": "You put", "pay": "Then you", "math": "Do the", "total": "Twenty six", "price": "For a car", "interest": "That extra",
        "worth": "And while", "under": "Early on", "follow": "Sell it", "sign": "So before", "multiply": "Multiply the",
        "deposit": "Add your", "compare": "Then compare", "motive": "Wanting nice", "honest": "This wont", "loop": "Because the"}
GAPS = {"example": 1.3, "math": 0.45, "total": 0.8}                  # silences cut into the voice before the big moments
ORDER = list(KEYS)
T = {}

def find(plain, phrase, at):
    key = [norm(w) for w in phrase.split()]
    hit = next((i for i in range(at, len(plain)) if plain[i:i + len(key)] == key), None)
    if hit is None: raise SystemExit("Shot phrase not in script: " + phrase)
    return hit

def plan(words, times, total):
    plain, at = [norm(w) for w in words], 0
    for name, phrase in KEYS.items():
        at = find(plain, phrase, at)
        T[name] = 0.0 if name == "hook" else max(0.0, times[at][0] - 0.08); at += 1
    T["end"] = total

def add_gaps(voice, words, times):
    plain, at, cuts = [norm(w) for w in words], 0, []
    for name, phrase in KEYS.items():
        at = find(plain, phrase, at)
        if name in GAPS: cuts.append((name, at, (times[at - 1][1] + times[at][0]) / 2))
        at += 1
    with wave.open(voice) as w: p = w.getparams(); a = np.frombuffer(w.readframes(p.nframes), np.int16)
    parts, last, added = [np.zeros(int(INTRO * p.framerate), np.int16)], 0, INTRO
    times = [(s + INTRO, e + INTRO) for s, e in times]
    for name, i, cut_at in cuts:
        k = int(cut_at * p.framerate); parts += [a[last:k], np.zeros(int(GAPS[name] * p.framerate), np.int16)]; last = k
        T["gap_" + name] = cut_at + added; added += GAPS[name]
        times[i:] = [(s + GAPS[name], e + GAPS[name]) for s, e in times[i:]]
    with wave.open("out/voice_gaps.wav", "wb") as w: w.setparams(p); w.writeframes(np.concatenate(parts + [a[last:]]).tobytes())
    return "out/voice_gaps.wav", times

# which shot covers which keys
SHOTS = ("hook", "dream", "perfect", "offer", "guess", "example", "math", "total", "worth", "follow", "sign", "motive", "loop")

def shot_of(now):
    name = [s for s in SHOTS if T[s] <= now + 1e-6]
    return name[-1] if name else "hook"

def end_of(name):
    i = SHOTS.index(name); return T[SHOTS[i + 1]] if i + 1 < len(SHOTS) else T["end"]

def since(now, name, dur): return min(max((now - T[name]) / dur, 0), 1)

def picture(now, name):
    k = min(max((now - T[name]) / max(end_of(name) - T[name], 0.1), 0), 1)
    if name == "hook": return hook(now, k)
    if name == "dream": return dream(now, k)
    if name == "perfect": return perfect(now, k)
    if name == "offer": return offer(now, k)
    if name == "guess": return guess(now, k)
    if name == "example":
        filled = min(max((now - T["pay"] - 0.6) / max(T["math"] - T["pay"] - 1.0, 0.5), 0), 1) ** 1.6
        return months(now, k, since(now, "down", 1.0), filled)
    if name == "math": return question(now, k)
    if name == "total": return total_(now, k, now - T["total"], since(now, "price", 2.0) if now >= T["price"] else 0, since(now, "interest", 1.0))
    if name == "worth": return worth(now, min((now - T["worth"]) / max(T["follow"] - T["worth"] - 0.8, 0.5), 1), since(now, "under", 1.0))
    if name == "follow": return follow(now, k)
    if name == "sign":
        step = 0.0
        for at, v in (("multiply", 1), ("deposit", 2), ("compare", 4)):
            if now >= T[at]: step = v - 1 + since(now, at, 0.9) if v < 4 else 2 + 2 * since(now, at, 1.4)
        return formula(now, k, step)
    if name == "motive": return motive(now, k, now >= T["honest"])
    return loop(now, k)

def paid(now):
    if now < T["pay"]: return 2000 if now >= T["down"] else 0
    if now >= T["math"]: return 26000
    return 2000 + 400 * int(round(60 * min(max((now - T["pay"] - 0.6) / max(T["math"] - T["pay"] - 1.0, 0.5), 0), 1) ** 1.6))

def hud(im, now):
    d = D(im)
    d.rounded_rectangle((60, 70, 390, 140), 35, fill=INK, outline=BRAND, width=5)
    text(d, (225, 105), "VAULTLINE", 36)
    if T["example"] <= now < T["math"] and paid(now):                  # the money meter, hidden before the reveal
        d.rounded_rectangle((590, 70, 1020, 140), 35, fill=BRAND)
        text(d, (805, 105), "PAID ${:,}".format(paid(now)), 34)
    return im

def frame(now):
    return hud(picture(now, shot_of(now)), now)

def final(now, total):
    name = shot_of(now); im = picture(now, name)
    i = SHOTS.index(name); q = (now - T[name]) / 0.36
    if i and q < 1 and name != "total":                                   # fly through: push into the old shot, emerge into the new
        if q < 0.5:
            u = S(q * 2); im = zoom(picture(T[name] - 0.001, SHOTS[i - 1]), 1 + 0.9 * u); fade = 1 - u
        else:
            u = S(q * 2 - 1); im = zoom(im, 1.35 - 0.35 * u); fade = u
        im = im.point(lambda v: int(v * (0.15 + 0.85 * fade)))
    if 0 <= now - T["total"] < 0.16:                                       # the number lands: one flash
        im = Image.blend(im, Image.new("RGB", im.size, (255, 236, 200)), 0.8 * (1 - (now - T["total"]) / 0.16))
    if T["gap_total"] <= now < T["total"]:                                 # hold in the dark
        im = im.point(lambda v: int(v * 0.3))
    hud(im, now)
    tail = (now - (total - LOOP)) / (LOOP - 1 / FPS)
    if tail > 0: im = Image.blend(im, frame(0.0), S(tail))                 # ends exactly on the first frame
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
        if g and font(88).getlength(" ".join(words[k].upper().strip(".,?") for k in g + [i])) > 940: groups.append(g); g = []
        g.append(i)
        size = sum(len(words[k]) + 1 for k in g)
        if w[-1] in ".?," or len(g) >= 3 or (size >= 11 and norm(w) not in weak): groups.append(g); g = []
    if g: groups.append(g)
    out, last, spans = [], 0.0, []
    for gi, g in enumerate(groups):
        if times[g[0]][0] < T.get("dream", 0): continue          # the hook card already shows these words
        stop = times[g[-1]][1] + 0.12
        if gi + 1 < len(groups): stop = min(stop, times[groups[gi + 1][0]][0])
        for n, i in enumerate(g):
            a = max(times[i][0], last)
            b = max(times[g[n + 1]][0] if n + 1 < len(g) else stop, a + 0.04); last = b; spans.append((a, b))
            txt = " ".join(("{\\c%s}%s{\\c&HFFFFFF&}" % (ass_colour((38, 190, 132)), words[k].upper().strip(".,?"))) if k == i else words[k].upper().strip(".,?") for k in g)
            out.append("Dialogue: 0,%s,%s,Cap,,0,0,0,,{\\an5\\pos(540,1475)}%s" % (stamp(a), stamp(b), txt))
    open("out/captions.ass", "w").write(head + "\n".join(out) + "\n")
    return max(font(88).getlength(" ".join(words[k].upper().strip(".,?") for k in g)) for g in groups), spans


def sound(voice, total):
    """Original score: low strings, heartbeat, silence, one huge hit, warm finish."""
    n = int(total * SR); r = np.random.default_rng(7); out = np.zeros(n)
    def tm(d): return np.arange(int(d * SR)) / SR
    def add(at, x): np.add.at(out, (int(max(at, 0) * SR) + np.arange(len(x))) % n, x)
    def hz(m): return 440 * 2 ** ((m - 69) / 12)
    def noise(d, k): return np.convolve(r.standard_normal(int(d * SR)), np.ones(k) / k, "same") * math.sqrt(k)
    def env(x, a, b):
        t = np.arange(len(x)) / SR; return x * np.minimum(1, t / a) * np.minimum(1, t[::-1] / b)
    def pad(a, b, notes, amp):
        d = max(b - a, 0.5) + 0.8; t = tm(d)
        add(a, env(sum(np.sin(2 * np.pi * hz(m) * t) + 0.6 * np.sin(2 * np.pi * hz(m) * 1.005 * t) + 0.2 * np.sin(4 * np.pi * hz(m) * 0.998 * t) for m in notes), 0.9, 0.9) * amp)
    def bell(at, m, amp):
        t = tm(1.4); add(at, (np.sin(2 * np.pi * hz(m) * t) + 0.3 * np.sin(2 * np.pi * hz(m) * 2.01 * t)) * np.exp(-3.2 * t) * np.minimum(1, t / 0.006) * amp)
    def hit(f, d, amp):
        t = tm(d); return (np.sin(2 * np.pi * f * t * (1 - 0.2 * t / d)) * np.exp(-3 * t) + noise(d, 90) * np.exp(-10 * t) * 0.5) * np.minimum(1, t / 0.003) * amp
    pad(0, T["dream"], (38, 45, 50), 0.045); pad(T["dream"], T["offer"], (43, 50, 59, 62), 0.035)
    pad(T["offer"], T["math"], (38, 45, 53), 0.035); pad(T["worth"], T["sign"], (34, 41, 50, 53), 0.04)
    pad(T["sign"], T["motive"], (41, 48, 57, 60), 0.032); pad(T["motive"], T["loop"], (36, 48, 55, 64), 0.04)
    pad(T["loop"], total, (38, 45, 50), 0.045); pad(T["total"], T["worth"], (26, 38, 45), 0.05)
    for i, at in enumerate(np.arange(T["dream"], T["offer"], 0.6)): bell(at, (74, 78, 81, 85)[i % 4], 0.05)
    for i, at in enumerate(np.arange(T["motive"], T["loop"], 0.75)): bell(at, (72, 76, 79, 84)[i % 4], 0.055)
    for a, b in ((0, T["dream"]), (T["math"], T["gap_total"] - 0.1), (T["follow"], T["sign"])):       # heartbeat
        for at in np.arange(a, b - 0.3, 0.85): add(at, hit(52, 0.35, 0.5)); add(at + 0.22, hit(45, 0.3, 0.32))
    t = tm(1.8); add(0.1, env(np.sin(2 * np.pi * np.cumsum(48 + 40 * np.sin(np.pi * t / 3.6)) / SR) + noise(1.8, 60) * 0.5, 0.5, 0.8) * 0.16)   # engine in the dark
    for name in SHOTS[1:]:
        if name != "total": add(T[name] - 0.2, env(noise(0.5, 14), 0.22, 0.22) * 0.09)
    span = max(T["math"] - T["pay"] - 1.0, 0.5)
    q = tm(0.03); tick = np.sin(2 * np.pi * 1900 * q) * np.exp(-180 * q) * 0.16
    for i in range(60): add(T["pay"] + 0.6 + span * (i / 60) ** (1 / 1.6), tick)                                        # one tick per payment
    add(T["total"], hit(36, 2.6, 1.0)); add(T["total"], env(noise(0.7, 4), 0.004, 0.6) * 0.3)
    add(T["price"] + 0.6, hit(60, 0.6, 0.5)); add(T["follow"] + 0.3, hit(40, 1.6, 0.55))
    rise = noise(max(end_of("math") - T["math"], 0.5), 10); add(T["math"], rise * np.linspace(0, 1, len(rise)) ** 2 * 0.14)
    def click(at, f, k, amp, d=0.25):
        t = tm(d); add(at, (np.sin(2 * np.pi * f * t) * 0.6 + noise(d, 4) * 0.4) * np.exp(-k * t) * np.minimum(1, t / 0.002) * amp)
    add(T["dream"] + 0.05, hit(85, 0.4, 0.55)); click(T["dream"] + 0.06, 220, 30, 0.2)            # door thunk
    t = tm(1.6); revs = 42 + 55 * np.exp(-((t - 0.45) / 0.25) ** 2)                               # engine start
    ph = 2 * np.pi * np.cumsum(revs) / SR
    add(T["dream"] + 0.6, env(np.sin(ph) + 0.5 * np.sin(2 * ph) + 0.25 * np.sin(3 * ph) + noise(1.6, 40) * 0.3, 0.08, 0.6) * 0.14)
    stop = T["gap_total"] - 0.1
    for at in np.arange(T["math"] + (end_of("math") - T["math"]) * 0.25, stop - 0.2, 0.19):       # pen scratch
        add(at, env(np.diff(noise(0.17, 2), prepend=0), 0.03, 0.06) * 0.11)
    for i, f in enumerate((1900, 2500, 1650, 2200)): click(T["follow"] + 0.25 + i * 0.14, f, 24, 0.17, 0.3)   # chain
    for key in ("multiply", "deposit", "compare"):                                                # calculator taps
        click(T[key] + 0.15, 1200, 70, 0.22); click(T[key] + 0.32, 1500, 70, 0.18)
    walk = T["motive"] + (T["loop"] - T["motive"]) * 0.62
    for at in np.arange(walk, T["loop"] - 0.2, 0.4): click(at, 110, 28, 0.2)                      # footsteps
    for i in range(3): bell(T["guess"] + 0.2 + i * 0.3, (76, 79, 83)[i], 0.09)
    for i in range(3): bell(T["gap_example"] + i * 0.4, 88, 0.07)
    x = np.arange(n) / SR
    for a, b in ((T["gap_total"] - 0.05, T["total"] - 0.01),):
        out *= np.interp(x, [0, a - 0.08, a, b, b + 0.01, total], [1, 1, 0, 0, 1, 1])
    np.repeat((np.tanh(out * 0.9) * 30000).astype(np.int16), 2).tofile("out/fx.raw")
    run("ffmpeg", "-v", "error", "-y", "-i", voice, "-f", "s16le", "-ar", str(SR), "-ac", "2", "-i", "out/fx.raw", "-filter_complex",
        "[0:a]acompressor=threshold=0.09:ratio=3:attack=8:release=160,loudnorm=I=-14:TP=-2:LRA=7,aresample=48000,apad,aformat=channel_layouts=stereo,asplit[v][key];[1:a]apad,volume=-10dB,equalizer=f=2200:t=q:w=0.8:g=-4[m];"
        "[m][key]sidechaincompress=threshold=0.04:ratio=3:attack=30:release=350[d];[v][d]amix=inputs=2:duration=longest:normalize=0,loudnorm=I=-14:TP=-2:LRA=11,aresample=48000,alimiter=limit=0.8:level=false[a]",
        "-map", "[a]", "-t", "%.3f" % total, "-c:a", "aac", "-b:a", "192k", "out/mix.m4a")

CREDITS = """PASTE INTO THE VIDEO DESCRIPTION:
All visuals and music are original. Narration uses a synthetic voice (turn on the AI-content label).
The loan is a made-up example: $2,000 down plus $400 x 60 months on a $20,000 price (roughly 12% APR). Real rates and fees vary.
The value chart is an illustration, not data. General education, not financial advice.
Source: Consumer Financial Protection Bureau, consumerfinance.gov/consumer-tools/auto-loans

TITLE IDEAS:
1. They showed you the car, not the debt
2. The $400 a month that isn't small
"""

def thumbnail(mark):
    im = stage(0.0); car(im, 540, 1420, 1040)
    im = light(im, [(960, 1215), (1300, 1000), (1300, 1420)], (255, 214, 130), 0.8, 40); d = D(im)
    text(d, (W / 2, 420), "THE CAR", 150); text(d, (W / 2, 620), "OR THE DEBT?", 150, GOLD)
    text(d, (W / 2, 820), "$400 A MONTH", 90, RED)
    return mark.draw(im, 1.0)

def render_part(job):
    index, first, last, total = job
    mark = Glass(HERE + "/emblem_white.png")
    vf = "setpts=PTS+%.6f/TB,ass=out/captions.ass:fontsdir=fonts,setpts=PTS-STARTPTS,format=yuv420p" % (first / FPS)
    path = "out/part%02d.mp4" % index
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "2160x3840", "-r", str(FPS), "-i", "-", "-vf", vf,
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-maxrate", "28M", "-bufsize", "56M", "-threads", "2", path], stdin=subprocess.PIPE)
    for f in range(first, last):
        enc.stdin.write(mark.draw(final(f / FPS, total), f / FPS).tobytes())
        if (f - first) % 150 == 0: print("[render] part", index, f - first, "/", last - first, flush=True)
    enc.stdin.close()
    if enc.wait(): raise RuntimeError("ffmpeg failed on part %d" % index)
    return path

def render(total):
    frames = int(round(total * FPS)); workers = os.cpu_count() or 2; parts = workers * 3
    edges = [round(frames * i / parts) for i in range(parts + 1)]
    with multiprocessing.get_context("fork").Pool(workers) as pool:
        paths = pool.map(render_part, [(i, edges[i], edges[i + 1], total) for i in range(parts)], chunksize=1)
    open("out/parts.txt", "w").write("".join("file '%s'\n" % os.path.basename(p) for p in paths))
    run("ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", "out/parts.txt", "-i", "out/mix.m4a", "-c", "copy", "-movflags", "+faststart", "out/full_4k.mp4")
    for p in paths: os.remove(p)

def contact_sheet():
    picks = [T[n] + (end_of(n) - T[n]) * 0.7 for n in SHOTS]
    sheet = Image.new("RGB", (7 * 360, 2 * 640))
    for i, at in enumerate(picks[:14]):
        run("ffmpeg", "-v", "error", "-y", "-ss", "%.2f" % at, "-i", "out/full_4k.mp4", "-frames:v", "1", "-vf", "scale=360:640", "out/tmp.png")
        sheet.paste(Image.open("out/tmp.png"), ((i % 7) * 360, (i // 7) * 640))
    os.remove("out/tmp.png"); sheet.save("out/contact_sheet.jpg", quality=88)

def quality_gate(widest, spans, wpm):
    def log(*a): return subprocess.run(["ffmpeg", "-hide_banner", "-nostats", *a, "-f", "null", "-"], capture_output=True, text=True).stderr
    def probe(p): return run("ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "csv=p=0", p).strip()
    a = log("-i", "out/full_4k.mp4", "-vn", "-af", "ebur128=peak=true")
    loud = float(re.findall(r"I:\s+(-?[\d.]+) LUFS", a)[-1]); peak = float(re.findall(r"Peak:\s+(-?[\d.]+) dBFS", a)[-1])
    v = log("-i", "out/preview.mp4", "-an", "-vf", "freezedetect=n=-60dB:d=2.5,blackdetect=d=0.2:pix_th=0.05")
    length = duration("out/full_4k.mp4")
    checks = [("length 62-95 s", 62 <= length <= 95, "%.1f s" % length), ("voice pace about 145 wpm", 141 <= wpm <= 150, "%.0f" % wpm),
              ("4K file is 2160x3840", probe("out/full_4k.mp4") == "2160,3840", ""), ("preview is 540x960", probe("out/preview.mp4") == "540,960", ""),
              ("captions fit the screen", widest <= 1000, "%.0f of 1000" % widest), ("captions never overlap", all(b <= c + 1e-6 for (_, b), (c, _) in zip(spans, spans[1:])), ""),
              ("loudness -16 to -12 LUFS", -16 <= loud <= -12, "%.1f" % loud), ("peak below -0.5 dB", peak <= -0.5, "%.1f" % peak),
              ("no frozen picture", "freeze_start" not in v, ""), ("no black frames", "black_start" not in v, "")]
    report = "\n".join("%s  %s  %s" % ("PASS" if ok else "FAIL", n, i) for n, ok, i in checks)
    open("out/quality.txt", "w").write(report + "\n"); print(report)
    return all(ok for _, ok, _ in checks), report

def main():
    os.makedirs("out", exist_ok=True)
    words = " ".join(b["text"] for b in CFG["beats"]).split()
    voice = pace(speak(), len(words)); length = duration(voice)
    wpm = len(words) / length * 60
    times = align(words, heard_words(voice), length)
    voice, times = add_gaps(voice, words, times); length = duration(voice)
    total = round((length + LOOP) * FPS) / FPS
    if length - times[-1][1] > 2.0 or not 61 <= total <= 100: raise SystemExit("Timing wrong: %.1f s" % total)
    plan(words, times, total); widest, spans = captions(words, times); sound(voice, total)
    open("out/CREDITS.txt", "w").write(CREDITS)
    thumbnail(Glass(HERE + "/emblem_white.png")).save("out/thumbnail.jpg", quality=93)
    render(total)
    run("ffmpeg", "-v", "error", "-y", "-i", "out/full_4k.mp4", "-vf", "scale=540:960:flags=lanczos", "-c:v", "libx264", "-preset", "medium", "-crf", "23", "-c:a", "copy", "-movflags", "+faststart", "out/preview.mp4")
    contact_sheet()
    ok, report = quality_gate(widest, spans, wpm)
    if not ok:
        telegram("sendMessage", "text", "VAULTLINE held back by the quality gate:\n" + report)
        telegram("sendDocument", "document", "out/contact_sheet.jpg", "Key shots")
        raise SystemExit("Quality gate failed")
    telegram("sendMessage", "text", "VAULTLINE ready. The 4K file is in the Actions artifact.\n" + report)
    telegram("sendVideo", "video", "out/preview.mp4", "540p preview")
    telegram("sendDocument", "document", "out/contact_sheet.jpg", "Key shots")
    telegram("sendDocument", "document", "out/thumbnail.jpg", "Thumbnail")
    telegram("sendDocument", "document", "out/CREDITS.txt", "Description and sources")

if __name__ == "__main__":
    try: main()
    except BaseException as e:
        telegram("sendMessage", "text", "VAULTLINE render failed: %s %s" % (type(e).__name__, str(e)[:600])); raise
