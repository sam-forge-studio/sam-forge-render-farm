"""Public file on a GitHub release, then Buffer schedules it on every channel of the brand."""
import json, subprocess, os
from ai import http

def host(path, tag):
    repo = os.environ["GITHUB_REPOSITORY"]
    if subprocess.run(["gh", "release", "view", tag], capture_output=True).returncode == 0:    # a retry reuses the release
        subprocess.run(["gh", "release", "upload", tag, path, "--clobber"], check=True)
    else:
        subprocess.run(["gh", "release", "create", tag, path, "--title", tag, "--notes", "automated video"], check=True)
    return "https://github.com/%s/releases/download/%s/%s" % (repo, tag, os.path.basename(path))

def attach(path, tag):
    subprocess.run(["gh", "release", "upload", tag, path, "--clobber"], check=True)
    return "https://github.com/%s/releases/download/%s/%s" % (os.environ["GITHUB_REPOSITORY"], tag, os.path.basename(path))

def gql(key, query, variables=None):
    d = json.loads(http("https://api.buffer.com", json.dumps({"query": query, "variables": variables or {}}).encode(),
                        {"Authorization": "Bearer " + key, "Content-Type": "application/json"}, tries=1))
    if d.get("errors"): raise RuntimeError("buffer: " + json.dumps(d["errors"])[:400])
    return d["data"]

def channels(key):
    out = []
    for o in gql(key, "query { account { organizations { id } } }")["account"]["organizations"]:
        q = "query($i: ChannelsInput!) { channels(input: $i) { id service type } }"
        out += [dict(c, org=o["id"]) for c in gql(key, q, {"i": {"organizationId": o["id"]}})["channels"]]
    return [c for c in out if c["service"].lower() in ("tiktok", "youtube") or (c["service"].lower() == "facebook" and c["type"] == "page")]

CREATE = """mutation($input: CreatePostInput!) { createPost(input: $input) {
 ... on PostActionSuccess { post { id } } ... on MutationError { message } } }"""

def schedule(key, channel, brand, script, url, due, thumb=""):
    service = channel["service"].lower()
    text = script["caption"] + "\n\n" + " ".join("#" + h.lstrip("#") for h in script["hashtags"]) + "\nSource: " + script["source"]
    text += "".join("\nImage: %s %s" % (b["image"]["credit"], b["image"]["page"]) for b in script["beats"] if b.get("image"))
    meta = {"youtube": {"title": script["title"][:95], "categoryId": brand["category"], "isAiGenerated": True, "madeForKids": False},
            "tiktok": {"isAiGenerated": True},
            "facebook": {"type": "reel"}}.get(service)
    post = {"channelId": channel["id"], "text": text[:2200], "schedulingType": "automatic", "mode": "customScheduled",
            "dueAt": due, "assets": [{"video": dict({"url": url}, **({"thumbnailUrl": thumb} if thumb else {}))}]}
    if meta: post["metadata"] = {service: meta}
    r = gql(key, CREATE, {"input": post})["createPost"]
    if "post" not in r: raise RuntimeError("%s: %s" % (service, r.get("message")))
    return r["post"]["id"]

def lessons(key, chans):
    """Learning loop: the best and weakest recent openings by reported metrics."""
    rows = []
    q = """query($i: PostsInput!) { posts(first: 60, input: $i) { edges { node { text metrics { type value } } } } }"""
    for c in chans:
        for e in gql(key, q, {"i": {"organizationId": c["org"], "filter": {"status": ["sent"], "channelIds": [c["id"]]}}})["posts"]["edges"]:
            m = {x["type"]: x["value"] for x in e["node"].get("metrics") or []}
            score = m.get("views") or m.get("impressions") or m.get("reach")
            if score: rows.append((score, e["node"]["text"].split("\n")[0][:120]))
    rows.sort(reverse=True)
    if len(rows) < 10: return ""
    return "Performed best: %s\nPerformed worst: %s\nLearn the style, never repeat a topic." % ([r[1] for r in rows[:5]], [r[1] for r in rows[-5:]])
