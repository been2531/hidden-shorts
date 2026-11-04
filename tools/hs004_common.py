"""hs_004 Tesla 4680 cell: shared narration + measured scene windows (tools/tts_measure.py) for the object/storyboard builders.
Re-run after any narration change: python3 tools/hs004_common.py && python3 tools/tts_measure.py /tmp/hs004_nar.json
&& python3 tools/obj_battery_4680.py && python3 tools/sb_hs004.py"""
import json, pathlib
ROOT = pathlib.Path(__file__).resolve().parents[1]
ID = "hs_004_tesla_4680"
VOICE, LANG, SPEED, PADS = "M1", "en", 1.15, dict(lead=0.1, gap=0.08, tail=0.12)
# (narration, source ids, beat, pause_after)  - sources: research/trends/2026-11-04_tesla_4680.md
NAR = [
 ("Tesla says batteries now limit how many cars it can build. Its answer: this cell.", "TSLA_Q3_26", None, None),
 ("The 4680. Forty-six millimeters wide, eighty tall.", "ANK_JES,VERGE", None, None),
 ("Slide off the can, and inside is one tight roll.", "ANK_JES", None, None),
 ("Unwind it: anode, separator, cathode, separator. More than three meters long.", "ANK_JES,ARS", None, None),
 ("Now slowly. Older cells drain that sheet through one or two skinny tabs. Current takes the long way.", "ARS,MDPI_CYL", "mechanism", None),
 ("Tesla laser-cuts the foil edge into flaps and folds them flat. Now most of the edge is the contact.", "VERGE,MDPI_CYL,ANK_JES", "mechanism", 0.9),
 ("Tesla says that shrinks the path from two hundred fifty millimeters to fifty.", "VERGE", None, None),
 ("A copper disk is welded on one end, aluminum on the other.", "ANK_JES", None, None),
 ("Back into the can, cap crimped on, sealed.", "ANK_JES", None, None),
 ("Tesla says it's ramping them for Cybercab, Semi and Model Y.", "TSLA_Q3_26", None, None),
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
    p = pathlib.Path("/tmp/hs004_nar.json"); p.write_text(json.dumps(nar_storyboard())); print(p)
