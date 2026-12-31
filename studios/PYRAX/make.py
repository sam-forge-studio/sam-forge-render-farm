#!/usr/bin/env python3
"""Tsunami short: Gemini voice (Charon) -> word timing -> drawn scenes -> captions -> 4K + Telegram."""
import multiprocessing, functools, hashlib, os, io, re, glob, json, math, time, wave, base64, subprocess, urllib.request
from difflib import SequenceMatcher
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageChops
import fx, scenes as sc, real, angles, v5, overlay

HERE = os.path.dirname(os.path.abspath(__file__))
W, H, FPS, WPM, SR, LOOP = 1080, 1920, 30, 140, 48000, 0.7
CFG = json.load(open(HERE + "/script.json"))

def run(*args):
    return subprocess.run(args, check=True, capture_output=True, text=True).stdout

def get(url, headers=None, data=None):
    req = urllib.request.Request(url, data=data, headers=dict({"User-Agent": "cosmara/1.0"}, **(headers or {})))
    for attempt in range(4):
        try:
            return urllib.request.urlopen(req, timeout=300).read()
        except urllib.error.HTTPError as e:
            if e.code < 500:
                raise
            time.sleep(10 * (attempt + 1))
        except Exception as e:
            print("[GET]", url[:90], e, flush=True); time.sleep(10 * (attempt + 1))
    raise SystemExit("Could not reach " + url[:90])

def duration(path):
    return float(run("ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path))

def norm(w):
    return re.sub(r"[^a-z0-9]", "", w.lower())

def heard_words(path):
    from faster_whisper import WhisperModel
    model = WhisperModel("base.en", device="cpu", compute_type="int8")
    # hand over raw samples (made by ffmpeg), so faster-whisper never opens the file with PyAV
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-f", "f32le", "-ac", "1", "-ar", "16000", "-"],
                         check=True, capture_output=True).stdout
    audio = np.frombuffer(raw, np.float32).copy()
    # listen in short pieces cut at pauses, so the word times cannot drift over a long recording
    log = subprocess.run(["ffmpeg", "-i", path, "-af", "silencedetect=n=-35dB:d=0.2", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    starts = [float(x) for x in re.findall(r"silence_start: ([\d.]+)", log)]
    ends = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", log)]
    cuts = [0.0]
    for a, b in zip(starts, ends):
        if (a + b) / 2 - cuts[-1] >= 10:
            cuts.append((a + b) / 2)
    cuts.append(len(audio) / 16000)
    out = []
    for a, b in zip(cuts, cuts[1:]):
        segs, _ = model.transcribe(audio[int(a * 16000):int(b * 16000)], word_timestamps=True, condition_on_previous_text=False)
        out += [(w.word.strip(), a + w.start, a + w.end) for s in segs for w in s.words]
    return out

def align(words, heard, total):
    times = [None] * len(words)
    sm = SequenceMatcher(None, [norm(w) for w in words], [norm(h[0]) for h in heard], autojunk=False)
    for a, b, n in sm.get_matching_blocks():
        for i in range(n):
            times[a + i] = (heard[b + i][1], heard[b + i][2])
    if sum(t is not None for t in times) < 0.7 * len(words):
        raise SystemExit("Voice does not match the script closely enough; delete the cache and run again")
    i = 0
    while i < len(words):                        # fill gaps (numbers are heard as digits)
        if times[i] is None:
            j = i
            while j < len(words) and times[j] is None:
                j += 1
            start = times[i - 1][1] if i else 0.0
            end = times[j][0] if j < len(words) else total
            weight = np.cumsum([0] + [len(words[k]) + 1 for k in range(i, j)]).astype(float)
            for k in range(i, j):
                times[k] = (start + (end - start) * weight[k - i] / weight[-1], start + (end - start) * weight[k - i + 1] / weight[-1])
            i = j
        else:
            i += 1
    return times

def stamp(t):
    return "%d:%02d:%05.2f" % (t // 3600, t % 3600 // 60, t % 60)

def captions(words, times):
    head = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 2

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Hook,Anton,150,&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,0,0,0,0,100,100,1,0,1,9,5,2,40,40,500,1
Style: Cap,Montserrat Black,108,&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,0,0,0,0,100,100,0,0,1,9,5,2,40,40,500,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    weak = {"a","the","with","about","of","to","for","that","can","and","her","is","in","on","or","if","an","so","be","do","not","ten","five","one","two"}
    groups, g = [], []
    for i, w in enumerate(words):
        g.append(i)
        size = sum(len(words[k]) + 1 for k in g)
        if w[-1] in ".?,!" or len(g) >= 4 or words[i + 1:i + 2] == ["saving"] or (size >= 11 and norm(w) not in weak):
            groups.append(g); g = []
    if g:
        groups.append(g)
    lines, spans = [], []
    for gi, g in enumerate(groups):
        stop = times[g[-1]][1] + 0.12
        if gi + 1 < len(groups):
            stop = min(stop, times[groups[gi + 1][0]][0])
        for n, i in enumerate(g):
            a = times[i][0]
            b = times[g[n + 1]][0] if n + 1 < len(g) else stop
            def show(k):
                w = norm(words[k])
                big = w in ("strange", "up", "run")
                tags = ("\\fscx128\\fscy128" if big else "") + ("\\c&H285BE4&" if k == i else "")
                return ("{%s}%s{\\r}" % (tags, words[k].upper().strip(".,?!"))) if tags else words[k].upper().strip(".,?!")
            hook = times[g[0]][0] < 3
            size = 118 if hook else 108
            wide = lambda s: overlay.font(s).getlength(" ".join(words[k].upper().strip(".,?!") for k in g)) * (1.12 if any(norm(words[k]) in ("strange", "up", "run") for k in g) else 1)
            while wide(size) > 960: size -= 4
            spans.append(wide(size))
            text = "{\\fs%d}" % size + " ".join(show(k) for k in g).replace("{\\r}", "{\\r\\fs%d}" % size)
            lines.append((a, b, "Cap", text))
    starts = []                                  # one caption on screen at a time, never two stacked
    for a, _, _, _ in lines:
        starts.append(round(max(a, starts[-1] + 0.04 if starts else 0.0), 2))
    out, shown = [], []
    for k, (a, b, style, text) in enumerate(lines):
        end = max(b, starts[k] + 0.04)
        if k + 1 < len(lines):
            end = min(end, starts[k + 1])
        shown.append((starts[k], end))
        out.append("Dialogue: 0,%s,%s,%s,,0,0,0,,%s" % (stamp(starts[k]), stamp(end), style, text))
    open("out/captions.ass", "w").write(head + "\n".join(out) + "\n")
    return max(spans), shown

def telegram(method, field, value, caption=""):
    token, chat = os.environ.get("TELEGRAM_BOT_TOKEN"), os.environ.get("TELEGRAM_CHAT_ID")
    if not token or not chat:
        return
    cmd = ["curl", "-sS", "--max-time", "900", "-K", "-", "--form-string", "chat_id=" + chat]
    if field == "text":
        cmd += ["--form-string", "text=" + value]
    else:
        cmd += ["--form-string", "caption=" + caption, "-F", "%s=@%s" % (field, value)]
    r = subprocess.run(cmd, input='url = "https://api.telegram.org/bot%s/%s"\n' % (token, method), capture_output=True, text=True)
    print("[telegram]", method, "ok" if '"ok":true' in r.stdout else "FAILED " + (r.stdout or r.stderr)[:200])

def find_voice(key, name):
    """Ask Gemini for the saved voice by its name, so no ID is ever typed by hand."""
    found, page = [], ""
    while True:
        d = json.loads(get("https://generativelanguage.googleapis.com/v1beta/voices?type=prompted" + page, {"x-goog-api-key": key}))
        found += [v for v in d.get("voices", []) if v.get("display_name") == name]
        token = d.get("next_page_token") or d.get("nextPageToken")
        if not token:
            break
        page = "&page_token=" + token
    if not found:
        raise SystemExit("No saved voice called %s. Run the PYRAX Voice Test with the same key." % name)
    best = max(found, key=lambda v: v.get("create_time") or v.get("created") or "")
    if len(found) > 1:
        print("[voice] %d voices are called %s, using the newest" % (len(found), name))
    print("[voice] found", name, best["id"])
    return best["id"]

def speak():
    path, tag = "out/voice_raw.wav", hashlib.sha1(json.dumps(CFG).encode()).hexdigest()
    if os.path.exists(path) and os.path.exists("out/voice_raw.hash") and open("out/voice_raw.hash").read() == tag:
        print("[voice] using the saved recording"); return path
    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        raise SystemExit("GEMINI_API_KEY is not set")
    content = [{"type": "text", "text": b["text"], "annotations": [{"type": "speech_metadata", "style": CFG["style_base"] + " " + b["style"]}]} for b in CFG["beats"]]
    voice_id = find_voice(key, CFG["voice_name"])
    errors = []
    for model in ("gemini-3.8-flash-tts", "gemini-3.8-flash-lite-tts"):
        body = json.dumps({"model": model, "input": [{"type": "user_input", "content": content}], "response_format": {"type": "audio"},
                           "generation_config": {"speech_config": [{"voice": voice_id}]}}).encode()
        try:
            d = json.loads(get("https://generativelanguage.googleapis.com/v1beta/interactions",
                               {"x-goog-api-key": key, "Content-Type": "application/json"}, body))
            data = base64.b64decode([c["data"] for s in d["steps"] if s.get("type") == "model_output"
                                     for c in s.get("content", []) if c.get("type") == "audio"][-1])
        except urllib.error.HTTPError as e:
            errors.append("%s: %s %s" % (model, e.code, e.read()[:300].decode(errors="replace"))); continue
        except (KeyError, IndexError, SystemExit) as e:
            errors.append("%s: %s" % (model, e)); continue
        if data[:4] == b"RIFF":
            open(path, "wb").write(data)
        else:
            with wave.open(path, "wb") as w:
                w.setnchannels(1); w.setsampwidth(2); w.setframerate(24000); w.writeframes(data)
        open("out/voice_raw.hash", "w").write(tag)
        print("[voice]", model, "PYRAX C"); telegram("sendMessage", "text", "Voice made with " + model); return path
    raise SystemExit("Voice failed. " + " | ".join(errors))

def pace(raw, nwords):
    run("ffmpeg", "-v", "error", "-y", "-i", raw, "-af", "silenceremove=start_periods=1:start_threshold=-45dB,areverse,silenceremove=start_periods=1:start_threshold=-50dB:start_silence=0.15,areverse", "out/voice_trim.wav")
    have = duration("out/voice_trim.wav")
    factor = min(max(WPM / (nwords / have * 60), 0.8), 1.15)
    if have / factor < 62.0:
        factor = have / 62.5
    run("ffmpeg", "-v", "error", "-y", "-i", "out/voice_trim.wav", "-af", "atempo=%.4f" % factor, "-ar", str(SR), "-ac", "1", "out/voice.wav")
    print("[voice] %.1f s at %.0f wpm (tempo x%.2f)" % (have / factor, nwords / have * factor * 60, factor))
    return "out/voice.wav"

# (words that start the shot, scene, big label)
# (words that start the shot, scene, big label)
SHOTS = [("The sea", "gone", "SHE SAW IT COMING"), ("You may", "gone", "MINUTES"),
         ("How fast", "guess", None), ("December", "tilly", "DECEMBER 2004"), ("Ten year", "close", "TILLY SMITH, 10"), ("the water", "eyes", None), ("like the", "close", None),
         ("Two weeks", "lesson", "2 WEEKS EARLIER"),
         ("Far away", "map", "2 HOURS AWAY"), ("a giant", "section", "EARTHQUAKE"), ("and lifted", "section", None), ("That wave", "section", None),
         ("In deep", "section", "500 MPH"), ("yet be", "section", "ABOUT 1 FOOT"),
         ("Near the", "section", None), ("it slows", "section", "IT SLOWS"), ("Up", "section", "UP"),
         ("Tilly told", "tug", "SHE SPOKE UP"), ("She is", "uphill", "ABOUT 100 SAVED"),
         ("So if", "quake2", "SHAKING?"), ("if the", "low", "ROARING?"), ("or pulls", "back", "PULLING BACK?"),
         ("do not", "back", "DON'T GO LOOK"), ("Don't wait", "escape", None), ("Run for", "top", "HIGH GROUND"),
         ("Run for", "top", None), ("More waves", "ruin", "FOR HOURS"), ("so stay", "sign", None), ("Because one", "beach", None)]
SHOTS = [s for i, s in enumerate(SHOTS) if not (s[0] == "Run for" and s[2] is None)]

def font(size):
    """scene font"""
    for p in ("fonts/Montserrat-Black.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"):
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default(size)

def zoom(im, z, dx=0, dy=0):
    s = 1 / z
    return im.transform((W, H), Image.AFFINE, (s, 0, W * (1 - s) / 2 + dx, 0, s, H * (1 - s) / 2 + dy), Image.BILINEAR)

class Film:
    def __init__(self, plan, total):
        self.plan, self.total = plan, total
        self.grain = [Image.fromarray(np.clip(128 + np.random.default_rng(i).normal(0, 4, (960, 540)), 0, 255).astype(np.uint8)).resize((W, H)).convert("RGB") for i in range(6)]
        self.groups = []                                 # neighbouring shots of one scene share one clock
        for p in plan:
            if self.groups and self.groups[-1][0] == p["pic"]: self.groups[-1][2] = p["end"]
            else: self.groups.append([p["pic"], p["start"], p["end"]])

    def scene(self, i, now):
        pic, a, b = self.groups[i]
        age = now - a; k = min(max(age / (b - a), 0), 1)
        if pic == "gone": return real.photo("wave", k, font)
        if pic == "guess": return real.photo("wave", k, font).point(lambda v: int(v * 0.3))
        if pic == "ruin": return real.photo("ruin", k, font)
        if pic == "sign": return real.photo("sign", k, font) if "sign" in real.loaded else v5.uphill(now, k)
        if pic == "section": return v5.section(now, age, font)
        if pic == "tilly": return v5.family(now, k)
        if pic == "close": return v5.closeup(now, k)
        if pic == "eyes": return v5.face(now, k)
        if pic == "tug": return v5.tug(now, k)
        if pic == "uphill": return v5.uphill(now, k)
        if pic == "back": return v5.drawback(now, k)
        if pic == "lesson": return v5.classroom(now, k, font)
        if pic in ("low", "top"): return getattr(angles, pic)(now, k)
        if pic == "map":                                  # match cut: froth rings turn into wave rings
            im = real.map_shot(age, k, font)
            if age < 0.7:
                d = ImageDraw.Draw(im); q = real.xy(95.9, 3.3); u = sc.S(age / 0.7); r = np.random.default_rng(11)
                for i in range(60):
                    x, y = r.uniform(0, W), r.uniform(0.5, 0.7) * H
                    x, y, s = x + (q[0] - x) * u, y + (q[1] - y) * u, 14 * (1 - u) + 3
                    d.ellipse((x - s, y - s, x + s, y + s), outline=(245, 240, 232), width=4)
            return im
        if pic == "beach": return v5.front_palms(v5.shore_bg(now, 0.7 * sc.S(age / (b - a)) if b >= self.total - 0.1 else 0.0, "gold"), now)
        if pic == "quake2": return sc.quake(now, age + 1.4)
        return v5.uphill(now, k)

    def frame(self, now):
        g = self.groups
        i = max(n for n, x in enumerate(g) if x[1] <= now + 1e-6)
        im = self.scene(i, now)
        t = (now - g[i][1]) / 0.3
        if i and t < 1:                                  # punch through the cut
            im = Image.blend(zoom(self.scene(i - 1, now), 1 + 0.35 * sc.S(t)), zoom(im, 1.18 - 0.18 * sc.S(t)), sc.S(t))
        pic, a, b = g[i]
        k = (now - a) / (b - a)
        shake = 14 * math.exp(-1.6 * max(now - a - 1.2, 0)) * (pic == "section" and now - a > 1.2) + 9 * (pic == "low")
        im = zoom(im, 1.03 + 0.07 * k, shake * math.sin(now * 47), shake * math.cos(now * 59))
        return im

    def final(self, now):
        im = self.frame(now)
        tail = (now - (self.total - LOOP)) / LOOP
        if tail > 0:                                     # land exactly on the first frame
            im = Image.blend(im, self.frame(0.0), sc.S(tail))
        return ImageChops.add(im, self.grain[int(now * FPS) % 6], 1.0, -128)

def score(plan, total):
    n = int(total * SR); r = np.random.default_rng(5); out = np.zeros(n)
    def add(at, x):
        np.add.at(out, (int(at * SR) + np.arange(len(x))) % n, x)        # wraps, so the loop is seamless
    def T(d): return np.arange(int(d * SR)) / SR
    def noise(d, k): return np.convolve(r.standard_normal(int(d * SR)), np.ones(k) / k, "same") * math.sqrt(k)
    def fade(x, a, b):
        u = np.arange(len(x)) / SR; return x * np.minimum(1, u / a) * np.minimum(1, u[::-1] / b)
    def hit(f, d, amp):
        u = T(d); return (np.sin(2 * np.pi * f * u * (1 - 0.15 * u / d)) * np.exp(-2.5 * u) + noise(d, 120) * np.exp(-8 * u) * 0.4) * np.minimum(1, u / 0.004) * amp
    first = lambda name: next(p["start"] for p in plan if (p["label"] == "EARTHQUAKE" if name == "quake" else p["pic"] == name))
    for i, start in enumerate(np.arange(0, total, 4.0)):                   # slow dark chords
        d = min(5.0, total - start + 1)
        for f in ((73.4, 110, 174.6), (58.3, 116.5, 146.8), (65.4, 98, 155.6), (55, 110, 164.8))[i % 4]:
            u = T(d); add(start, fade(sum(np.sin(2 * np.pi * f * h * u * 1.001 ** h) / h ** 2 for h in (1, 2, 3, 4)), 1.2, 1.2) * 0.04)
    g0 = next(p for p in plan if p["pic"] == "guess")
    for i in range(3): add(g0["end"] - 1.2 + i * 0.4, fade(np.sin(2 * np.pi * 1320 * T(0.12)), 0.005, 0.08) * 0.14)
    u = T(total); add(0, noise(total, 40) * (0.035 + 0.025 * np.sin(2 * np.pi * u / 5.3)))     # surf
    add(0, hit(42, 2.5, 0.5))
    q = first("quake") + 1.4
    add(q - 1.4, fade(noise(5, 500), 1.3, 2) * 0.35); add(q, hit(34, 3, 0.8))
    add(first("low") - 2.0, fade(noise(2.0, 8) * (T(2.0) / 2.0) ** 2.5, 0.01, 0.03) * 0.3)
    add(first("low"), hit(38, 3, 0.8)); add(first("low"), fade(noise(3.2, 25), 0.15, 1.2) * 0.3)
    for p in plan[1:]:
        add(p["start"] - 0.2, fade(noise(0.45, 14), 0.2, 0.2) * 0.07)
        if p["label"]: add(p["start"], hit(70, 1.2, 0.22))
    at = first("escape")
    while at < total - 5:
        add(at, hit(60, 0.3, 0.25)); add(at + 0.18, hit(55, 0.3, 0.16)); at += 0.55
    up = next(p["start"] for p in plan if p["label"] == "UP")
    out *= np.interp(np.arange(n) / SR, [0, up - 0.7, up - 0.5, up - 0.05, up, total], [1, 1, 0.0, 0.0, 1, 1])
    add(up, hit(32, 2.5, 0.7))
    hush = next(p["start"] for p in plan if p["pic"] == "lesson")
    at = next(p["start"] for p in plan if p["pic"] == "tilly")
    while at < hush - 1.2:                               # birds, then nothing
        for c in range(int(r.integers(2, 5))):
            u = T(0.09); add(at + c * 0.13, np.sin(2 * np.pi * (2600 + 900 * r.random() + 9000 * u) * u) * np.sin(np.pi * u / 0.09) * 0.07)
        at += r.uniform(0.5, 1.0)
    angles.camera_sounds(plan, total, add, T, noise, fade, hit, r)
    under = up - first("quake")
    add(first("quake"), fade(noise(under, 220), 0.8, 0.4) * 0.22)                 # muffled underwater rumble
    back = first("back"); t = np.arange(n) / SR
    out *= np.interp(t, [0, back - 0.15, back, back + 1.1, back + 1.3, total], [1, 1, 0.02, 0.02, 1, 1])   # the hush
    add(back + 1.2, fade(noise(2.6, 30), 0.5, 1.2) * 0.45); add(back + 1.2, hit(36, 2.5, 0.5))                # then the roar
    return np.tanh(out * 0.9)

def sound(voice, plan, total):
    np.repeat((score(plan, total) * 30000).astype(np.int16), 2).tofile("out/fx.raw")
    run("ffmpeg", "-v", "error", "-y", "-i", voice, "-f", "s16le", "-ar", str(SR), "-ac", "2", "-i", "out/fx.raw", "-filter_complex",
        "[0:a]acompressor=threshold=0.09:ratio=3:attack=8:release=160,loudnorm=I=-14:TP=-2:LRA=7,aresample=48000,apad,aformat=channel_layouts=stereo,asplit[v][key];[1:a]apad,volume=-13dB,equalizer=f=2200:t=q:w=0.8:g=-5[m];"
        "[m][key]sidechaincompress=threshold=0.03:ratio=5:attack=30:release=450[d];[v][d]amix=inputs=2:duration=longest:normalize=0,"
        "loudnorm=I=-14:TP=-2:LRA=11,aresample=48000,alimiter=limit=0.8:level=false[a]",
        "-map", "[a]", "-t", "%.3f" % total, "-c:a", "aac", "-b:a", "192k", "out/mix.m4a")

def add_gap(voice, words, times, gap=1.3):
    i = next(i for i in range(len(words)) if words[i] == "December")
    cut = (times[i - 1][1] + times[i][0]) / 2
    with wave.open(voice) as w: p = w.getparams(); a = np.frombuffer(w.readframes(p.nframes), np.int16)
    k = int(cut * p.framerate)
    with wave.open("out/voice_gaps.wav", "wb") as w:
        w.setparams(p); w.writeframes(np.concatenate([a[:k], np.zeros(int(gap * p.framerate), np.int16), a[k:]]).tobytes())
    times[i:] = [(s + gap, e + gap) for s, e in times[i:]]
    return "out/voice_gaps.wav", times

def build(words, times, total):
    plain, plan, at = [norm(w) for w in words], [], 0
    for phrase, pic, label in SHOTS:
        key = [norm(w) for w in phrase.split()]
        at = next((i for i in range(at, len(plain)) if plain[i:i + len(key)] == key), None)
        if at is None:
            raise SystemExit("Shot phrase not in script: " + phrase)
        plan.append({"start": max(0.0, times[at][0] - 0.08) if plan else 0.0, "pic": pic, "label": label}); at += 1
    at_of = lambda ph: next(plan[n] for n, s in enumerate(SHOTS) if s[0] == ph)["start"]
    v5.MARK.update(quake=at_of("a giant"), lift=at_of("and lifted"), deep=at_of("In deep"), foot=at_of("yet be"),
                   near=at_of("Near the"), up=at_of("Up"), end=at_of("Tilly told"))
    for i, p in enumerate(plan):
        p["end"] = plan[i + 1]["start"] if i + 1 < len(plan) else total
    return plan

CREDITS = """PASTE INTO THE VIDEO DESCRIPTION:
Real photos:
- Ao Nang, Thailand, 26 Dec 2004: David Rydevik, public domain (Wikimedia Commons). This is not Tilly's beach.
- Sumatra, 2 Jan 2005: U.S. Navy photo by Philip A. McDaniel, public domain (Wikimedia Commons).
- Evacuation sign, Nehalem, Oregon: Nathan Wood, USGS (public domain).
Map coastlines: Natural Earth (public domain), simplified. Other scenes are original illustrations.
Narration uses a synthetic voice (turn on the AI-content label).
Tilly Smith, Mai Khao beach, 26 December 2004: UN Office for Disaster Risk Reduction (undrr.org).
Safety: NOAA and weather.gov/safety/tsunami. Not an official warning; follow local authorities.

TITLE IDEAS:
1. A 10 year old saw this and cleared the beach
2. The sea is acting strange. What now?
3. The lesson that saved about 100 people
"""

PLAN = []
def picture(film, mark, now, plan, total):
    since = now - next(q["start"] for q in plan if q["label"] == "UP")
    im = mark.draw(film.final(now), now, 1 - since / 0.6 if 0 <= since < 0.6 else 0).resize((2160, 3840), Image.LANCZOS)
    overlay.draw(im, plan, 0.0 if now > total - LOOP / 2 else now)
    return im

def render_part(job):
    index, first, last, total = job
    mark = fx.Glass(HERE + "/emblem_white.png"); film = Film(PLAN, total)
    vf = "eq=contrast=1.06:saturation=1.08,vignette=PI/6,setpts=PTS+%.6f/TB,ass=out/captions.ass:fontsdir=fonts,setpts=PTS-STARTPTS,format=yuv420p" % (first / FPS)
    path = "out/part%02d.mp4" % index
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "2160x3840", "-r", str(FPS), "-i", "-", "-vf", vf,
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-maxrate", "28M", "-bufsize", "56M", "-threads", "2", path], stdin=subprocess.PIPE)
    for f in range(first, last):
        enc.stdin.write(picture(film, mark, f / FPS, PLAN, total).tobytes())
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
    picks = [PLAN[i]["start"] + (PLAN[i]["end"] - PLAN[i]["start"]) * 0.7 for i in np.linspace(0, len(PLAN) - 1, 14).astype(int)]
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
    v = log("-i", "out/preview.mp4", "-an", "-vf", "freezedetect=n=-60dB:d=2.5,blackdetect=d=0.6:pix_th=0.05")
    length = duration("out/full_4k.mp4")
    checks = [("length 62-100 s", 62 <= length <= 100, "%.1f s" % length), ("voice pace about 140 wpm", 136 <= wpm <= 146, "%.0f" % wpm),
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
    real.fetch(get)                                      # photos first, so a bad link fails before the voice is made
    voice = pace(speak(), len(words))
    length = duration(voice); wpm = len(words) / length * 60
    times = align(words, heard_words(voice), length)
    voice, times = add_gap(voice, words, times); length = duration(voice)
    total = round((length + 0.3) * FPS) / FPS
    if length - times[-1][1] > 2.0 or not 62 <= total <= 100:
        raise SystemExit("Timing wrong: %.1f s" % total)
    plan = build(words, times, total); PLAN[:] = plan
    widest, spans = captions(words, times)
    open("out/CREDITS.txt", "w").write(CREDITS)
    sound(voice, plan, total)
    thumb = real.photo("wave", 0.2, font); d = ImageDraw.Draw(thumb)
    for y, t, c in ((560, "SHE SAW IT", "white"), (760, "COMING", v5.ORANGE)):
        d.text((W / 2, y), t, font=font(160), fill=c, anchor="mm", stroke_width=10, stroke_fill="black")
    mark = fx.Glass(HERE + "/emblem_white.png")
    mark.draw(thumb, 1.0).save("out/thumbnail.jpg", quality=92)
    render(total)
    run("ffmpeg", "-v", "error", "-y", "-i", "out/full_4k.mp4", "-vf", "scale=540:960:flags=lanczos", "-c:v", "libx264", "-preset", "medium", "-crf", "23", "-c:a", "copy", "-movflags", "+faststart", "out/preview.mp4")
    contact_sheet()
    ok, report = quality_gate(widest, spans, wpm)
    if not ok:
        telegram("sendMessage", "text", "PYRAX held back by the quality gate:\n" + report)
        telegram("sendDocument", "document", "out/contact_sheet.jpg", "Key shots")
        raise SystemExit("Quality gate failed")
    telegram("sendMessage", "text", "PYRAX ready. The 4K file is in the Actions artifact.\n" + report)
    telegram("sendVideo", "video", "out/preview.mp4", "540p preview")
    telegram("sendDocument", "document", "out/contact_sheet.jpg", "Key shots")
    telegram("sendDocument", "document", "out/thumbnail.jpg", "Thumbnail")
    telegram("sendDocument", "document", "out/CREDITS.txt", "Description and sources")

if __name__ == "__main__":
    try:
        main()
    except BaseException as e:
        telegram("sendMessage", "text", "Tsunami render failed: %s %s" % (type(e).__name__, str(e)[:300]))
        raise
