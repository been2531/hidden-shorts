"""Writes storyboards/hs_006_roadster_thrusters.json (hs_003 default style: full script ~35-40 s, premium lower-third captions,
plain big key labels, slow mechanism holds, no camera shake, keyword-first title). Windows = master seconds of
shotlib/objects/roadster_thrusters.json. ALL performance/hardware facts are Tesla/Musk CLAIMS from the 2026-10-15 event (car not shipped)."""
import json, pathlib
ROOT = pathlib.Path(__file__).resolve().parents[1]
obj = json.loads((ROOT / "shotlib/objects/roadster_thrusters.json").read_text()); T = obj["master_seconds"]
u = lambda t: round(t / T, 5)
SFX = "assets/sfx/src/100-CC0-SFX_0/"
def shot(label, a, b, secs, cue=None):
    d = dict(type="shot", label=label, template="assembly", object="roadster_thrusters", seconds=secs, params=dict(window=[u(a), u(b)]), fit=True)
    if cue: d["cue"] = cue
    return d
def seq(*shots): return dict(type="sequence", shots=list(shots))
def fx(f, t, g, dur=None):
    d = dict(file=f if f.startswith("synth:") else SFX + f, at_master=t, gain_db=g)
    if dur: d["dur"] = dur
    return d
PLAIN = dict(style="plain", pos=[540, 300], size=124)
scenes = [
 dict(narration="Tesla's new Roadster jumped over cars on air alone. What's inside?", source="TECHCRUNCH,DEALROOM",
      visual=seq(shot("hero_burst", 0, 2.0, 1.9), shot("exploded_overview", 2.0, 4.2, 2.3, cue="on")),
      sfx=[fx("noise_01.ogg", 0.0, -26, 1.0), fx("synth:whoosh_up", 1.05, -15, 0.6)]),
 dict(narration="Tesla says two carbon tanks hold about 600 liters of air.", source="TECHCRUNCH,CARANDDRIVER",
      visual=dict(**seq(shot("tanks", 4.2, 6.0, 2.0), shot("tanks_charged", 6.0, 7.6, 1.8, cue="about")), key=dict(text="600 L", cue="about", hold=2.0, **{**PLAIN, "pos": [540, 600]})),
      sfx=[fx("metal_03.ogg", 4.7, -20, 0.2), fx("metal_03.ogg", 5.2, -21, 0.2), fx("hit_02.ogg", 5.8, -20, 0.15), fx("synth:whoosh_up", 6.2, -24, 0.5)]),
 dict(narration="Ten nozzles: four at the back, then four underneath, two up front.", source="ELECTREK,CARANDDRIVER",
      visual=dict(**seq(shot("nozzles_rear", 7.6, 9.4, 2.0), shot("nozzles_under_front", 9.4, 12.2, 2.0, cue="then")),
                  key=dict(text="10 NOZZLES", cue="ten", hold=1.8, **PLAIN)),
      sfx=[fx("hit_01.ogg", 8.2, -21, 0.12), fx("hit_01.ogg", 8.35, -22, 0.12), fx("hit_01.ogg", 8.5, -22, 0.12), fx("hit_01.ogg", 8.65, -22, 0.12),
           fx("hit_03.ogg", 9.6, -21, 0.12), fx("hit_03.ogg", 9.9, -22, 0.12), fx("hit_02.ogg", 10.8, -21, 0.12), fx("hit_02.ogg", 10.95, -22, 0.12)]),
 dict(narration="Four fans pull air from under the car.", source="CARANDDRIVER",
      visual=shot("fans_skirt", 12.2, 15.6, 3.2), sfx=[fx("metal_01.ogg", 12.6, -22, 0.2), fx("metal_01.ogg", 13.0, -23, 0.2), fx("hit_04.ogg", 14.4, -20, 0.2)]),
 dict(narration="Then the body wraps around it all.", source="",
      visual=shot("wheels_body", 15.6, 18.2, 2.4), sfx=[fx("hit_02.ogg", 15.8, -21, 0.15), fx("hit_02.ogg", 16.1, -22, 0.15), fx("slam_02.ogg", 16.8, -18, 0.4), fx("switch_01.ogg", 17.7, -18)]),
 dict(narration="Now slowly. The fans suck the car down, up to two g's, Tesla claims.", source="VERGE,CARANDDRIVER", beat="mechanism",
      visual=dict(**seq(shot("xray_fans", 18.2, 20.4, 2.4), shot("suction_streaks", 20.4, 22.6, 2.6, cue="up")), key=dict(text="2 G", cue="two", hold=2.0, **PLAIN)),
      sfx=[fx("machine_01.ogg", 18.9, -24, 3.4), fx("synth:whoosh_up", 19.4, -22, 1.2)]),
 dict(narration="Enough, Tesla says, to cling to an upside-down road.", source="CARANDDRIVER,VERGE", beat="mechanism", pause_after=0.6,
      visual=seq(shot("roll_over_hang", 22.6, 26.2, 2.2), shot("roll_back", 26.2, 28.0, 1.8, cue="upside-down")),
      sfx=[fx("synth:whoosh_up", 23.1, -20, 1.6), fx("slam_01.ogg", 25.1, -22, 0.3), fx("synth:whoosh_down", 26.8, -22, 1.0)]),
 dict(narration="Open the valves: air blasts out the back, and the car shoots forward.", source="ELECTREK,DEALROOM", beat="mechanism",
      visual=seq(shot("valve_lines", 28.0, 29.6, 2.2), shot("rear_thrust", 29.6, 32.4, 2.6, cue="back")),
      sfx=[fx("switch_02.ogg", 28.3, -16), fx("noise_02.ogg", 29.6, -15, 2.4), fx("synth:whoosh_up", 29.7, -16, 1.4)]),
 dict(narration="Tesla's stage timer: zero to sixty in 0.81 seconds.", source="VERGE,ELECTREK",
      visual=dict(**shot("timer_hold", 32.4, 35.0, 2.8), key=dict(text="0.81 s", cue="sixty", hold=2.2, **PLAIN))),
 dict(narration="Fire the nozzles underneath: it hops. Nothing burns.", source="DEALROOM,CARANDDRIVER", beat="mechanism",
      visual=seq(shot("hop", 35.0, 37.2, 2.2), shot("land", 37.2, 38.6, 1.8, cue="hops")), sfx=[fx("noise_01.ogg", 35.4, -16, 2.2), fx("synth:whoosh_up", 35.6, -18, 1.0), fx("hit_04.ogg", 37.8, -18, 0.25)]),
 dict(narration="The catch: refills take hours. Production is promised for 2028.", source="ELECTREK,TECHCRUNCH",
      visual=dict(**seq(shot("catch_xray", 38.6, 40.2, 1.9), shot("catch_hold", 40.2, 41.6, 1.9, cue="production")), key=dict(text="2028", cue="promised", hold=2.0, **PLAIN))),
 dict(narration="Until it ships, it's all Tesla's claims.", source="TECHCRUNCH",
      visual=shot("loop_hero", 41.6, T, 2.6), sfx=[fx("noise_01.ogg", 42.0, -26, 1.6)]),
]
sb = dict(id="hs_006_roadster_thrusters", brand="hidden_systems", lang="en", voice="M1", speed=1.15,
  status="v3: car matched to the 2026-10-15 reveal (owner t96u), v2 trimmed narration kept; NOT uploaded, NOT approved",
  title="Tesla Roadster Thrusters: How It Flies On Air 🤔", title_keywords=["Tesla Roadster", "Thrusters"],
  title_alternatives=["Tesla Roadster Thrusters: Can Air Really Make It Fly? 🤔", "Tesla Roadster Flying: What's Inside? 🤔"],
  title_rule="keyword-first (owner 2026-11-03 22:52 KST): core search keywords lead, <= ~60 chars",
  chrome=False, xfade=0.0, scrim=0, caption_style="premium", pads=dict(lead=0.1, gap=0.08, tail=0.12),
  qa_shorts=dict(onset_max=0.3, beat_range=[1.5, 4.0], loop_max_diff=14.0), shot_defaults=dict(width=720, height=1280, fps=30),
  duration_range=[30, 46], look="pen", scrim_color=[247, 246, 242], pen_style="clean", frame_blend=False, encode=dict(crf=17, preset="medium"),
  format=dict(name="assembly", object="shotlib/objects/roadster_thrusters.json", master_seconds=T,
              loop="'...Tesla's claims.' runs into 'Tesla's new Roadster jumped over cars'; last frame = first frame (hovering car, same camera)",
              mechanism="x-ray suction (fans + air streaks), slow roll to hang under the road, valve feed lines -> rear-thrust launch, hop on the down nozzles"),
  style=dict(owner_note="hs_003 default: full script, premium lower-third captions + plain big key labels (no box/underline), slow mechanism holds, no camera shake, photoreal-look hero from frame 0, no Tesla logo"),
  sources=[
   dict(id="VERGE", url="https://www.theverge.com/transportation/1012552/tesla-roadster-next-gen-reveal-elon-musk", accessed="2026-11-03", used_for="event demo (upside-down ramp, flip, flight); fan suction up to 2 g; 0-60 claimed 0.81 s on stage; trims"),
   dict(id="TECHCRUNCH", url="https://techcrunch.com/2026/10/15/tesla-reveals-spacex-powered-roadster-that-flies-and-falls-with-style/", accessed="2026-11-03", used_for="jumped over Tesla line-up; Lars Moravy: 10 thrusters, 600 L compressed air, rechargeable; COPVs in every usable void; Musk: production 2028"),
   dict(id="ELECTREK", url="https://electrek.co/2026/10/15/an-updated-technical-look-at-teslas-kick-flipping-0-60-in-1s-next-gen-roadster/", accessed="2026-11-03", used_for="4 rear ports, one downward thruster at each corner, two front for yaw; refill currently 6-7 h (target 30 min); 0.81 s stage timer"),
   dict(id="CARANDDRIVER", url="https://www.caranddriver.com/news/a74165059/tesla-roadster-thrusters-fan-system-explained/", accessed="2026-11-03", used_for="two COPVs, 600 L, ~250 kg air, replace passenger seat; 10 nozzles; four rear fans; ground sealing; can sit on an upside-down road; up to 2 g at 200 mph"),
   dict(id="DEALROOM", url="https://dealroom.co/news/163149-tesla-unveils-a-flying-spacex-thruster-roadster-targets-production-in-20/", accessed="2026-11-03", used_for="cold gas = vents high-pressure air, nothing burns; jump over line-up; 2028"),
  ],
  fact_notes=["Every hardware/performance figure is a Tesla or Musk claim from the 2026-10-15 event; the car has NOT shipped -> narration: 'Tesla says', 'Tesla claims', 'it says', 'stage timer said', 'promised', 'it's all Tesla's claims'.",
              "Thruster count/placement per Electrek (Rocket trim, 10 nozzles: 4 rear, 4 down at the corners, 2 front); the 600 L / two-tank set-up is the Rocket trim (TechCrunch, Car and Driver).",
              "2 g is Tesla's figure at high speed (Car and Driver: 'up to 2 g at 200 mph'); upside-down: Car and Driver says the suction can hold it on an upside-down road even at a standstill.",
              "Refill 'hours' = Electrek: currently six or seven hours (Tesla target 30 min).",
              "v3 (owner t96u 2026-11-04): 3D car modelled after the revealed next-gen Roadster (research/roadster_ref/README.md): Ano White wedge, gold-tinted greenhouse, full-width front/rear light bars, black rocker + diffuser with 4 rear ports, pop-up wing, thin-blade wheels. Own 3D model, NO Tesla logo/wordmark, no official footage/photos in the video. v4 (owner t98u): split greenhouse (gold glass + body-colour A-pillar/roof rail, B-pillar, rear buttress), single side crease, black rocker wedge, thin front bar, profile measured off the press side view; hero hovers over a simplified Model 3 / Model Y / Cybertruck line-up (own 3D, no logos) and the hop jumps over that line-up (kickflip demo). Plumes / streaks are stylised."],
  scenes=scenes)
p = ROOT / "storyboards/hs_006_roadster_thrusters.json"; p.write_text(json.dumps(sb, indent=1, ensure_ascii=False)); print(p)
