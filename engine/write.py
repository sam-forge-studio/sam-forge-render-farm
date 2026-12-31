"""Topic -> source -> script (3 hooks) -> independent fact check."""
import json
from ai import ask, wiki
import premium

KINDS = """hook {title}                      opening question, max 8 words
stat {number, unit, label}         one big figure
flow {title, items[2-4]}           cause and effect steps
layers {title, items[2-4]}         cutaway, outside to inside
cycle {title, items[3-4]}          repeating loop
scale {title, items[2-4] of {name, value, unit}}   size comparison, same unit
zoom {title, items[2-3]}           nested, big to small
points {title, items[2-4]}         short list"""

SHAPES = ["open on the strangest moment, then rewind to how it happens", "a question, two wrong guesses, then the real answer",
          "follow one object or signal through every step", "compare it with something from daily life, then show where that breaks",
          "a countdown toward the key moment", "start with the failure, then show what prevents it", "build from smallest part to whole"]
PACES = ["quick punchy beats", "slow build then fast payoff", "steady, with one long pause-worthy reveal"]

def topic_and_script(key, name, brand, done, lessons, feedback="", series=""):
    pick = ask(key, f"""You plan short videos for {name}. Territory: {brand['niche']}.
Propose 6 specific, surprising topics not similar to any of these: {json.dumps(done[-200:])}
{lessons}
This episode belongs to the recurring series "{series}".
Return JSON {{"topics":[{{"topic":str,"wikipedia":"exact English Wikipedia article title"}}]}}""")["topics"]
    for t in pick:
        source, url = wiki(t["wikipedia"])
        if len(source) > 2500: break
    else: raise RuntimeError("no topic had a usable source")
    s = ask(key, f"""Write a 70-85 second vertical video for {name} about: {t['topic']}
Use ONLY facts found in SOURCE. Delivery: {brand['delivery']}.
Story shape for this episode: {SHAPES[len(done) % len(SHAPES)]}. Pacing: {PACES[len(done) % len(PACES)]}. Choose the order of visual kinds to suit this topic.
Include one beat with a clear point of view: why this matters or what is most surprising, framed as a takeaway, adding no new facts.
175 to 200 spoken words in 9 to 11 beats. Simple English, short sentences.
The first beat is kind "hook" and its first sentence lands within 2 seconds. Offer 3 different hooks and choose the strongest. This brand's hook style: {premium.HOOKS[name]}.
The last beat flows back into the opening. Each beat has a visual showing what is being said. Use at least 4 different kinds. On-screen text under 22 characters each.
Kinds:
{KINDS}
This is an episode of the series "{series}"; end by inviting people to follow for the next one.
On up to 3 beats where a real photograph helps (a place, object, planet, machine; never a person) add "photo": "short Wikimedia Commons search".
{lessons}
{('A previous attempt was rejected: ' + feedback) if feedback else ''}
Return JSON {{"hooks":[str,str,str],"best_hook":int,"title":"under 80 chars","caption":"2 sentences","hashtags":[5 strings],
"beats":[{{"say":str,"kind":str, ...fields for that kind}}]}}
SOURCE:
{source}""")
    s.update(topic=t["topic"], source=url)
    check = ask(key, f"""You are a strict fact checker. Compare every claim and number in SCRIPT with SOURCE.
A takeaway clearly framed as opinion is allowed if it adds no new fact. Reject anything unsupported, exaggerated or misleading, any medical or financial advice, and anything outside: {brand['niche']}.
Return JSON {{"pass":bool,"problems":[str]}}
SCRIPT: {json.dumps(s)}
SOURCE: {source}""")
    if check.get("pass") is not True: raise RuntimeError("fact check: " + "; ".join(check.get("problems", []))[:600])
    validate(s)
    return s

def validate(s):
    words = sum(len(b["say"].split()) for b in s["beats"])
    if not 160 <= words <= 215: raise RuntimeError("script is %d words" % words)
    for b in s["beats"]:
        if b.get("kind") in ("flow", "layers", "cycle", "scale", "zoom", "points") and len(b.get("items") or []) < 2:
            raise RuntimeError("visual %s has no items" % b["kind"])
    s["beats"][0]["kind"] = "hook"
    s["beats"][0].setdefault("title", s["hooks"][s.get("best_hook", 0) % 3])
