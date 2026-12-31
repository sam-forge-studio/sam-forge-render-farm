#!/usr/bin/env python3
"""UNFOLDED episode 1: the Mona Lisa theft. Voice -> word timing -> cinematic shots -> captions -> 4K -> Telegram."""
import os, sys, json, math, wave, base64, hashlib, subprocess, urllib.request, urllib.error
import numpy as np
from PIL import Image, ImageDraw
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from lib import *
from scenes import *
from mark import Glass
FPS, LOOP, INTRO = 30, 0.45, 0.35
CFG = json.load(open(HERE + "/script.json"))
MODELS = ("gemini-3.8-flash-lite-tts", "gemini-3.8-flash-tts")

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
    raise SystemExit("Voice Unfolded C not found. Saved voices under this key: " + (", ".join(v.get("display_name", "?") for v in found) or "none"))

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
        telegram("sendMessage", "text", "UNFOLDED voice made with " + model); return path
    raise SystemExit("Voice failed. " + " | ".join(errors))

# one shot per beat of the script, found by its first three words
KEYS = {b["shot"]: " ".join(b["text"].split()[:3]) for b in CFG["beats"]}
GAPS = {"found": 0.5, "arrest": 0.5, "reveal": 0.6}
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
    r = find(plain, "The painting is", 0); cuts.append(("reveal", r, (times[r - 1][1] + times[r][0]) / 2)); cuts.sort(key=lambda c: c[1])
    with wave.open(voice) as w: p = w.getparams(); a = np.frombuffer(w.readframes(p.nframes), np.int16)
    parts, last, added = [np.zeros(int(INTRO * p.framerate), np.int16)], 0, INTRO
    times = [(s + INTRO, e + INTRO) for s, e in times]
    for name, i, cut_at in cuts:
        k = int(cut_at * p.framerate); parts += [a[last:k], np.zeros(int(GAPS[name] * p.framerate), np.int16)]; last = k
        T["gap_" + name] = cut_at + added; added += GAPS[name]
        times[i:] = [(s + GAPS[name], e + GAPS[name]) for s, e in times[i:]]
    with wave.open("out/voice_gaps.wav", "wb") as w: w.setparams(p); w.writeframes(np.concatenate(parts + [a[last:]]).tobytes())
    return "out/voice_gaps.wav", times

SHOTS = tuple(KEYS)

def shot_of(now):
    name = [s for s in SHOTS if T[s] <= now + 1e-6]
    return name[-1] if name else "hook"

def end_of(name):
    i = SHOTS.index(name); return T[SHOTS[i + 1]] if i + 1 < len(SHOTS) else T["end"]

def picture(now, name):
    k = min(max((now - T[name]) / max(end_of(name) - T[name], 0.1), 0), 1)
    NOW[0] = now
    if "gap_reveal" in T: REVEAL[0] = (T["gap_reveal"] + GAPS["reveal"] - T["arrest"]) / max(end_of("arrest") - T["arrest"], 0.1)
    im = globals()["shot_" + name](now, k); dust(ImageDraw.Draw(im), now)
    return im

def camera(name, k):
    keys = CAM.get(name, [(0, 1.0, 540, 960), (1, 1.05, 540, 960)])
    for a, b in zip(keys, keys[1:]):
        if k < b[0]:
            t = S((k - a[0]) / (b[0] - a[0])); return [a[n] + (b[n] - a[n]) * t for n in (1, 2, 3)]
    return list(keys[-1][1:])

def view(now, name):
    """scene, then camera move, then the headline on top so a close-up never cuts it"""
    im = picture(now, name); k = (now - T[name]) / max(end_of(name) - T[name], 0.1)
    z, cx, cy = camera(name, k)
    step = int((now - T[name]) / 2.0); since = now - T[name] - step * 2.0     # a punch-in every 2 s
    if step: z *= 1 + 0.045 * (S(since / 0.16) if step % 2 else 1 - S(since / 0.16))
    w, h = W / z, H / z; x = min(max(cx - w / 2, 0), W - w); y = min(max(cy - h / 2, 0), H - h)
    im = im.resize((W, H), Image.BICUBIC, box=(x, y, x + w, y + h))
    d = ImageDraw.Draw(im)
    if name in HEADS: head(d, *HEADS[name])
    d.rounded_rectangle((60, 90, 300, 150), 10, outline=ROSE, width=4)          # series badge
    d.text((180, 120), "CASE 001", font=font(34), fill=WHITE, anchor="mm")
    return im

def final(now, total):
    name = shot_of(now); im = view(now, name)
    i = SHOTS.index(name); q = (now - T[name]) / 0.28
    if i and q < 1:                                   # clean wipe: the two shots never overlap
        x = int(W * S(q)); old = view(T[name] - 0.001, SHOTS[i - 1])
        old.paste(im.crop((0, 0, x, H)), (0, 0)); ImageDraw.Draw(old).rectangle((x - 8, 0, x + 8, H), fill=ROSE); im = old
    tail = (now - (total - LOOP)) / (LOOP - 1 / FPS)
    if tail > 0: im = Image.blend(im, view(0.0, "hook"), S(tail))      # ends exactly on the first frame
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
        stop = times[g[-1]][1] + 0.12
        if gi + 1 < len(groups): stop = min(stop, times[groups[gi + 1][0]][0])
        for n, i in enumerate(g):
            a = max(times[i][0], last)
            b = max(times[g[n + 1]][0] if n + 1 < len(g) else stop, a + 0.04); last = b
            txt = " ".join(("{\\c%s}%s{\\c&HFFFFFF&}" % (ass_colour((214, 92, 112)), words[k].upper().strip(".,?"))) if k == i else words[k].upper().strip(".,?") for k in g)
            out.append("Dialogue: 0,%s,%s,Cap,,0,0,0,,{\\an5\\pos(540,1475)}%s" % (stamp(a), stamp(b), txt))
    open("out/captions.ass", "w").write(head + "\n".join(out) + "\n")


def sound(voice, total):
    """Original score: low drone, clock ticks, deep hits on reveals."""
    n = int(total * SR); r = np.random.default_rng(11); out = np.zeros(n)
    def tm(d): return np.arange(int(d * SR)) / SR
    def add(at, x): np.add.at(out, (int(max(at, 0) * SR) + np.arange(len(x))) % n, x)
    t = tm(total)
    out += (np.sin(2 * np.pi * 55 * t) + 0.6 * np.sin(2 * np.pi * 82.5 * t) + 0.35 * np.sin(2 * np.pi * 110.4 * t)) * (0.035 + 0.012 * np.sin(2 * np.pi * t / 7))
    for i, at in enumerate(np.arange(0, total - 0.1, 0.5)):
        k = tm(0.05); add(at, np.sin(2 * np.pi * (2100 if i % 2 else 1600) * k) * np.exp(-110 * k) * 0.07)
    def noise(d, width):
        return np.convolve(r.standard_normal(int(d * SR)), np.ones(width) / width, "same")
    def effect(kind, at):
        if kind == "steps":
            for n in range(4):
                k = tm(0.12); add(at + n * 0.33, (noise(0.12, 30) * 1.6 + np.sin(2 * np.pi * 90 * k)) * np.exp(-35 * k) * 0.3)
        elif kind == "thud":
            k = tm(0.9); add(at, (np.sin(2 * np.pi * 52 * k) * np.exp(-5 * k) + noise(0.9, 8) * np.exp(-28 * k)) * np.minimum(1, k / 0.003) * 0.6)
        elif kind == "paper":
            k = tm(0.35); add(at, noise(0.35, 3) * np.sin(np.pi * k / 0.35) * np.abs(np.sin(2 * np.pi * 17 * k)) * 0.22)
        elif kind == "lift":
            k = tm(0.45); add(at, noise(0.45, 16) * np.sin(np.pi * k / 0.45) ** 2 * 0.5)
        else:
            for n in (0, 0.09):
                k = tm(0.06); add(at + n, np.sin(2 * np.pi * 900 * k) * np.exp(-80 * k) * 0.25)
    for name in SHOTS:
        for when, kind in CUES.get(name, []):
            effect(kind, T[name] + when * (end_of(name) - T[name]))
        k = tm(0.3); add(T[name] - 0.1, noise(0.3, 10) * np.sin(np.pi * k / 0.3) ** 2 * 0.3)
    a, b = int(T["gap_reveal"] * SR), int((T["gap_reveal"] + GAPS["reveal"]) * SR)
    out[a:b] *= 0.0                                   # dead silence, then the hit
    effect("thud", T["gap_reveal"] + GAPS["reveal"])
    np.repeat((np.tanh(out * 0.9) * 30000).astype(np.int16), 2).tofile("out/fx.raw")
    run("ffmpeg", "-v", "error", "-y", "-i", voice, "-f", "s16le", "-ar", str(SR), "-ac", "2", "-i", "out/fx.raw", "-filter_complex",
        "[0:a]acompressor=threshold=0.09:ratio=3:attack=8:release=160,loudnorm=I=-14:TP=-2:LRA=7,aresample=48000,apad,aformat=channel_layouts=stereo,asplit[v][key];[1:a]apad,volume=-10dB,equalizer=f=2200:t=q:w=0.8:g=-4[m];"
        "[m][key]sidechaincompress=threshold=0.04:ratio=3:attack=30:release=350[d];[v][d]amix=inputs=2:duration=longest:normalize=0,loudnorm=I=-14:TP=-2:LRA=11,aresample=48000,alimiter=limit=0.8:level=false[a]",
        "-map", "[a]", "-t", "%.3f" % total, "-c:a", "aac", "-b:a", "192k", "out/mix.m4a")

CREDITS = """PASTE INTO THE VIDEO DESCRIPTION:
All visuals and music are original illustrations. Narration uses a synthetic voice (turn on the AI-content label).
Sources: history.com/articles/the-heist-that-made-the-mona-lisa-famous
en.wikipedia.org/wiki/Vincenzo_Peruggia
nationalgeographic.com/history/article/louvre-museum-robbery-mona-lisa

TITLE IDEAS:
1. The day the Mona Lisa vanished
2. He stole the Mona Lisa and police let him go

#truecrime #history #monalisa #unfolded
"""

def thumbnail(mark):
    im, d = stage(2.0, False); frame(d, 0, True)
    text(d, (540, 330), "STOLEN", 210); text(d, (540, 500), "THE MONA LISA", 90, ROSE)
    stamp_mark(d, 1420, "MISSING", 1.0)
    return mark.draw(im, 1.0)

def main():
    os.makedirs("out", exist_ok=True)
    words = " ".join(b["text"] for b in CFG["beats"]).split()
    voice = pace(speak(), len(words)); length = duration(voice)
    times = align(words, heard_words(voice), length)
    voice, times = add_gaps(voice, words, times); length = duration(voice)
    total = round((length + LOOP) * FPS) / FPS
    if length - times[-1][1] > 2.0 or not 61 <= total <= 100: raise SystemExit("Timing wrong: %.1f s" % total)
    plan(words, times, total); captions(words, times); sound(voice, total)
    open("out/CREDITS.txt", "w").write(CREDITS)
    mark = Glass(HERE + "/emblem_white.png")
    thumbnail(mark).save("out/thumbnail.jpg", quality=92)
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "%dx%d" % (W, H), "-r", str(FPS), "-i", "-", "-i", "out/mix.m4a",
        "-vf", "vignette=PI/6,noise=c0s=4:c0f=t,scale=2160:3840:flags=lanczos,unsharp=5:5:0.4,ass=out/captions.ass:fontsdir=fonts,format=yuv420p",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-maxrate", "24M", "-bufsize", "48M", "-c:a", "copy", "-movflags", "+faststart", "out/full_4k.mp4"], stdin=subprocess.PIPE)
    for f in range(int(round(total * FPS))):
        enc.stdin.write(mark.draw(final(f / FPS, total), f / FPS).tobytes())
        if f % 300 == 0: print("[render]", f, flush=True)
    enc.stdin.close()
    if enc.wait(): raise SystemExit("ffmpeg failed")
    run("ffmpeg", "-v", "error", "-y", "-i", "out/full_4k.mp4", "-vf", "scale=540:960", "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-c:a", "copy", "-movflags", "+faststart", "out/preview.mp4")
    telegram("sendMessage", "text", "UNFOLDED ready: %.0f seconds. 4K file is in the Actions artifact." % total)
    telegram("sendVideo", "video", "out/preview.mp4", "Preview")
    telegram("sendDocument", "document", "out/thumbnail.jpg", "Thumbnail")
    telegram("sendDocument", "document", "out/CREDITS.txt", "Description credits")

if __name__ == "__main__":
    try: main()
    except BaseException as e:
        telegram("sendMessage", "text", "UNFOLDED render failed: %s %s" % (type(e).__name__, str(e)[:600])); raise
