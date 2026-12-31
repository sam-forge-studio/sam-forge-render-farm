#!/usr/bin/env python3
"""VITALOR episode 1: what happens when you cut your finger. Voice -> timing -> one-take animation -> captions -> 4K -> Telegram."""
import os, sys, json, math, wave, base64, hashlib, subprocess, urllib.parse, urllib.error, re, multiprocessing
import functools
import numpy as np
from PIL import Image, ImageDraw
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from lib import *
from scenes import *
import scenes
from mark import Glass
FPS, LOOP, INTRO = 30, 0.6, 0.15
CFG = json.load(open(HERE + "/script.json"))
MODELS = ("gemini-3.8-flash-tts", "gemini-3.8-flash-lite-tts")
API = "https://generativelanguage.googleapis.com/v1beta/"
GAPS = {"platelets": 1.6, "scab": 0.7, "hunters": 0.5, "scar": 0.4}           # silence before these shots
SHOTS = tuple(b["shot"] for b in CFG["beats"])
T = {}

def find_voice(key):
    """The locked voice, found by name. Stops before any speech request if it is missing."""
    found, page = [], ""
    while True:
        d = json.loads(get(API + "voices?type=prompted" + page, {"x-goog-api-key": key}))
        found += d.get("voices", [])
        token = d.get("next_page_token") or d.get("nextPageToken")
        if not token: break
        page = "&page_token=" + urllib.parse.quote(token)
    hits = [v for v in found if norm(v.get("display_name", "")) == norm(CFG["voice_name"])]
    if not hits: raise SystemExit("Voice %s not found under this key" % CFG["voice_name"])
    return hits[-1]["id"]

def usable(path):
    try:
        with wave.open(path) as w: return w.getnframes() > 10 * w.getframerate()
    except (OSError, EOFError, wave.Error): return False

def speak():
    path, tag_ = "out/voice_raw.wav", hashlib.sha1(json.dumps(CFG).encode()).hexdigest()
    if usable(path) and os.path.exists("out/voice_raw.hash") and open("out/voice_raw.hash").read() == tag_:
        print("[voice] using the saved recording"); return path
    key = os.environ.get("GEMINI_API_KEY") or sys.exit("GEMINI_API_KEY is not set")
    content = [{"type": "text", "text": b["text"], "annotations": [{"type": "speech_metadata", "style": CFG["style_base"] + " " + b["style"]}]} for b in CFG["beats"]]
    voice_id, errors = find_voice(key), []
    for model in MODELS:
        body = json.dumps({"model": model, "input": [{"type": "user_input", "content": content}], "response_format": {"type": "audio"},
                           "generation_config": {"speech_config": [{"voice": voice_id}]}}).encode()
        try:
            d = json.loads(get(API + "interactions", {"x-goog-api-key": key, "Content-Type": "application/json"}, body))
            data = base64.b64decode([c["data"] for s in d["steps"] if s.get("type") == "model_output" for c in s.get("content", []) if c.get("type") == "audio"][-1])
        except urllib.error.HTTPError as e:
            errors.append("%s: %s %s" % (model, e.code, e.read()[:300])); continue
        except (KeyError, IndexError, SystemExit) as e:
            errors.append("%s: %s" % (model, e)); continue
        if data[:4] == b"RIFF": open(path, "wb").write(data)
        else:
            with wave.open(path, "wb") as w:
                w.setnchannels(1); w.setsampwidth(2); w.setframerate(24000); w.writeframes(data)
        open("out/voice_raw.hash", "w").write(tag_); return path
    raise SystemExit("Voice failed. " + " | ".join(errors))

def starts_of():
    """word index where each shot begins"""
    at, out = 0, []
    for b in CFG["beats"]: out.append(at); at += len(b["text"].split())
    return out

def add_gaps(voice, times):
    with wave.open(voice) as w: p = w.getparams(); a = np.frombuffer(w.readframes(p.nframes), np.int16)
    parts, last, added = [np.zeros(int(INTRO * p.framerate), np.int16)], 0, INTRO
    times = [(s + INTRO, e + INTRO) for s, e in times]
    for name, i in zip(SHOTS, starts_of()):
        if name not in GAPS: continue
        cut = (times[i - 1][1] + times[i][0]) / 2 - added; k = int(cut * p.framerate)
        parts += [a[last:k], np.zeros(int(GAPS[name] * p.framerate), np.int16)]; last = k
        T["gap_" + name] = cut + added; added += GAPS[name]
        times[i:] = [(s + GAPS[name], e + GAPS[name]) for s, e in times[i:]]
    with wave.open("out/voice_gaps.wav", "wb") as w: w.setparams(p); w.writeframes(np.concatenate(parts + [a[last:]]).tobytes())
    return "out/voice_gaps.wav", times

def plan(times, total):
    for name, i in zip(SHOTS, starts_of()): T[name] = 0.0 if name == "hook" else times[i][0] - 0.1
    T["end"] = total

def shot_of(now): return [s for s in SHOTS if T[s] <= now + 1e-6][-1]
def end_of(name):
    i = SHOTS.index(name); return T[SHOTS[i + 1]] if i + 1 < len(SHOTS) else T["end"]

def camera(now):
    """one take: fly from the last framing to the next, never cut"""
    name = shot_of(now); i = SHOTS.index(name); x, y, z = CAMS[name]
    px, py, pz = CAMS[SHOTS[i - 1]] if i else (540, 200, 4.2)
    t = S((now - T[name]) / (0.9 if i else 1.6))
    z = math.exp(math.log(pz) + (math.log(z) - math.log(pz)) * t)
    z *= 1 + 0.06 * min((now - T[name]) / max(end_of(name) - T[name], 1), 1)      # slow push in
    beat = math.exp(-((now % 0.6) * 14)) * 0.012 if name in ("hook", "squeeze", "hunters") else 0
    return [px + (x - px) * t, py + (y - py) * t, z * (1 + beat)]

def scene(now):
    name = shot_of(now); k = min(max((now - T[name]) / max(end_of(name) - T[name], 0.1), 0), 1)
    scenes.CAM[:] = camera(now)
    im = backdrop().copy(); drift(im, now, 9, 80, 22, 110, 45)        # far layer
    globals_ = getattr(scenes, "shot_" + name); globals_(im, D(im), now, k)
    drift(im, now, 3, 190, 34, 100, 190)                               # near layer
    out = part(k, 0.55, 0.75) if name == "scar" else (1 - part(k, 0.0, 0.8) if name == "loop" else 0)
    if out > 0:                                                        # pull out to the fingertip, or dive back in
        z = 1 + 2.5 * (1 - out)
        im = Image.blend(im, fingertip(now, 1.0 if name == "scar" else 0, 1.0 if name == "loop" else 0, z), out)
    d = D(im)
    if name == "scar": meter(d, part(k, 0.45, 0.95))
    return im

def hud(im, name, now):
    im.paste(BLACK, (0, 0), scrim()); d = D(im); kicker, title, clock = HEADS[name]; t = now - T[name]
    d.rounded_rectangle((60, 90, 330, 160), 35, fill=BLACK, outline=CYAN, width=4)
    d.text((195, 125), "VITALOR", font=font(34), fill=IVORY, anchor="mm")
    d.rounded_rectangle((W - 390, 90, W - 60, 160), 35, fill=CRIMSON)
    d.text((W - 225, 125), clock, font=font(34), fill=IVORY, anchor="mm")
    slam = 1 if name == "hook" else S(t / 0.25)
    d.text((540, 265), kicker, font=font(46), fill=CYAN, anchor="mm", stroke_width=4, stroke_fill=BLACK)
    n = int(112 + 60 * (1 - slam))
    while d.textlength(title, font=font(n)) > W - 90: n -= 3
    d.text((540, 385), title, font=font(n), fill=IVORY, anchor="mm", stroke_width=8, stroke_fill=BLACK)
    return im

@functools.lru_cache(maxsize=None)
def scrim():
    a = np.clip((560 - np.arange(960) * 2) / 330, 0, 1) * 215
    return Image.fromarray(np.repeat(a[:, None], 540, 1).astype(np.uint8)).resize((W * K, H * K), Image.BILINEAR)

def final(now, total):
    im = hud(scene(now), shot_of(now), now)
    tail = (now - (total - LOOP)) / (LOOP - 1 / FPS)
    if tail > 0: im = Image.blend(im, hud(scene(0.0), "hook", 0.0), S(tail))      # ends exactly on the first frame
    return im

def captions(words, times):
    head = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 2

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,Montserrat Black,84,&H00FFFFFF,&H00FFFFFF,&H000A060C,&H80000000,0,0,0,0,100,100,0,0,1,8,4,2,40,40,420,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    clean = lambda k: words[k].upper().strip(".,?")
    groups, g = [], []
    for i, w in enumerate(words):
        if g and font(84).getlength(" ".join(clean(k) for k in g + [i])) > 940: groups.append(g); g = []
        g.append(i)
        if w[-1] in ".?," or len(g) >= 3 or sum(len(words[k]) + 1 for k in g) >= 13: groups.append(g); g = []
    if g: groups.append(g)
    out, last, spans = [], 0.0, []
    for gi, g in enumerate(groups):
        stop = times[g[-1]][1] + 0.12
        if gi + 1 < len(groups): stop = min(stop, times[groups[gi + 1][0]][0])
        for n, i in enumerate(g):
            a = max(times[i][0], last)
            b = max(times[g[n + 1]][0] if n + 1 < len(g) else stop, a + 0.04); last = b; spans.append((a, b))
            txt = " ".join(("{\\c&HECE03C&}%s{\\c&HFFFFFF&}" % clean(k)) if k == i else clean(k) for k in g)
            out.append("Dialogue: 0,%s,%s,Cap,,0,0,0,,{\\an5\\pos(540,1475)}%s" % (stamp(a), stamp(b), txt))
    open("out/captions.ass", "w").write(head + "\n".join(out) + "\n")
    return max(font(84).getlength(" ".join(clean(k) for k in g)) for g in groups), spans

def sound(voice, total):
    """Original score: pad, a heartbeat that speeds up with danger, wet whooshes, silence before the seal."""
    n = int(total * SR); r = np.random.default_rng(7); out = np.zeros(n)
    def tm(d): return np.arange(int(d * SR)) / SR
    def add(at, x): np.add.at(out, (int(max(at, 0) * SR) + np.arange(len(x))) % n, x)
    def noise(d, width): return np.convolve(r.standard_normal(int(d * SR)), np.ones(width) / width, "same")
    t = tm(total)[:n]
    out[:len(t)] += (np.sin(2 * np.pi * 55 * t) + 0.5 * np.sin(2 * np.pi * 82.4 * t) + 0.3 * np.sin(2 * np.pi * 164.8 * t)) * (0.03 + 0.012 * np.sin(2 * np.pi * t / 8))
    bpm = {"guess": 125, "hook": 105, "squeeze": 115, "platelets": 120, "fibrin": 110, "scab": 80, "hunters": 140, "cleaners": 90, "builders": 80, "skin": 72, "scar": 64, "loop": 105}
    at = 0.0
    while at < total - 0.4:
        for off, amp in ((0, 0.34), (0.17, 0.2)):
            k = tm(0.22); add(at + off, np.sin(2 * np.pi * (48 + 30 * np.exp(-30 * k)) * k) * np.exp(-18 * k) * np.minimum(1, k / 0.004) * amp)
        at += 60 / bpm[shot_of(at)]
    def thud(at):
        k = tm(1.0); add(at, (np.sin(2 * np.pi * 46 * k) * np.exp(-4 * k) + noise(1.0, 10) * np.exp(-25 * k)) * np.minimum(1, k / 0.003) * 0.6)
    def bubble(at, f):
        k = tm(0.09); add(at, np.sin(2 * np.pi * (f * k + 4000 * k * k)) * np.sin(np.pi * k / 0.09) * 0.12)
    for name in SHOTS[1:]:
        k = tm(0.6); add(T[name] - 0.2, noise(0.6, 24) * np.sin(np.pi * k / 0.6) ** 2 * 1.1)
        for j in range(5): bubble(T[name] + 0.05 * j, 260 + 90 * j)
    thud(0.02)
    for i in range(3): bubble(T["gap_platelets"] + i * 0.5, 900); bubble(T["gap_platelets"] + i * 0.5 + 0.02, 1350)
    for name in ("platelets", "cleaners", "skin"):
        for j in range(8): bubble(T[name] + 0.4 + j * 0.23, 420 + 60 * (j % 4))
    g = T["gap_scab"]; out[int(g * SR):int((g + GAPS["scab"]) * SR)] = 0
    thud(g + GAPS["scab"]); thud(T["gap_hunters"] + 0.2)
    np.repeat((np.tanh(out * 0.9) * 30000).astype(np.int16), 2).tofile("out/fx.raw")
    run("ffmpeg", "-v", "error", "-y", "-i", voice, "-f", "s16le", "-ar", str(SR), "-ac", "2", "-i", "out/fx.raw", "-filter_complex",
        "[0:a]acompressor=threshold=0.09:ratio=3:attack=8:release=160,loudnorm=I=-14:TP=-2:LRA=7,aresample=48000,apad,aformat=channel_layouts=stereo,asplit[v][key];[1:a]apad,volume=-8dB,equalizer=f=2200:t=q:w=0.8:g=-4[m];"
        "[m][key]sidechaincompress=threshold=0.04:ratio=3:attack=30:release=350[d];[v][d]amix=inputs=2:duration=longest:normalize=0,loudnorm=I=-14:TP=-2:LRA=11,aresample=48000,alimiter=limit=0.8:level=false[a]",
        "-map", "[a]", "-t", "%.3f" % total, "-c:a", "aac", "-b:a", "192k", "out/mix.m4a")

CREDITS = """PASTE INTO THE VIDEO DESCRIPTION:
Ever wondered what your body does after a small cut? Animation is illustrative, not to scale. Timing varies between people.
A deep cut, or bleeding that will not stop with firm pressure, needs medical care.
Original animation and sound. Narration uses a synthetic voice (turn on the AI-content label).
Sources: ncbi.nlm.nih.gov/books/NBK535406
ncbi.nlm.nih.gov/books/NBK470443
pmc.ncbi.nlm.nih.gov/articles/8432991

TITLE IDEAS:
1. What happens in your body when you cut your finger
2. Your body's rescue mission starts in seconds

#humanbody #biology #science #vitalor
"""

def thumbnail(mark):
    scenes.CAM[:] = (540, 200, 2.4)
    im = backdrop().copy(); tissue(im, D(im), 1.0); spill(D(im), 1.0, 1.0)
    d = neutrophil(im, D(im), 400, 300, 1.0, 66)
    for s, y, n, c in (("YOU’RE CUT", 330, 150, IVORY), ("NOW WHAT?", 490, 110, CYAN)):
        d.text((540, y), s, font=font(n), fill=c, anchor="mm", stroke_width=10, stroke_fill=BLACK)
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
    sheet = Image.new("RGB", (6 * 360, 2 * 640))
    for i, at in enumerate(picks[:12]):
        run("ffmpeg", "-v", "error", "-y", "-ss", "%.2f" % at, "-i", "out/full_4k.mp4", "-frames:v", "1", "-vf", "scale=360:640", "out/tmp.png")
        sheet.paste(Image.open("out/tmp.png"), ((i % 6) * 360, (i // 6) * 640))
    os.remove("out/tmp.png"); sheet.save("out/contact_sheet.jpg", quality=88)

def quality_gate(widest, spans, wpm):
    def log(*a): return subprocess.run(["ffmpeg", "-hide_banner", "-nostats", *a, "-f", "null", "-"], capture_output=True, text=True).stderr
    def probe(p): return run("ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "csv=p=0", p).strip()
    a = log("-i", "out/full_4k.mp4", "-vn", "-af", "ebur128=peak=true")
    loud = float(re.findall(r"I:\s+(-?[\d.]+) LUFS", a)[-1]); peak = float(re.findall(r"Peak:\s+(-?[\d.]+) dBFS", a)[-1])
    v = log("-i", "out/preview.mp4", "-an", "-vf", "freezedetect=n=-60dB:d=2.5,blackdetect=d=0.2:pix_th=0.05")
    length = duration("out/full_4k.mp4")
    checks = [("length 62-85 s", 62 <= length <= 85, "%.1f s" % length), ("voice pace about 140 wpm", 136 <= wpm <= 146, "%.0f" % wpm),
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
    voice, times = add_gaps(voice, times); length = duration(voice)
    total = round((length + LOOP) * FPS) / FPS
    if length - times[-1][1] > 2.0 or not 61 <= total <= 90: raise SystemExit("Timing wrong: %.1f s" % total)
    plan(times, total); widest, spans = captions(words, times); sound(voice, total)
    open("out/CREDITS.txt", "w").write(CREDITS)
    thumbnail(Glass(HERE + "/emblem_white.png")).save("out/thumbnail.jpg", quality=93)
    render(total)
    run("ffmpeg", "-v", "error", "-y", "-i", "out/full_4k.mp4", "-vf", "scale=540:960:flags=lanczos", "-c:v", "libx264", "-preset", "medium", "-crf", "23", "-c:a", "copy", "-movflags", "+faststart", "out/preview.mp4")
    contact_sheet()
    ok, report = quality_gate(widest, spans, wpm)
    if not ok:
        telegram("sendMessage", "text", "VITALOR held back by the quality gate:\n" + report)
        telegram("sendDocument", "document", "out/contact_sheet.jpg", "Key shots")
        raise SystemExit("Quality gate failed")
    telegram("sendMessage", "text", "VITALOR ready. The 4K file is in the Actions artifact.\n" + report)
    telegram("sendVideo", "video", "out/preview.mp4", "540p preview")
    telegram("sendDocument", "document", "out/contact_sheet.jpg", "Key shots")
    telegram("sendDocument", "document", "out/thumbnail.jpg", "Thumbnail")
    telegram("sendDocument", "document", "out/CREDITS.txt", "Description and sources")

if __name__ == "__main__":
    try: main()
    except BaseException as e:
        telegram("sendMessage", "text", "VITALOR render failed: %s %s" % (type(e).__name__, str(e)[:600])); raise
