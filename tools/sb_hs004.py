"""Writes storyboards/hs_004_tesla_4680.json (owner approved topic 2026-11-04 08:54 KST "hs_004 승인").
House style = hs_008: full ~40 s script (measured, tools/tts_measure.py), premium lower-third captions, plain big key labels
(no box/underline), slow mechanism holds, no camera shake, keyword-first title ending in 🤔, clean crisp 3D on cream.
Format 분해 후 조립: cell drops in (hook: Tesla Q3-2026 'batteries are the limit') -> size vs 2170 -> can slides off -> roll
unwinds into cathode/separator/anode/separator -> SLOW: single tab = long path -> SLOW: laser cuts flaps, folds them = short
paths -> re-roll, shingled end glows (250 -> 50 mm) -> Cu/Al disks welded -> can + cap back on -> cells line up (ramp).
Object: shotlib/objects/battery_4680.json (tools/obj_battery_4680.py). Sources: research/trends/2026-11-04_tesla_4680.md."""
import json, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from hs004_common import NAR, ID, VOICE, LANG, SPEED, PADS, windows, ROOT
B = windows(); T = round(B[-1], 3)
u = lambda t: round(t / T, 5)
SFX = "assets/sfx/src/100-CC0-SFX_0/"
def shot(label, a, b, cue=None):
    d = dict(type="shot", label=label, template="assembly", object="battery_4680", seconds=round(b - a, 2), params=dict(window=[u(a), u(b)]), fit=True)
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
    if i == 0: return seq(shot("hook_drop", a, a + 2.4), shot("hook_hero", a + 2.4, b, cue="answer"))
    if i == 1: return dict(**shot("size_vs_2170", a, b), key=dict(text="46 × 80 MM", cue="Forty", hold=2.0, **PLAIN))
    if i == 2: return shot("can_off", a, b)
    if i == 3: return dict(**seq(shot("unwind", a, a + 2.6), shot("four_layers", a + 2.6, b, cue="More")), key=dict(text="3+ METERS", cue="three", hold=1.6, **PLAIN))
    if i == 4: return seq(shot("single_tab", a, a + 3.2), shot("long_path", a + 3.2, b, cue="Current"))
    if i == 5: return seq(shot("laser_cut", a, a + 3.0), shot("fold_contact", a + 3.0, b, cue="folds"))
    if i == 6: return dict(**shot("reroll_end_glow", a, b), key=dict(text="250 → 50 MM", cue="fifty", hold=1.8, **PLAIN))
    if i == 7: return shot("disks_weld", a, b)
    if i == 8: return shot("can_back", a, b)
    return shot("ramp_cells", a, b)
S = dict(zip(["hook", "size", "open", "unwind", "tab", "tabless", "short", "disks", "back", "ramp"], B))
SFXS = {0: [fx("metal_03.ogg", 0.3, -17, 0.25), fx("synth:whoosh_down", 0.02, -20, 0.35)],
        2: [fx("synth:whoosh_up", S["open"] + 0.15, -20, 0.9)],
        3: [fx("synth:whoosh_down", S["unwind"] + 0.25, -23, 1.4)],
        4: [fx("hit_02.ogg", S["tab"] + 0.45, -24, 0.12), fx("synth:whoosh_up", S["tab"] + 1.0, -28, 3.0)],
        5: [fx("switch_01.ogg", S["tabless"] + 0.3, -22), fx("machine_01.ogg", S["tabless"] + 0.5, -31, 2.2)] + [fx("hit_02.ogg", S["tabless"] + 2.95 + 0.25 * k, -27, 0.1) for k in range(4)],
        6: [fx("synth:whoosh_down", S["short"] + 0.3, -24, 1.6)],
        7: [fx("metal_03.ogg", S["disks"] + 0.8, -22, 0.2), fx("switch_01.ogg", S["disks"] + 1.0, -26), fx("metal_03.ogg", S["disks"] + 1.6, -22, 0.2), fx("switch_01.ogg", S["disks"] + 1.85, -26)],
        8: [fx("synth:whoosh_down", S["back"] + 0.05, -22, 0.8), fx("metal_03.ogg", S["back"] + 0.95, -18, 0.25), fx("hit_02.ogg", S["back"] + 1.3, -20, 0.12)],
        9: [fx("hit_02.ogg", S["ramp"] + 0.9, -27, 0.12)]}
scenes = []
for i, (n, src, beat, pause) in enumerate(NAR):
    s = dict(narration=n, source=src, visual=visual(i))
    if beat: s["beat"] = beat
    if pause is not None: s["pause_after"] = pause
    if SFXS.get(i): s["sfx"] = SFXS[i]
    scenes.append(s)
SRC = json.loads((ROOT / "research/trends/2026-11-04_tesla_4680.sources.json").read_text())
sb = dict(id=ID, brand="hidden_systems", lang=LANG, voice=VOICE, speed=SPEED,
  status="READY - AI stage done 2026-11-04 (narration measured %.2f s, object shotlib/objects/battery_4680.json, stills locked); render/QA/upload by Routinizer scripts; slot 2026-11-08 22:00 KST (upload needs owner approval)" % T,
  title="Tesla 4680 Battery: What's Inside The Tabless Cell? 🤔", title_keywords=["Tesla 4680 Battery", "Tesla 4680", "4680 cell"],
  title_alternatives=["Tesla 4680 Battery: Why A Bigger Cell Works Better 🤔", "Tesla 4680 Battery: How The Tabless Design Works 🤔"],
  title_rule="keyword-first (owner 2026-11-03 22:52 KST): core search keyword leads, <= ~60 chars, ends with 🤔",
  chrome=False, xfade=0.0, scrim=0, caption_style="premium", pads=PADS,
  qa_shorts=dict(onset_max=0.3, beat_range=[1.5, 4.0], loop_max_diff=999.0), shot_defaults=dict(width=720, height=1280, fps=30),
  duration_range=[30, 46], look="pen", scrim_color=[247, 246, 242], pen_style="clean", frame_blend=False, encode=dict(crf=17, preset="medium"),
  format=dict(name="assembly", objects=["shotlib/objects/battery_4680.json"], master_seconds=T,
              loop="none on purpose: ends on finished cells lining up (Tesla's ramp line); loop QA threshold relaxed to 999",
              mechanism="SLOW 1: flat electrode sheet, one skinny tab at the far end, teal current path crawls the full sheet length then up the tab; SLOW 2: laser cuts the foil edge into flaps, flaps fold flat, short teal paths light up along the edge (held 0.9 s); then the re-rolled end glows (every flap = a contact)"),
  style=dict(owner_note="clean crisp 3D on cream (pen_style clean = no filter), captions lower third only, plain big keys at top (no box, no underline), no camera shake (timeline.shake 0), slow mechanism holds; generic can with no logo/wordmark; every fading part keeps material alpha 1 (fades via alpha actions only)"),
  ip_notes="generic 4680-format cell modelled from published teardown dimensions; no Tesla logo/wordmark on screen; no official footage; Tesla named factually; performance numbers attributed as Tesla claims",
  sources=SRC["sources"], fact_notes=SRC["fact_notes"], scenes=scenes)
p = ROOT / f"storyboards/{ID}.json"; p.write_text(json.dumps(sb, indent=1, ensure_ascii=False)); print(p, sum(len(s["narration"].split()) for s in scenes), "words", T, "s")

# keep every beat inside qa_shorts.beat_range (re-times cuts on narration word starts)
import subprocess, sys
subprocess.run([sys.executable, str(ROOT / "tools/fix_beats.py"), str(p)], check=True)
