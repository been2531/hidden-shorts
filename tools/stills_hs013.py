"""Look-lock stills for hs_013 (no episode render): key frames of shotlib/objects/earbud.json -> out/hs_013_airpods_pro/stills + contact sheet."""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from hs013_common import windows
from stills_common import contact
B = windows()
SHOTS = [(0.5, "hero earbud"), (B[1] + 1.8, "tip off: foam"), (B[2] + 1.6, "shell open: battery"), (B[2] + 3.2, "speaker + chip"),
         (B[3] + 2.6, "noise wave -> outer mic"), (B[3] + 4.4, "chip flips the wave"), (B[3] + 6.6, "speaker plays anti-noise"), (B[4] + 2.0, "waves cancel"),
         (B[4] + 3.6, "inner mic checks"), (B[5] + 1.3, "squeeze sensor"), (B[5] + 3.6, "two stem mics"), (B[6] + 2.6, "heart-rate sensor"),
         (B[7] + 2.8, "glued battery: 0/10"), (B[8] + 1.0, "reassembling"), (B[9] - 0.05, "back together")]
if len(sys.argv) > 1: SHOTS = [(float(a), "t") for a in sys.argv[1:]]
print(contact("earbud", "hs_013_airpods_pro", SHOTS))
