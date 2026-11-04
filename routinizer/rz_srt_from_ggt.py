#!/usr/bin/env python3
"""EN captions for a GlobeFlip GGT episode (no AI, no network): lines.json text + ggt/layout.json line times (seconds in the final mp4)
-> country/upload/<slug>.en.srt (channels.json captions_srt_pattern). Long lines are split at sentence/comma breaks into cues of
<= ~42 chars, timed by character share of the line. Never overwrites an srt it did not write (sidecar <srt>.rz.json holds the sha).
  rz_srt_from_ggt.py <episode dir> [--out X.srt] [--print]"""
import hashlib, json, os, re, sys

MAXC = 42
SRT_DIR = os.environ.get("GF_SRT_DIR", "/workspace/next6/eng_test/country/upload")


def _ts(t):
    ms = int(round(max(0.0, t) * 1000)); h, ms = divmod(ms, 3600000); m, ms = divmod(ms, 60000); s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def chunks(text):
    parts = [p.strip() for p in re.split(r"(?<=[.?!,;:])\s+", text.strip()) if p.strip()]
    out = []
    for p in parts:
        if out and len(out[-1]) + 1 + len(p) <= MAXC:
            out[-1] += " " + p
        elif len(p) <= MAXC:
            out.append(p)
        else:   # long clause: split on words
            cur = ""
            for w in p.split():
                if cur and len(cur) + 1 + len(w) > MAXC:
                    out.append(cur); cur = w
                else:
                    cur = (cur + " " + w).strip()
            if cur:
                out.append(cur)
    return out


def build(ep):
    g = os.path.join(ep, "ggt")
    lines = json.load(open(os.path.join(g, "lines.json"), encoding="utf-8"))
    times = json.load(open(os.path.join(g, "layout.json"), encoding="utf-8")).get("lines") or {}
    cues = []
    for k in sorted(times, key=lambda x: times[x][0]):
        if k not in lines:
            continue
        t0, t1 = map(float, times[k]); cs = chunks(str(lines[k])); tot = sum(len(c) for c in cs) or 1; t = t0
        for c in cs:
            d = (t1 - t0) * len(c) / tot
            cues.append((t, t + d, c)); t += d
    if not cues:
        raise ValueError("no timed lines (layout.json lines x lines.json)")
    return "".join(f"{i}\n{_ts(a)} --> {_ts(b)}\n{c}\n\n" for i, (a, b, c) in enumerate(cues, 1))


def write_for(ep, out=None):
    slug = os.path.basename(os.path.normpath(ep)); out = out or os.path.join(SRT_DIR, f"{slug}.en.srt")
    txt = build(ep); side = out + ".rz.json"
    if os.path.exists(out):
        mine = (json.load(open(side)) if os.path.exists(side) else {}).get("sha256")
        cur = hashlib.sha256(open(out, "rb").read()).hexdigest()
        if mine != cur:
            return f"kept existing {out} (not written by routinizer)"
    os.makedirs(os.path.dirname(out), exist_ok=True)
    tmp = out + ".tmp"; open(tmp, "w", encoding="utf-8").write(txt); os.replace(tmp, out)
    json.dump(dict(sha256=hashlib.sha256(txt.encode()).hexdigest(), source=ep, by="rz_srt_from_ggt"), open(side, "w"))
    return out


if __name__ == "__main__":
    ep = sys.argv[1]
    if "--print" in sys.argv:
        print(build(ep))
    else:
        print(write_for(ep, sys.argv[sys.argv.index("--out") + 1] if "--out" in sys.argv else None))
