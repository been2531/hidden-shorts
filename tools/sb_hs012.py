"""Writes storyboards/hs_012_model_y_teardown.json (owner pt125u "제작해보자": series_plan next-6 #3, Sat 2026-11-21 22:00 KST).
House style = hs_004/hs_009/hs_010/hs_011: full ~40 s measured script, premium lower-third captions, plain big keys (no box/underline),
slow mechanism holds, no camera shake, keyword-first title ending in 🤔, clean crisp 3D on cream. Format 분해 후 조립: Quicksilver
Model Y hero -> x-ray flash of the rear casting -> glass roof + body lift off -> steel cage + rear casting -> SLOW: casting lifts into
a giga press, dies close, molten aluminium fills, hot casting out -> 70 stampings converge into the one casting -> SLOW: pack slides
out, lid off, thousands of cells, coolant snakes light -> one motor per axle + fixed gear spins -> exploded stack -> reassembled.
Object: shotlib/objects/model_y.json (tools/obj_model_y.py). Sources: research/trends/2026-11-04_model_y_teardown.md. Env HS012_STATUS overrides status."""
import json, os, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from hs012_common import NAR, ID, VOICE, LANG, SPEED, PADS, windows, ROOT, KEYS
B = windows(); T = round(B[-1], 3)
u = lambda t: round(t / T, 5)
SFX = "assets/sfx/src/100-CC0-SFX_0/"
OBJ = "model_y"
def shot(label, a, b, cue=None):
    d = dict(type="shot", label=label, template="assembly", object=OBJ, seconds=round(b - a, 2), params=dict(window=[u(a), u(b)]), fit=True)
    if cue: d["cue"] = cue
    return d
seq = lambda *s: dict(type="sequence", shots=list(s))
def fx(f, t, g, dur=None, master=True):
    d = dict(file=f if f.startswith("synth:") else SFX + f, gain_db=g); d["at_master" if master else "at"] = t
    if dur: d["dur"] = dur
    return d
PLAIN = dict(style="plain", pos=[540, 290], size=124)
def visual(i):
    a, b = B[i], B[i + 1]
    if i == 0: return dict(**seq(shot("hook_hero_model_y", a, a + 1.6), shot("hook_xray_casting", a + 1.6, b, cue="one")), key=dict(text="70 PARTS → 1", cue="seventy", hold=2.0, **PLAIN))
    if i == 1: return shot("glass_roof_body_off", a, b)
    if i == 2: return shot("steel_cage_rear_casting", a, b)
    if i == 3: return seq(shot("casting_into_press", a, a + 2.4), shot("molten_aluminum_fill", a + 2.4, a + 4.6, cue="molten"), shot("hot_casting_out", a + 4.6, b, cue="whole"))
    if i == 4: return dict(**seq(shot("seventy_stampings", a, a + 2.4), shot("converge_into_one", a + 2.4, b, cue="Musk")), key=dict(text="~300 ROBOTS", cue="three", hold=1.6, **dict(PLAIN, size=110)))
    if i == 5: return seq(shot("pack_slides_out", a, a + 2.4), shot("cells_coolant_snake", a + 2.4, b, cue="thousands"))
    if i == 6: return shot("two_motors_fixed_gear", a, b)
    if i == 7: return dict(**shot("exploded_stack", a, b), key=dict(text="#1 IN 2023", cue="best", hold=2.0, **PLAIN))
    return seq(shot("reassemble", a, a + 2.2), shot("back_together_hero", a + 2.2, b, cue="body"))
S = dict(zip(KEYS, B))
SFXS = {0: [fx("synth:whoosh_up", S["hook"] + 1.6, -28, 0.6)],
        1: [fx("synth:whoosh_up", S["skin"] + 0.1, -22, 1.0)],
        2: [fx("metal_03.ogg", S["body"] + 2.6, -22, 0.2)],
        3: [fx("synth:whoosh_up", S["press"] + 0.2, -26, 0.8), fx("hit_02.ogg", S["press"] + 2.2, -18, 0.15), fx("synth:rumble", S["press"] + 2.4, -26, 2.0), fx("synth:whoosh_down", S["press"] + 4.4, -26, 0.8)],
        4: [fx("synth:whoosh_down", S["before"] + 1.8, -24, 1.4), fx("metal_03.ogg", S["before"] + 3.3, -20, 0.2)],
        5: [fx("synth:whoosh_up", S["pack"] + 0.2, -24, 1.2), fx("synth:whoosh_up", S["pack"] + 3.0, -30, 2.4)],
        6: [fx("machine_01.ogg", S["motors"] + 1.0, -30, 2.4)],
        7: [fx("synth:whoosh_up", S["best"] + 0.3, -26, 1.2)],
        8: [fx("synth:whoosh_down", S["back"] + 0.6, -24, 1.4), fx("hit_02.ogg", S["back"] + 2.2, -24, 0.12)]}
scenes = []
for i, (n, src, beat, pause) in enumerate(NAR):
    s = dict(narration=n, source=src, visual=visual(i))
    if beat: s["beat"] = beat
    if pause is not None: s["pause_after"] = pause
    if SFXS.get(i): s["sfx"] = SFXS[i]
    scenes.append(s)
STATUS = os.environ.get("HS012_STATUS")
SRC = json.loads((ROOT / "research/trends/2026-11-04_model_y_teardown.sources.json").read_text())
sb = dict(id=ID, brand="hidden_systems", lang=LANG, voice=VOICE, speed=SPEED,
  status=STATUS or "READY - AI stage done 2026-11-04 (narration measured %.2f s, object shotlib/objects/model_y.json, stills locked); render/QA/upload by Routinizer scripts; slot 2026-11-21 22:00 KST (owner topic approval pt125u)" % T,
  title="Tesla Model Y: Why Is Its Back End ONE Piece? 🤔", title_keywords=["Tesla Model Y", "Model Y teardown", "gigacasting"],
  title_alternatives=["Tesla Model Y: What's Inside The Best-Selling EV? 🤔", "Tesla Model Y Teardown: 70 Parts Into 1 🤔"],
  title_rule="keyword-first (owner 2026-11-03 22:52 KST): core search keyword leads, <= ~60 chars, ends with 🤔",
  chrome=False, xfade=0.0, scrim=0, caption_style="premium", pads=PADS,
  qa_shorts=dict(onset_max=0.3, beat_range=[1.5, 4.0], loop_max_diff=999.0), shot_defaults=dict(width=720, height=1280, fps=30),
  duration_range=[30, 46], look="pen", scrim_color=[247, 246, 242], pen_style="clean", frame_blend=False, encode=dict(crf=17, preset="medium"),
  format=dict(name="assembly", objects=[f"shotlib/objects/{OBJ}.json"], master_seconds=T,
              loop="soft: ends on the reassembled Model Y hero like the opening frame",
              mechanism="SLOW 1: the rear casting lifts into a giga press, the top die closes, molten aluminium fills from the shot sleeve, dies open on a glowing casting that cools; then 70 stampings converge into it; SLOW 2: the pack slides out, lid off, thousands of cells glow, coolant snakes light module by module; then both motors glow and their fixed gears spin"),
  style=dict(owner_note="clean crisp 3D on cream (pen_style clean = no filter), captions lower third only, plain big keys at top (no box, no underline), no camera shake (timeline.shake 0), slow mechanism holds; own Model Y-shaped geometry with no logo/text; every fading part keeps material alpha 1 (fades via alpha actions only)"),
  ip_notes="own procedural Model Y-shaped body (2025 Juniper proportions/cues: front light bar, rear light bar, glass roof) with NO Tesla logo/wordmark/text; no official footage; Tesla/Musk claims attributed; cage, press and cell count illustrative",
  sources=SRC["sources"], fact_notes=SRC["fact_notes"], scenes=scenes)
p = ROOT / f"storyboards/{ID}.json"; p.write_text(json.dumps(sb, indent=1, ensure_ascii=False)); print(p, sum(len(s["narration"].split()) for s in scenes), "words", T, "s")

# keep every beat inside qa_shorts.beat_range (re-times cuts on narration word starts)
import subprocess, sys
subprocess.run([sys.executable, str(ROOT / "tools/fix_beats.py"), str(p)], check=True)
