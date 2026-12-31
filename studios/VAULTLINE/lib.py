"""Shared helpers: download, timing, pacing, Telegram."""
import os, re, time, subprocess, urllib.request
from difflib import SequenceMatcher
import numpy as np
WPM, SR = 145, 48000

def run(*args):
    return subprocess.run(args, check=True, capture_output=True, text=True).stdout

def get(url, headers=None, data=None):
    req = urllib.request.Request(url, data=data, headers=dict({"User-Agent": "vaultline/1.0"}, **(headers or {})))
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

def pace(raw, nwords):
    run("ffmpeg", "-v", "error", "-y", "-i", raw, "-af", "silenceremove=start_periods=1:start_threshold=-45dB,areverse,silenceremove=start_periods=1:start_threshold=-50dB:start_silence=0.15,areverse", "out/voice_trim.wav")
    have = duration("out/voice_trim.wav")
    factor = min(max(WPM / (nwords / have * 60), 0.8), 1.25)
    run("ffmpeg", "-v", "error", "-y", "-i", "out/voice_trim.wav", "-af", "atempo=%.4f" % factor, "-ar", str(SR), "-ac", "1", "out/voice.wav")
    print("[voice] %.1f s at %.0f wpm (tempo x%.2f)" % (have / factor, nwords / have * factor * 60, factor))
    return "out/voice.wav"
