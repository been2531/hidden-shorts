"""Writes storyboards/hs_015_ai_rack.json (owner pt125u "제작해보자": series_plan next-6 #6, Sat 2026-11-28 22:00 KST).
House style = hs_004/hs_009..hs_014: full ~40 s measured script, premium lower-third captions, no keys this time (dark rack behind the
top band would hurt legibility), slow mechanism holds, no camera shake, keyword-first title ending in 🤔, clean crisp 3D on cream.
Format 분해 후 조립: black GPU rack hero -> trays slide, one compute tray opens (4 GPUs + 2 CPUs) -> all compute trays light (72 GPUs)
-> SLOW: switch trays glow in the middle, side panels ghost, rear copper spine -> why copper -> SLOW: cold plates drop onto the chips,
inlet tubes teal, plates + outlet orange -> rear manifolds + floor pipes to a coolant unit -> rack closes -> reassembled.
Object: shotlib/objects/ai_rack.json (tools/obj_ai_rack.py). Sources: research/trends/2026-11-04_ai_rack.md. Env HS015_STATUS overrides status."""
import json, os, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from hs015_common import NAR, ID, VOICE, LANG, SPEED, PADS, windows, ROOT, KEYS
B = windows(); T = round(B[-1], 3)
u = lambda t: round(t / T, 5)
SFX = "assets/sfx/src/100-CC0-SFX_0/"
OBJ = "ai_rack"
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
    if i == 0: return shot("hook_hero_rack", a, b)
    if i == 1: return seq(shot("trays_slide", a, a + 2.4), shot("compute_tray_open_gpus_cpus", a + 2.4, b, cue="four"))
    if i == 2: return shot("all_compute_trays_light", a, b)
    if i == 3: return seq(shot("switch_trays_middle", a, a + 3.2), shot("rear_copper_spine", a + 3.2, b, cue="copper"))
    if i == 4: return shot("copper_glow", a, b)
    if i == 5: return seq(shot("cold_plates_drop", a, a + 3.0), shot("coolant_in_teal", a + 3.0, a + 5.0, cue="enters"), shot("coolant_out_orange", a + 5.0, b, cue="leaves"))
    if i == 6: return shot("manifolds_to_coolant_unit", a, b)
    if i == 7: return shot("rack_closes_weight", a, b)
    return shot("back_together", a, b)
S = dict(zip(KEYS, B))
SFXS = {0: [fx("synth:rumble", S["hook"] + 0.3, -32, 2.0)],
        1: [fx("synth:whoosh_up", S["trays"] + 0.9, -26, 1.0), fx("switch_01.ogg", S["trays"] + 2.3, -22)],
        2: [fx("synth:whoosh_up", S["gpus"] + 0.3, -28, 1.2)],
        3: [fx("synth:whoosh_down", S["spine"] + 1.4, -26, 1.2)],
        4: [fx("hit_02.ogg", S["copper"] + 0.8, -28, 0.1)],
        5: [fx("switch_01.ogg", S["cold"] + 2.5, -22), fx("synth:rumble", S["cold"] + 4.2, -32, 3.0)],
        6: [fx("synth:whoosh_down", S["loop"] + 0.2, -26, 1.2)],
        7: [fx("metal_03.ogg", S["weight"] + 0.6, -22, 0.2)],
        8: [fx("synth:whoosh_down", S["back"] + 0.1, -26, 1.0)]}
scenes = []
for i, (n, src, beat, pause) in enumerate(NAR):
    s = dict(narration=n, source=src, visual=visual(i))
    if beat: s["beat"] = beat
    if pause is not None: s["pause_after"] = pause
    if SFXS.get(i): s["sfx"] = SFXS[i]
    scenes.append(s)
STATUS = os.environ.get("HS015_STATUS")
SRC = json.loads((ROOT / "research/trends/2026-11-04_ai_rack.sources.json").read_text())
sb = dict(id=ID, brand="hidden_systems", lang=LANG, voice=VOICE, speed=SPEED,
  status=STATUS or "READY - AI stage done 2026-11-04 (narration measured %.2f s, object shotlib/objects/ai_rack.json, stills locked); render/QA/upload by Routinizer scripts; slot 2026-11-28 22:00 KST (owner topic approval pt125u)" % T,
  title="AI Data Center Rack: Why It Needs Liquid Cooling 🤔", title_keywords=["AI data center", "server rack", "liquid cooling"],
  title_alternatives=["AI Server Rack: What's Inside 72 GPUs? 🤔", "Nvidia AI Rack: What's Inside? 🤔"],
  title_rule="keyword-first (owner 2026-11-03 22:52 KST): core search keyword leads, <= ~60 chars, ends with 🤔",
  chrome=False, xfade=0.0, scrim=0, caption_style="premium", pads=PADS,
  qa_shorts=dict(onset_max=0.3, beat_range=[1.5, 4.0], loop_max_diff=999.0), shot_defaults=dict(width=720, height=1280, fps=30),
  duration_range=[30, 46], look="pen", scrim_color=[247, 246, 242], pen_style="clean", frame_blend=False, encode=dict(crf=17, preset="medium"),
  format=dict(name="assembly", objects=[f"shotlib/objects/{OBJ}.json"], master_seconds=T,
              loop="soft: ends on the closed rack hero like the opening frame",
              mechanism="SLOW 1: the nine middle switch trays glow teal one by one, side panels ghost, the camera swings to the rear where 72 drawn copper strands (standing in for 5,000+) loop from every compute tray to the switch block and glow; SLOW 2: copper cold plates drop onto the 2 CPUs + 4 GPUs of the open tray, tubes appear, inlet tubes glow teal (45 C), plates then outlet tubes glow orange (65 C); rear inlet/outlet manifolds glow and run along the floor to a coolant unit"),
  style=dict(owner_note="clean crisp 3D on cream (pen_style clean = no filter), captions lower third only, plain big keys at top (no box, no underline), no camera shake (timeline.shake 0), slow mechanism holds; own rack geometry with no logo/text; every fading part keeps material alpha 1 (fades via alpha actions only)"),
  ip_notes="own procedural generic GPU rack (no Nvidia logo, trade dress or text); tray order per Nvidia docs, sizes/cable count/tube routing illustrative; Nvidia and press claims attributed",
  sources=SRC["sources"], fact_notes=SRC["fact_notes"], scenes=scenes)
p = ROOT / f"storyboards/{ID}.json"; p.write_text(json.dumps(sb, indent=1, ensure_ascii=False)); print(p, sum(len(s["narration"].split()) for s in scenes), "words", T, "s")

# keep every beat inside qa_shorts.beat_range (re-times cuts on narration word starts)
import subprocess, sys
subprocess.run([sys.executable, str(ROOT / "tools/fix_beats.py"), str(p)], check=True)
