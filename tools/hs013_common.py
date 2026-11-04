"""hs_013 AirPods Pro (3): shared narration + measured scene windows (tools/tts_measure.py) for the object/storyboard builders.
Owner: pt125u "제작해보자" (series_plan next-6 #4, Tue 2026-11-24). Generic stem-earbud geometry (no Apple logo/trade dress copy).
Facts only from research/trends/2026-11-04_airpods_pro.md. Re-run after any narration change: python3 tools/hs013_common.py &&
python3 tools/tts_measure.py /tmp/hs013_nar.json && python3 tools/obj_earbud.py && python3 tools/sb_hs013.py"""
import json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from asm_kit import ROOT, windows_for, nar_storyboard as _nar
ID = "hs_013_airpods_pro"
VOICE, LANG, SPEED, PADS = "M1", "en", 1.15, dict(lead=0.1, gap=0.08, tail=0.12)
KEYS = ["hook", "tip", "open", "anc", "cancel", "stem", "heart", "repair", "back"]
NAR = [
 ("This earbud plays sound to erase sound. So what's inside?", "APPLE_ANC,APPLE_SPECS", None, None),
 ("Pull off the tip: foam inside seals your ear.", "APPLE_NEWS,IFIXIT_P3", None, None),
 ("Open the shell: a coin-shaped battery, a speaker, and a chip, all glued in.", "IFIXIT_P3,APPLE_SPECS", None, None),
 ("Now slowly. An outside microphone hears the noise. The chip flips that wave upside down, and the speaker plays it.", "APPLE_ANC,APPLE_SPECS", "mechanism", 0.4),
 ("The waves cancel, and the noise mostly disappears. An inside mic checks what's left.", "APPLE_ANC", None, None),
 ("Squeeze the stem: a sensor feels it. Two microphones aim at your mouth.", "APPLE_ANC,APPLE_SPECS", "mechanism", 0.4),
 ("New in the Pro 3: an infrared sensor that reads your heart rate, right from your ear.", "APPLE_NEWS,IFIXIT_P3", None, None),
 ("The catch: iFixit scored them zero out of ten for repair. The battery is glued in.", "IFIXIT_P3,MACRUMORS", None, None),
 ("Back together. Sound that erases sound.", "APPLE_SPECS", None, None),
]
def nar_storyboard(): return _nar(ID, NAR, VOICE, LANG, SPEED, PADS)
def windows(): return windows_for(ID)
if __name__ == "__main__":
    p = pathlib.Path("/tmp/hs013_nar.json"); p.write_text(json.dumps(nar_storyboard())); print(p)
