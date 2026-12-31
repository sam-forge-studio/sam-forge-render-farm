"""Looks at one still of every drawn scene before the slow video render."""
import json
from PIL import Image
from ai import ask
import illus

def stills(stage, script, work):
    shots = []
    for i, b in enumerate(script["beats"]):
        if b["kind"] not in illus.ARTED: continue
        c = dict(b, badge=script.get("badge", ""), hits=[], cast=[dict(x, at=0.0) for x in b.get("cast") or []],
                 art=[dict(x, at=0.0) for x in b.get("art") or []])
        path = "%s/still%d.jpg" % (work, i)
        stage.frame(c, 3.6, 4.0, 1.6, 75).resize((540, 960), Image.LANCZOS).save(path, quality=88)
        shots.append((i, path))
    return shots

def bad_scenes(key, stage, script, work):
    """{beat index: problem}. A failed check never blocks the video."""
    try:
        shots = stills(stage, script, work)
        said = [{"image": n + 1, "i": i, "say": script["beats"][i]["say"]} for n, (i, _) in enumerate(shots)]
        r = ask(key, "Each image is a still of one scene. Report only clear failures: empty scene, picture does not match its words, "
                "wrong label, clipped or overlapping parts. " + json.dumps(said) + ' Return JSON {"bad":[{"i":int,"problem":str}]}',
                [p for _, p in shots])
        return {int(x["i"]): str(x["problem"])[:200] for x in r.get("bad") or []}
    except Exception as e:
        print("[review] skipped:", str(e)[:200]); return {}
