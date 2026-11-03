"""Writes storyboards/hs_007_optimus_hand.json (hs_003 default style: full script ~38-40 s, premium lower-third captions,
plain big key labels (no box/underline), slow mechanism holds, no camera shake, keyword-first title). Windows = master
seconds of shotlib/objects/optimus_hand.json (scene boundaries SCENE_T, written by tools/obj_optimus_hand.py).
Hardware facts = Tesla patents (Apr 2026) / Musk statements; production hand may differ (Musk: patent joint was changed)."""
import json, pathlib
ROOT = pathlib.Path(__file__).resolve().parents[1]
obj = json.loads((ROOT / "shotlib/objects/optimus_hand.json").read_text()); T = obj["master_seconds"]; B = obj["scene_t"]
u = lambda t: round(t / T, 5)
SFX = "assets/sfx/src/100-CC0-SFX_0/"
def shot(label, a, b, cue=None):
    d = dict(type="shot", label=label, template="assembly", object="optimus_hand", seconds=round(b - a, 2), params=dict(window=[u(a), u(b)]), fit=True)
    if cue: d["cue"] = cue
    return d
def seq(*shots): return dict(type="sequence", shots=list(shots))
def fx(f, t, g, dur=None):
    d = dict(file=f if f.startswith("synth:") else SFX + f, at_master=t, gain_db=g)
    if dur: d["dur"] = dur
    return d
M = lambda k: obj["design_to_master"][str(k)] if str(k) in obj["design_to_master"] else None
def mt(t):   # design time -> master time (same piecewise map as the object builder)
    D, Mm = obj["remap"]["design"], obj["remap"]["master"]
    for (a, b), (c, d) in zip(zip(D, D[1:]), zip(Mm, Mm[1:])):
        if a <= t <= b: return round(c + (d - c) * (t - a) / (b - a), 3)
    return Mm[-1]
PLAIN = dict(style="plain", pos=[540, 290], size=124)
NAR = [
 ("Tesla's robot is in production. Musk says the hard part is the hand.", "TECHCRUNCH,ELECTREK,FIERCE", None),
 ("Strip the skin: Tesla's patents put no motors in the hand.", "TESLARATI,NOTATESLAAPP", None),
 ("They're in the forearm: twenty-five actuators per hand, Musk says.", "EV_COM,SUPRACITE", None),
 ("In the patent, each finger gets three thin cables, like tendons.", "TESLARATI,NOTATESLAAPP", None),
 ("They pass through the wrist's center into the palm.", "NOTATESLAAPP", None),
 ("Then the fingers, and a soft, glove-like skin.", "TESLARATI_TEASER", None),
 ("Now slowly. An actuator pulls one cable, and the finger curls.", "TESLARATI", "mechanism"),
 ("Pull a different one, and only the tip bends.", "TESLARATI,SUPRACITE", "mechanism"),
 ("Tesla's patent counts twenty-two degrees of freedom. Double the old hand.", "TESLARATI,TESLANORTH", None),
 ("Bend the wrist: cables pass through its center, so fingers don't twitch.", "NOTATESLAAPP", "mechanism"),
 ("The catch: robot fingers can't heal, Musk says. The hand still isn't perfected.", "VERGE,FIERCE,ELECTREK", None),
 ("Deliveries: late 2027, he says.", "ELECTREK", None),
]
def visual(i):
    a, b = B[i], B[i + 1]
    if i == 0: return shot("hero_burst", a, b)
    if i == 1: return shot("exploded_overview", a, b)
    if i == 2: return dict(**shot("forearm_actuators", a, b), key=dict(text="25", cue="twenty-five", hold=2.0, **PLAIN))
    if i == 3: return dict(**shot("cables", a, b), key=dict(text="3 CABLES", cue="three", hold=1.9, **PLAIN))
    if i == 4: return shot("wrist_palm", a, b)
    if i == 5: return shot("fingers_skin", a, b)
    if i == 6: return seq(shot("xray_in", a, mt(19.45)), shot("index_curl", mt(19.45), b, cue="pulls"))
    if i == 7: return shot("tip_bend", a, b)
    if i == 8: return dict(**shot("dof_wave", a, b), key=dict(text="22", cue="twenty-two", hold=2.0, **PLAIN))
    if i == 9: return seq(shot("wrist_bend", a, mt(31.6)), shot("wrist_back", mt(31.6), b, cue="so"))
    if i == 10: return seq(shot("catch_tips", a, mt(35.2)), shot("grip_sensors", mt(35.2), b, cue="hand"))
    return dict(**shot("loop_hero", a, b), key=dict(text="2027", cue="late", hold=1.8, style="plain", pos=[835, 1010], size=124))
SFXS = {0: [fx("synth:whoosh_up", mt(1.0), -15, 0.6), fx("noise_01.ogg", mt(1.05), -26, 0.8)],
        2: [fx("hit_01.ogg", mt(5.0) + 0.1 * k, -23, 0.1) for k in range(0, 12, 3)] + [fx("metal_03.ogg", mt(4.6), -20, 0.2)],
        3: [fx("switch_01.ogg", mt(8.4), -20), fx("synth:whoosh_up", mt(8.0), -24, 0.8)],
        4: [fx("metal_01.ogg", mt(11.0), -21, 0.2), fx("hit_02.ogg", mt(11.35), -21, 0.12), fx("metal_03.ogg", mt(11.7), -21, 0.2), fx("hit_04.ogg", mt(12.2), -20, 0.2)],
        5: [fx("hit_02.ogg", mt(14.6), -22, 0.12), fx("hit_02.ogg", mt(15.2), -22, 0.12), fx("slam_02.ogg", mt(16.3), -19, 0.35), fx("switch_02.ogg", mt(17.3), -18)],
        6: [fx("synth:whoosh_down", mt(17.8), -24, 0.8), fx("machine_01.ogg", mt(19.2), -24, 2.8)],
        7: [fx("machine_01.ogg", mt(23.8), -25, 1.8)],
        8: [fx("hit_01.ogg", mt(26.7) + 0.45 * k, -23, 0.1) for k in range(5)],
        9: [fx("synth:whoosh_up", mt(29.8), -23, 1.6), fx("synth:whoosh_down", mt(32.6), -24, 0.8)],
        10: [fx("switch_01.ogg", mt(35.2), -20)],
        11: [fx("noise_01.ogg", mt(38.4), -27, 1.2)]}
scenes = []
for i, (n, src, beat) in enumerate(NAR):
    s = dict(narration=n, source=src, visual=visual(i))
    if beat: s["beat"] = beat
    if i == 7: s["pause_after"] = 1.0      # hold the tip-only bend
    if SFXS.get(i): s["sfx"] = SFXS[i]
    scenes.append(s)
sb = dict(id="hs_007_optimus_hand", brand="hidden_systems", lang="en", voice="M1", speed=1.15,
  status="v1: NOT uploaded, NOT approved (owner t100u: prepare next video alongside hs_006)",
  title="Tesla Optimus Hand: Why Musk Says It's The Hardest Part 🤔", title_keywords=["Tesla Optimus", "Optimus Hand"],
  title_alternatives=["Tesla Optimus Hand: No Motors Inside? 🤔", "Tesla Optimus Hand: 22 Joints, Pulled By Cables 🤔"],
  title_rule="keyword-first (owner 2026-11-03 22:52 KST): core search keywords lead, <= ~60 chars",
  chrome=False, xfade=0.0, scrim=0, caption_style="premium", pads=dict(lead=0.1, gap=0.08, tail=0.12),
  qa_shorts=dict(onset_max=0.3, beat_range=[1.5, 4.0], loop_max_diff=14.0), shot_defaults=dict(width=720, height=1280, fps=30),
  duration_range=[30, 46], look="pen", scrim_color=[247, 246, 242], pen_style="clean", frame_blend=False, encode=dict(crf=17, preset="medium"),
  format=dict(name="assembly", object="shotlib/objects/optimus_hand.json", master_seconds=T,
              loop="'Deliveries: late 2027, he says.' runs into 'Tesla's robot is in production'; last frame = first frame (hero hand, same camera)",
              mechanism="x-ray: actuator pulls one cable -> index curls; another -> only the tip bends; 22-DoF finger wave; wrist bends while fingers stay"),
  style=dict(owner_note="hs_003 default: full script, premium lower-third captions + plain big key labels (no box/underline), slow mechanism holds, no camera shake, recognisable product from frame 0, no Tesla logo"),
  sources=[
   dict(id="TECHCRUNCH", url="https://techcrunch.com/2026/10/21/tesla-stars-optimus-robot-production-in-california-as-profit-falls-43/", accessed="2026-11-04", used_for="Fremont early production; 'first production-quality bots'"),
   dict(id="ELECTREK", url="https://electrek.co/2026/10/22/tesla-optimus-delivery-late-2027-hands-ai-problems/", accessed="2026-11-04", used_for="Musk: hand is the main issue; deliveries ~end of 2027"),
   dict(id="VERGE", url="https://www.theverge.com/tech/1016492/tesla-optimus-robots-production-musk-q3-earnings", accessed="2026-11-04", used_for="'We're building robots that do not have perfected hands'; robot hands can't heal"),
   dict(id="FIERCE", url="https://www.fiercesensors.com/ai/musk-spills-optimus-hand-teslas-planned-optimus-academy", accessed="2026-11-04", used_for="'It is mostly the hand'; humans self-repair, robots don't"),
   dict(id="TESLARATI", url="https://www.teslarati.com/tesla-optimus-v3-hand-arm-details-revealed-new-patents/", accessed="2026-11-04", used_for="patent: actuators in forearm, 4 DoF/finger, 2 wrist, 3 cables per finger, selective routing, 22 DoF"),
   dict(id="NOTATESLAAPP", url="https://www.notateslaapp.com/news/4010/engineering-optimus-hands-and-knees", accessed="2026-11-04", used_for="wrist lateral->vertical cable stack at the rotation centres (no crosstalk); Musk: patented rolling joint already changed"),
   dict(id="EV_COM", url="https://eletric-vehicles.com/tesla/tesla-files-patents-revealing-optimus-gen-3-mechanical-blueprint/", accessed="2026-11-04", used_for="Musk X 2025-11-15: 50 actuators (25 in each forearm and hand); forearm patent 23+2 linear actuators around a rotary actuator"),
   dict(id="SUPRACITE", url="https://read.supracite.com/articles/tesla-optimus-hand/", accessed="2026-11-04", used_for="patent reading: 25 linear actuators embodiment; cable routing"),
   dict(id="TESLANORTH", url="https://teslanorth.com/2026/10/08/tesla-optimus-tactile-sensor-patent/", accessed="2026-11-04", used_for="Gen 2 hand 11 DoF (Dec 2023) -> 22 DoF = double; tactile skin patent"),
   dict(id="TESLARATI_TEASER", url="https://www.teslarati.com/tesla-optimus-human-like-hands-teaser/", accessed="2026-11-04", used_for="look reference only: black glove-like hands, champagne-gold forearms (Tesla AI Weibo 2026-03-11)"),
  ],
  fact_notes=["All hardware details are Tesla patent filings (published Apr 2026) or Musk statements; Optimus V3 not publicly revealed; Musk said the patented finger joint was already changed -> narration attributes: 'Tesla's patents', 'In the patent', 'Musk says', 'he says'.",
              "'25 actuators per hand' = Musk: '25 in each forearm and hand' (X, 2025-11-15).",
              "'Double the old hand': Gen 2 hand (Dec 2023) 11 DoF vs 22 DoF in the patent.",
              "'only the tip bends' illustrates the patent's selective cable routing (cables behind some joints, in front of others); our animation is illustrative.",
              "3D: own procedural model after the Mar-2026 teaser look (black knit-glove hand, dark-grey pads, champagne-gold forearm); NO Tesla logo/wordmark; no Tesla photos/footage in the video; inner layout illustrative."],
  scenes=scenes)
p = ROOT / "storyboards/hs_007_optimus_hand.json"; p.write_text(json.dumps(sb, indent=1, ensure_ascii=False)); print(p, sum(len(s["narration"].split()) for s in scenes), "words")
