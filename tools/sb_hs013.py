"""Writes storyboards/hs_013_airpods_pro.json (owner pt125u "제작해보자": series_plan next-6 #4, Tue 2026-11-24 22:00 KST).
House style = hs_004/hs_009..hs_012: full ~38 s measured script, premium lower-third captions, plain big keys (no box/underline), slow
mechanism holds, no camera shake, keyword-first title ending in 🤔, clean crisp 3D on cream. Format 분해 후 조립: white stem earbud
hero -> tip off (foam) -> shell halves part (glued coin battery, driver, chip) -> SLOW: noise wave reaches the outer mic, the chip
grows an inverted copy, the speaker plays it, waves merge into a flat line, inner mic checks -> SLOW: stem squeeze sensor + two mic
beams -> heart-rate IR pulses + trace -> glue beads around the battery (iFixit 0/10) -> reassembled.
Object: shotlib/objects/earbud.json (tools/obj_earbud.py). Sources: research/trends/2026-11-04_airpods_pro.md. Env HS013_STATUS overrides status."""
import json, os, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from hs013_common import NAR, ID, VOICE, LANG, SPEED, PADS, windows, ROOT, KEYS
B = windows(); T = round(B[-1], 3)
u = lambda t: round(t / T, 5)
SFX = "assets/sfx/src/100-CC0-SFX_0/"
OBJ = "earbud"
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
    if i == 0: return shot("hook_hero_earbud", a, b)
    if i == 1: return shot("tip_off_foam", a, b)
    if i == 2: return shot("shell_open_battery_driver_chip", a, b)
    if i == 3: return seq(shot("noise_wave_outer_mic", a, a + 3.2), shot("chip_flips_wave", a + 3.2, a + 5.4, cue="flips"), shot("speaker_plays_antinoise", a + 5.4, b, cue="speaker"))
    if i == 4: return seq(shot("waves_cancel", a, a + 2.4), shot("inner_mic_checks", a + 2.4, b, cue="inside"))
    if i == 5: return seq(shot("stem_squeeze_sensor", a, a + 2.4), shot("stem_mic_beams", a + 2.4, b, cue="Two"))
    if i == 6: return shot("heart_rate_infrared", a, b)
    if i == 7: return dict(**shot("glued_battery_repair_zero", a, b), key=dict(text="REPAIR: 0/10", cue="zero", hold=2.0, **dict(PLAIN, size=110)))
    return shot("back_together", a, b)
S = dict(zip(KEYS, B))
SFXS = {0: [fx("synth:whoosh_up", S["hook"] + 0.4, -30, 0.6)],
        1: [fx("switch_01.ogg", S["tip"] + 0.3, -24)],
        2: [fx("synth:whoosh_up", S["open"] + 0.1, -24, 0.9)],
        3: [fx("synth:rumble", S["anc"] + 0.6, -30, 2.4), fx("synth:whoosh_up", S["anc"] + 3.6, -28, 1.2)],
        4: [fx("synth:whoosh_down", S["cancel"] + 0.2, -26, 1.2)],
        5: [fx("switch_01.ogg", S["stem"] + 1.0, -20), fx("switch_01.ogg", S["stem"] + 1.5, -22)],
        6: [fx("hit_02.ogg", S["heart"] + 1.0, -30, 0.1), fx("hit_02.ogg", S["heart"] + 1.9, -30, 0.1)],
        7: [fx("metal_03.ogg", S["repair"] + 1.2, -24, 0.2)],
        8: [fx("synth:whoosh_down", S["back"] + 0.1, -24, 1.0), fx("switch_01.ogg", S["back"] + 1.3, -22)]}
scenes = []
for i, (n, src, beat, pause) in enumerate(NAR):
    s = dict(narration=n, source=src, visual=visual(i))
    if beat: s["beat"] = beat
    if pause is not None: s["pause_after"] = pause
    if SFXS.get(i): s["sfx"] = SFXS[i]
    scenes.append(s)
STATUS = os.environ.get("HS013_STATUS")
SRC = json.loads((ROOT / "research/trends/2026-11-04_airpods_pro.sources.json").read_text())
sb = dict(id=ID, brand="hidden_systems", lang=LANG, voice=VOICE, speed=SPEED,
  status=STATUS or "READY - AI stage done 2026-11-04 (narration measured %.2f s, object shotlib/objects/earbud.json, stills locked); render/QA/upload by Routinizer scripts; slot 2026-11-24 22:00 KST (owner topic approval pt125u)" % T,
  title="AirPods Pro: How They Erase Noise With Sound 🤔", title_keywords=["AirPods Pro", "AirPods Pro 3", "noise cancelling"],
  title_alternatives=["AirPods Pro: What's Inside A Tiny Earbud? 🤔", "AirPods Pro 3: What's Inside? 🤔"],
  title_rule="keyword-first (owner 2026-11-03 22:52 KST): core search keyword leads, <= ~60 chars, ends with 🤔",
  chrome=False, xfade=0.0, scrim=0, caption_style="premium", pads=PADS,
  qa_shorts=dict(onset_max=0.3, beat_range=[1.5, 4.0], loop_max_diff=999.0), shot_defaults=dict(width=720, height=1280, fps=30),
  duration_range=[30, 46], look="pen", scrim_color=[247, 246, 242], pen_style="clean", frame_blend=False, encode=dict(crf=17, preset="medium"),
  format=dict(name="assembly", objects=[f"shotlib/objects/{OBJ}.json"], master_seconds=T,
              loop="soft: ends on the reassembled earbud hero like the opening frame",
              mechanism="SLOW 1: an orange noise wave slides in to the outer mic (glows), the chip glows and a teal inverted copy grows out of a flat line, the driver glows and sends rings; then the teal wave moves onto the orange one, both fade into a flat grey line and the inner mic glows; SLOW 2: the stem pinches and its sensor strip glows, then two mic beams light toward the mouth"),
  style=dict(owner_note="clean crisp 3D on cream (pen_style clean = no filter), captions lower third only, plain big keys at top (no box, no underline), no camera shake (timeline.shake 0), slow mechanism holds; own earbud geometry with no logo/text; every fading part keeps material alpha 1 (fades via alpha actions only)"),
  ip_notes="own procedural stem-earbud geometry (white head, angled nozzle, silicone tip, short stem) with NO Apple logo/text; internal layout illustrative; Apple claims attributed; iFixit score attributed",
  sources=SRC["sources"], fact_notes=SRC["fact_notes"], scenes=scenes)
p = ROOT / f"storyboards/{ID}.json"; p.write_text(json.dumps(sb, indent=1, ensure_ascii=False)); print(p, sum(len(s["narration"].split()) for s in scenes), "words", T, "s")

# keep every beat inside qa_shorts.beat_range (re-times cuts on narration word starts)
import subprocess, sys
subprocess.run([sys.executable, str(ROOT / "tools/fix_beats.py"), str(p)], check=True)
