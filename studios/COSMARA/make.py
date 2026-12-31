#!/usr/bin/env python3
"""COSMARA: what if the Sun vanished. Voice -> word timing -> cinematic shots -> captions -> 4K -> Telegram."""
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
    raise SystemExit("Voice cosmara_c3 not found. Saved voices under this key: " + (", ".join(v.get("display_name", "?") for v in found) or "none"))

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
        telegram("sendMessage", "text", "COSMARA voice made with " + model); return path
    raise SystemExit("Voice failed. " + " | ".join(errors))

# shot keys: the first words of each shot
KEYS = {"hook": "The Sun", "guess": "How long", "still": "You still", "light": "Because its", "gravity": "Even its", "dark": "Then in", "drift": "Earth stops",
        "moon": "Look up", "jupiter": "Yet Jupiter", "cold": "Within about", "vents": "But deep", "truth": "The Sun cant", "past": "But every", "loop": "So right"}
SHOTS = tuple(KEYS)
# word cues: something new on screen every few seconds, timed to the voice
CUES = {"hook": {"vanished": "vanished", "noidea": "And you"}, "guess": {}, "still": {"see": "see it", "warm": "Warm", "bright": "Bright", "exact": "Exactly"},
        "light": {"eight": "eight minutes"}, "gravity": {"grav": "gravity hasnt", "speed": "Gravity moves", "nothing": "circling nothing"},
        "dark": {"instant": "one instant", "black": "black"}, "drift": {"stops": "stops", "flies": "It flies", "thirty": "thirty"},
        "moon": {"look": "Look up", "gone": "gone too", "borrowed": "borrowed"}, "jupiter": {"jupiter": "Jupiter", "old": "on light", "left": "that left"},
        "cold": {"within": "Within", "plants": "Plants", "oceans": "Oceans"}, "vents": {"deep": "deep down", "vents": "volcanic", "life": "some life"},
        "truth": {"cant": "cant", "really": "really"}, "past": {"every": "every time", "past": "seeing the"}, "loop": {"right": "right now"}}
GAPS = {"guess": 0.4, "still": 1.4, "dark": 0.5, "drift": 1.3}          # a breath after the hook, and silence around the blackout
T = {}
def find(plain, phrase, at):
    key = [norm(w) for w in phrase.split()]
    hit = next((i for i in range(at, len(plain)) if plain[i:i + len(key)] == key), None)
    if hit is None: raise SystemExit("Shot phrase not in script: " + phrase)
    return hit


def plan(words, times, total):
    plain, at = [norm(w) for w in words], 0
    for i, (name, phrase) in enumerate(KEYS.items()):
        at = find(plain, phrase, at)
        T[name] = 0.0 if name == "hook" else max(0.0, times[at][0] - 0.08)
        if name == "drift": T[name] = T["gap_drift"] + GAPS["drift"] - 0.1          # hold the blackout first
        here = at
        for cue, words_ in CUES[name].items():
            here = find(plain, words_, here); T[name + "." + cue] = times[here][0]
        at += 1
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
        if times[g[0]][0] < T.get("guess", 0): continue          # the hook card already shows these words
        stop = times[g[-1]][1] + 0.12
        if gi + 1 < len(groups): stop = min(stop, times[groups[gi + 1][0]][0])
        for n, i in enumerate(g):
            a = max(times[i][0], last)
            b = max(times[g[n + 1]][0] if n + 1 < len(g) else stop, a + 0.04); last = b; spans.append((a, b))
            txt = " ".join(("{\\c%s}%s{\\c&HFFFFFF&}" % (ass_colour((80, 160, 255)), words[k].upper().strip(".,?"))) if k == i else words[k].upper().strip(".,?") for k in g)
            out.append("Dialogue: 0,%s,%s,Cap,,0,0,0,,{\\an5\\pos(540,1475)}%s" % (stamp(a), stamp(b), txt))
    open("out/captions.ass", "w").write(head + "\n".join(out) + "\n")
    return max(font(88).getlength(" ".join(words[k].upper().strip(".,?") for k in g)) for g in groups), spans


def end_of(name):
    i = SHOTS.index(name); return T[SHOTS[i + 1]] if i + 1 < len(SHOTS) else T["end"]

def shot_of(now): return [s for s in SHOTS if T[s] <= now + 1e-6][-1]

FUN = {n: globals()[n] for n in SHOTS}

def picture(now, name):
    t = now - T[name]; k = min(max(t / max(end_of(name) - T[name], 0.1), 0), 1)
    return FUN[name](now, k, lambda cue: now - T[name + "." + cue])

CLOCK = {"guess": "T + 0 SEC", "still": "T + 1 MIN", "light": "T + 1 TO 8 MIN", "gravity": "T + 8 MIN", "dark": "T + 8 MIN 20",
         "drift": "T + 9 MIN", "moon": "T + 9 MIN", "jupiter": "T + 10 MIN", "cold": "T + 1 WEEK", "vents": "LONG AFTER"}

def hud(im, name):
    d = D(im)
    d.rounded_rectangle((60, 70, 390, 140), 35, fill=INK, outline=BRAND, width=5)
    text(d, (225, 105), "COSMARA", 36)
    if name in CLOCK:                                                      # the story clock
        d.rounded_rectangle((620, 70, 1020, 140), 35, fill=BRAND)
        text(d, (820, 105), CLOCK[name], 32, max_w=370)
    return im

def frame(now):
    return hud(picture(now, shot_of(now)), shot_of(now))

def final(now, total):
    name = shot_of(now); im = picture(now, name)
    i = SHOTS.index(name); q = (now - T[name]) / 0.4
    if i and q < 1:                                                        # fly through: push in, then emerge
        if q < 0.5:
            u = S(q * 2); im = zoom(picture(T[name] - 0.001, SHOTS[i - 1]), 1 + 0.7 * u); fade = 1 - u
        else:
            u = S(q * 2 - 1); im = zoom(im, 1.3 - 0.3 * u); fade = u
        im = im.point(lambda v: int(v * (0.2 + 0.8 * fade)))
    gone = now - T["hook.vanished"]
    if 0 <= gone < 0.14: im = Image.blend(im, Image.new("RGB", im.size, (255, 240, 210)), 0.85 * (1 - gone / 0.14))
    black = now - T["dark.black"]
    if 0 <= black < 0.45: im = im.point(lambda v: int(v * max(0.0, 1 - black / 0.06)))     # the lights go out
    else: hud(im, name)
    im = film(im, int(now * FPS))
    tail = (now - (total - LOOP)) / (LOOP - 1 / FPS)
    if tail > 0: im = Image.blend(im, film(frame(0.0), 0), S(tail))         # ends exactly on the first frame
    return im

def sound(voice, total):
    """Original score: deep drone, glass bells, a vacuum of silence at the blackout, warm return."""
    n = int(total * SR); r = np.random.default_rng(7); out = np.zeros(n)
    def tm(d): return np.arange(int(d * SR)) / SR
    def add(at, x): np.add.at(out, (int(max(at, 0) * SR) + np.arange(len(x))) % n, x)
    def hz(m): return 440 * 2 ** ((m - 69) / 12)
    def noise_(d, k): return np.convolve(r.standard_normal(int(d * SR)), np.ones(k) / k, "same") * math.sqrt(k)
    def env(x, a, b):
        t = np.arange(len(x)) / SR; return x * np.minimum(1, t / a) * np.minimum(1, t[::-1] / b)
    def pad(a, b, notes, amp):
        d = max(b - a, 0.5) + 1.2; t = tm(d)
        x = sum(np.sin(2 * np.pi * hz(m) * t) + 0.7 * np.sin(2 * np.pi * hz(m) * 1.004 * t + 1) + 0.18 * np.sin(6 * np.pi * hz(m) * t) for m in notes)
        add(a, env(x * (0.85 + 0.15 * np.sin(2 * np.pi * 0.23 * t)), 1.3, 1.3) * amp)
    def bell(at, m, amp):
        t = tm(2.0); add(at, (np.sin(2 * np.pi * hz(m) * t) + 0.25 * np.sin(2 * np.pi * hz(m) * 2.76 * t)) * np.exp(-2.4 * t) * np.minimum(1, t / 0.005) * amp)
    def hit(f, d, amp):
        t = tm(d); return (np.sin(2 * np.pi * f * t * (1 - 0.2 * t / d)) * np.exp(-2.4 * t) + noise_(d, 120) * np.exp(-8 * t) * 0.5) * np.minimum(1, t / 0.004) * amp
    pad(0, T["still"], (33, 40, 45), 0.05); pad(T["still"], T["light"], (45, 52, 61, 64), 0.03); pad(T["light"], T["dark"], (41, 48, 57, 60), 0.033)
    pad(T["drift"], T["moon"], (31, 38, 46, 50), 0.05); pad(T["moon"], T["cold"], (38, 45, 53, 64), 0.03); pad(T["cold"], T["vents"], (34, 41, 49), 0.042)
    pad(T["vents"], T["truth"], (36, 48, 55, 62), 0.035); pad(T["truth"], T["loop"], (41, 53, 57, 64), 0.035); pad(T["loop"], total, (33, 40, 45), 0.05)
    for a, b, notes, step in ((T["still"], T["dark"], (76, 81, 85, 88), 1.0), (T["moon"], T["cold"], (74, 79, 81, 86), 1.3), (T["vents"], total - 2, (72, 76, 79, 84), 0.9)):
        for i, at in enumerate(np.arange(a + 0.3, b - 0.5, step)): bell(at, notes[i % 4], 0.045)
    add(T["hook.vanished"], hit(34, 2.4, 0.9)); add(T["hook.vanished"] - 0.6, env(noise_(0.6, 6), 0.55, 0.02) * 0.2)
    add(T["dark.black"], hit(29, 1.0, 0.8))
    add(T["drift"], hit(32, 3.0, 0.8)); add(T["drift"], env(noise_(3.0, 90), 0.8, 1.5) * 0.14)
    add(T["moon.gone"], hit(60, 1.2, 0.35))
    for name in SHOTS[1:]:
        if name != "drift": add(T[name] - 0.25, env(noise_(0.7, 22), 0.3, 0.3) * 0.085)
    for at in np.arange(T["dark"], T["dark.black"] - 0.2, 0.8): add(at, hit(50, 0.35, 0.5)); add(at + 0.2, hit(43, 0.3, 0.3))
    q = tm(0.03); tick = np.sin(2 * np.pi * 1500 * q) * np.exp(-200 * q) * 0.12
    for at in np.arange(T["light"] + 0.2, T["gravity"] - 0.2, 0.25): add(at, tick)
    for at in np.arange(T["cold.within"], T["cold"] + 0.9 * (end_of("cold") - T["cold"]), 0.3): add(at, tick * 0.8)
    for i in range(3): bell(T["guess"] + 0.2 + i * 0.35, (76, 81, 85)[i], 0.09)
    for i in range(3): bell(T["gap_still"] + i * 0.45, 88, 0.08)
    x = np.arange(n) / SR
    a, b = T["dark.black"] + 0.5, T["drift"] - 0.02                        # nothing at all after the blackout
    if b > a: out *= np.interp(x, [0, a - 0.1, a, b, b + 0.01, total], [1, 1, 0, 0, 1, 1])
    np.repeat((np.tanh(out * 0.9) * 30000).astype(np.int16), 2).tofile("out/fx.raw")
    run("ffmpeg", "-v", "error", "-y", "-i", voice, "-f", "s16le", "-ar", str(SR), "-ac", "2", "-i", "out/fx.raw", "-filter_complex",
        "[0:a]acompressor=threshold=0.09:ratio=3:attack=8:release=160,loudnorm=I=-14:TP=-2:LRA=7,aresample=48000,apad,aformat=channel_layouts=stereo,asplit[v][key];[1:a]apad,volume=-10dB,equalizer=f=2200:t=q:w=0.8:g=-4[m];"
        "[m][key]sidechaincompress=threshold=0.04:ratio=3:attack=30:release=350[d];[v][d]amix=inputs=2:duration=longest:normalize=0,loudnorm=I=-14:TP=-2:LRA=11,aresample=48000,alimiter=limit=0.8:level=false[a]",
        "-map", "[a]", "-t", "%.3f" % total, "-c:a", "aac", "-b:a", "192k", "out/mix.m4a")

CREDITS = """PASTE INTO THE VIDEO DESCRIPTION:
A thought experiment: the Sun cannot simply vanish. All visuals and music are original, code-generated art (not real space imagery).
Narration uses a synthetic voice (turn on the AI-content label). Sizes and distances are not to scale; times and temperatures are approximate.
Sources: livescience.com/planet-earth/what-would-happen-to-earth-if-the-sun-suddenly-vanished
popsci.com/science/article/2013-07/if-sun-went-out-how-long-could-life-earth-survive

TITLE IDEAS:
1. The Sun vanished. You have 8 minutes of not knowing
2. What if the Sun disappeared right now?
"""

def thumbnail(mark):
    im = sky(0.0); im = halo(im, 540, 1050, 360, (255, 140, 40), 0.9); d = D(im)
    d.ellipse((180, 690, 900, 1410), fill=(2, 2, 5), outline=GOLD, width=10)
    sphere(im, "earth", 830, 1370, 170, 1.0, sun=(-0.8, 0.5, 0.1)); d = D(im)
    text(d, (W / 2, 320), "THE SUN IS", 140); text(d, (W / 2, 500), "GONE", 220, GOLD)
    text(d, (W / 2, 1600), "AND YOU DON’T KNOW", 70, ICE)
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
    v = log("-i", "out/preview.mp4", "-an", "-vf", "freezedetect=n=-60dB:d=2.5,blackdetect=d=1.5:pix_th=0.03")
    length = duration("out/full_4k.mp4")
    checks = [("length 62-100 s", 62 <= length <= 100, "%.1f s" % length), ("voice pace about 140 wpm", 136 <= wpm <= 146, "%.0f" % wpm),
              ("4K file is 2160x3840", probe("out/full_4k.mp4") == "2160,3840", ""), ("preview is 540x960", probe("out/preview.mp4") == "540,960", ""),
              ("captions fit the screen", widest <= 1000, "%.0f of 1000" % widest), ("captions never overlap", all(b <= c + 1e-6 for (_, b), (c, _) in zip(spans, spans[1:])), ""),
              ("loudness -16 to -12 LUFS", -16 <= loud <= -12, "%.1f" % loud), ("peak below -0.5 dB", peak <= -0.5, "%.1f" % peak),
              ("no frozen picture", "freeze_start" not in v, ""), ("no long black (blackout is meant)", "black_start" not in v, "")]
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
    for kind in ("earth", "ice", "moon", "jupiter", "sun"): texture(kind)      # built once, shared by all workers
    render(total)
    run("ffmpeg", "-v", "error", "-y", "-i", "out/full_4k.mp4", "-vf", "scale=540:960:flags=lanczos", "-c:v", "libx264", "-preset", "medium", "-crf", "23", "-c:a", "copy", "-movflags", "+faststart", "out/preview.mp4")
    contact_sheet()
    ok, report = quality_gate(widest, spans, wpm)
    if not ok:
        telegram("sendMessage", "text", "COSMARA held back by the quality gate:\n" + report)
        telegram("sendDocument", "document", "out/contact_sheet.jpg", "Key shots")
        raise SystemExit("Quality gate failed")
    telegram("sendMessage", "text", "COSMARA ready. The 4K file is in the Actions artifact.\n" + report)
    telegram("sendVideo", "video", "out/preview.mp4", "540p preview")
    telegram("sendDocument", "document", "out/contact_sheet.jpg", "Key shots")
    telegram("sendDocument", "document", "out/thumbnail.jpg", "Thumbnail")
    telegram("sendDocument", "document", "out/CREDITS.txt", "Description and sources")

if __name__ == "__main__":
    try: main()
    except BaseException as e:
        telegram("sendMessage", "text", "COSMARA render failed: %s %s" % (type(e).__name__, str(e)[:600])); raise
