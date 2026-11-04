"""hs_010 Starship Raptor engine: shared narration + measured scene windows (tools/tts_measure.py) for the object/storyboard builders.
Owner: pt125u "제작해보자" (series_plan next-6 #1, Tue 2026-11-17). Facts only from research/trends/2026-11-04_raptor_engine.md
(SpaceX / Musk claims attributed). Re-run after any narration change: python3 tools/hs010_common.py &&
python3 tools/tts_measure.py /tmp/hs010_nar.json && python3 tools/obj_raptor_engine.py && python3 tools/sb_hs010.py"""
import json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from asm_kit import ROOT, windows_for, nar_storyboard as _nar
ID = "hs_010_raptor_engine"
VOICE, LANG, SPEED, PADS = "M1", "en", 1.15, dict(lead=0.1, gap=0.08, tail=0.12)
KEYS = ["hook", "props", "apart", "preburn", "chamber", "regen", "inside", "specs", "back"]
NAR = [
 ("This is SpaceX's Raptor 3. Older Raptors were wrapped in pipes. Where did they go?", "SPACEX_R123,MUSK_R3", None, None),
 ("It burns liquid methane and liquid oxygen, each with its own pump.", "WIKI_RAPTOR,BECKER", None, None),
 ("Lift off the gimbal, a turbopump on each side, then the nozzle.", "SPACEX_R123,BECKER", None, None),
 ("Now slowly. Each pump is spun by its own small burner: one methane-rich, one oxygen-rich.", "WIKI_RAPTOR,BECKER,TBOTS", "mechanism", 0.4),
 ("Then all that hot gas pours into the main chamber. Almost nothing is wasted.", "WIKI_RAPTOR,BECKER", None, None),
 ("Cold methane runs through channels in the chamber walls, carrying heat away before it burns.", "BECKER,SCD", "mechanism", 0.4),
 ("Musk says Raptor 3 moved the side pipes inside the metal, so it needs no heat shield.", "MUSK_R3,TCT_R3", None, None),
 ("SpaceX says: one and a half tons of engine, about two hundred fifty tons of thrust.", "SLL_R3,SFN_B22,WIKI_RAPTOR", None, None),
 ("Back together. Every Super Heavy booster fires thirty-three of them.", "SFN_B22,SPACE_B22", None, None),
]
def nar_storyboard(): return _nar(ID, NAR, VOICE, LANG, SPEED, PADS)
def windows(): return windows_for(ID)
if __name__ == "__main__":
    p = pathlib.Path("/tmp/hs010_nar.json"); p.write_text(json.dumps(nar_storyboard())); print(p)
