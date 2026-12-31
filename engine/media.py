"""Voice timing, sound, captions, render and technical checks."""
import re, json, wave, subprocess
from difflib import SequenceMatcher
import numpy as np
from PIL import Image
from kit import Stage, W, H
import sound, premium, os
from emblem import Glass
EMBLEM = os.path.join(os.path.dirname(os.path.abspath(__file__)), "emblem_white.png")
FPS, SR = 30, 48000

def run(*a): return subprocess.run(a, check=True, capture_output=True, text=True)
def duration(p): return float(run("ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", p).stdout)
def norm(w): return re.sub(r"[^a-z0-9]", "", w.lower())

def word_times(path, words):
    from faster_whisper import WhisperModel
    segs, _ = WhisperModel("base.en", device="cpu", compute_type="int8").transcribe(path, word_timestamps=True, condition_on_previous_text=False)
    heard = [(w.word, w.start, w.end) for s in segs for w in s.words]
    total, times = duration(path), [None] * len(words)
    for a, b, n in SequenceMatcher(None, [norm(w) for w in words], [norm(h[0]) for h in heard], autojunk=False).get_matching_blocks():
        for i in range(n): times[a + i] = (heard[b + i][1], heard[b + i][2])
    if sum(t is not None for t in times) < .7 * len(words): raise RuntimeError("voice does not match the script")
    known = [i for i, t in enumerate(times) if t]
    mids = np.interp(range(len(words)), [-1] + known + [len(words)], [0] + [times[i][0] for i in known] + [total])
    return [times[i] or (float(mids[i]), float(mids[i]) + .2) for i in range(len(words))]

def cue(beat, spoken, word, default):
    """Seconds into the beat at which this word is said."""
    w = norm(str(word or "").split(" ")[0])
    return next((start for said, start in spoken if w and norm(said) == w), default)

def captions(words, times, accent, path, skip_until):
    stamp = lambda t: "%d:%02d:%05.2f" % (t // 3600, t % 3600 // 60, t % 60)
    col = "&H%02X%02X%02X&" % tuple(accent[::-1])
    head = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 2
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: C,Montserrat Black,78,&H00FFFFFF,&H00FFFFFF,&H00100B08,&H80000000,0,0,0,0,100,100,0,0,1,8,3,5,40,40,40,1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    clean = [re.sub(r"[{}\\]", "", w).upper().strip(".,;:") for w in words]
    groups, g = [], []
    for i, w in enumerate(words):
        g.append(i)
        if w[-1] in ".?!," or len(g) == 3 or sum(len(words[k]) for k in g) >= 13: groups.append(g); g = []
    if g: groups.append(g)
    lines, last = [], skip_until
    big = set("one two three four five six seven eight nine ten hundred thousand million billion never only secret gone".split())
    key = lambda k: any(c.isdigit() for c in clean[k]) or norm(clean[k]) in big
    for g in groups:
        for n, i in enumerate(g):
            if times[i][0] < skip_until: continue
            a = max(times[i][0], last); b = max(times[g[n + 1]][0] if n + 1 < len(g) else times[i][1] + .1, a + .05); last = b
            t = " ".join("{\\c%s\\fscx122\\fscy122}%s{\\c&HFFFFFF&\\fscx100\\fscy100}" % (col, clean[k]) if key(k)
                         else "{\\c%s}%s{\\c&HFFFFFF&}" % (col, clean[k]) if k == i else clean[k] for k in g)
            fit = "\\fs%d" % max(42, int(78 * min(1, 18 / max(sum(len(clean[k]) + 1 for k in g), 1))))
            lines.append("Dialogue: 0,%s,%s,C,,0,0,0,,{\\pos(540,1520)%s}%s" % (stamp(a), stamp(b), fit, t))
    open(path, "w").write(head + "\n".join(lines) + "\n")

def render(name, brand, script, voice, times, work, fonts, studio=None):
    """times: one (start, end) per spoken word across all beats."""
    words = [w for b in script["beats"] for w in b["say"].split()]
    total = duration(voice) + .3
    if not 61 <= total <= 100: raise RuntimeError("length %.1f s is outside 61-100" % total)
    starts, i = [], 0
    for b in script["beats"]:
        starts.append(0.0 if i == 0 else max(times[i][0] - .1, starts[-1] + .5)); i += len(b["say"].split())
    ends = starts[1:] + [total]
    hits, i = [], 0
    for n, b in enumerate(script["beats"]):
        count = len(b["say"].split())
        spoken = [(words[k], max(times[k][0] - starts[n], 0)) for k in range(i, i + count)]; i += count
        b["hits"] = []
        for item in list(b.get("cast") or []) + list(b.get("art") or []):
            if item.get("on"): item["at"] = cue(b, spoken, item["on"], 0.0)
            if item.get("hit") and len(hits) < 3: b["hits"].append(item.get("at", 0.0)); hits.append(starts[n] + item.get("at", 0.0))
    rises = []
    for n in premium.reveals(script):
        rises.append(starts[n] + .1)
        script["beats"][n]["hits"].append(.1); hits.append(starts[n] + .1)
    for n, b in enumerate(script["beats"]): b["start"] = starts[n]; b["badge"] = script.get("badge", "")
    mark = Glass(EMBLEM, brand["accent"])
    sound.soundtrack(name, voice, starts, sorted(hits), total, work + "/mix.m4a", rises)
    captions(words, times, brand["accent"], work + "/cap.ass", ends[0])
    stage, out = Stage(brand, name, studio), work + "/video.mp4"
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "%dx%d" % (W * 2, H * 2), "-r", str(FPS), "-i", "-",
        "-i", work + "/mix.m4a", "-vf", "ass=%s/cap.ass:fontsdir=%s,format=yuv420p" % (work, fonts), "-c:v", "libx264", "-preset", "veryfast",
        "-crf", "20", "-maxrate", "24M", "-bufsize", "48M", "-c:a", "copy", "-shortest", "-movflags", "+faststart", out], stdin=subprocess.PIPE)
    b = 0
    seed = sum(map(ord, str(script.get("topic", ""))))             # camera and cuts differ from episode to episode
    for f in range(int(total * FPS)):
        now = f / FPS
        while now >= ends[b] and b < len(ends) - 1: b += 1
        t = now - starts[b]
        im = stage.frame(script["beats"][b], t, ends[b] - starts[b], now, total)
        q = t / .28
        if b and 0 <= q < 1:
            old = stage.frame(script["beats"][b - 1], ends[b - 1] - starts[b - 1], ends[b - 1] - starts[b - 1], now, total)
            im = premium.cut(old, im, q, (b + seed) % 3, tuple(brand["accent"]))
        if b == 0 and t < .7:                                 # open already moving
            z = 1 + .28 * (1 - t / .7) ** 2; w, h = im.size
            im = im.resize((w, h), Image.BILINEAR, box=(w / 2 - w / 2 / z, h * .44 - h * .44 / z, w / 2 + w / 2 / z, h * .44 + h * .56 / z))
        move = (seed + b * (1 + seed % 3)) % 4
        if move:                                              # drift left, drift right or pull back
            p = min(t / max(ends[b] - starts[b], .1), 1); w, h = im.size
            z = 1.05 - (.05 * p if move == 3 else .01)
            dx = 0 if move == 3 else (p - .5) * (w - w / z) * (1 if move == 1 else -1)
            im = im.resize((w, h), Image.BILINEAR, box=(w / 2 - w / 2 / z + dx, h / 2 - h / 2 / z, w / 2 + w / 2 / z + dx, h / 2 + h / 2 / z))
        premium.signature(name, im, script, b, t, now, tuple(brand["accent"]), tuple(brand["bg"]))
        if f == 0: first = im.copy()
        left = total - now
        if left < .4: im = Image.blend(im, first, 1 - left / .4)        # the end flows into the opening
        enc.stdin.write(mark.draw(im, now).tobytes())
    enc.stdin.close()
    if enc.wait(): raise RuntimeError("ffmpeg failed")
    shots = []
    for k in range(len(starts)):                         # one frame per scene for the visual critic
        p = work + "/shot%d.jpg" % k; at = starts[k] + (ends[k] - starts[k]) * .85
        run("ffmpeg", "-v", "error", "-y", "-ss", "%.2f" % at, "-i", out, "-frames:v", "1", "-vf", "scale=540:960", p); shots.append(p)
    return out, shots, total

def technical(video):
    seen = run("ffmpeg", "-i", video, "-an", "-vf", "scale=270:480,blackdetect=d=1:pic_th=0.995:pix_th=0.03,freezedetect=n=-60dB:d=3", "-f", "null", "-").stderr
    if "black_start" in seen or "freeze_start" in seen: raise RuntimeError("video has black or frozen frames")
    log = run("ffmpeg", "-i", video, "-af", "silencedetect=n=-40dB:d=2,volumedetect", "-f", "null", "-").stderr
    loud = re.search(r"mean_volume: (-?[\d.]+)", log)
    if "silence_start" in log or not loud or float(loud.group(1)) < -28: raise RuntimeError("audio is silent or too quiet")
