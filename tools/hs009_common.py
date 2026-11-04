"""hs_009 Cybertruck teardown: shared narration + measured scene windows (tools/tts_measure.py) for the object/storyboard builders.
Owner: pt116u (topic), pt119u "속 뼈대 훅으로 가자" (hook = exoskeleton vs inner skeleton). Facts only from
research/trends/2026-11-04_cybertruck_teardown.md (Tesla claims attributed; unverifiable list avoided).
Re-run after any narration change: python3 tools/hs009_common.py && python3 tools/tts_measure.py /tmp/hs009_nar.json
&& python3 tools/obj_cybertruck_teardown.py && python3 tools/sb_hs009.py"""
import json, pathlib
ROOT = pathlib.Path(__file__).resolve().parents[1]
ID = "hs_009_cybertruck_teardown"
VOICE, LANG, SPEED, PADS = "M1", "en", 1.15, dict(lead=0.1, gap=0.08, tail=0.12)
KEYS = ["hook", "skin", "frame", "cast", "pack", "motors", "steer", "wire", "back"]
# (narration, source ids, beat, pause_after)
NAR = [
 ("Tesla calls this steel skin an exoskeleton. Lift it off, and there's a skeleton inside.", "TESLA_CT,MUNRO_STRUCT", None, None),
 ("Bare stainless steel, no paint, all flat panels.", "TESLA_CT,IEV_SPECS", None, None),
 ("Now slowly. Munro's teardown found a normal steel frame inside, with boron-steel pillars.", "MUNRO_STRUCT,TESLAORACLE,AUTOEVO", "mechanism", 0.4),
 ("Front and rear, giant castings replace whole welded assemblies.", "MUNRO_CAST,MARKLINES", None, None),
 ("The floor is the battery: over thirteen hundred 4680 cells, and the seats mount right on it.", "IEV_PASSPORT,AUTOPIAN,BATTDESIGN", "mechanism", 0.4),
 ("Two motors, one per axle. The Cyberbeast adds a third.", "CD_2026,CARS_2026", None, None),
 ("No steering shaft. The wheel just sends a signal, and all four wheels steer by wire.", "TESLA_MANUAL,FEV", "mechanism", 0.4),
 ("Tesla says its forty-eight-volt wiring loop cut cross-car wires from four ninety to one fifty-five.", "TESLA_MANUAL,FEV,ASSEMBLY", None, None),
 ("Skin back on: exoskeleton outside, skeleton inside.", "MUNRO_STRUCT", None, None),
]
def nar_storyboard():
    sc = []
    for n, src, beat, pause in NAR:
        s = dict(narration=n, source=src)
        if beat: s["beat"] = beat
        if pause is not None: s["pause_after"] = pause
        sc.append(s)
    return dict(id=ID, voice=VOICE, lang=LANG, speed=SPEED, pads=PADS, scenes=sc)
WIN = ROOT / "cache" / f"tts_measure_{ID}" / "windows.json"
def windows():
    d = json.loads(WIN.read_text()); return [w[0] for w in d["windows"]] + [d["total"]]
if __name__ == "__main__":
    p = pathlib.Path("/tmp/hs009_nar.json"); p.write_text(json.dumps(nar_storyboard())); print(p)
