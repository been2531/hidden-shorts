"""Look-lock stills for hs_014 (no episode render): key frames of shotlib/objects/padlock.json -> out/hs_014_padlock/stills + contact sheet."""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from hs014_common import windows
from stills_common import contact
B = windows()
SHOTS = [(0.5, "hero padlock + key"), (B[1] + 1.8, "plates fan apart"), (B[2] + 0.4, "plug + pin stacks"), (B[2] + 3.0, "turned to cutaway"),
         (B[3] + 1.9, "key pins"), (B[3] + 3.9, "springs"), (B[3] + 6.0, "drivers block"), (B[4] + 1.4, "right key in"),
         (B[4] + 3.6, "SHEAR LINE"), (B[5] + 2.6, "wrong key: stuck"), (B[6] + 2.0, "back upright"), (B[6] + 4.2, "balls in, shackle pops"),
         (B[7] + 3.6, "1865 flat key"), (B[8] + 0.9, "shackle closing"), (B[9] - 0.05, "back together")]
if len(sys.argv) > 1: SHOTS = [(float(a), "t") for a in sys.argv[1:]]
print(contact("padlock", "hs_014_padlock", SHOTS))
