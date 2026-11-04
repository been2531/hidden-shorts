"""hs_012 Tesla Model Y teardown: shared narration + measured scene windows (tools/tts_measure.py) for the object/storyboard builders.
Owner: pt125u "제작해보자" (series_plan next-6 #3, Sat 2026-11-21). Facts only from research/trends/2026-11-04_model_y_teardown.md.
Re-run after any narration change: python3 tools/hs012_common.py && python3 tools/tts_measure.py /tmp/hs012_nar.json &&
python3 tools/obj_model_y.py && python3 tools/sb_hs012.py"""
import json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from asm_kit import ROOT, windows_for, nar_storyboard as _nar
ID = "hs_012_model_y_teardown"
VOICE, LANG, SPEED, PADS = "M1", "en", 1.15, dict(lead=0.1, gap=0.08, tail=0.12)
KEYS = ["hook", "skin", "body", "press", "before", "pack", "motors", "best", "back"]
NAR = [
 ("Tesla says the back of this car is one piece of metal, instead of seventy. What's inside?", "TESLA_MY,ELECTREK_RC", None, None),
 ("Glass roof off, body panels off.", "TESLA_MY", None, None),
 ("Underneath: a stamped steel cage, and one giant aluminum casting at the back.", "TESLA_MY,ARSENAL", None, None),
 ("Now slowly. A huge press squeezes molten aluminum into a steel mold. The whole rear floor, in one shot.", "ELECTREK_GP,SAE_MET", "mechanism", 0.4),
 ("Before, about seventy stamped parts were welded here. Musk said it cut three hundred robots.", "ELECTREK_RC,ELECTREK_GP", None, None),
 ("Now the floor is the battery: thousands of small cells, with coolant snaking between them.", "MUNRO_PACK,INSIDEEVS_MUNRO", "mechanism", 0.4),
 ("One motor on each axle for all-wheel drive, each with a single fixed gear.", "TESLA_MY,TESLA_OM_SUB", None, None),
 ("That helped make Model Y the world's best-selling car of 2023, says JATO.", "JATO_2023", None, None),
 ("Back together: casting, battery, motors, and the body on top.", "TESLA_MY", None, None),
]
def nar_storyboard(): return _nar(ID, NAR, VOICE, LANG, SPEED, PADS)
def windows(): return windows_for(ID)
if __name__ == "__main__":
    p = pathlib.Path("/tmp/hs012_nar.json"); p.write_text(json.dumps(nar_storyboard())); print(p)
