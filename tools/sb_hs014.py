"""Writes storyboards/hs_014_padlock.json (owner pt125u "제작해보자": series_plan next-6 #5, Thu 2026-11-26 22:00 KST).
House style = hs_004/hs_009..hs_013: full ~39 s measured script, premium lower-third captions, plain big keys (no box/underline), slow
mechanism holds, no camera shake, keyword-first title ending in 🤔, clean crisp 3D on cream. Format 분해 후 조립: laminated padlock + key
hero -> plates fan apart -> plug + 4 pin stacks -> SLOW: key pin / driver / spring named, drivers block the shear line -> right key lifts
every split to the shear line -> wrong key: pin 2 too high (red ring), plug stuck -> SLOW: plug + cam turn, two balls slip in, shackle
pops -> Yale 1865 flat key -> reassembled.
Object: shotlib/objects/padlock.json (tools/obj_padlock.py). Sources: research/trends/2026-11-04_padlock.md. Env HS014_STATUS overrides status."""
import json, os, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from hs014_common import NAR, ID, VOICE, LANG, SPEED, PADS, windows, ROOT, KEYS
B = windows(); T = round(B[-1], 3)
u = lambda t: round(t / T, 5)
SFX = "assets/sfx/src/100-CC0-SFX_0/"
OBJ = "padlock"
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
    if i == 0: return shot("hook_hero_padlock_and_key", a, b)
    if i == 1: return shot("plates_fan_apart", a, b)
    if i == 2: return shot("plug_and_pin_stacks", a, b)
    if i == 3: return seq(shot("key_pin_driver_spring", a, a + 4.3), shot("drivers_block_shear_line", a + 4.3, b, cue="block"))
    if i == 4: return dict(**seq(shot("right_key_slides_in", a, a + 1.7), shot("pins_lift_to_shear_line", a + 1.7, b, cue="lifts")), key=dict(text="SHEAR LINE", cue="shear", hold=1.8, **PLAIN))
    if i == 5: return seq(shot("wrong_key_in", a, a + 2.0), shot("pin_too_high_stuck", a + 2.0, b, cue="Stuck"))
    if i == 6: return seq(shot("plug_and_cam_turn", a, a + 2.6), shot("balls_slip_shackle_pops", a + 2.6, b, cue="balls"))
    if i == 7: return shot("yale_1865_flat_key", a, b)
    return shot("back_together", a, b)
S = dict(zip(KEYS, B))
SFXS = {0: [fx("synth:whoosh_up", S["hook"] + 0.4, -30, 0.6)],
        1: [fx("metal_03.ogg", S["plates"] + 0.3, -24, 0.2), fx("synth:whoosh_up", S["plates"] + 2.4, -26, 0.9)],
        2: [fx("synth:whoosh_down", S["cyl"] + 0.8, -26, 1.2)],
        3: [fx("switch_01.ogg", S["pins"] + 5.9, -24)],
        4: [fx("synth:whoosh_up", S["key"] + 0.3, -28, 1.0), fx("switch_01.ogg", S["key"] + 2.0, -22), fx("switch_01.ogg", S["key"] + 2.4, -24)],
        5: [fx("switch_01.ogg", S["wrong"] + 1.7, -22), fx("hit_02.ogg", S["wrong"] + 2.5, -26, 0.1)],
        6: [fx("switch_01.ogg", S["turn"] + 2.6, -20), fx("metal_03.ogg", S["turn"] + 3.4, -22, 0.2)],
        7: [fx("synth:whoosh_down", S["history"] + 0.6, -26, 1.2)],
        8: [fx("metal_03.ogg", S["back"] + 1.1, -20, 0.2)]}
scenes = []
for i, (n, src, beat, pause) in enumerate(NAR):
    s = dict(narration=n, source=src, visual=visual(i))
    if beat: s["beat"] = beat
    if pause is not None: s["pause_after"] = pause
    if SFXS.get(i): s["sfx"] = SFXS[i]
    scenes.append(s)
STATUS = os.environ.get("HS014_STATUS")
SRC = json.loads((ROOT / "research/trends/2026-11-04_padlock.sources.json").read_text())
sb = dict(id=ID, brand="hidden_systems", lang=LANG, voice=VOICE, speed=SPEED,
  status=STATUS or "READY - AI stage done 2026-11-04 (narration measured %.2f s, object shotlib/objects/padlock.json, stills locked); render/QA/upload by Routinizer scripts; slot 2026-11-26 22:00 KST (owner topic approval pt125u)" % T,
  title="Padlock: How The Right Key Actually Works 🤔", title_keywords=["padlock", "pin tumbler lock", "how a lock works"],
  title_alternatives=["Padlock: What's Inside A Cheap Lock? 🤔", "Pin Tumbler Lock: How A Key Opens It 🤔"],
  title_rule="keyword-first (owner 2026-11-03 22:52 KST): core search keyword leads, <= ~60 chars, ends with 🤔",
  chrome=False, xfade=0.0, scrim=0, caption_style="premium", pads=PADS,
  qa_shorts=dict(onset_max=0.3, beat_range=[1.5, 4.0], loop_max_diff=999.0), shot_defaults=dict(width=720, height=1280, fps=30),
  duration_range=[30, 46], look="pen", scrim_color=[247, 246, 242], pen_style="clean", frame_blend=False, encode=dict(crf=17, preset="medium"),
  format=dict(name="assembly", objects=[f"shotlib/objects/{OBJ}.json"], master_seconds=T,
              loop="soft: ends on the reassembled padlock + key hero like the opening frame",
              mechanism="SLOW 1 (root turned so the plug lies flat, pins up): key pins, drivers and springs glow in turn, a teal shear line appears and the drivers glow orange across it, the plug jiggles but cannot turn; right key slides in and each split lifts to the shear line; wrong key leaves pin 2 high (red ring); SLOW 2 (upright): the plug and its cam bar turn 90 deg, both steel balls slip inward out of the shackle notches, shackle pops up"),
  style=dict(owner_note="clean crisp 3D on cream (pen_style clean = no filter), captions lower third only, plain big keys at top (no box, no underline), no camera shake (timeline.shake 0), slow mechanism holds; own padlock geometry with no logo/text; every fading part keeps material alpha 1 (fades via alpha actions only)"),
  ip_notes="own procedural generic laminated padlock (no brand, logo or text); 4-pin stack layout per a common 4-pin padlock, heights and cam/ball layout illustrative; no lock-picking instructions",
  sources=SRC["sources"], fact_notes=SRC["fact_notes"], scenes=scenes)
p = ROOT / f"storyboards/{ID}.json"; p.write_text(json.dumps(sb, indent=1, ensure_ascii=False)); print(p, sum(len(s["narration"].split()) for s in scenes), "words", T, "s")

# keep every beat inside qa_shorts.beat_range (re-times cuts on narration word starts)
import subprocess, sys
subprocess.run([sys.executable, str(ROOT / "tools/fix_beats.py"), str(p)], check=True)
