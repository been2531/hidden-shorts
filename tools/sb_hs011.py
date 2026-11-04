"""Writes storyboards/hs_011_car_key_fob.json (owner pt125u "제작해보자": series_plan next-6 #2, Thu 2026-11-19 22:00 KST).
House style = hs_004/hs_009/hs_010: full ~40 s measured script, premium lower-third captions, plain big keys (no box/underline), slow
mechanism holds, no camera shake, keyword-first title ending in 🤔, clean crisp 3D on cream. Format 분해 후 조립: generic modern fob ->
back shell off (coin battery, hidden blade slides out) -> front off (board, chip, antenna) -> SLOW: unlock press, counter 0110 -> 0111,
scrambled into a new 12-bit hop row, old red row rejected -> SLOW: car door handle sends LF rings, fob answers with UHF rings ->
relay boxes chain the call to the far key -> dead battery: fob touches the start button, ring lights -> reassembled.
Object: shotlib/objects/key_fob.json (tools/obj_key_fob.py). Sources: research/trends/2026-11-04_car_key_fob.md. Env HS011_STATUS overrides status."""
import json, os, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from hs011_common import NAR, ID, VOICE, LANG, SPEED, PADS, windows, ROOT, KEYS
B = windows(); T = round(B[-1], 3)
u = lambda t: round(t / T, 5)
SFX = "assets/sfx/src/100-CC0-SFX_0/"
OBJ = "key_fob"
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
    if i == 0: return seq(shot("hook_hero_fob", a, a + 1.0), shot("hook_press_ring", a + 1.0, b, cue="password"))
    if i == 1: return shot("back_off_battery_blade", a, b)
    if i == 2: return shot("front_off_board_chip_antenna", a, b)
    if i == 3: return seq(shot("press_counter_up", a, a + 3.0), shot("scramble_hop_code", a + 3.0, b, cue="scrambles"))
    if i == 4: return seq(shot("new_code_row", a, a + 2.0), shot("old_code_rejected", a + 2.0, b, cue="recorded"))
    if i == 5: return seq(shot("door_lf_call", a, a + 3.0), shot("key_uhf_answer", a + 3.0, b, cue="answers"))
    if i == 6: return dict(**shot("relay_attack_chain", a, b), key=dict(text="RELAY ATTACK", cue="relay", hold=2.2, **dict(PLAIN, size=110)))
    if i == 7: return dict(**shot("dead_battery_start_button", a, b), key=dict(text="DEAD BATTERY?", cue="Dead", hold=1.8, **dict(PLAIN, size=106)))
    return seq(shot("reassemble", a, a + 2.2), shot("back_together_hero", a + 2.2, b, cue="brand"))
S = dict(zip(KEYS, B))
SFXS = {0: [fx("switch_01.ogg", S["hook"] + 1.05, -20), fx("synth:whoosh_up", S["hook"] + 1.1, -30, 0.5)],
        1: [fx("metal_03.ogg", S["shell"] + 0.3, -22, 0.2), fx("synth:whoosh_down", S["shell"] + 1.2, -26, 0.6)],
        2: [fx("synth:whoosh_up", S["board"] + 0.2, -24, 0.8)],
        3: [fx("switch_01.ogg", S["counter"] + 1.1, -20), fx("synth:whoosh_up", S["counter"] + 3.1, -28, 1.2)],
        4: [fx("hit_02.ogg", S["newcode"] + 2.3, -24, 0.12)],
        5: [fx("synth:whoosh_up", S["pocket"] + 0.8, -30, 1.2), fx("synth:whoosh_down", S["pocket"] + 3.1, -30, 1.0)],
        6: [fx("synth:whoosh_up", S["relay"] + 0.6, -26, 1.6)],
        7: [fx("switch_01.ogg", S["dead"] + 2.0, -20), fx("synth:whoosh_up", S["dead"] + 2.2, -30, 0.8)],
        8: [fx("synth:whoosh_down", S["back"] + 0.2, -24, 1.2), fx("switch_01.ogg", S["back"] + 2.4, -22)]}
scenes = []
for i, (n, src, beat, pause) in enumerate(NAR):
    s = dict(narration=n, source=src, visual=visual(i))
    if beat: s["beat"] = beat
    if pause is not None: s["pause_after"] = pause
    if SFXS.get(i): s["sfx"] = SFXS[i]
    scenes.append(s)
STATUS = os.environ.get("HS011_STATUS")
SRC = json.loads((ROOT / "research/trends/2026-11-04_car_key_fob.sources.json").read_text())
sb = dict(id=ID, brand="hidden_systems", lang=LANG, voice=VOICE, speed=SPEED,
  status=STATUS or "READY - AI stage done 2026-11-04 (narration measured %.2f s, object shotlib/objects/key_fob.json, stills locked); render/QA/upload by Routinizer scripts; slot 2026-11-19 22:00 KST (owner topic approval pt125u)" % T,
  title="Car Key Fob: Why It Changes Its Code Every Click 🤔", title_keywords=["Car Key Fob", "smart key", "keyless entry"],
  title_alternatives=["Car Key Fob: What's Inside? 🤔", "Smart Car Key: How Keyless Entry Works 🤔"],
  title_rule="keyword-first (owner 2026-11-03 22:52 KST): core search keyword leads, <= ~60 chars, ends with 🤔",
  chrome=False, xfade=0.0, scrim=0, caption_style="premium", pads=PADS,
  qa_shorts=dict(onset_max=0.3, beat_range=[1.5, 4.0], loop_max_diff=999.0), shot_defaults=dict(width=720, height=1280, fps=30),
  duration_range=[30, 46], look="pen", scrim_color=[247, 246, 242], pen_style="clean", frame_blend=False, encode=dict(crf=17, preset="medium"),
  format=dict(name="assembly", objects=[f"shotlib/objects/{OBJ}.json"], master_seconds=T,
              loop="soft: ends on the reassembled fob hero like the opening frame",
              mechanism="SLOW 1: unlock pressed, 4-bit counter row 0110 ticks to 0111, scrambled into a fresh 12-bit teal hop row; an old row turns red and gets an X; SLOW 2: car door handle sends weak LF rings to the fob, fob answers with UHF rings; relay boxes then chain the call to a far key"),
  style=dict(owner_note="clean crisp 3D on cream (pen_style clean = no filter), captions lower third only, plain big keys at top (no box, no underline), no camera shake (timeline.shake 0), slow mechanism holds; own generic fob geometry with no logo/text; every fading part keeps material alpha 1 (fades via alpha actions only)"),
  ip_notes="own generic modern fob (squircle shell, 4 buttons with generic glyphs, chrome trim, hidden blade); no maker logo or brand shape; generic stylised car door; bit rows illustrative, not real KeeLoq output",
  sources=SRC["sources"], fact_notes=SRC["fact_notes"], scenes=scenes)
p = ROOT / f"storyboards/{ID}.json"; p.write_text(json.dumps(sb, indent=1, ensure_ascii=False)); print(p, sum(len(s["narration"].split()) for s in scenes), "words", T, "s")

# keep every beat inside qa_shorts.beat_range (re-times cuts on narration word starts)
import subprocess, sys
subprocess.run([sys.executable, str(ROOT / "tools/fix_beats.py"), str(p)], check=True)
