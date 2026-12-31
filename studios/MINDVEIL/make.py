#!/usr/bin/env python3
"""MINDVEIL video 1: how one question can rewrite your memory.
Voice -> word timing -> native 4K shots -> captions -> sound -> quality gate -> Telegram."""
import os, sys, json, wave, base64, hashlib, subprocess, urllib.error, re, multiprocessing
import numpy as np
from PIL import Image, ImageDraw
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from lib import *
import scenes
from scenes import Canvas, S, font
from mark import Glass
FPS, LOOP, INTRO = 30, 0.45, 0.45
CFG = json.load(open(HERE + "/script.json"))
MODELS = ("gemini-3.8-flash-tts", "gemini-3.8-flash-lite-tts")     # primary, then fallback
SHOTS = tuple(b["shot"] for b in CFG["beats"])
GAPS = {"ask": 0.25, "rewind": 2.4, "rewrite": 0.5, "study": 0.3, "numbers": 0.2, "real": 0.45, "defense": 0.45}  # silence BEFORE the shot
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
    raise SystemExit("Voice Mindveil C3 not found. Saved voices under this key: " + (", ".join(v.get("display_name", "?") for v in found) or "none"))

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
        telegram("sendMessage", "text", "MINDVEIL voice made with " + model); return path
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
    # the pause before the reveal belongs to the question on screen (countdown), then the rewind starts
    start, gap = T["gap_rewind"]; T["rewind"] = start + gap - 0.15
    with wave.open("out/voice_gaps.wav", "wb") as w: w.setparams(p); w.writeframes(np.concatenate(parts + [a[last:]]).tobytes())
    return "out/voice_gaps.wav", out

def end_of(name):
    i = SHOTS.index(name); return T[SHOTS[i + 1]] if i + 1 < len(SHOTS) else T["end"]

def shot_of(now): return [s for s in SHOTS if T[s] <= now + 1e-6][-1]

def picture(now, name):
    start, stop = T[name], end_of(name)
    t = max(now - start, 0.0); k = min(t / max(stop - start, 0.1), 1.0)
    if name == "ask": scenes.T_GAP[:] = T["gap_rewind"]
    return getattr(scenes, "shot_" + name)(now, k, t)

def badge(im):
    c = Canvas(im)
    c.rect((60, 80, 330, 138), (20, 12, 40), scenes.LAV, 4, r=29); c.text(195, 109, "MINDVEIL", 32, fit=240)

def frame(now, total):
    name = shot_of(now); im = picture(now, name)
    i = SHOTS.index(name); q = (now - T[name]) / 0.22
    if i and q < 1:                       # quick push transition with a violet edge
        old = picture(T[name] - 0.001, SHOTS[i - 1]); x = int(2160 * S(q))
        both = Image.new("RGB", (2160, 3840)); both.paste(old, (-x, 0)); both.paste(im, (2160 - x, 0)); im = both
        ImageDraw.Draw(im).rectangle((2160 - x - 14, 0, 2160 - x + 14, 3840), fill=scenes.LAV)
    scenes.motes(im, now); badge(im)
    tail = (now - (total - LOOP)) / (LOOP - 1 / FPS)
    if tail > 0:                          # ends exactly on the first frame
        first = picture(0.0, "hook"); scenes.motes(first, 0.0); badge(first); im = Image.blend(im, first, S(tail))
    return im

def grouped(words):
    weak = {"a", "the", "of", "to", "in", "it", "as", "and", "is", "your", "so", "not", "an", "from", "you", "that", "how"}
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
Style: Cap,Montserrat Black,86,&H00FFFFFF,&H00FFFFFF,&H00180A10,&H80000000,0,0,0,0,100,100,0,0,1,8,4,2,40,40,420,1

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
            txt = " ".join(("{\\c&HFF8CB4&}%s{\\c&HFFFFFF&}" % clean(words[k])) if k == i else clean(words[k]) for k in g)
            out.append("Dialogue: 0,%s,%s,Cap,,0,0,0,,{\\an5\\pos(540,1475)}%s" % (stamp(a), stamp(b), txt))
    open("out/captions.ass", "w").write(head + "\n".join(out) + "\n")
    widest = max(font(86).getlength(" ".join(clean(words[k]) for k in g)) for g in groups)
    return widest, spans

def sound(voice, total):
    """Original score: low drone, heartbeat, crash, rewind, muffled recall, silence before reveals."""
    n = int(total * SR); r = np.random.default_rng(7); out = np.zeros(n)
    def tm(d): return np.arange(int(d * SR)) / SR
    def add(at, x): np.add.at(out, (int(max(at, 0) * SR) + np.arange(len(x))) % n, x)
    def noise(d, width): return np.convolve(r.standard_normal(int(d * SR)), np.ones(width) / width, "same")
    t = tm(total)
    out += (np.sin(2 * np.pi * 49 * t) + 0.6 * np.sin(2 * np.pi * 73.6 * t) + 0.3 * np.sin(2 * np.pi * 98.5 * t)) * (0.034 + 0.012 * np.sin(2 * np.pi * t / 8))
    def crash_hit(at, vol=1.0):
        k = tm(1.1); add(at, (np.sin(2 * np.pi * 48 * k) * np.exp(-4.5 * k) + noise(1.1, 14) * 2.2 * np.exp(-7 * k)) * np.minimum(1, k / 0.002) * 0.55 * vol)
        for f in (311, 523, 877):
            k = tm(0.7); add(at + 0.02, np.sin(2 * np.pi * f * k) * np.exp(-7 * k) * 0.05 * vol)
    def heart(a, b, vol=0.4):
        for at in np.arange(a, b, 0.86):
            for off, v in ((0, 1.0), (0.22, 0.65)):
                k = tm(0.22); add(at + off, np.sin(2 * np.pi * 54 * k) * np.exp(-17 * k) * np.minimum(1, k / 0.01) * vol * v)
    def whoosh(at, d=0.3, vol=0.3):
        k = tm(d); add(at, noise(d, 10) * np.sin(np.pi * k / d) ** 2 * vol)
    def ping(at, f, vol=0.12):
        k = tm(0.35); add(at, np.sin(2 * np.pi * f * k) * np.exp(-11 * k) * vol)
    crash_hit(0.02)
    for name in SHOTS[1:]: whoosh(T[name] - 0.12)
    ping(T["trap"] + 0.3, 660)
    start, gap = T["gap_rewind"]
    for i in range(3): ping(start + i * gap / 3, 990, 0.2)
    span = end_of("rewind") - T["rewind"]
    k = tm(span * 0.3); add(T["rewind"], np.sin(2 * np.pi * (900 * k - 300 * k * k / k[-1])) * (0.5 + 0.5 * np.sin(2 * np.pi * 14 * k)) * 0.09)
    crash_hit(T["rewind"] + span * (0.3 + 0.7 * 0.7 / 2.6), 0.8)
    s, e = T["rewrite"], end_of("rewrite")
    heart(s, e); whoosh(s + (e - s) * 0.08, 1.1, 0.35)
    k = tm(e - s); add(s, noise(e - s, 90) * 1.2 * np.sin(np.pi * k / k[-1]))        # muffled, under-water recall
    for i in range(14): ping(s + (e - s) * (0.55 + 0.028 * i), 2400 + (i * 331) % 1500, 0.04)
    s, e = T["numbers"], end_of("numbers")
    for i in range(16): ping(s + (e - s) * (0.2 + 0.02 * i), 1500, 0.06)
    for i in range(7): ping(s + (e - s) * (0.62 + 0.025 * i), 1100, 0.06)
    heart(T["repeat"], end_of("repeat"), 0.5)
    for i in range(3): ping(T["defense"] + (end_of("defense") - T["defense"]) * (0.14 + 0.09 * i), 1320, 0.14)
    for name in ("rewrite", "real"):                                                   # dead silence, then a low hit
        a, g = T["gap_" + name]
        out[int(a * SR):int((a + g) * SR)] *= 0.05
        k = tm(0.8); add(a + g, np.sin(2 * np.pi * 52 * k) * np.exp(-5 * k) * 0.35)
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
        ("length 62-90 s", 62 <= length <= 90, "%.1f s" % length),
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
How one question can rewrite what you remember.
Source: Loftus & Palmer (1974), Reconstruction of automobile destruction, Journal of Verbal Learning and Verbal Behavior 13, 585-589.
The study tested the wording of questions on film witnesses. It did not study manipulators or relationships;
those examples apply the idea to everyday life.
All visuals and music are original. Narration uses a synthetic voice (turn on the AI-content label).

TITLE IDEAS:
1. Did you see broken glass?
2. One question can rewrite your memory

#darkpsychology #humanbehavior #manipulation #memory #mindveil
"""

def thumbnail(mark):
    im, c = scenes.stage(1.0, 1.08); scenes.crash(c, 0.09); ui = Canvas(im)
    ui.text(540, 420, "DID YOU SEE", 120, stroke=6); ui.text(540, 570, "GLASS?", 230, scenes.HOT, stroke=8)
    badge(im); return mark.draw(im, 1.0)

def main():
    os.makedirs("out", exist_ok=True)
    words = " ".join(b["text"] for b in CFG["beats"]).split()
    voice = pace(speak(), len(words)); length = duration(voice)
    wpm = len(words) / length * 60
    times = align(words, heard_words(voice), length)
    voice, times = add_gaps(voice, words, times); length = duration(voice)
    total = round((length + LOOP) * FPS) / FPS
    if length - times[-1][1] > 2.0 or not 55 <= total <= 100: raise SystemExit("Timing wrong: %.1f s" % total)
    T["end"] = total
    widest, spans = captions(words, times); sound(voice, total)
    open("out/CREDITS.txt", "w").write(CREDITS)
    thumbnail(Glass(HERE + "/emblem_white.png")).save("out/thumbnail.jpg", quality=93)
    render(total)
    run("ffmpeg", "-v", "error", "-y", "-i", "out/full_4k.mp4", "-vf", "scale=540:960:flags=lanczos", "-c:v", "libx264", "-preset", "medium", "-crf", "23", "-c:a", "copy", "-movflags", "+faststart", "out/preview.mp4")
    contact_sheet()
    ok, report = quality_gate(widest, spans, wpm)
    if not ok:
        telegram("sendMessage", "text", "MINDVEIL held back by the quality gate:\n" + report)
        telegram("sendDocument", "document", "out/contact_sheet.jpg", "Key shots")
        raise SystemExit("Quality gate failed")
    telegram("sendMessage", "text", "MINDVEIL ready. The 4K file is in the Actions artifact.\n" + report)
    telegram("sendVideo", "video", "out/preview.mp4", "540p preview")
    telegram("sendDocument", "document", "out/contact_sheet.jpg", "Key shots")
    telegram("sendDocument", "document", "out/thumbnail.jpg", "Thumbnail")
    telegram("sendDocument", "document", "out/CREDITS.txt", "Description and source")

if __name__ == "__main__":
    try: main()
    except BaseException as e:
        telegram("sendMessage", "text", "MINDVEIL render failed: %s %s" % (type(e).__name__, str(e)[:600])); raise
