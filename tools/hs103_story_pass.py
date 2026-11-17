"""hs_103 story pass: vertical chain, per-beat groups, wave reset timing.

Root causes fixed here (review_1117e):
  * radio-wave fronts reset from full size to zero with a "step" while still
    fully opaque (burst=1): a 0.674 W one-frame jump the plan gate reported as
    `part snap`.  The reset now lands where the burst has already faded to 0
    (invisible), and the front grows continuously until then.
  * the detector stayed on screen in every beat, so each shot framed the whole
    chain and no node ever got bigger than ~150 px.  Parts now belong to
    per-beat groups (d = detector, c = camera module, a = AI module,
    s = answer tablet), and the chain is one vertical cutaway column, so the
    camera cuts to a real close-up of each link (hs_104's cam/cut/rfd idea).
"""
import json
from pathlib import Path

P = Path(__file__).resolve().parents[1] / "stories/hs_103_exam_ai_cheat.json"
d = json.loads(P.read_text())
tr = d["tracks"]

# per-beat groups.  Hook and payoff are the detector's wide shot (the photo's
# pose); the two middle beats show one link of the chain each.
tr["d"] = [[0, 1], [3.0, 0, "step"], [8.7, 1, "step"], [13.2, 1]]
tr["c"] = [[0, 1], [6.2, 0, "step"], [8.7, 1, "step"], [13.2, 1]]
tr["a"] = [[0, 0], [3.0, 1, "step"], [8.7, 0, "step"], [13.2, 0]]
tr["s"] = [[0, 0], [6.2, 1, "step"], [8.7, 0, "step"], [13.2, 0]]
tr["uplink_v"] = [[0, 0], [3.0, 1, "step"], [8.7, 0, "step"], [13.2, 0]]
tr.pop("bpath", None)

# wave fronts: grow until the burst has faded out, reset only where invisible
for k, t0 in (("w1", 8.75), ("w2", 8.9), ("w3", 9.05)):
    old = [x for x in tr[k] if x[0] < 6.0]      # the small camera-beat pulse (reset at 5.85, burst 0)
    tr[k] = old + [[t0, 0, "step"], [11.9, 1, "linear"], [11.9, 0, "step"], [13.2, 0]]

# the burst starts at the payoff cut, not under the AI beat (it used to rise 5.75-8.8)
tr["burst"] = [[0, 0], [3.9, 0], [4.0, 1, "smootherstep"], [5.5, 1], [5.75, 0, "smootherstep"],
               [8.62, 0], [8.85, 1, "smootherstep"], [11.6, 1], [11.9, 0, "smootherstep"], [13.2, 0]]

# each middle beat frames its own link; the payoff is the detector's wide shot
d["beats"][1]["frame"] = {"parts": ["camera_node", "cam_ant_tip", "ai_node"], "pad": 20}
d["beats"][2]["frame"] = {"parts": ["ai_node", "screen_node"], "pad": 20}
d["principle"]["anchors"] = {"camera_node->ai_node": ["ai_node", "camera_node"]}

d["version"] = int(d.get("version", 1)) + 1
d["visual_notes"] = [n for n in d.get("visual_notes", [])] + [
    "review_1117e: the chain is one vertical cutaway column (camera module -> AI module -> answer tablet); "
    "each middle beat cuts to its own link, the hook and payoff stay on the detector's wide shot.",
]
P.write_text(json.dumps(d, indent=1, ensure_ascii=False))
print("tracks:", ", ".join(sorted(d["tracks"])))
