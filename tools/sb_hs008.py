"""Writes storyboards/hs_008_undersea_cable.json - remake of hs_001 (owner t111u 2026-11-04: "그래 리메이크하자. 구성잘해서").
House style = hs_003/hs_007: full ~38-40 s script (measured, tools/tts_measure.py), premium lower-third captions, plain big key
labels (no box/underline), slow mechanism holds, no camera shake, keyword-first title ending in 🤔, clean crisp 3D on cream.
Format 분해 후 조립: cable snaps (hook, topical Oct-2026 breaks) -> peel layer by layer (real LW order) -> repeater amplifies
light (slow) -> copper powers it from shore -> reassemble (+ garden hose for scale) -> cable on the sea floor (hs_001 seabed /
anchor shots reused). Objects: shotlib/objects/undersea_cable.json, undersea_repeater.json (tools/obj_undersea_cable.py).
Sources: research/trends/2026-11-04_undersea_cable.md."""
import json, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from hs008_common import NAR, ID, VOICE, LANG, SPEED, PADS, windows, ROOT
B = windows(); T = round(B[-1], 3)
u = lambda t: round(t / T, 5)
SFX = "assets/sfx/src/100-CC0-SFX_0/"
H1 = json.loads((ROOT / "storyboards/hs_001_v3.json").read_text())["scenes"]
SEABED = dict(H1[0]["visual"]); DIVE = dict(H1[7]["visual"]["shots"][1]); ANCHOR = dict(H1[6]["visual"]["shots"][0])
for v in (SEABED, DIVE, ANCHOR): v.pop("cue", None)
def shot(obj, label, a, b, cue=None):
    d = dict(type="shot", label=label, template="assembly", object=obj, seconds=round(b - a, 2), params=dict(window=[u(a), u(b)]), fit=True)
    if cue: d["cue"] = cue
    return d
C = lambda *a, **k: shot("undersea_cable", *a, **k)
R = lambda *a, **k: shot("undersea_repeater", *a, **k)
seq = lambda *s: dict(type="sequence", shots=list(s))
def fx(f, t, g, dur=None, master=True):
    d = dict(file=f if f.startswith("synth:") else SFX + f, gain_db=g); d["at_master" if master else "at"] = t
    if dur: d["dur"] = dur
    return d
PLAIN = dict(style="plain", pos=[540, 290], size=124)
def visual(i):
    a, b = B[i], B[i + 1]
    if i == 0: return seq(C("hook_snap", a, a + 2.4), C("cut_face_dark", a + 2.4, b, cue="Traffic"))
    if i == 1: return C("cut_face", a, b)
    if i == 2: return C("peel_pe", a, b)
    if i == 3: return dict(**C("peel_copper", a, b), key=dict(text="15,000 V", cue="fifteen", hold=1.9, **PLAIN))
    if i == 4: return seq(C("peel_steel", a, a + 1.9), C("core_fibers", a + 1.9, b, cue="core"))
    if i == 5: return dict(**seq(R("light_fades", a, a + 3.0), R("to_repeater", a + 3.0, b, cue="every")), key=dict(text="50–100 KM", cue="fifty", hold=2.2, **PLAIN))
    if i == 6: return seq(R("laser_pump", a, a + 2.4), R("light_out", a + 2.4, b, cue="light"))
    if i == 7: return R("copper_power", a, b)
    if i == 8: return C("reassemble_hose", a, b)
    if i == 9: return dict(SEABED, label="seabed")
    return dict(**seq(dict(DIVE, label="dive"), dict(ANCHOR, label="anchor", cue="fishing")), key=dict(text="~200 / YEAR", cue="hundred", hold=1.9, **PLAIN))
S = dict(zip(["hook", "cause", "pe", "cu", "steel", "rep", "amp", "power", "back", "deep", "faults"], B))
SFXS = {0: [fx("metal_03.ogg", 0.22, -17, 0.25), fx("synth:whoosh_up", 0.25, -16, 0.6), fx("glass_02.ogg", 1.55, -27, 0.3)],
        2: [fx("synth:whoosh_down", S["pe"] + 0.25, -22, 0.9)],
        3: [fx("synth:whoosh_down", S["cu"] + 0.25, -23, 0.8), fx("machine_02.ogg", S["cu"] + 1.4, -30, 1.4)],
        4: [fx("synth:whoosh_down", S["steel"] + 0.15, -23, 0.8), fx("synth:whoosh_down", S["steel"] + 1.95, -25, 0.7)],
        5: [fx("synth:whoosh_up", S["rep"] + 3.6, -25, 0.9)],
        6: [fx("switch_01.ogg", S["amp"] + 0.2, -22), fx("machine_01.ogg", S["amp"] + 0.6, -27, 3.0), fx("synth:whoosh_up", S["amp"] + 3.3, -22, 0.7)],
        7: [fx("machine_03.ogg", S["power"] + 0.1, -29, 1.6)],
        8: [fx("hit_02.ogg", S["back"] + 0.3 + 0.25 * k, -21, 0.12) for k in range(4)] + [fx("plop_01.ogg", S["back"] + 1.45, -26)]}
scenes = []
for i, (n, src, beat, pause) in enumerate(NAR):
    s = dict(narration=n, source=src, visual=visual(i))
    if beat: s["beat"] = beat
    if pause is not None: s["pause_after"] = pause
    if SFXS.get(i): s["sfx"] = SFXS[i]
    scenes.append(s)
SRC = json.loads((ROOT / "research/trends/2026-11-04_undersea_cable.sources.json").read_text())
sb = dict(id=ID, brand="hidden_systems", lang=LANG, voice=VOICE, speed=SPEED,
  status="pre-production: stills + measured VO only (box rule: no full render on Wed morning); NOT rendered, NOT uploaded; target slot Tue 2026-11-10 22:00 KST (upload needs owner approval)",
  remake_of="hs_001_undersea_cables (owner t111u)",
  title="Undersea Cables: What's Inside The Internet's Lifeline? 🤔", title_keywords=["Undersea Cables", "Submarine Cable"],
  title_alternatives=["Undersea Cables: Why Your Internet Runs On Copper And Glass 🤔", "Undersea Cables: How Light Crosses The Ocean 🤔"],
  title_rule="keyword-first (owner 2026-11-03 22:52 KST): core search keyword leads, <= ~60 chars, ends with 🤔",
  chrome=False, xfade=0.0, scrim=0, caption_style="premium", pads=PADS,
  qa_shorts=dict(onset_max=0.3, beat_range=[1.5, 4.0], loop_max_diff=999.0), shot_defaults=dict(width=720, height=1280, fps=30),
  duration_range=[30, 46], look="pen", scrim_color=[247, 246, 242], pen_style="clean", frame_blend=False, encode=dict(crf=17, preset="medium"),
  ambience=dict(synth="underwater", gain_db=-34),
  format=dict(name="assembly", objects=["shotlib/objects/undersea_cable.json", "shotlib/objects/undersea_repeater.json"], master_seconds=T,
              loop="none on purpose: owner asked to end on the cable lying across the seabed (loop QA threshold relaxed to 999)",
              mechanism="repeater: pulse dims over distance -> enters housing (x-ray) -> pump laser on, erbium-doped coil glows -> pulse leaves bigger/brighter (held 1.0 s); copper line glows = powered from shore"),
  style=dict(owner_note="clean crisp 3D on cream (pen_style clean = no filter), captions lower third only, plain big keys at top (no box, no underline), no camera shake, slow mechanism holds; hs_001 '150–200 A YEAR' black box removed"),
  sources=SRC["sources"], fact_notes=SRC["fact_notes"], scenes=scenes)
p = ROOT / f"storyboards/{ID}.json"; p.write_text(json.dumps(sb, indent=1, ensure_ascii=False)); print(p, sum(len(s["narration"].split()) for s in scenes), "words", T, "s")
