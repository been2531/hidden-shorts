"""Look-lock stills for hs_015 (no episode render): key frames of shotlib/objects/ai_rack.json -> out/hs_015_ai_rack/stills + contact sheet."""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from hs015_common import windows
from stills_common import contact
B = windows()
SHOTS = [(0.5, "hero rack"), (B[1] + 1.4, "trays slide"), (B[1] + 3.6, "tray open: 4 GPU + 2 CPU"), (B[2] + 2.0, "72 GPUs light"),
         (B[3] + 2.4, "switch trays (middle)"), (B[3] + 6.0, "rear copper spine"), (B[4] + 2.0, "why copper"), (B[5] + 2.2, "cold plates drop"),
         (B[5] + 4.6, "coolant in ~45 C"), (B[5] + 7.0, "out ~65 C"), (B[6] + 1.8, "manifolds -> coolant unit"), (B[7] + 1.4, "rack closes"),
         (B[8] + 1.0, "reassembling"), (B[9] - 0.05, "back together")]
if len(sys.argv) > 1: SHOTS = [(float(a), "t") for a in sys.argv[1:]]
print(contact("ai_rack", "hs_015_ai_rack", SHOTS))
