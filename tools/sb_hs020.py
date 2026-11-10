"""Write storyboards/hs_020_faa_floppy.json as DRAFT. Run: python3 tools/sb_hs020.py"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
T = 39.0
secs = [3.1, 2.9, 3.2, 3.4, 3.5, 3.0, 2.7, 2.6, 2.9, 3.1, 3.0, 3.4]
assert abs(sum(secs) - 36.8) < 0.05, sum(secs)
wins, acc = [], 0.0
for i, s in enumerate(secs):
    a = acc / T
    acc += s
    wins.append([round(a, 5), 1.0 if i == len(secs) - 1 else round(acc / T, 5)])


def whoosh(g=-24, f=0.12, d=0.48):
    return [{"file": "synth:whoosh_up", "at_frac": f, "dur": d, "gain_db": g}]


def scene(i, caption, narration, source, label, extra=None):
    rec = {
        "narration": narration,
        "caption": caption,
        "source": source,
        "visual": {
            "type": "shot", "label": label, "template": "assembly",
            "object": "floppy", "seconds": secs[i],
            "params": {"window": wins[i]}, "fit": True,
        },
        "sfx": whoosh(-26 if i > 3 else -24),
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
    scene(0, "FAA retires floppies",
          "The F.A.A. is retiring decades-old floppy disks.",
          "FAA_EIDS_1105", "hook_shutter"),
    scene(1, "Weather on old disks",
          "Those disks carried weather and other critical information.",
          "FAA_EIDS_1105", "explode_overview"),
    scene(2, "A digital display",
          "A new system called E-I-D-S replaces them with a digital board.",
          "FAA_EIDS_1105", "shell_hold"),
    scene(3, "Four old systems",
          "It replaces four systems from the nineteen-eighties.",
          "FAA_EIDS_1105", "wide_hold"),
    scene(4, "First five upgrades",
          "First upgrades include Atlantic City, Nashville and Rochester.",
          "FAA_EIDS_1105", "turn_hold"),
    scene(5, "Four hundred thirty-five",
          "They plan four hundred thirty-five sites by twenty twenty-eight.",
          "FAA_EIDS_1105", "reassemble_partial"),
    scene(6, "A sliding shutter",
          "A sliding metal shutter protects the magnetic disk.",
          "FLOPPY_MECH", "shutter_hold"),
    scene(7, "A liner keeps dust",
          "A liner inside the shell keeps dust off the disk as it turns.",
          "FLOPPY_MECH", "liner_hold"),
    scene(8, "A spinning magnetic disk",
          "When the shutter opens, a hub spins that disk so a head can read it.",
          "FLOPPY_MECH", "disk_spin"),
    scene(9, "Alerts shared instantly",
          "New boards share flight alerts and airspace schedules instantly.",
          "FAA_EIDS_1105", "hub_hold"),
    scene(10, "Pilot reports too",
          "They also help share pilot reports and notices with controllers.",
          "FAA_EIDS_1105", "wide_close"),
    scene(11, "so now you know why",
          "Would you still trust a weather update on a floppy? So now you know why",
          "FAA_EIDS_1105", "loop_reassembled",
          extra={"ending_question": "Would you still trust a weather update on a floppy?"}),
]

sb = {
    "id": "hs_020_faa_floppy",
    "brand": "hidden_systems",
    "lang": "en",
    "voice": "M1",
    "speed": 1.15,
    "status": "DRAFT — awaiting preview 19/19 and caption read-through; publish_at_kst 2026-11-18 10:00 KST (Wed); topic approved as slot hs_020; do not mark READY until likeness stills are compared to 3.5-inch floppy reference photos",
    "title": "FAA Floppy Disks: Why Are They Retiring? 🤔",
    "title_kind": "news",
    "title_keywords": ["FAA Floppy Disks"],
    "title_keywords_secondary": ["FAA", "floppy disk", "E-IDS", "air traffic"],
    "title_alternatives": [
        "FAA Floppies: Why Retire The Disks? 🤔",
        "FAA Floppy Disks: Why Replace Them Now? 🤔",
    ],
    "title_rule": "news: keyword first, one question, 🤔; 42 chars",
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
            "storyboards/hs_020_faa_floppy/ref_floppy_open.jpg",
            "storyboards/hs_020_faa_floppy/ref_magnetic_disk.jpg",
            "storyboards/hs_020_faa_floppy/ref_floppy_35.jpg",
            "storyboards/hs_020_faa_floppy/ref_floppy_closed.jpg",
        ],
        "checked": False,
        "notes": "Shape reference: Wikimedia 3.5-inch floppy disassembly (shell, liner, magnetic disk, hub with two holes, shutter, spring) plus closed-disk family photos. Our model is a generic black 3.5-inch disk with a blank label and no brand, no lined writing, no FAA wordmark and no facility ident. Thickness is slightly exaggerated so the shutter reads on camera. A square disk in 9:16 cannot fill 70% of frame height without cropping the sides; hook targets ~55-62% height with the whole disk in frame.",
    },
    "format": {
        "name": "assembly",
        "objects": ["shotlib/objects/floppy.json"],
        "master_seconds": 39.0,
        "loop": "soft: last unfinished line runs into line 1; last frame = first assembled hero",
        "hook": "1s in-use (metal shutter slides open) on cream, whole disk in frame, then a slow push-in; ghost explode at 1.2s",
        "explode": "ghost outer shell, parts stay near home; keep the square disk fully in frame",
        "ending": "last 2–3 s: leftover weather-on-a-floppy question + the unfinished loop line",
        "caption_frame": "keep captions at margin_v 540; frame the focus in y 300-1250",
    },
    "style": {
        "owner_note": "clean crisp 3D on cream, keyword chunks 2-5 words. Do not imply planes were unsafe solely because of floppy disks. No FAA wordmark."
    },
    "ip_notes": "own procedural generic 3.5-inch floppy (no brand, logo, label text, FAA wordmark or facility ident). Parts match a public disassembly photo. E-IDS is described in narration only; do not model a real facility display or copy an FAA mark.",
    "sources": [
        {
            "id": "FAA_EIDS_1105",
            "url": "https://www.faa.gov/newsroom/trumps-transportation-secretary-sean-p-duffy-begins-retiring-decades-old-floppy-disks-air",
            "accessed": "2026-11-10",
            "used_for": "FAA newsroom Nov 5, 2026: Secretary Duffy announced the FAA is replacing outdated floppy disks that contain vital weather and other critical information with E-IDS. E-IDS replaces four systems dating back to the 1980s in more than 400 FAA facilities. First five upgrades: Atlantic City International, Nashville International, Greater Rochester International, data processing hubs in Atlanta and Salt Lake City. Install in 435 sites by end of 2028. Bedford: moving away from outdated manual processes and technology that once relied on floppy disks so controllers can instantly share critical flight alerts, restricted airspace schedules, and pilot reports. E-IDS is a digital display board and also improves PIREP and NOTAM collection/distribution.",
        },
        {
            "id": "FLOPPY_MECH",
            "url": "https://commons.wikimedia.org/wiki/File:Floppy_disk_internal_diagram.svg",
            "accessed": "2026-11-10",
            "used_for": "Public diagram and disassembly photos of a typical 3.5-inch floppy: shutter, spring, liner, magnetic disk, hub. Mechanism lines (shutter protects the disk; liner keeps dust off; hub spins the disk so a head can read it) describe a generic floppy, not FAA hardware.",
        },
    ],
    "fact_notes": [
        "'The F.A.A. is retiring decades-old floppy disks' = FAA_EIDS_1105 (Duffy announcement; floppy disks containing vital weather and other critical information).",
        "'Those disks carried weather and other critical information for controllers' = FAA_EIDS_1105.",
        "'A new system called E-I-D-S replaces them with a digital board' = FAA_EIDS_1105 (Enterprise Information Display System; digital display board).",
        "'four systems from the nineteen-eighties' (more than four hundred facilities is in the description) = FAA_EIDS_1105.",
        "'Atlantic City, Nashville and Rochester' = FAA_EIDS_1105 first upgrades (Atlanta and Salt Lake City hubs named in the description).",
        "'four hundred thirty-five sites by twenty twenty-eight' = FAA_EIDS_1105.",
        "'A sliding metal shutter protects the magnetic disk' = generic 3.5-inch floppy, FLOPPY_MECH.",
        "'A liner inside the shell keeps dust off the disk' = generic floppy liner, FLOPPY_MECH.",
        "'a hub spins that disk so a head can read it' = generic floppy, FLOPPY_MECH.",
        "'New boards share flight alerts and airspace schedules instantly' = Bedford paraphrase, FAA_EIDS_1105.",
        "'They also help share pilot reports and notices' = FAA_EIDS_1105 (PIREP and NOTAM collection/distribution).",
        "Do not imply planes were unsafe solely because of floppy disks. Do not narrate copper-wire, SAI, electronic flight-strip or IP-voice-switch stats.",
        "Visual: generic black 3.5-inch floppy; blank label; no FAA / facility / brand text.",
    ],
    "scenes": scenes,
    "firstComment": "Would you still trust a weather update on a floppy?",
    "playlist": ["tech"],
}

out = ROOT / "storyboards/hs_020_faa_floppy.json"
out.write_text(json.dumps(sb, indent=2, ensure_ascii=False) + "\n")
print("wrote", out, "scenes", len(scenes), "secs", round(sum(secs), 2), "title", len(sb["title"]))
