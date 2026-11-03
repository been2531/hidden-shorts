"""hs_008 undersea cable remake: shared narration + measured scene windows (tools/tts_measure.py) for the object/storyboard builders."""
import json, pathlib
ROOT = pathlib.Path(__file__).resolve().parents[1]
ID = "hs_008_undersea_cable"
VOICE, LANG, SPEED, PADS = "M1", "en", 1.15, dict(lead=0.1, gap=0.08, tail=0.12)
# (narration, source ids, beat, pause_after)
NAR = [
 ("In October, undersea cables broke off Taiwan and Hong Kong. Traffic had to be rerouted.", "SCS_TPE,SCS_SJC2", None, None),
 ("The causes? Not established. So what's inside one?", "SCS_TPE,SCS_SJC2", None, None),
 ("First, polyethylene insulates it from the sea.", "ISCPC_HB,KISORCA", None, None),
 ("Then copper, carrying power. Up to fifteen thousand volts.", "ISCPC_HB,PHOTONICA,HACKADAY", None, None),
 ("Steel wires for strength. At the core, a gel-filled tube holds fibers thin as a hair.", "ISCPC_HB,OALC4,TG_FAQ", None, None),
 ("Now slowly. Light fades. So every fifty to a hundred kilometers, a repeater boosts it.", "KISORCA,PHOTONICA,ISCPC_HB", "mechanism", None),
 ("Lasers energize erbium-doped fiber, and the light leaves stronger.", "ISCPC_HB,KISORCA,HACKADAY", "mechanism", 1.0),
 ("That copper powers it, all the way from shore.", "ISCPC_HB,PHOTONICA", None, None),
 ("Put it back together: as wide as a garden hose.", "TG_FAQ,ISCPC_HB", None, None),
 ("In the deep, it lies right on the sea floor.", "TG_FAQ", None, None),
 ("About two hundred faults a year, mostly from fishing gear and anchors.", "TG_FAQ", None, None),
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
    p = pathlib.Path("/tmp/hs008_nar.json"); p.write_text(json.dumps(nar_storyboard())); print(p)
