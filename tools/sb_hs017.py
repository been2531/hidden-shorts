"""Write storyboards/hs_017_macbook_logo.json. Run: python3 tools/sb_hs017.py"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
T = 39.0
secs = [3.2, 4.9, 3.8, 4.8, 4.5, 4.4, 5.0, 7.4]
assert abs(sum(secs) - 38.0) < 0.05
wins = []
acc = 0.0
for i, s in enumerate(secs):
    a = acc / T
    acc += s
    b = 1.0 if i == len(secs) - 1 else acc / T
    wins.append([round(a, 5), round(b, 5)])

whoosh = lambda g=-24, f=0.12, d=0.5: [{
    "file": "synth:whoosh_up", "at_frac": f, "dur": d, "gain_db": g
}]

scenes = [
    {
        "caption": "glowing lid again",
        "narration": "The mark on this laptop lid is glowing again.",
        "source": "HT149248",
        "visual": {
            "type": "shot", "label": "hook_glow", "template": "assembly",
            "object": "laptop", "seconds": secs[0],
            "params": {"window": wins[0]}, "fit": True,
        },
        "sfx": [
            {"file": "assets/sfx/src/100-CC0-SFX_0/switch_01.ogg", "at_frac": 0.18, "gain_db": -8},
            {"file": "synth:whoosh_up", "at_frac": 0.48, "dur": 0.55, "gain_db": -22},
        ],
        "action": "in_use",
    },
    {
        "caption": "new MacBook Pro",
        "narration": "Apple's new MacBook Pro with a PROLED display has a lit lid mark again.",
        "source": "HT149248",
        "visual": {
            "type": "shot", "label": "explode_overview", "template": "assembly",
            "object": "laptop", "seconds": secs[1],
            "params": {"window": wins[1]}, "fit": True,
        },
        "sfx": whoosh(-24, 0.15, 0.55),
    },
    {
        "caption": "on when awake",
        "narration": "Apple says the mark stays on whenever the Mac is awake.",
        "source": "HT149248",
        "visual": {
            "type": "shot", "label": "mark_hold", "template": "assembly",
            "object": "laptop", "seconds": secs[2],
            "params": {"window": wins[2]}, "fit": True,
        },
        "sfx": whoosh(-26, 0.12, 0.45),
    },
    {
        "caption": "follows the room",
        "narration": "It dims and brightens with the screen, and with the light in the room.",
        "source": "HT149248",
        "visual": {
            "type": "shot", "label": "mark_pulse", "template": "assembly",
            "object": "laptop", "seconds": secs[3],
            "params": {"window": wins[3]}, "fit": True,
        },
        "sfx": whoosh(-24, 0.12, 0.50),
    },
    {
        "caption": "old backlight trick",
        "narration": "Older glowing lids often borrowed light from an LCD backlight — reviewers say.",
        "source": "REVIEW_BACKLIGHT",
        "visual": {
            "type": "shot", "label": "oled_reveal", "template": "assembly",
            "object": "laptop", "seconds": secs[4],
            "params": {"window": wins[4]}, "fit": True,
        },
        "sfx": whoosh(-26, 0.15, 0.45),
    },
    {
        "caption": "OLED makes its light",
        "narration": "This panel is OLED, so each pixel makes its own light.",
        "source": "NEWSROOM_OLED",
        "visual": {
            "type": "shot", "label": "oled_stack", "template": "assembly",
            "object": "laptop", "seconds": secs[5],
            "params": {"window": wins[5]}, "fit": True,
        },
        "sfx": whoosh(-24, 0.12, 0.50),
    },
    {
        "caption": "lamp behind cutout",
        "narration": "Reviewers say a lamp now sits behind the cutout. Terminal can switch it off.",
        "source": "REVIEW_BACKLIGHT",
        "visual": {
            "type": "shot", "label": "lamp_close", "template": "assembly",
            "object": "laptop", "seconds": secs[6],
            "params": {"window": wins[6]}, "fit": True,
        },
        "sfx": whoosh(-26, 0.12, 0.45),
    },
    {
        "caption": "so now you know why",
        "narration": "Apple posted that command on November fifth. Would you leave the glow on? So now you know why",
        "source": "HT149248",
        "visual": {
            "type": "shot", "label": "loop_reassembled", "template": "assembly",
            "object": "laptop", "seconds": secs[7],
            "params": {"window": wins[7]}, "fit": True,
        },
        "sfx": whoosh(-24, 0.18, 0.55),
        "ending_question": "Would you leave the glow on?",
    },
]

words = sum(len(s["narration"].split()) for s in scenes)
print("words", words, "windows", wins)

sb = {
    "id": "hs_017_macbook_logo",
    "brand": "hidden_systems",
    "lang": "en",
    "voice": "M1",
    "speed": 1.15,
    "status": "READY for render/QA/upload by Routinizer scripts - NOT uploaded; publish_at_kst 2026-11-14 10:00 KST (Sat); topic approved by owner (t159s693); schedule t163u/t164u daily batch; likeness checked 2026-11-10 against Apple Newsroom product photo (body shape only; mark is a rounded rectangle, not the Apple silhouette)",
    "title": "MacBook Logo: Why Is It Glowing Again? 🤔",
    "title_kind": "news",
    "title_keywords": ["MacBook"],
    "title_keywords_secondary": ["MacBook Pro", "PROLED", "illuminated logo", "OLED"],
    "title_alternatives": [
        "MacBook Glow: Why Did the Lid Light Return? 🤔",
        "Laptop Lid Light: Why Is It Back? 🤔",
    ],
    "title_rule": "news: keyword first, one question, 🤔; 40 chars",
    "caption_style": "keyword_chunks",
    "explode_starts_s": 1.2,
    "chrome": False,
    "xfade": 0.0,
    "scrim": 0,
    "pads": {"lead": 0.1, "gap": 0.14, "tail": 0.12},
    "qa_shorts": {"onset_max": 0.3, "beat_range": [1.5, 4.0], "loop_max_diff": 14.0},
    "shot_defaults": {"width": 720, "height": 1280, "fps": 30},
    "duration_range": [38, 41],
    "look": "pen",
    "pen_style": "clean",
    "frame_blend": False,
    "encode": {"crf": 17, "preset": "medium"},
    "likeness": {
        "references": ["storyboards/hs_017_macbook_logo/ref_apple_newsroom.jpg"],
        "checked": True,
        "notes": "Compared 1080 captioned hook/lamp/end stills with storyboards/hs_017_macbook_logo/ref_apple_newsroom.jpg (Apple Newsroom front-of-laptop product photo). Generic thin aluminum clamshell of similar proportion; keyboard is a deck with row ridges, not a copied layout. The lid mark is a rounded rectangle / stadium — NOT the Apple silhouette. Lamp board and tandem OLED stack are illustrative.",
    },
    "format": {
        "name": "assembly",
        "objects": ["shotlib/objects/laptop.json"],
        "master_seconds": 39.0,
        "loop": "soft: last unfinished line runs into line 1; last frame = first assembled hero",
        "hook": "1s in-use (rounded-rect lid mark lights up) on cream, then a slow push-in; ghost explode at 1.2s",
        "explode": "ghost lid shell, lamp and tandem OLED layers stay near home, subject fills 60-80% of frame height",
        "ending": "last 2–3 s: leftover date fact + a question, then the unfinished loop line",
        "caption_frame": "keep captions at margin_v 540; frame the focus in y 300-1250",
    },
    "style": {
        "owner_note": "clean crisp 3D on cream (pen_style clean = no filter), captions lower third only, keyword chunks 2-5 words (no box, no underline), no camera shake, slow mechanism holds; own generic aluminum laptop with a rounded-rect mark — never the Apple silhouette"
    },
    "ip_notes": "own procedural generic aluminum clamshell (no brand, logo or Apple silhouette). Shape loosely referenced from the Apple Newsroom product photo (keyboard/screen front view only). The glowing mark is a rounded rectangle. The lamp behind the cutout is illustrative — Apple Support HT149248 does not describe the internal lamp. Tandem OLED two-layer stack follows the Newsroom description of two self-illuminating pixel layers, simplified.",
    "sources": [
        {
            "id": "HT149248",
            "url": "https://support.apple.com/en-us/149248",
            "accessed": "2026-11-10",
            "used_for": "Apple Support HT149248 (published November 5, 2026): MacBook Pro with PROLED XDR Display has an illuminated mark on the back of the display; on when the Mac is awake; dims/brightens with screen brightness AND the ambient light sensor; turn off via Terminal `sudo defaults write com.apple.CoreBrightness LEBacklightMode -int 0`; turn back on by deleting that key; reinstalling macOS turns illumination back on.",
        },
        {
            "id": "NEWSROOM_OLED",
            "url": "https://www.apple.com/newsroom/2026/10/apple-unveils-groundbreaking-macbook-pro-with-proled-xdr-display/",
            "accessed": "2026-11-10",
            "used_for": "Apple Newsroom October 28, 2026: new 14- and 16-inch MacBook Pro with PROLED XDR Display; tandem OLED described as two self-illuminating pixel layers; pre-order Oct 28, availability beginning November 6. The press release does NOT mention the glowing lid mark — do not narrate the glow as a Newsroom claim.",
        },
        {
            "id": "REVIEW_BACKLIGHT",
            "url": "https://9to5mac.com/",
            "accessed": "2026-11-10",
            "used_for": "Review-reported (9to5Mac / Chance Miller, around November 5, 2026): older glowing lids borrowed light from an LCD backlight; the new OLED panel has no backlight to draw from, so a different approach is required. Marked in narration as what reviewers say. Apple Support does not describe a lamp behind the cutout.",
        },
    ],
    "fact_notes": [
        "'The mark on this laptop lid is glowing again' = HT149248 (illuminated mark on the back of the display). Visual mark is a rounded rectangle, not the Apple logo.",
        "'Apple's new MacBook Pro with a PROLED display has a lit lid mark again' = product name from Newsroom + HT149248; the glow itself is an HT149248 fact, not a Newsroom claim.",
        "'the mark stays on whenever the Mac is awake' = HT149248.",
        "'dims and brightens with the screen, and with the light in the room' = HT149248 (screen brightness AND ambient light sensor).",
        "'Older glowing lids often borrowed light from an LCD backlight — reviewers say' = REVIEW_BACKLIGHT, not an Apple Support finding.",
        "'This panel is OLED, so each pixel makes its own light' = NEWSROOM_OLED (tandem OLED, two self-illuminating pixel layers).",
        "'Reviewers say a lamp now sits behind the cutout' = REVIEW_BACKLIGHT / general implication; Apple Support does not describe the lamp. Visual is illustrative.",
        "'Terminal can switch it off' / 'Apple posted that command on November fifth' = HT149248 (published November 5, 2026; Terminal command documented there).",
        "Visual: generic aluminum clamshell; rounded-rect mark; no Apple silhouette, no wordmarks.",
    ],
    "scenes": scenes,
    "firstComment": "Would you leave the glowing lid on, or kill it in Terminal?",
    "playlist": ["tech"],
}

narr = " ".join(s["narration"] for s in scenes)
print("full word count", len(narr.split()))
out = ROOT / "storyboards/hs_017_macbook_logo.json"
out.write_text(json.dumps(sb, indent=1) + "\n")
print("wrote", out)
