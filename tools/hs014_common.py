"""hs_014 pin-tumbler padlock: shared narration + measured scene windows (tools/tts_measure.py) for the object/storyboard builders.
Owner: pt125u "제작해보자" (series_plan next-6 #5, Thu 2026-11-26). Generic laminated-steel padlock geometry (no brand logo/text).
Facts only from research/trends/2026-11-04_padlock.md. Re-run after any narration change: python3 tools/hs014_common.py &&
python3 tools/tts_measure.py /tmp/hs014_nar.json && python3 tools/obj_padlock.py && python3 tools/sb_hs014.py"""
import json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from asm_kit import ROOT, windows_for, nar_storyboard as _nar
ID = "hs_014_padlock"
VOICE, LANG, SPEED, PADS = "M1", "en", 1.15, dict(lead=0.1, gap=0.08, tail=0.12)
KEYS = ["hook", "plates", "cyl", "pins", "key", "wrong", "turn", "history", "back"]
NAR = [
 ("Only one key opens this padlock, and the secret is a few tiny heights. So what's inside?", "WIKI_PIN,MASTER_3", None, None),
 ("Peel it apart: the body is a stack of steel plates, riveted together.", "WIKI_PAD,MASTER_3", None, None),
 ("Inside: a plug you turn, with four pin stacks pressing on it.", "MASTER_3,WIKI_PIN", None, None),
 ("Now slowly. Each stack is a key pin, a driver pin, and a spring. With no key, the drivers block the gap.", "WIKI_PIN,YALE_1861", "mechanism", 0.4),
 ("Slide in the right key. Each cut lifts its split to exactly the gap: the shear line.", "WIKI_PIN", None, None),
 ("A wrong key leaves one pin too high or too low. Stuck.", "WIKI_PIN", None, None),
 ("Turn it: two steel balls slip out of the shackle's notches, and it pops free.", "WIKI_PAD,MASTER_3", "mechanism", 0.4),
 ("The idea is ancient, but Linus Yale Junior patented this flat-key design in 1865.", "LEMELSON,YALE_1865", None, None),
 ("Back together. The right key is just the right heights.", "WIKI_PIN", None, None),
]
def nar_storyboard(): return _nar(ID, NAR, VOICE, LANG, SPEED, PADS)
def windows(): return windows_for(ID)
if __name__ == "__main__":
    p = pathlib.Path("/tmp/hs014_nar.json"); p.write_text(json.dumps(nar_storyboard())); print(p)
