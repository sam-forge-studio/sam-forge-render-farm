"""Score in each brand's character, whooshes on cuts, impacts on the action, a breath of silence before the biggest hit."""
import subprocess
import numpy as np
SR = 48000
#           root  bpm  notes of the loop   pulse  shimmer  kick
STYLE = {"COSMARA": (55, 60, (0, 7, 12, 7), .06, .30, 0), "AEONIS": (65, 76, (0, 0, 1, 7), .18, .05, .55),
         "MECHORA": (55, 100, (0, 0, 12, 0), .20, .04, .40), "VAULTLINE": (58, 112, (0, 3, 7, 10), .18, .06, .45),
         "MINDVEIL": (49, 66, (0, 1, 0, 6), .12, .16, .25), "PYRAX": (41, 92, (0, 0, 3, 1), .22, .03, .60),
         "UNFOLDED": (52, 80, (0, 3, 2, 3), .16, .08, .35), "ENIGMORA": (46, 72, (0, 7, 6, 3), .12, .22, .20),
         "VITALOR": (61, 88, (0, 4, 7, 4), .15, .14, .35)}

def soundtrack(name, voice, cuts, hits, total, out, rises=()):
    root, bpm, notes, pulse, shimmer, kick = STYLE[name]
    n = int(total * SR); r = np.random.default_rng(len(name) * 7); x = np.zeros(n)
    def tm(d): return np.arange(int(d * SR)) / SR
    def add(at, s):
        i = int(max(at, 0) * SR); s = s[:max(n - i, 0)]; x[i:i + len(s)] += s
    def tone(f, d, amp, decay, attack=.01):
        t = tm(d); return np.sin(2 * np.pi * f * t) * np.exp(-decay * t) * np.minimum(1, t / attack) * amp
    def noise(d, k): return np.convolve(r.standard_normal(int(d * SR)), np.ones(k) / k, "same")
    beat = 60 / bpm
    for k, at in enumerate(np.arange(0, total, beat)):
        f = root * 2 ** (notes[k % 4] / 12)
        add(at, tone(f * 2, .55, pulse, 6))
        if k % 4 == 0:
            add(at, tone(f * 4, beat * 4, .045, .3, .8) + tone(f * 6.02, beat * 4, .03, .3, .8))
            if kick: add(at, tone(50, .35, kick, 11, .003))
        if k % 2: add(at + beat / 2, tone(f * 16, .9, shimmer * .3, 4))
    for at in cuts[1:]:
        s = noise(.34, 12); add(at - .2, s * np.sin(np.linspace(0, np.pi, len(s))) * .28)
    for at in rises:                                          # riser, then a short breath before the figure
        d = min(1.1, at); s = noise(d, 8); k = np.linspace(0, 1, len(s))
        add(at - d, (s * .5 + np.sin(2 * np.pi * np.cumsum(200 + 900 * k) / SR) * .12) * k ** 2 * (k < .9))
    for i, at in enumerate(hits):
        add(at, tone(46, .9, .85, 4, .003)); s = noise(.3, 5); add(at, s * np.exp(-14 * tm(.3)) * .5)
        if i == len(hits) // 2 and at > .5: x[int((at - .3) * SR):int(at * SR)] *= .05
    def smooth(k): v = noise(total + .1, k)[:n]; return v / (np.abs(v).max() + 1e-9)
    t = tm(total + .1)[:n]; lfo = lambda f: .6 + .4 * np.sin(2 * np.pi * f * t)
    if name == "ENIGMORA": x += smooth(400) * lfo(.13) * .16                       # underwater wash
    elif name == "PYRAX": x += smooth(900) * lfo(.21) * .22                        # low rumble
    elif name == "MECHORA":
        for at in np.arange(.3, total, .6): add(at, noise(.02, 2) * np.exp(-300 * tm(.02)) * .12)   # machine clicks
    elif name == "VITALOR":
        for at in np.arange(.2, total, .9): add(at, tone(58, .18, .22, 22)); add(at + .24, tone(52, .18, .16, 22))
    elif name == "UNFOLDED":
        for at in np.arange(.5, total, 1.0): add(at, noise(.015, 2) * np.exp(-350 * tm(.015)) * .1)  # clock
    elif name == "VAULTLINE":
        for at in np.arange(1.7, total, 3.4): add(at, tone(2600, .5, .025, 9))     # coin chime
    elif name == "COSMARA": x += smooth(120) * lfo(.07) * .06
    elif name == "AEONIS": x += smooth(60) * lfo(.3) * .05                          # desert wind
    else: x += np.sin(2 * np.pi * 110 * t) * lfo(.11) * .03                         # MINDVEIL drone
    j = int(.3 * SR); ramp = np.linspace(0, 1, j); x[-j:] = x[-j:] * (1 - ramp) + x[:j] * ramp   # loop join
    pcm = out + ".raw"; (np.tanh(x) * 26000).astype(np.int16).tofile(pcm)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", voice, "-f", "s16le", "-ar", str(SR), "-ac", "1", "-i", pcm, "-filter_complex",
        "[0:a]aresample=48000,acompressor=threshold=0.09:ratio=3,loudnorm=I=-14:TP=-2,aresample=48000,apad,asplit[v][k];[1:a]volume=-9dB[m];"
        "[m][k]sidechaincompress=threshold=0.04:ratio=4[d];[v][d]amix=inputs=2:duration=longest:normalize=0,alimiter=limit=0.85[a]",
        "-map", "[a]", "-t", "%.3f" % total, "-ac", "2", "-c:a", "aac", "-b:a", "192k", out], check=True)
