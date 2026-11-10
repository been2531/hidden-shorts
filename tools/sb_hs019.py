"""Write storyboards/hs_019_usb_c_charger.json as DRAFT. Run: python3 tools/sb_hs019.py"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
T = 39.0
secs = [3.2, 3.4, 2.9, 2.7, 2.8, 2.7, 3.0, 3.5, 2.8, 3.5, 2.8, 3.6]
assert abs(sum(secs) - 36.9) < 0.05, sum(secs)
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
            "object": "usb_c_charger", "seconds": secs[i],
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
    scene(0, "USB-C is required",
          "The European Union now requires USB-C as the common charging port.",
          "EU_COMMON_CHARGER", "hook_prongs"),
    scene(1, "Phones since twenty-four",
          "Phones, tablets and cameras had to use it from December twenty twenty-four.",
          "EU_COMMON_CHARGER", "explode_overview"),
    scene(2, "Laptops since April",
          "Laptops had to follow from April twenty twenty-six.",
          "EU_COMMON_CHARGER", "brick_hold"),
    scene(3, "One common charger",
          "The rule is meant so one charger can power many devices.",
          "EU_COMMON_CHARGER", "port_hold"),
    scene(4, "Sold separately now",
          "The rules also let shops sell the charger separately from the device.",
          "EU_COMMON_CHARGER", "wide_hold"),
    scene(5, "Labels on the box",
          "A label should show what kind of charging the device supports.",
          "EU_COMMON_CHARGER", "face_hold"),
    scene(6, "A small wall brick",
          "Inside, the wall current is chopped and stepped down.",
          "INDUSTRY_GAN", "internals"),
    scene(7, "A compact switch",
          "Industry explainers say that switch takes less space and runs cooler.",
          "INDUSTRY_GAN", "gan_hold"),
    scene(8, "Not the speed itself",
          "Gallium nitride does not set the charging speed by itself.",
          "INDUSTRY_GAN", "gan_clear"),
    scene(9, "Watts set the speed",
          "Watts and Power Delivery set how fast a device can charge.",
          "EU_COMMON_CHARGER", "pd_hold"),
    scene(10, "The port talks back",
          "The port and the device agree on a voltage before real power flows.",
          "EU_COMMON_CHARGER", "port_talk"),
    scene(11, "so now you know why",
          "Would you still keep a separate charger for every gadget? So now you know why",
          "EU_COMMON_CHARGER", "loop_reassembled",
          extra={"ending_question": "Would you still keep a separate charger for every gadget?"}),
]

sb = {
    "id": "hs_019_usb_c_charger",
    "brand": "hidden_systems",
    "lang": "en",
    "voice": "M1",
    "speed": 1.15,
    "status": "READY for render/QA/upload by Routinizer scripts - NOT uploaded; publish_at_kst 2026-11-17 22:00 KST (Tue); topic approved as slot hs_019; preview 19/19 (duration 39.505s) with frame caption read-through; likeness checked against compact GaN cube refs (IoU 0.511 compare / 0.418 brick); whole charger in hook, no floating cable, cap inside closed shell",
    "title": "USB-C: Why Did the EU Standardize It? 🤔",
    "title_kind": "news",
    "title_keywords": ["USB-C"],
    "title_keywords_secondary": ["USB-C charger", "EU common charger", "USB Power Delivery", "GaN"],
    "title_alternatives": [
        "USB-C: Why Did Europe Standardize It? 🤔",
        "USB-C Chargers: Why Did the EU Mandate Them? 🤔",
    ],
    "title_rule": "news: keyword first, one question, 🤔; 39 chars",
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
            "storyboards/hs_019_usb_c_charger/ref_gan_compare.jpg",
            "storyboards/hs_019_usb_c_charger/ref_gan_brick.jpg",
            "storyboards/hs_019_usb_c_charger/ref_teardown.jpg",
        ],
        "checked": True,
        "notes": "Compared house-look hook/explode/s10 stills to Wikimedia compact GaN cube photos (ref_gan_compare.jpg IoU 0.511, ref_gan_brick.jpg IoU 0.418). Generic warm-white rounded cube with folding US prongs and a single USB-C port — no Apple/Anker/TUNEWEAR marks. Hook shows the whole charger; explode has no floating cable; the capacitor stays inside the shell when it is closed.",
    },
    "format": {
        "name": "assembly",
        "objects": ["shotlib/objects/usb_c_charger.json"],
        "master_seconds": 39.0,
        "loop": "soft: last unfinished line runs into line 1; last frame = first assembled hero",
        "hook": "1s in-use (prongs unfold, USB-C plug slides in) on cream, cube filling ~65-75% of frame height, then a slow push-in; ghost explode at 1.2s",
        "explode": "ghost outer shell, parts stay near home, subject fills 60-80% of frame height",
        "ending": "last 2–3 s: leftover one-charger-for-every-gadget question + the unfinished loop line",
        "caption_frame": "keep captions at margin_v 540; frame the focus in y 300-1250",
    },
    "style": {
        "owner_note": "clean crisp 3D on cream, keyword chunks 2-5 words, no camera shake. Do not claim GaN itself makes charging faster."
    },
    "ip_notes": "own procedural generic fold-prong USB-C PD charger (no brand, logo or text). Shape loosely referenced from Wikimedia photos of compact GaN cubes. Do not clone Apple's white laptop brick or Anker's two-tone faceplate. Internal layout (fuse, cap, GaN package, transformer, rectifier, PD IC, USB-C) is illustrative.",
    "sources": [
        {
            "id": "EU_COMMON_CHARGER",
            "url": "https://single-market-economy.ec.europa.eu/sectors/electrical-and-electronic-engineering-industries-eei/radio-equipment-directive-red/one-common-charging-solution-all_en",
            "accessed": "2026-11-10",
            "used_for": "EU common charger / Radio Equipment Directive: USB-C as the common port; phones, tablets, cameras, headphones, speakers, consoles, e-readers, earbuds, keyboards, mice and navigation since 28 December 2024; laptops since 28 April 2026; harmonised fast charging; unbundling the charger from the device; labels so buyers can see supported charging.",
        },
        {
            "id": "INDUSTRY_GAN",
            "url": "https://commission.europa.eu/news-and-media/news/eu-common-charger-rules-power-all-your-devices-single-charger-2024-12-28_en",
            "accessed": "2026-11-10",
            "used_for": "Commission explainer confirming the common-charger timeline. GaN lines in the script are marked as industry explainers (smaller magnetics, less heat) and the narration states GaN does not itself set charging speed; watts and USB PD negotiation do. Layout of the GaN package is illustrative.",
        },
    ],
    "fact_notes": [
        "'The European Union now requires USB-C as the common charger port' = EU_COMMON_CHARGER (USB-C common port under the Radio Equipment Directive).",
        "'Phones, tablets, cameras and more had to use it from December twenty twenty-four' = EU_COMMON_CHARGER (28 December 2024 for phones/tablets/cameras/headphones/speakers/consoles/e-readers/earbuds/keyboards/mice/navigation). Spoken line says 'and more' rather than listing every category.",
        "'Laptops had to follow from April twenty twenty-six' = EU_COMMON_CHARGER (28 April 2026). Already in force as of this recording date (2026-11-10).",
        "'one charger can power many devices' = purpose of the common-charger rules.",
        "'sell the charger separately from the device' = unbundling requirement.",
        "'A label should show what kind of charging the device supports' = labelling / consumer-information requirement of the rules.",
        "'the wall current is chopped and stepped down' = general switch-mode charger mechanism, illustrative.",
        "'Industry explainers say that switch takes less space and runs cooler' = industry explanation, marked as such; not a test we ran.",
        "'Gallium nitride does not set the charging speed by itself' = hard constraint. Do not claim GaN makes charging faster.",
        "'Watts and USB Power Delivery negotiation set how fast a device can charge' = protocol/wattage, not the semiconductor material.",
        "'The port and the device agree on a voltage before real power flows' = USB PD handshake, general.",
        "Visual: generic warm-white fold-prong cube; no brand / wattage / logo text. Internal layout is illustrative.",
    ],
    "scenes": scenes,
    "firstComment": "Would you still keep a separate charger for every gadget?",
    "playlist": ["tech"],
}

out = ROOT / "storyboards/hs_019_usb_c_charger.json"
out.write_text(json.dumps(sb, indent=2, ensure_ascii=False) + "\n")
print("wrote", out, "scenes", len(scenes), "secs", round(sum(secs), 2), "title", len(sb["title"]))
