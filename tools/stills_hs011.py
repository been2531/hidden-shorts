"""Look-lock stills for hs_011 (no episode render): key frames of shotlib/objects/key_fob.json -> out/hs_011_car_key_fob/stills + contact sheet."""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from hs011_common import windows
from stills_common import contact
B = windows()
SHOTS = [(0.5, "hero fob"), (1.4, "press: answer ring"), (B[1] + 2.4, "back off, battery, blade"), (B[2] + 2.4, "board: chip + antenna"),
         (B[3] + 1.8, "counter 0110"), (B[3] + 2.8, "press -> 0111"), (B[3] + 5.0, "scrambled hop code"), (B[4] + 1.0, "new code"), (B[4] + 3.2, "old code rejected"),
         (B[5] + 2.6, "door: LF call"), (B[5] + 5.0, "key answers (UHF)"), (B[6] + 2.2, "relay attack"), (B[7] + 3.0, "dead battery: start button"),
         (B[8] + 1.0, "reassembling"), (B[9] - 0.05, "back together")]
if len(sys.argv) > 1: SHOTS = [(float(a), "t") for a in sys.argv[1:]]
print(contact("key_fob", "hs_011_car_key_fob", SHOTS))
