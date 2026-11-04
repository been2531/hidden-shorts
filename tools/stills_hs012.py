"""Look-lock stills for hs_012 (no episode render): key frames of shotlib/objects/model_y.json -> out/hs_012_model_y_teardown/stills + contact sheet."""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from hs012_common import windows
from stills_common import contact
B = windows()
SHOTS = [(0.5, "hero Model Y"), (2.9, "x-ray: one casting"), (B[1] + 1.2, "glass roof + body off"), (B[2] + 2.6, "steel cage + rear casting"),
         (B[3] + 1.0, "casting lifts out"), (B[3] + 2.4, "press closes"), (B[3] + 3.6, "molten aluminium"), (B[3] + 5.6, "casting out, hot"),
         (B[4] + 1.4, "70 stampings"), (B[4] + 3.3, "converge into one"), (B[5] + 2.4, "pack slides out"), (B[5] + 4.8, "cells + coolant"),
         (B[6] + 2.4, "two motors + fixed gear"), (B[7] + 2.6, "exploded stack"), (B[9] - 0.05, "back together")]
if len(sys.argv) > 1: SHOTS = [(float(a), "t") for a in sys.argv[1:]]
print(contact("model_y", "hs_012_model_y_teardown", SHOTS))
