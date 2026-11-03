"""Writes storyboards/hs_005_foldable_hinge.json (v3, owner 2026-11-03 22:28 KST: hs_003 default style - full script,
premium script captions + big key labels, slow mechanism holds). Windows are master-timeline seconds of shotlib/objects/foldable_hinge.json."""
import json, pathlib
ROOT = pathlib.Path(__file__).resolve().parents[1]
obj = json.loads((ROOT / "shotlib/objects/foldable_hinge.json").read_text()); T = obj["master_seconds"]
u = lambda t: round(t / T, 5)
SFX = "assets/sfx/src/100-CC0-SFX_0/"
def shot(label, a, b, secs, cue=None):
    d = dict(type="shot", label=label, template="assembly", object="foldable_hinge", seconds=secs, params=dict(window=[u(a), u(b)]), fit=True)
    if cue: d["cue"] = cue
    return d
def seq(*shots): return dict(type="sequence", shots=list(shots))
def fx(f, t, g, dur=None):
    d = dict(file=f if f.startswith("synth:") else SFX + f, at_master=t, gain_db=g)
    if dur: d["dur"] = dur
    return d
PLAIN = dict(style="plain", pos=[540, 300], size=124)
scenes = [
 dict(narration="iPhone Duo screens are cracking near the hinge, just days after launch.", source="VERGE,MACRUMORS",
      visual=shot("hero_crack_burst", 0, 2.6, 3.2), sfx=[fx("glass_01.ogg", 0.15, -20), fx("synth:whoosh_up", 1.05, -15, 0.6)]),
 dict(narration="Apple says a small number of units are affected. So what's inside this hinge?", source="VERGE,MACRUMORS,MACWORLD",
      visual=seq(shot("core_gears", 2.6, 4.6, 2.4), shot("core_cams", 4.6, 6.4, 2.0, cue="so")),
      sfx=[fx("hit_01.ogg", 3.6, -18, 0.18), fx("hit_02.ogg", 4.5, -19, 0.18), fx("metal_03.ogg", 5.2, -24, 0.18)]),
 dict(narration="A chain of thin metal links, like a watch band, shares the bend.", source="IFIXIT",
      visual=shot("link_chain", 6.4, 9.8, 3.3), sfx=[fx("hit_02.ogg", 6.8, -20, 0.15), fx("hit_02.ogg", 7.3, -21, 0.15), fx("hit_01.ogg", 7.8, -20, 0.15)]),
 dict(narration="A flex cable crosses the gap to power the other half.", source="IFIXIT",
      visual=shot("flex_cable", 9.8, 13.0, 3.0), sfx=[fx("hit_03.ogg", 10.3, -20, 0.18), fx("hit_02.ogg", 11.9, -17, 0.18)]),
 dict(narration="Gears keep both halves turning together, under one fragile folding screen.", source="IFIXIT,HTX-CT",
      visual=shot("halves_screen", 13.0, 16.6, 3.6), sfx=[fx("hit_03.ogg", 13.5, -17, 0.2), fx("hit_03.ogg", 13.8, -18, 0.2), fx("synth:whoosh_up", 14.4, -24, 0.4), fx("hit_01.ogg", 15.0, -22, 0.15)]),
 dict(narration="Now watch it fold slowly.", source="", beat="mechanism",
      visual=shot("sync_fold", 16.6, 19.2, 2.2), sfx=[fx("synth:whoosh_up", 17.2, -21, 1.2), fx("metal_01.ogg", 18.2, -24, 0.25)]),
 dict(narration="The screen curls into a teardrop, so it never folds flat.", source="IFIXIT,HTX-CT", beat="mechanism", pause_after=0.7,
      visual=seq(shot("slow_close", 19.2, 21.6, 2.1), shot("teardrop_end_view", 21.6, 24.8, 2.1, cue="so")), sfx=[fx("switch_01.ogg", 22.6, -14)]),
 dict(narration="Here's the likely problem. iFixit suspects the center support bar doesn't drop down far enough.", source="IFIXIT", beat="mechanism",
      visual=seq(shot("approach_hot_spot", 24.8, 26.0, 2.85), shot("bar_presses", 26.0, 28.6, 3.1, cue="center")),
      sfx=[fx("hit_02.ogg", 26.3, -16, 0.2), fx("metal_05.ogg", 26.5, -22, 0.3)]),
 dict(narration="That leaves a stress hot spot, so metal presses on the fragile screen.", source="IFIXIT", beat="mechanism",
      visual=dict(**seq(shot("hot_spot_hold", 28.6, 29.8, 1.8), shot("crack_appears", 29.8, 31.4, 2.4, cue="metal")), key=dict(text="HOT SPOT", cue="hot", hold=2.0, **PLAIN)),
      sfx=[fx("glass_02.ogg", 30.05, -14), fx("glass_01.ogg", 30.5, -20)]),
 dict(narration="One YouTuber tortured a unit, and found a thin middle link snapped at a notch.", source="CURIOUSHAGI",
      visual=dict(**seq(shot("to_link", 31.4, 32.1, 2.0), shot("link_snap", 32.1, 34.6, 2.3, cue="found")), key=dict(text="SNAPPED LINK", cue="snapped", hold=2.0, **PLAIN)),
      sfx=[fx("metal_07.ogg", 32.25, -13), fx("hit_04.ogg", 32.3, -18, 0.2)]),
 dict(narration="Apple hasn't confirmed the cause. For now, it's replacing affected units.", source="VERGE,MACRUMORS,MACWORLD",
      visual=seq(shot("pull_back", 34.6, 36.4, 1.9), shot("loop_hero", 36.4, T, 2.2, cue="for"))),
]
sb = dict(id="hs_005_foldable_hinge", brand="hidden_systems", lang="en", voice="M1", speed=1.1,
  status="v4 crackgate angle (owner 22:55 KST); full script, premium captions, plain key labels, photoreal-look hero; NOT uploaded, NOT approved",
  title="iPhone Duo Crackgate: Is The Hinge Cracking Screens? 🤔", title_keywords=["iPhone Duo", "Crackgate"],
  title_alternatives=["iPhone Duo Crackgate: Why The Hinge Cracks The Screen 🤔", "iPhone Duo Crackgate: The Hinge Hot Spot 🤔"],
  title_rule="keyword-first (owner 2026-11-03 22:52 KST): core search keywords lead, <= ~60 chars",
  chrome=False, xfade=0.0, scrim=0, caption_style="premium", pads=dict(lead=0.1, gap=0.14, tail=0.12),
  qa_shorts=dict(onset_max=0.3, beat_range=[1.5, 4.0], loop_max_diff=14.0), shot_defaults=dict(width=720, height=1280, fps=30),
  duration_range=[30, 45], look="pen", scrim_color=[247, 246, 242], pen_style="clean", frame_blend=False, encode=dict(crf=17, preset="medium"),
  format=dict(name="assembly", object="shotlib/objects/foldable_hinge.json", master_seconds=T,
              loop="'Now you know why' runs into 'This phone folds flat'; last frame = first frame (closed phone, same camera)",
              mechanism="slow close to the teardrop with an end-on hold; slow holds at 90 and 145 deg; then one real-speed close/open/close with magnet snap"),
  style=dict(owner_note="2026-11-03 22:28 KST: hs_003 default restored - full ~120-word script, ~35-40 s, slow mechanism holds, premium lower-third script captions + big key labels (100+ PARTS, < 4 mm, 15-145 deg)"),
  sources=[
   dict(id="VERGE", url="https://www.theverge.com/tech/1018760/iphone-duo-crackgate-inside-screen-hinge-crack", accessed="2026-11-03", used_for="'crackgate'; bright line from the centre to the right side; hinge tightens, crack; Apple statement: issue on a small number of units, AppleCare replacement"),
   dict(id="VERGE-IFIXIT", url="https://www.theverge.com/tech/1020145/iphone-duo-crackgate-broken-screen-hinge", accessed="2026-11-03", used_for="iFixit (Shahram Mokhtari): screen pushes against part of the hinge; centre support bar might not drop down far enough; metal hitting the screen"),
   dict(id="CURIOUSHAGI", url="https://www.theverge.com/tech/1018290/dissected-iphone-duo-crackgate-hinge-screen", accessed="2026-11-03", used_for="YouTuber CuriousHagi reproduced a crack in durability (torture) testing; thin middle link snapped at a small notch; marks at the support plate"),
   dict(id="MACRUMORS", url="https://www.macrumors.com/2026/10/26/iphone-duo-crack-apple-response/", accessed="2026-11-03", used_for="Apple statement; cause not stated; iFixit: centre support bar may not retract"),
   dict(id="APPLEINSIDER", url="https://appleinsider.com/articles/26/10/25/hinge-damage-suspected-to-be-behind-iphone-duo-screen-cracks", accessed="2026-11-03", used_for="iFixit simulation: centre support doesn't drop far enough -> stress hotspot where the crossing flex cable meets the central hinge support"),
   dict(id="MACWORLD", url="(owner-provided: Macworld 2026-11-02)", accessed="2026-11-03", used_for="follow-up coverage (not opened this run)"),
   dict(id="IFIXIT", url="https://www.ifixit.com/News/119895/iphone-duo-teardown", accessed="2026-11-03", used_for="hinge anatomy: waterdrop bend, watch-band links, sync gears, springs, accordion flex cable"),
   dict(id="HTX-CT", url="https://www.iclarified.com/102981/ct-scan-reveals-how-iphone-duos-hinge-works-video", accessed="2026-11-03", used_for="gears keep both halves at the same angle; teardrop"),
  ],
  fact_notes=["Cause NOT confirmed by Apple: narration says 'likely' / 'iFixit suspects' / 'hasn't confirmed'.",
              "Apple: 'an issue impacting the inner display on a small number of iPhone Duo units' -> AppleCare replacement (AppleCare+ not required).",
              "CuriousHagi broke his unit in a torture/durability test -> narration says 'tortured a unit'.",
              "3D model is generic: no Apple logo; crack is a stylised line (no real photos/footage).",
              "Title uses 'Is ...?' (question) because the cause is suspected, not confirmed."],
  scenes=scenes)
p = ROOT / "storyboards/hs_005_foldable_hinge.json"; p.write_text(json.dumps(sb, indent=1, ensure_ascii=False)); print(p)
