"""Gemini text/vision/voice, Wikipedia facts, Telegram."""
import os, json, time, base64, wave, subprocess, urllib.request, urllib.parse, urllib.error

TEXT = ("gemini-3.8-flash", "gemini-3.5-flash-lite")
TTS = ("gemini-3.8-flash-tts", "gemini-3.8-flash-lite-tts")
ROOT = "https://generativelanguage.googleapis.com/v1beta/"

def http(url, data=None, headers=None, method=None, tries=4):
    req = urllib.request.Request(url, data=data, method=method, headers={"User-Agent": "samforge/1.0 (github actions)", **(headers or {})})
    for n in range(tries):
        try:
            return urllib.request.urlopen(req, timeout=300).read()
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503) or n == tries - 1:
                raise RuntimeError("%s %s" % (e.code, e.read()[:300])) from None
        except OSError as e:
            if n == tries - 1: raise RuntimeError(str(e)) from None
        time.sleep(30 * (n + 1))

def ask(key, prompt, images=()):
    """One JSON answer. Falls back to the lighter model when the first is out of quota."""
    parts = [{"text": prompt}] + [{"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(open(p, "rb").read()).decode()}} for p in images]
    body = json.dumps({"contents": [{"parts": parts}], "generationConfig": {"responseMimeType": "application/json"}}).encode()
    errors = []
    for model in TEXT:
        try:
            d = json.loads(http(ROOT + "models/%s:generateContent" % model, body, {"x-goog-api-key": key, "Content-Type": "application/json"}, tries=2))
            return json.loads("".join(p.get("text", "") for p in d["candidates"][0]["content"]["parts"]))
        except (RuntimeError, KeyError, IndexError, ValueError) as e:
            errors.append("%s: %s" % (model, e))
    raise RuntimeError(" | ".join(errors))

def saved_voice(key, name):
    d = json.loads(http(ROOT + "voices?type=prompted", headers={"x-goog-api-key": key}))
    return next((v["id"] for v in d.get("voices", []) if v.get("display_name", "").lower() == name.lower()), None)

def speak(key, brand, beats, path):
    voice = brand["voice"]
    if brand["saved_voice"]:
        try: voice = saved_voice(key, brand["saved_voice"]) or voice
        except RuntimeError as e: print("[voice] saved voice lookup failed:", e)
    content = [{"type": "text", "text": b["say"], "annotations": [{"type": "speech_metadata", "style": brand["delivery"] + ", about 165 words per minute"}]} for b in beats]
    errors = []
    for model in TTS:
        body = json.dumps({"model": model, "input": [{"type": "user_input", "content": content}], "response_format": {"type": "audio"},
                           "generation_config": {"speech_config": [{"voice": voice}]}}).encode()
        try:
            d = json.loads(http(ROOT + "interactions", body, {"x-goog-api-key": key, "Content-Type": "application/json"}))
            data = base64.b64decode([c["data"] for s in d["steps"] if s.get("type") == "model_output" for c in s.get("content", []) if c.get("type") == "audio"][-1])
        except (RuntimeError, KeyError, IndexError) as e:
            errors.append("%s: %s" % (model, e)); continue
        if data[:4] == b"RIFF": open(path, "wb").write(data)
        else:
            with wave.open(path, "wb") as w:
                w.setnchannels(1); w.setsampwidth(2); w.setframerate(24000); w.writeframes(data)
        return path
    raise RuntimeError("voice failed: " + " | ".join(errors))

def wiki(title):
    q = urllib.parse.urlencode({"action": "query", "prop": "extracts", "explaintext": 1, "redirects": 1, "format": "json", "titles": title})
    page = next(iter(json.loads(http("https://en.wikipedia.org/w/api.php?" + q))["query"]["pages"].values()))
    return page.get("extract", "")[:14000], "https://en.wikipedia.org/wiki/" + urllib.parse.quote(page.get("title", title).replace(" ", "_"))

def telegram(text, video=None):
    token, chat = os.environ.get("TELEGRAM_BOT_TOKEN"), os.environ.get("TELEGRAM_CHAT_ID")
    if not token or not chat: return print("[telegram off]", text)
    cmd = ["curl", "-sS", "--max-time", "600", "-K", "-", "--form-string", "chat_id=" + chat,
           "--form-string", ("caption=" if video else "text=") + text[:1000]]
    if video: cmd += ["-F", "video=@" + video]
    r = subprocess.run(cmd, input='url = "https://api.telegram.org/bot%s/%s"\n' % (token, "sendVideo" if video else "sendMessage"), capture_output=True, text=True)
    if '"ok":true' not in r.stdout: print("[telegram] failed", r.stdout[:200])
