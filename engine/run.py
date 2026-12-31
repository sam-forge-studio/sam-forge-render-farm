"""python engine/run.py BRAND   fills this brand's next empty posting slots."""
import os, sys, json, shutil, tempfile, datetime as dt
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
import ai, write, media, publish, studios, extras, kit, premium, review, selftest, illus as art

BRANDS = json.load(open(HERE + "/brands.json"))
LIVE = os.environ.get("LIVE") == "1"

def open_slots(brand, state, now):
    out = []
    for day in range(3):
        for hm in brand["slots"]:
            h, m = map(int, hm.split(":"))
            at = (now + dt.timedelta(days=day)).replace(hour=h, minute=m, second=0, microsecond=0)
            iso = at.strftime("%Y-%m-%dT%H:%M:00.000Z")
            if now + dt.timedelta(hours=1) < at < now + dt.timedelta(hours=40) and iso not in state["slots"]: out.append(iso)
    return sorted(out)

def make(name, brand, key, state, extra):
    """Returns (script, video, passed). The bar is the brand's own base video.
    A retry keeps the script and voice and redraws only the weak scenes; a second rejection starts fresh."""
    feedback, best, script, voice, redo, rejected = "", None, None, None, None, 0
    studio = studios.load(name); ref = "%s/studios/%s/ref.jpg" % (ROOT, name)
    for attempt in range(3):
        work = tempfile.mkdtemp()
        try:
            if script is None:
                series = extras.SERIES[name][len(state["topics"]) % 2]
                new_script = write.topic_and_script(key, name, brand, state["topics"], extra, feedback, series)
                new_script["series"] = series; new_script["number"] = state.get("count", 0) + 1
                new_script["badge"] = "%s #%03d" % (premium.BADGE.get(name, series).upper(), new_script["number"])
                new_script["title"] = "%s | %s" % (new_script["title"][:70], series)
                extras.photos(new_script, name, work)
                script, voice, redo, drawn = new_script, None, None, False
            stage = kit.Stage(brand, name, studio)
            if not drawn or redo:
                art.illustrate(key, script, brand, studio[1], extras.library(name), only=redo)
                drawn, redo = True, None
                weak = review.bad_scenes(key, stage, script, work)
                if weak:
                    print("[review] redrawing", weak, flush=True)
                    art.illustrate(key, script, brand, studio[1], extras.library(name), only=weak)
            if voice is None:
                spoken = ai.speak(key, brand, script["beats"], work + "/voice.wav")
                words = [w for b in script["beats"] for w in b["say"].split()]
                times = media.word_times(spoken, words); voice = spoken
            video, shots, _ = media.render(name, brand, script, voice, times, work, ROOT + "/fonts", studio)
            media.technical(video)
            extras.cover(stage, script, script["series"], video[:-4] + "_cover.jpg")
            has = os.path.exists(ref)
            verdict = ai.ask(key, ("The FIRST image is a contact sheet from this brand's hand-made base video; the rest are frames from a new video. "
                             if has else "These are frames from a new short video. ") +
                             "Score art direction, detail, depth and clarity from 1 to 10 for the base (8 if there is none) and for the new one. "
                             "List real defects: clipped or overlapping text, parts off screen, wrong labels, empty scenes, pictures not matching this script: "
                             + json.dumps([{"i": i, "say": b["say"], "kind": b["kind"], "archive_photo": (b.get("image") or {}).get("title")} for i, b in enumerate(script["beats"])]) +
                             ' Return JSON {"base":int,"new":int,"defects":[str],"bad_scenes":[{"i":int,"problem":str}]}', ([ref] if has else []) + shots)
            new, base, bad = int(verdict["new"]), int(verdict["base"]), verdict.get("defects") or []
            if not bad and new >= base: extras.keep(name, script); return script, video, True
            if best is None or new - len(bad) > best[0]:
                best = (new - len(bad), dict(script, beats=[dict(b) for b in script["beats"]]), video)
            rejected += 1
            try: redo = {int(x["i"]): str(x["problem"])[:200] for x in verdict.get("bad_scenes") or []
                         if script["beats"][int(x["i"])]["kind"] in art.ARTED}
            except (KeyError, ValueError, TypeError, IndexError): redo = None
            why = "scored %d against base %d: %s" % (new, base, "; ".join(bad)[:400])
            if rejected > 1 or not redo: script = None
            raise RuntimeError(why)
        except Exception as e:
            if isinstance(e, (ImportError, NameError)) or "unexpected keyword argument" in str(e): raise   # a retry cannot fix code
            feedback = str(e)[:500]; print("[attempt %d] %s" % (attempt + 1, feedback), flush=True)
            if feedback.startswith("length") or "is silent" in feedback or "black or frozen" in feedback: script = None
            if "voice does not match" in feedback: voice = None
    if best: return best[1], best[2], False
    raise RuntimeError("3 attempts failed. Last: " + feedback)

def preview(video):
    """Telegram bots cap uploads at 50 MB, so chat gets a small copy; the posted file stays 4K."""
    small = video[:-4] + "_%s_preview.mp4" % dt.datetime.now(dt.timezone.utc).strftime("%H%M%S")
    media.run("ffmpeg", "-v", "error", "-y", "-i", video, "-vf", "scale=540:960", "-crf", "27", "-c:a", "copy", small)
    os.makedirs(ROOT + "/previews", exist_ok=True); shutil.copy(small, ROOT + "/previews/")   # kept even if Telegram fails
    return small

def main(name):
    brand = BRANDS[name]; path = "%s/state/%s.json" % (ROOT, name)
    state = json.load(open(path)) if os.path.exists(path) else {"topics": [], "slots": {}}
    def save(): json.dump(state, open(path, "w"), indent=1)
    key = os.environ.get("GEMINI_KEY"); bkey = os.environ.get("BUFFER_KEY")
    if not key: raise RuntimeError("Gemini key missing")
    selftest.run()
    chans, extra = [], ""
    if LIVE:
        chans = publish.channels(bkey)
        if not chans: raise RuntimeError("no Buffer channels")
        try: extra = publish.lessons(bkey, chans)
        except Exception as e: print("[learning] skipped:", e)
    todo = open_slots(brand, state, dt.datetime.now(dt.timezone.utc))[:2 if LIVE else 1]
    def one(due):
        script, video, passed = make(name, brand, key, state, extra + "\n" + premium.retention(ROOT, name, state))
        state["topics"].append(script["topic"])
        state.setdefault("made", {})[script["title"]] = [[round(b["start"], 1), b["say"]] for b in script["beats"]]; save()
        note = "%s | %s\n%s\nSource: %s" % (name, due, script["title"], script["source"])
        if not LIVE:
            ai.telegram("PREVIEW, not posted\n" + note, preview(video)); return
        tag = "%s-%s" % (name.lower(), due[:16].replace(":", ""))
        cover = video[:-4] + "_cover.jpg"
        for b in script["beats"]:
            for k in ("art", "svg_source"): b.pop(k, None)
        final = os.path.dirname(video) + "/" + tag + ".mp4"; os.rename(video, final)
        url = publish.host(final, tag)
        named = os.path.dirname(final) + "/" + tag + "_cover.jpg"; os.rename(cover, named)
        thumb = publish.attach(named, tag)
        if brand["hold"] or not passed:
            state["slots"][due] = {"held": tag, "script": script, "url": url, "thumb": thumb}; save()
            state["count"] = script["number"]; state["slots"][due]["number"] = script["number"]
            premium.history(ROOT, name, script["number"], script["title"], due, "waiting for approval"); save()
            ai.telegram(("BELOW BASE QUALITY. " if not passed else "") + "NEEDS YOUR OK: run the workflow with approve = %s\n%s" % (tag, note), preview(final)); return
        state["slots"][due] = {"posted": [], "title": script["title"]}; save()
        errors = []
        for c in chans:
            try: state["slots"][due]["posted"].append(publish.schedule(bkey, c, brand, script, url, due, thumb))
            except Exception as e: errors.append(str(e))
        if not state["slots"][due]["posted"]: del state["slots"][due]
        if due in state["slots"]:
            state["count"] = script["number"]; premium.history(ROOT, name, script["number"], script["title"], due, "scheduled")
        save()
        if errors: ai.telegram("%s posting problem: %s" % (name, " | ".join(errors)[:700]))
    failed = []
    for due in todo:
        try: one(due)
        except Exception as e:                                # one bad video no longer stops the next
            failed.append("%s: %s" % (due, str(e)[:300])); print("[failed]", failed[-1], flush=True)
    if failed: raise RuntimeError(" | ".join(failed))

def approve(name, tag):
    path = "%s/state/%s.json" % (ROOT, name); state = json.load(open(path))
    due, item = next((d, v) for d, v in state["slots"].items() if v.get("held") == tag)
    at = dt.datetime.now(dt.timezone.utc) + dt.timedelta(minutes=20)
    when = max(due, at.strftime("%Y-%m-%dT%H:%M:00.000Z")); key = os.environ["BUFFER_KEY"]
    sent = item.setdefault("sent", {})                       # saved per channel, so a retry never posts twice
    def save(): json.dump(state, open(path, "w"), indent=1)
    errors = []
    for c in publish.channels(key):
        if c["id"] in sent: continue
        try: sent[c["id"]] = publish.schedule(key, c, BRANDS[name], item["script"], item["url"], when, item.get("thumb", "")); save()
        except Exception as e: errors.append("%s: %s" % (c["service"], e))
    if errors or not sent:
        raise RuntimeError("approval incomplete, approve again to send only the missing ones. " + " | ".join(errors)[:500])
    if item.get("number"): premium.history(ROOT, name, item["number"], item["script"]["title"], when, "scheduled")
    state["slots"][due] = {"posted": list(sent.values()), "title": item["script"]["title"]}; save()

if __name__ == "__main__":
    name = sys.argv[1]; tag = os.environ.get("APPROVE", "")
    try:
        if tag:
            if tag.startswith(name.lower() + "-"): approve(name, tag)
        else: main(name)
    except Exception as e:
        ai.telegram("%s run failed: %s" % (name, str(e)[:700])); raise
