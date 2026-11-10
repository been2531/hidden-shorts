"""Write storyboards/hs_021_ebike_battery.json as DRAFT. Run: python3 tools/sb_hs021.py"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
T = 39.0
secs = [3.3, 2.6, 3.3, 2.8, 2.6, 2.5, 2.4, 3.3, 2.5, 3.1, 2.6, 2.8, 3.5]
assert abs(sum(secs) - 37.3) < 0.05, sum(secs)
wins = []
acc = 0.0
for i, s in enumerate(secs):
    a = acc / T
    acc += s
    b = 1.0 if i == len(secs) - 1 else acc / T
    wins.append([round(a, 5), round(b, 5)])


def whoosh(g=-24, f=0.12, d=0.5):
    return [{"file": "synth:whoosh_up", "at_frac": f, "dur": d, "gain_db": g}]


def scene(i, caption, narration, source, label, extra=None):
    vis = {
        "type": "shot",
        "label": label,
        "template": "assembly",
        "object": "ebike_battery",
        "seconds": secs[i],
        "params": {"window": wins[i]},
        "fit": True,
    }
    rec = {
        "narration": narration,
        "caption": caption,
        "source": source,
        "visual": vis,
        "sfx": whoosh(-22 if i == 0 else (-24 if i < 4 else -26), 0.12 if i else 0.48, 0.55 if i == 0 else 0.48),
        "captions": [caption],
    }
    if extra:
        rec.update(extra)
    if i == 0:
        rec["sfx"] = [
            {"file": "assets/sfx/src/100-CC0-SFX_0/switch_01.ogg", "at_frac": 0.12, "gain_db": -8},
            {"file": "synth:whoosh_up", "at_frac": 0.48, "dur": 0.55, "gain_db": -22},
        ]
        rec["action"] = "in_use"
    return rec


scenes = [
    scene(0, "Six adults died",
          "A three-alarm fire in Brooklyn killed six adults this month.",
          "NYC_MAYOR_1105", "hook_latch"),
    scene(1, "Called before dawn",
          "The call came in at one thirty-nine in the morning.",
          "NYC_MAYOR_1105", "explode_overview"),
    scene(2, "Cause not named",
          "Investigators said it is too early to name a cause.",
          "NYC_MAYOR_1105", "pack_hold"),
    scene(3, "Not that fire",
          "This is not that fire. This is a typical e-bike pack.",
          "NYC_MAYOR_1105", "pack_turn"),
    scene(4, "Rows of lithium cells",
          "Inside, rows of cylindrical lithium cells store the energy.",
          "GENERAL_LIION", "cells_reveal"),
    scene(5, "Cells in a rack",
          "A plastic rack holds those cells in a tight grid.",
          "GENERAL_LIION", "rack_hold"),
    scene(6, "Ions between layers",
          "Each cell moves ions between two layers.",
          "GENERAL_LIION", "cell_close"),
    scene(7, "Cells can run away",
          "If a cell overheats or is overcharged, that reaction can run away.",
          "GENERAL_LIION", "runaway_glow"),
    scene(8, "Heat can jump cells",
          "Heat can then spread from one cell to the next.",
          "GENERAL_LIION", "heat_spread"),
    scene(9, "A protection board",
          "A protection board should cut current when voltage or heat goes too far.",
          "GENERAL_LIION", "pcm_hold"),
    scene(10, "Not a Brooklyn finding",
          "None of this names what started the Brooklyn fire.",
          "NYC_MAYOR_1105", "wide_hold"),
    scene(11, "Findings will be shared",
          "Officials said they will share findings when the investigation is done.",
          "NYC_MAYOR_1105", "reassemble"),
    scene(12, "so now you know why",
          "Would you charge a pack like this indoors overnight? So now you know why",
          "NYC_MAYOR_1105", "loop_reassembled",
          extra={"ending_question": "Would you charge a pack like this indoors overnight?"}),
]

sb = {
    "id": "hs_021_ebike_battery",
    "brand": "hidden_systems",
    "lang": "en",
    "voice": "M1",
    "speed": 1.15,
    "status": "READY for render/QA/upload by Routinizer scripts - NOT uploaded; publish_at_kst 2026-11-16 19:00 KST (Mon); topic approved as slot hs_021; preview 19/19 (duration 38.279s) with frame caption read-through; likeness checked against handle-top pedelec refs (IoU 0.529 rack / 0.443 downtube); aligned 18650 grid and s11 handle in frame",
    "title": "E-Bike Battery: Why Can A Pack Run Away? 🤔",
    "title_kind": "news",
    "title_keywords": ["E-Bike Battery"],
    "title_keywords_secondary": ["e-bike battery", "Brooklyn fire", "lithium battery", "thermal runaway"],
    "title_alternatives": [
        "E-Bike Batteries: Why Can A Pack Run Away? 🤔",
        "E-Bike Pack: Why Can Cells Run Away? 🤔",
    ],
    "title_rule": "news: keyword first, one question, 🤔; 44 chars. Do not title this as if Brooklyn's cause is known.",
    "caption_style": "keyword_chunks",
    "explode_starts_s": 1.2,
    "chrome": False,
    "xfade": 0.0,
    "scrim": 0,
    "pads": {"lead": 0.1, "gap": 0.14, "tail": 0.12},
    "qa_shorts": {"onset_max": 0.3, "beat_range": [1.5, 4.0], "loop_max_diff": 14.0},
    "shot_defaults": {"width": 720, "height": 1280, "fps": 30},
    "duration_range": [38, 40],
    "look": "pen",
    "pen_style": "clean",
    "frame_blend": False,
    "encode": {"crf": 17, "preset": "medium"},
    "likeness": {
        "references": [
            "storyboards/hs_021_ebike_battery/ref_rack_pack.jpg",
            "storyboards/hs_021_ebike_battery/ref_downtube_pack.jpg",
            "storyboards/hs_021_ebike_battery/ref_18650_pcm.jpg",
        ],
        "checked": True,
        "notes": "Compared house-look hook/explode/s11 stills to Wikimedia handle-top rack (ref_rack_pack.jpg, IoU 0.529) and Yamaha-style downtube loop-handle (ref_downtube_pack.jpg, IoU 0.443) photos. Generic satin-charcoal handle-top pack: loop above the case, four LED window, gold bottom pads, no Bosch/Yamaha marks. Explode shows a tidy 3x2x3 18650 grid with nickel strips; s11 keeps the handle and top in frame.",
    },
    "format": {
        "name": "assembly",
        "objects": ["shotlib/objects/ebike_battery.json"],
        "master_seconds": 39.0,
        "loop": "soft: last unfinished line runs into line 1; last frame = first assembled hero",
        "hook": "1s in-use (latch clicks, LEDs blink) on cream, standing pack filling ~65-75% of frame height, then a slow push-in; ghost explode at 1.2s",
        "explode": "ghost outer shell, parts stay near home, subject fills 60-80% of frame height",
        "ending": "last 2–3 s: leftover indoor-charging question + the unfinished loop line",
        "caption_frame": "keep captions at margin_v 540; frame the focus in y 300-1250",
    },
    "style": {
        "owner_note": "clean crisp 3D on cream (pen_style clean = no filter), captions lower third only, keyword chunks 2-5 words (no box, no underline), no camera shake, slow mechanism holds; own generic e-bike pack geometry with no logo/text. NEVER name the Brooklyn fire's cause."
    },
    "ip_notes": "own procedural generic handle-top e-bike lithium pack (no brand, logo or text). Shape loosely referenced from Wikimedia photos of a Bosch Powerpack 400 and a Yamaha-style downtube pack (handle loop, tall rounded case, LED window, bottom contacts). 18 cylindrical cells, nickel strips and a green PCM are illustrative — not a teardown of any commercial pack and not a depiction of the Sunset Park fire. Do not place Bosch, Yamaha, ESPRESSO, POWERPACK or Li-ion wordmarks on the model.",
    "sources": [
        {
            "id": "NYC_MAYOR_1105",
            "url": "https://www.nyc.gov/mayors-office/news/2026/11/transcript--mayor-mamdani-holds-press-conference-on-brooklyn-fir",
            "accessed": "2026-11-10",
            "used_for": "Mayor / FDNY press conference Nov 5, 2026: call at 1:39 AM to 653 58th Street, Sunset Park, Brooklyn; intense fast-growing three-alarm fire; six adults died; under control 4:28 AM; 74 units and 231 fire and EMS personnel. Quote: it is still too early to determine the cause. Fire marshals investigating; findings will be shared when finalized. Address and unit counts used in the description, not every spoken line.",
        },
        {
            "id": "GENERAL_LIION",
            "url": "https://www.cpsc.gov/Recalls/2027/HAIARA-Power-Banks-Recalled-Due-to-Risk-of-Serious-Injury-or-Death-from-Fire-and-Burn-Hazards-Sold-on-Amazon-com-by-Mitrytech",
            "accessed": "2026-11-10",
            "used_for": "General lithium-ion mechanism language only (ion shuttle between layers, thermal runaway if a cell overheats or is overcharged, heat spreading cell to cell, protection board cutting current), matching hs_016. NOT a finding about the Brooklyn fire or about any named e-bike pack.",
        },
    ],
    "fact_notes": [
        "'A three-alarm fire in Brooklyn killed six adults this month' = NYC_MAYOR_1105 (three-alarm; Sunset Park, Brooklyn; six adults died; Nov 5, 2026, which is this month as of record and publish).",
        "'The call came in at one thirty-nine in the morning' = NYC_MAYOR_1105 (1:39 AM).",
        "'Investigators said it is too early to name a cause' = NYC_MAYOR_1105 (mayor: still too early to determine the cause; fire marshals are investigating — named as investigators in speech).",
        "'This is not that fire. This is how a typical e-bike pack is built' = explicit disclaimer. Do not say the Brooklyn fire was an e-bike battery fire.",
        "'rows of cylindrical lithium cells store the energy' = general pack construction; cell count in the model (18) is illustrative.",
        "'Each cell moves ions between two layers' = general Li-ion; not a Brooklyn finding.",
        "'If a cell overheats or is overcharged, that chemical reaction can run away' = general thermal-runaway mechanism, NOT a named cause of the Brooklyn fire.",
        "'Heat can then spread from one cell to the next' = general propagation; illustration only.",
        "'A protection board should cut current when voltage or heat goes too far' = general PCM/BMS role. Do not say any pack at the Brooklyn scene lacked one.",
        "'None of this names what started the Brooklyn fire' = NYC_MAYOR_1105 (cause not determined).",
        "'Officials said they will share the findings when the investigation is done' = NYC_MAYOR_1105 (findings shared when finalized).",
        "Do not narrate that investigators found a battery, an e-bike, or a scooter at the scene — that is press reporting, not an official cause, and is omitted from spoken lines.",
        "Do not narrate citywide e-bike / lithium-ion fire counts.",
        "A slight swell and warm glow on one cell during the runaway beat is an illustration of thermal runaway, not a depiction of the Brooklyn fire.",
        "Visual: generic satin-charcoal handle-top pack; no brand / model / Li-ion text.",
    ],
    "scenes": scenes,
    "firstComment": "Would you charge an e-bike pack indoors overnight?",
    "playlist": ["breaks"],
}

out = ROOT / "storyboards/hs_021_ebike_battery.json"
out.write_text(json.dumps(sb, indent=2, ensure_ascii=False) + "\n")
print("wrote", out, "scenes", len(scenes), "secs", sum(secs), "title", len(sb["title"]))
