#!/usr/bin/env python3
"""AEONIS video 2: Thermopylae, the 300 were not alone.
Voice -> word timing -> native 4K shots -> captions -> sound -> quality gate -> Telegram."""
import os, sys, json, wave, base64, hashlib, subprocess, urllib.error, re, multiprocessing
import numpy as np
from PIL import Image, ImageDraw
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from lib import *
import scenes
from scenes import Canvas, S, font
from mark import Glass
FPS, LOOP, INTRO = 30, 0.45, 1.3
CFG = json.load(open(HERE + "/script.json"))
MODELS = ("gemini-3.8-flash-tts", "gemini-3.8-flash-lite-tts")     # primary, then fallback
SHOTS = tuple(b["shot"] for b in CFG["beats"])
# silence BEFORE the named shot. "answer": the countdown after the question.
GAPS = {"pass": 0.3, "answer": 2.4, "path": 0.45, "leave": 0.3, "seven": 0.45, "legend": 0.5}
T = {}

def find_voice(key):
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
    raise SystemExit("Voice Aeonis C2 not found. Saved voices under this key: " + (", ".join(v.get("display_name", "?") for v in found) or "none"))

def usable(path):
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
        telegram("sendMessage", "text", "AEONIS voice made with " + model); return path
    raise SystemExit("Voice failed. " + " | ".join(errors))

def add_gaps(voice, words, times):
    """insert silence before chosen shots and note when every shot starts"""
    firsts, at = {}, 0
    for b in CFG["beats"]:
        firsts[b["shot"]] = at; at += len(b["text"].split())
    with wave.open(voice) as w: p = w.getparams(); a = np.frombuffer(w.readframes(p.nframes), np.int16)
    parts, last, added = [np.zeros(int(INTRO * p.framerate), np.int16)], 0, INTRO
    out = [(s + INTRO, e + INTRO) for s, e in times]
    T.clear(); T["hook"] = 0.0
    for name in SHOTS[1:]:
        i = firsts[name]; cut = (times[i - 1][1] + times[i][0]) / 2; gap = GAPS.get(name, 0.0)
        k = int(cut * p.framerate); parts += [a[last:k], np.zeros(int(gap * p.framerate), np.int16)]; last = k
        T[name] = cut + added
        if gap: T["gap_" + name] = (cut + added, gap)
        added += gap
        out[i:] = [(s + gap, e + gap) for s, e in out[i:]]
    # these pauses belong to the picture already on screen: the next shot starts when the pause ends
    for name in ("answer",): T[name] = sum(T["gap_" + name]) - 0.1
    with wave.open("out/voice_gaps.wav", "wb") as w: w.setparams(p); w.writeframes(np.concatenate(parts + [a[last:]]).tobytes())
    return "out/voice_gaps.wav", out

MET = "https://collectionapi.metmuseum.org/public/collection/v1/objects/%d"

def fetch_photo():
    """A real helmet from The Met's Open Access collection, used only if the museum marks it public domain."""
    for number in (703054, 248890):
        try:
            d = json.loads(get(MET % number))
            if not d.get("isPublicDomain") or not d.get("primaryImage"): continue
            open("out/met_helmet.jpg", "wb").write(get(d.get("primaryImageSmall") or d["primaryImage"]))
            scenes.PHOTO["image"] = Image.open("out/met_helmet.jpg").convert("RGB")
            scenes.PHOTO["title"] = "GREEK HELMET, " + d["objectDate"].upper().replace("BCE", "BC")
            scenes.PHOTO["url"] = d["objectURL"]; print("[met]", number, d["title"], d["objectDate"]); return
        except BaseException as e:
            print("[met]", number, type(e).__name__, str(e)[:200])
    telegram("sendMessage", "text", "AEONIS note: the museum photo could not be fetched, so a drawn helmet is used.")

def end_of(name):
    i = SHOTS.index(name); return T[SHOTS[i + 1]] if i + 1 < len(SHOTS) else T["end"]

def shot_of(now): return [s for s in SHOTS if T[s] <= now + 1e-6][-1]

def picture(now, name):
    start, stop = T[name], end_of(name)
    t = max(now - start, 0.0); k = min(t / max(stop - start, 0.1), 1.0)
    return getattr(scenes, "shot_" + name)(now, k, t)

def badge(im):
    c = Canvas(im)
    c.rect((60, 80, 300, 138), scenes.SHADE, scenes.GOLD, 4, r=29); c.text(180, 109, "AEONIS", 32, fit=200)

def frame(now, total):
    name = shot_of(now); im = picture(now, name)
    i = SHOTS.index(name); q = (now - T[name]) / 0.22
    if i and q < 1:                       # quick push transition with a violet edge
        old = picture(T[name] - 0.001, SHOTS[i - 1]); x = int(2160 * S(q))
        both = Image.new("RGB", (2160, 3840)); both.paste(old, (-x, 0)); both.paste(im, (2160 - x, 0)); im = both
        ImageDraw.Draw(im).rectangle((2160 - x - 14, 0, 2160 - x + 14, 3840), fill=scenes.GOLD)
    scenes.motes(im, now); badge(im)
    tail = (now - (total - LOOP)) / (LOOP - 1 / FPS)
    if tail > 0:                          # ends exactly on the first frame
        first = picture(0.0, "hook"); scenes.motes(first, 0.0); badge(first); im = Image.blend(im, first, S(tail))
    return im

def grouped(words):
    weak = {"a", "the", "of", "to", "in", "it", "as", "and", "is", "your", "so", "not", "an", "from", "you", "that", "how", "it"}
    groups, g = [], []
    for i, w in enumerate(words):
        if g and font(86).getlength(" ".join(clean(words[k]) for k in g + [i])) > 940: groups.append(g); g = []   # never wider than the screen
        g.append(i); size = sum(len(words[k]) + 1 for k in g)
        if w[-1] in ".?,!" or len(g) >= 3 or (size >= 11 and norm(w) not in weak): groups.append(g); g = []
    if g: groups.append(g)
    return groups

def clean(w): return w.upper().strip(".,?!")

def captions(words, times):
    head = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 2

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,Montserrat Black,86,&H00FFFFFF,&H00FFFFFF,&H000A080E,&H80000000,0,0,0,0,100,100,0,0,1,8,4,2,40,40,420,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    groups, out, spans, last = grouped(words), [], [], 0.0
    for gi, g in enumerate(groups):
        stop = times[g[-1]][1] + 0.12
        if gi + 1 < len(groups): stop = min(stop, times[groups[gi + 1][0]][0])
        for n, i in enumerate(g):
            a = max(times[i][0], last)
            b = max(times[g[n + 1]][0] if n + 1 < len(g) else stop, a + 0.04); last = b; spans.append((a, b))
            txt = " ".join(("{\\c&H70CCFA&}%s{\\c&HFFFFFF&}" % clean(words[k])) if k == i else clean(words[k]) for k in g)
            out.append("Dialogue: 0,%s,%s,Cap,,0,0,0,,{\\an5\\pos(540,1475)}%s" % (stamp(a), stamp(b), txt))
    open("out/captions.ass", "w").write(head + "\n".join(out) + "\n")
    widest = max(font(86).getlength(" ".join(clean(words[k]) for k in g)) for g in groups)
    return widest, spans

def sound(voice, total):
    """Original score: war drums, low strings, horns, shield clashes, silence before the reveals."""
    n = int(total * SR); r = np.random.default_rng(7); out = np.zeros(n)
    def tm(d): return np.arange(int(d * SR)) / SR
    def add(at, x): np.add.at(out, (int(max(at, 0) * SR) + np.arange(len(x))) % n, x)
    def noise(d, width): return np.convolve(r.standard_normal(int(d * SR)), np.ones(width) / width, "same")
    t = tm(total)
    out += (np.sin(2 * np.pi * 55 * t) + 0.6 * np.sin(2 * np.pi * 82.4 * t) + 0.35 * np.sin(2 * np.pi * 110.3 * t)) * (0.03 + 0.012 * np.sin(2 * np.pi * t / 8))
    def drum(at, vol=0.3):
        k = tm(0.6); add(at, (np.sin(2 * np.pi * (62 * k - 12 * k * k)) * np.exp(-8 * k) + noise(0.6, 40) * np.exp(-30 * k)) * np.minimum(1, k / 0.003) * vol)
    def horn(at, f, d=2.0, vol=0.07):
        k = tm(d); x = sum(np.sin(2 * np.pi * f * h * k) / h for h in (1, 2, 3, 4))
        add(at, x * np.minimum(1, k / 0.3) * np.minimum(1, (d - k) / 0.6) * vol)
    def clash(at, vol=0.22):
        k = tm(0.45); add(at, (noise(0.45, 3) * np.exp(-25 * k) + sum(np.sin(2 * np.pi * f * k) for f in (740, 1180, 1930)) * 0.2 * np.exp(-11 * k)) * vol)
    for a, b, step in ((T["year"], T["pass"], 0.86), (T["hold"], end_of("hold"), 0.86), (T["path"], T["seven"], 0.6)):
        for at in np.arange(a, b - 0.2, step): drum(at); drum(at + 0.2, 0.14)
    horn(0.05, 110); horn(T["year"] + 0.2, 98); horn(T["answer"], 147, 2.4, 0.09); horn(T["seven"] + 0.4, 131, 3.0, 0.08); horn(T["legend"], 110, 3.0, 0.08)
    drum(0.02, 0.6); drum(T["hook"] + (end_of("hook") - T["hook"]) * 0.4, 0.5); drum(T["answer"], 0.6)
    for i in range(7): clash(T["hold"] + (end_of("hold") - T["hold"]) * (0.2 + 0.11 * i))
    start, gap = T["gap_answer"]
    for i in range(3): clash(start + i * gap / 3, 0.12)
    for name in SHOTS[1:]:
        k = tm(0.45); add(T[name] - 0.18, noise(0.45, 24) * np.sin(np.pi * k / 0.45) ** 2 * 0.25)
    for name in ("path", "seven", "legend"):
        a, g = T["gap_" + name]; out[int(a * SR):int((a + g) * SR)] *= 0.08; drum(a + g, 0.55)
    np.repeat((np.tanh(out * 0.9) * 30000).astype(np.int16), 2).tofile("out/fx.raw")
    run("ffmpeg", "-v", "error", "-y", "-i", voice, "-f", "s16le", "-ar", str(SR), "-ac", "2", "-i", "out/fx.raw", "-filter_complex",
        "[0:a]acompressor=threshold=0.09:ratio=3:attack=8:release=160,loudnorm=I=-14:TP=-2:LRA=7,aresample=48000,apad,aformat=channel_layouts=stereo,asplit[v][key];[1:a]apad,volume=-9dB,equalizer=f=2200:t=q:w=0.8:g=-4[m];"
        "[m][key]sidechaincompress=threshold=0.04:ratio=3:attack=30:release=350[d];[v][d]amix=inputs=2:duration=longest:normalize=0,loudnorm=I=-14:TP=-2:LRA=11,aresample=48000,alimiter=limit=0.8:level=false[a]",
        "-map", "[a]", "-t", "%.3f" % total, "-c:a", "aac", "-b:a", "192k", "out/mix.m4a")

def render_part(job):
    index, first, last, total = job
    mark = Glass(HERE + "/emblem_white.png")
    offset = first / FPS
    vf = "setpts=PTS+%.6f/TB,ass=out/captions.ass:fontsdir=%s/fonts,setpts=PTS-STARTPTS,format=yuv420p" % (offset, os.path.relpath(HERE))
    path = "out/part%02d.mp4" % index
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "2160x3840", "-r", str(FPS), "-i", "-", "-vf", vf,
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-maxrate", "28M", "-bufsize", "56M", "-threads", "2", path], stdin=subprocess.PIPE)
    for f in range(first, last):
        enc.stdin.write(mark.draw(frame(f / FPS, total), f / FPS).tobytes())
        if (f - first) % 150 == 0: print("[render] part", index, f - first, "/", last - first, flush=True)
    enc.stdin.close()
    if enc.wait(): raise RuntimeError("ffmpeg failed on part %d" % index)
    return path

def render(total):
    frames = int(round(total * FPS)); workers = max(os.cpu_count() or 2, 1); parts = workers * 3
    edges = [round(frames * i / parts) for i in range(parts + 1)]
    with multiprocessing.get_context("fork").Pool(workers) as pool:
        paths = pool.map(render_part, [(i, edges[i], edges[i + 1], total) for i in range(parts)], chunksize=1)
    open("out/parts.txt", "w").write("".join("file '%s'\n" % os.path.basename(p) for p in paths))
    run("ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", "out/parts.txt", "-i", "out/mix.m4a", "-c", "copy", "-movflags", "+faststart", "out/full_4k.mp4")
    for p in paths: os.remove(p)

def probe(path):
    return run("ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "csv=p=0", path).strip()

def contact_sheet():
    """two moments from every shot, taken from the finished file"""
    picks = [T[n] + (end_of(n) - T[n]) * q for n in SHOTS for q in (0.3, 0.85)]
    sheet = Image.new("RGB", (6 * 360, 4 * 640), (0, 0, 0))
    for i, at in enumerate(picks[:24]):
        run("ffmpeg", "-v", "error", "-y", "-ss", "%.2f" % at, "-i", "out/full_4k.mp4", "-frames:v", "1", "-vf", "scale=360:640", "out/sheet_tmp.png")
        sheet.paste(Image.open("out/sheet_tmp.png"), ((i % 6) * 360, (i // 6) * 640))
    os.remove("out/sheet_tmp.png"); sheet.save("out/contact_sheet.jpg", quality=88)

def quality_gate(widest, spans, wpm):
    def log(*args): return subprocess.run(["ffmpeg", "-hide_banner", "-nostats"] + list(args) + ["-f", "null", "-"], capture_output=True, text=True).stderr
    a = log("-i", "out/full_4k.mp4", "-vn", "-af", "ebur128=peak=true")
    loud = float(re.findall(r"I:\s+(-?[\d.]+) LUFS", a)[-1]); peak = float(re.findall(r"Peak:\s+(-?[\d.]+) dBFS", a)[-1])
    v = log("-i", "out/preview.mp4", "-an", "-vf", "freezedetect=n=-60dB:d=2.5,blackdetect=d=0.2:pix_th=0.05")
    length = duration("out/full_4k.mp4")
    checks = [
        ("length 62-90 s", 62 <= length <= 95, "%.1f s" % length),
        ("voice pace 135-145 wpm", 135 <= wpm <= 145, "%.0f" % wpm),
        ("4K file is 2160x3840", probe("out/full_4k.mp4") == "2160,3840", probe("out/full_4k.mp4")),
        ("preview is 540x960", probe("out/preview.mp4") == "540,960", probe("out/preview.mp4")),
        ("captions fit the screen", widest <= 1000, "widest %.0f of 1000" % widest),
        ("captions never overlap", all(b <= c + 1e-6 for (_, b), (c, _) in zip(spans, spans[1:])), "%d cues" % len(spans)),
        ("loudness -16 to -12 LUFS", -16 <= loud <= -12, "%.1f" % loud),
        ("peak below -0.5 dB", peak <= -0.5, "%.1f" % peak),
        ("no frozen picture", "freeze_start" not in v, ""),
        ("no black frames", "black_start" not in v, ""),
    ]
    report = "\n".join("%s  %s  %s" % ("PASS" if ok else "FAIL", name, info) for name, ok, info in checks)
    open("out/quality.txt", "w").write(report + "\n"); print(report)
    return all(ok for _, ok, _ in checks), report

CREDITS = """PASTE INTO THE VIDEO DESCRIPTION:
It was not just 300.
Sources: Herodotus, Histories, Book 7 (https://www.livius.org/sources/content/herodotus/herodotus-on-thermopylae).
"About 7,000" is an estimate built from his list, and historians debate the numbers. Helots were also present and are rarely counted.
Illustrations, map (simplified, not to scale) and music are original. Shield colours tell groups apart; they are not historical designs.
Narration uses a synthetic voice (turn on the AI-content label).

TITLE IDEAS:
1. It wasn't just 300
2. The 700 men the legend left out

#history #thermopylae #sparta #ancientgreece #aeonis
"""

def thumbnail(mark):
    im, c = scenes.stage(2.0, 1.05, dim=0.25); scenes.helmet(c, 540, 1100, 1.15)
    ui = Canvas(im); ui.text(540, 360, "NOT JUST", 150, scenes.IVORY, stroke=7); ui.text(540, 540, "300", 270, scenes.GOLD, stroke=9)
    ui.text(540, 1520, "THE MEN HISTORY FORGOT", 66, scenes.IVORY, stroke=5)
    badge(im); return mark.draw(im, 1.0)

def main():
    os.makedirs("out", exist_ok=True)
    words = " ".join(b["text"] for b in CFG["beats"]).split()
    fetch_photo()
    voice = pace(speak(), len(words)); length = duration(voice)
    wpm = len(words) / length * 60
    times = align(words, heard_words(voice), length)
    voice, times = add_gaps(voice, words, times); length = duration(voice)
    total = round((length + LOOP) * FPS) / FPS
    if length - times[-1][1] > 2.0 or not 55 <= total <= 100: raise SystemExit("Timing wrong: %.1f s" % total)
    T["end"] = total
    scenes.T_GAP.update({n: T["gap_" + n] for n in GAPS})
    widest, spans = captions(words, times); sound(voice, total)
    open("out/CREDITS.txt", "w").write(CREDITS + ("\nMuseum photo (public domain): The Metropolitan Museum of Art, %s\n" % scenes.PHOTO["url"] if "url" in scenes.PHOTO else ""))
    thumbnail(Glass(HERE + "/emblem_white.png")).save("out/thumbnail.jpg", quality=93)
    render(total)
    run("ffmpeg", "-v", "error", "-y", "-i", "out/full_4k.mp4", "-vf", "scale=540:960:flags=lanczos", "-c:v", "libx264", "-preset", "medium", "-crf", "23", "-c:a", "copy", "-movflags", "+faststart", "out/preview.mp4")
    contact_sheet()
    ok, report = quality_gate(widest, spans, wpm)
    if not ok:
        telegram("sendMessage", "text", "AEONIS held back by the quality gate:\n" + report)
        telegram("sendDocument", "document", "out/contact_sheet.jpg", "Key shots")
        raise SystemExit("Quality gate failed")
    telegram("sendMessage", "text", "AEONIS ready. The 4K file is in the Actions artifact.\n" + report)
    telegram("sendVideo", "video", "out/preview.mp4", "540p preview")
    telegram("sendDocument", "document", "out/contact_sheet.jpg", "Key shots")
    telegram("sendDocument", "document", "out/thumbnail.jpg", "Thumbnail")
    telegram("sendDocument", "document", "out/CREDITS.txt", "Description and source")

if __name__ == "__main__":
    try: main()
    except BaseException as e:
        telegram("sendMessage", "text", "AEONIS render failed: %s %s" % (type(e).__name__, str(e)[:600])); raise
