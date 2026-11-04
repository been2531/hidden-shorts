"""Writes storyboards/hs_010_raptor_engine.json (owner pt125u "제작해보자": series_plan next-6 #1, Tue 2026-11-17 22:00 KST).
House style = hs_004/hs_009: full ~40 s script (measured, tools/tts_measure.py), premium lower-third captions, plain big key labels
(no box/underline), slow mechanism holds, no camera shake, keyword-first title ending in 🤔, clean crisp 3D on cream.
Format 분해 후 조립: Raptor 3 hero -> Raptor 1/2-style pipe ghost appears and dissolves (hook: where did the plumbing go?) -> methane /
oxygen pumps light -> apart (gimbal up, pumps out, nozzle down) -> SLOW: pumps x-ray, turbines spin, fuel-rich then oxygen-rich
preburner light -> hot gas from both flows into the chamber -> SLOW: pumps + nozzle back, methane duct + cooling channels light band
by band -> pipe ghost sinks into the metal, internal paths glow (Musk: no heat shield) -> gimbal back, static-fire plume (SpaceX: 1.5 t,
~250 tf) -> 33-engine Super Heavy cluster. Object: shotlib/objects/raptor_engine.json (tools/obj_raptor_engine.py).
Sources: research/trends/2026-11-04_raptor_engine.md. Env HS010_STATUS overrides status (HOLD while iterating)."""
import json, os, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from hs010_common import NAR, ID, VOICE, LANG, SPEED, PADS, windows, ROOT, KEYS
B = windows(); T = round(B[-1], 3)
u = lambda t: round(t / T, 5)
SFX = "assets/sfx/src/100-CC0-SFX_0/"
OBJ = "raptor_engine"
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
    if i == 0: return seq(shot("hook_hero", a, a + 1.6), shot("hook_pipes_ghost", a + 1.6, a + 3.5, cue="Older"), shot("hook_pipes_gone", a + 3.5, b, cue="Where"))
    if i == 1: return dict(**shot("two_pumps_light", a, b), key=dict(text="METHANE + OXYGEN", cue="methane", hold=2.2, **dict(PLAIN, size=100)))
    if i == 2: return shot("apart_gimbal_pumps_nozzle", a, b)
    if i == 3: return dict(**seq(shot("pumps_xray_turbines", a, a + 3.2), shot("preburners_light", a + 3.2, b, cue="one")), key=dict(text="2 PREBURNERS", cue="burner", hold=2.4, **PLAIN))
    if i == 4: return shot("hot_gas_into_chamber", a, b)
    if i == 5: return seq(shot("parts_back_duct_lights", a, a + 2.4), shot("cooling_channels", a + 2.4, b, cue="carrying"))
    if i == 6: return dict(**seq(shot("pipe_ghost_back", a, a + 1.6), shot("paths_inside_metal", a + 1.6, b, cue="inside")), key=dict(text="NO HEAT SHIELD", cue="heat", hold=1.8, **dict(PLAIN, size=110)))
    if i == 7: return dict(**seq(shot("gimbal_back", a, a + 1.4), shot("static_fire_plume", a + 1.4, b, cue="tons")), key=dict(text="~250 TONS", cue="two", hold=2.0, **PLAIN))
    return dict(**shot("super_heavy_33_cluster", a, b), key=dict(text="× 33", cue="thirtythree", hold=1.6, **PLAIN))
S = dict(zip(KEYS, B))
SFXS = {0: [fx("metal_03.ogg", 0.32, -18, 0.25), fx("synth:whoosh_up", S["hook"] + 1.6, -26, 0.6), fx("synth:whoosh_down", 3.6, -24, 0.8)],
        1: [fx("switch_01.ogg", S["props"] + 0.55, -24), fx("switch_01.ogg", S["props"] + 1.45, -24)],
        2: [fx("synth:whoosh_up", S["apart"] + 0.15, -22, 0.9), fx("synth:whoosh_down", S["apart"] + 1.8, -22, 0.9)],
        3: [fx("machine_01.ogg", S["preburn"] + 3.3, -31, 2.6), fx("synth:rumble", S["preburn"] + 3.4, -28, 2.5)],
        4: [fx("synth:whoosh_down", S["chamber"] + 0.3, -24, 1.4), fx("synth:rumble", S["chamber"] + 1.6, -26, 2.0)],
        5: [fx("metal_03.ogg", S["regen"] + 0.85, -20, 0.2), fx("synth:whoosh_up", S["regen"] + 1.6, -28, 2.0)],
        6: [fx("synth:whoosh_down", S["inside"] + 1.4, -24, 1.6)],
        7: [fx("metal_03.ogg", S["specs"] + 1.0, -18, 0.25), fx("synth:rumble", S["specs"] + 1.4, -20, 3.0)],
        8: [fx("synth:whoosh_up", S["back"] + 0.3, -24, 1.4), fx("hit_02.ogg", S["back"] + 2.0, -24, 0.12)]}
scenes = []
for i, (n, src, beat, pause) in enumerate(NAR):
    s = dict(narration=n, source=src, visual=visual(i))
    if beat: s["beat"] = beat
    if pause is not None: s["pause_after"] = pause
    if SFXS.get(i): s["sfx"] = SFXS[i]
    scenes.append(s)
STATUS = os.environ.get("HS010_STATUS")
SRC = json.loads((ROOT / "research/trends/2026-11-04_raptor_engine.sources.json").read_text())
sb = dict(id=ID, brand="hidden_systems", lang=LANG, voice=VOICE, speed=SPEED,
  status=STATUS or "READY - AI stage done 2026-11-04 (narration measured %.2f s, object shotlib/objects/raptor_engine.json, stills locked); render/QA/upload by Routinizer scripts; slot 2026-11-17 22:00 KST (owner topic approval pt125u)" % T,
  title="Starship Raptor Engine: Where Did All The Pipes Go? 🤔", title_keywords=["Starship Raptor Engine", "Raptor 3", "SpaceX Raptor"],
  title_alternatives=["Starship Raptor Engine: How It Works Inside 🤔", "SpaceX Raptor 3: How Full-Flow Combustion Works 🤔"],
  title_rule="keyword-first (owner 2026-11-03 22:52 KST): core search keyword leads, <= ~60 chars, ends with 🤔",
  chrome=False, xfade=0.0, scrim=0, caption_style="premium", pads=PADS,
  qa_shorts=dict(onset_max=0.3, beat_range=[1.5, 4.0], loop_max_diff=999.0), shot_defaults=dict(width=720, height=1280, fps=30),
  duration_range=[30, 46], look="pen", scrim_color=[247, 246, 242], pen_style="clean", frame_blend=False, encode=dict(crf=17, preset="medium"),
  format=dict(name="assembly", objects=[f"shotlib/objects/{OBJ}.json"], master_seconds=T,
              loop="none on purpose: ends on the 33-engine Super Heavy cluster; loop QA threshold relaxed to 999",
              mechanism="SLOW 1: pumps out to the sides go x-ray, turbines spin, the methane-rich preburner lights, then the oxygen-rich one; hot gas from both runs into the main chamber, which glows; SLOW 2: pumps + nozzle back on, the big methane duct lights teal and cooling channels light band by band down the x-ray nozzle, then around the chamber"),
  style=dict(owner_note="clean crisp 3D on cream (pen_style clean = no filter), captions lower third only, plain big keys at top (no box, no underline), no camera shake (timeline.shake 0), slow mechanism holds; own Raptor-3-shaped geometry with no logo/text/serials; every fading part keeps material alpha 1 (fades via alpha actions only)"),
  ip_notes="own procedural Raptor-3-like engine (public silhouette: dark nozzle, flared skirt + clamp band, ribbed chamber, J duct, side pods, gimbal block); no SpaceX logo/wordmark/serials; no official footage; SpaceX/Musk claims attributed; internals (duct roles, channel routing) illustrative",
  sources=SRC["sources"], fact_notes=SRC["fact_notes"], scenes=scenes)
p = ROOT / f"storyboards/{ID}.json"; p.write_text(json.dumps(sb, indent=1, ensure_ascii=False)); print(p, sum(len(s["narration"].split()) for s in scenes), "words", T, "s")

# keep every beat inside qa_shorts.beat_range (re-times cuts on narration word starts)
import subprocess, sys
subprocess.run([sys.executable, str(ROOT / "tools/fix_beats.py"), str(p)], check=True)
