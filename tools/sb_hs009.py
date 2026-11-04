"""Writes storyboards/hs_009_cybertruck_teardown.json (owner: pt116u topic, pt119u "속 뼈대 훅으로 가자" hook).
House style = hs_008/hs_004: full ~40 s script (measured, tools/tts_measure.py), premium lower-third captions, plain big key labels
(no box/underline), slow mechanism holds, no camera shake, keyword-first title ending in 🤔, clean crisp 3D on cream.
Format 분해 후 조립: hero Cybertruck -> skin lifts off (hook: Tesla says exoskeleton / skeleton inside) -> flat stainless panels
-> SLOW: inner frame, boron-steel A/B pillars glow -> giant castings slide out -> SLOW: pack slides out with the seats on its lid,
1,344 cells glow -> drive units (dual; Cyberbeast 3rd) -> SLOW: steer-by-wire signal, 4 wheels turn -> 48 V loop -> skin back on.
Object: shotlib/objects/cybertruck_teardown.json (tools/obj_cybertruck_teardown.py). Sources: research/trends/2026-11-04_cybertruck_teardown.md."""
import json, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from hs009_common import NAR, ID, VOICE, LANG, SPEED, PADS, windows, ROOT, KEYS
B = windows(); T = round(B[-1], 3)
u = lambda t: round(t / T, 5)
SFX = "assets/sfx/src/100-CC0-SFX_0/"
def shot(label, a, b, cue=None):
    d = dict(type="shot", label=label, template="assembly", object="cybertruck_teardown", seconds=round(b - a, 2), params=dict(window=[u(a), u(b)]), fit=True)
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
    if i == 0: return seq(shot("hook_hero", a, a + 2.35), shot("hook_skin_lifts", a + 2.35, b, cue="Lift"))
    if i == 1: return shot("flat_panels", a, b)
    if i == 2: return dict(**seq(shot("frame_reveal", a, a + 2.9), shot("boron_pillars", a + 2.9, b, cue="boron")), key=dict(text="BORON STEEL", cue="boron", hold=2.0, **dict(PLAIN, size=112)))
    if i == 3: return shot("giant_castings", a, b)
    if i == 4: return dict(**seq(shot("pack_out", a, a + 2.3), shot("lid_seats_lift", a + 2.3, a + 4.6), shot("cells_glow", a + 4.6, b, cue="seats")), key=dict(text="1,344 CELLS", cue="thirteen", hold=2.2, **PLAIN))
    if i == 5: return dict(**shot("drive_units", a, b), key=dict(text="CYBERBEAST: 3", cue="Cyberbeast", hold=1.4, **dict(PLAIN, size=104)))
    if i == 6: return seq(shot("steer_signal", a, a + 2.9), shot("four_wheel_steer", a + 2.9, b, cue="all"))
    if i == 7: return dict(**seq(shot("loop_lights", a, a + 2.6), shot("loop_pulse", a + 2.6, b, cue="cross")), key=dict(text="490 → 155", cue="four", hold=2.2, **PLAIN))
    return shot("skin_back_on", a, b)
S = dict(zip(KEYS, B))
SFXS = {0: [fx("synth:whoosh_up", 2.4, -21, 1.0), fx("metal_03.ogg", 2.45, -22, 0.2)],
        1: [fx("synth:whoosh_down", S["skin"] + 0.2, -26, 1.2)],
        2: [fx("synth:whoosh_up", S["frame"] + 0.1, -24, 0.8), fx("switch_01.ogg", S["frame"] + 3.6, -24)],
        3: [fx("machine_01.ogg", S["cast"] + 0.25, -30, 1.0), fx("hit_02.ogg", S["cast"] + 2.95, -24, 0.12)],
        4: [fx("synth:whoosh_down", S["pack"] + 0.2, -22, 1.4), fx("synth:whoosh_up", S["pack"] + 2.2, -24, 1.0), fx("switch_01.ogg", S["pack"] + 3.4, -24)],
        5: [fx("synth:whoosh_up", S["motors"] + 0.1, -24, 0.8), fx("hit_02.ogg", S["motors"] + 1.6, -26, 0.12), fx("metal_03.ogg", S["motors"] + 3.0, -22, 0.2)],
        6: [fx("switch_01.ogg", S["steer"] + 1.0, -24), fx("machine_01.ogg", S["steer"] + 2.6, -32, 0.9)],
        7: [fx("switch_01.ogg", S["wire"] + 0.2, -24), fx("synth:whoosh_up", S["wire"] + 2.4, -30, 1.6)],
        8: [fx("synth:whoosh_down", S["back"] + 0.1, -21, 1.0), fx("metal_03.ogg", S["back"] + 1.15, -18, 0.25), fx("hit_02.ogg", S["back"] + 1.4, -21, 0.12)]}
scenes = []
for i, (n, src, beat, pause) in enumerate(NAR):
    s = dict(narration=n, source=src, visual=visual(i))
    if beat: s["beat"] = beat
    if pause is not None: s["pause_after"] = pause
    if SFXS.get(i): s["sfx"] = SFXS[i]
    scenes.append(s)
import os
STATUS = os.environ.get("HS009_STATUS")
SRC = json.loads((ROOT / "research/trends/2026-11-04_cybertruck_teardown.sources.json").read_text())
sb = dict(id=ID, brand="hidden_systems", lang=LANG, voice=VOICE, speed=SPEED,
  status=STATUS or "READY - AI stage done 2026-11-04 (narration measured %.2f s, object shotlib/objects/cybertruck_teardown.json, stills locked); render/QA/upload by Routinizer scripts; slot 2026-11-14 22:00 KST (upload needs owner approval)" % T,
  title="Tesla Cybertruck Teardown: What's Under The Steel Skin? 🤔", title_keywords=["Tesla Cybertruck Teardown", "Cybertruck Teardown", "Cybertruck"],
  title_alternatives=["Tesla Cybertruck Teardown: Exoskeleton Or Skeleton? 🤔", "Tesla Cybertruck Teardown: What Holds It Together? 🤔"],
  title_rule="keyword-first (owner 2026-11-03 22:52 KST): core search keyword leads, <= ~60 chars, ends with 🤔",
  chrome=False, xfade=0.0, scrim=0, caption_style="premium", pads=PADS,
  qa_shorts=dict(onset_max=0.3, beat_range=[1.5, 4.0], loop_max_diff=999.0), shot_defaults=dict(width=720, height=1280, fps=30),
  duration_range=[30, 46], look="pen", scrim_color=[247, 246, 242], pen_style="clean", frame_blend=False, encode=dict(crf=17, preset="medium"),
  format=dict(name="assembly", objects=["shotlib/objects/cybertruck_teardown.json"], master_seconds=T,
              loop="none on purpose: ends on the reassembled truck (skin back on); loop QA threshold relaxed to 999",
              mechanism="SLOW 1: skin gone, conventional frame holds, boron-steel A/B pillars glow teal; SLOW 2: pack slides out with the seats on its lid, lid + seats lift, 1,344 cells glow (4 blocks x 7 x 48); SLOW 3: steering wheel turns, a teal signal (no shaft) runs to the front and rear actuators, all four wheels turn"),
  style=dict(owner_note="clean crisp 3D on cream (pen_style clean = no filter), captions lower third only, plain big keys at top (no box, no underline), no camera shake (timeline.shake 0), slow mechanism holds; own Cybertruck geometry with no logo/wordmark; every fading part keeps material alpha 1 (fades via alpha actions only)"),
  ip_notes="own procedural Cybertruck-shaped geometry (current production look: single-peak roofline, flat stainless panels, light bars, hex aero covers, vault tonneau); no Tesla logo/wordmark; no official footage; Tesla named factually; Tesla claims attributed ('Tesla says'); inner layout illustrative",
  sources=SRC["sources"], fact_notes=SRC["fact_notes"], scenes=scenes)
p = ROOT / f"storyboards/{ID}.json"; p.write_text(json.dumps(sb, indent=1, ensure_ascii=False)); print(p, sum(len(s["narration"].split()) for s in scenes), "words", T, "s")

# keep every beat inside qa_shorts.beat_range (re-times cuts on narration word starts)
import subprocess, sys
subprocess.run([sys.executable, str(ROOT / "tools/fix_beats.py"), str(p)], check=True)
