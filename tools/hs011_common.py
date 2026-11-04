"""hs_011 car smart key / key fob: shared narration + measured scene windows (tools/tts_measure.py) for the object/storyboard builders.
Owner: pt125u "제작해보자" (series_plan next-6 #2, Thu 2026-11-19). Generic modern fob, no brand shape. Facts only from
research/trends/2026-11-04_car_key_fob.md. Re-run after any narration change: python3 tools/hs011_common.py &&
python3 tools/tts_measure.py /tmp/hs011_nar.json && python3 tools/obj_key_fob.py && python3 tools/sb_hs011.py"""
import json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from asm_kit import ROOT, windows_for, nar_storyboard as _nar
ID = "hs_011_car_key_fob"
VOICE, LANG, SPEED, PADS = "M1", "en", 1.15, dict(lead=0.1, gap=0.08, tail=0.12)
KEYS = ["hook", "shell", "board", "counter", "newcode", "pocket", "relay", "dead", "back"]
NAR = [
 ("Your car key changes its password every time you press it. So what's inside?", "MCHP_HCS370,MCHP_FAQ", None, None),
 ("A coin battery, and a hidden metal key for emergencies.", "TOYOTA_BATT,TOYOTA_DEAD", None, None),
 ("Under the buttons: a tiny board, a chip, and an antenna.", "FRANCILLON,MCHP_HCS370", None, None),
 ("Now slowly. Press unlock, and a counter goes up by one. The chip scrambles it with a secret key.", "MCHP_HCS370,MCHP_HCS515", "mechanism", 0.4),
 ("So every code looks completely new, and a recorded old one gets rejected.", "MCHP_HCS370,MCHP_AN663", None, None),
 ("Walk up with it in your pocket: the car sends a weak low-frequency call, and the key answers by radio.", "FRANCILLON,NDSS_SLIDES", "mechanism", 0.4),
 ("That's the weak spot. Thieves can relay that call from your house to the car.", "FRANCILLON,ADAC", None, None),
 ("Dead battery? Touch the key to the start button, and the car powers a tiny chip inside it.", "TOYOTA_DEAD,FRANCILLON", None, None),
 ("Back together: battery, board and blade. A brand-new password, every click.", "MCHP_HCS370", None, None),
]
def nar_storyboard(): return _nar(ID, NAR, VOICE, LANG, SPEED, PADS)
def windows(): return windows_for(ID)
if __name__ == "__main__":
    p = pathlib.Path("/tmp/hs011_nar.json"); p.write_text(json.dumps(nar_storyboard())); print(p)
