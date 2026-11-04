"""hs_015 AI data center rack (GB200 NVL72-class): shared narration + measured scene windows (tools/tts_measure.py) for the builders.
Owner: pt125u "제작해보자" (series_plan next-6 #6, Sat 2026-11-28). Generic liquid-cooled GPU rack geometry (no Nvidia logo/trade dress).
Facts only from research/trends/2026-11-04_ai_rack.md. Re-run after any narration change: python3 tools/hs015_common.py &&
python3 tools/tts_measure.py /tmp/hs015_nar.json && python3 tools/obj_ai_rack.py && python3 tools/sb_hs015.py"""
import json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from asm_kit import ROOT, windows_for, nar_storyboard as _nar
ID = "hs_015_ai_rack"
VOICE, LANG, SPEED, PADS = "M1", "en", 1.15, dict(lead=0.1, gap=0.08, tail=0.12)
KEYS = ["hook", "trays", "gpus", "spine", "copper", "cold", "loop", "weight", "back"]
NAR = [
 ("This AI rack draws about 120 kilowatts, so it's cooled by liquid. What's inside?", "NV_DGX,REGISTER", None, None),
 ("Slide out the trays: eighteen compute trays, each with four GPUs and two CPUs.", "NV_DGX,NV_NVL72", None, None),
 ("That's seventy-two GPUs. Nvidia says they act like one giant GPU.", "NV_NVL72", None, None),
 ("Now slowly. Nine switch trays sit in the middle. Behind them, over five thousand copper cables link every GPU.", "NV_OCP,NV_DGX,REGISTER", "mechanism", 0.4),
 ("Why copper? Reportedly, optics would add twenty more kilowatts.", "REGISTER", None, None),
 ("Now the heat. A cold plate sits on each chip. Coolant enters near forty-five degrees and leaves near sixty-five Celsius.", "NV_OCP,DCD", "mechanism", 0.4),
 ("Pipes at the back carry the heat out to the building's cooling.", "NV_OCP,SMC", None, None),
 ("The whole rack weighs about three thousand pounds.", "REGISTER", None, None),
 ("Back together: one giant GPU, cooled by liquid.", "NV_NVL72", None, None),
]
def nar_storyboard(): return _nar(ID, NAR, VOICE, LANG, SPEED, PADS)
def windows(): return windows_for(ID)
if __name__ == "__main__":
    p = pathlib.Path("/tmp/hs015_nar.json"); p.write_text(json.dumps(nar_storyboard())); print(p)
