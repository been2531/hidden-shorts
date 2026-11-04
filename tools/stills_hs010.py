"""Look-lock stills for hs_010 (no episode render): key frames of shotlib/objects/raptor_engine.json at 540x960 ->
out/hs_010_raptor_engine/stills/ + labelled contact sheet stills_contact_sheet.jpg. Cheap: single frames, taskset 0-2, nice 19."""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from hs010_common import windows
from stills_common import contact
B = windows()
SHOTS = [(0.8, "hero Raptor 3"), (2.6, "legacy pipes ghost"), (4.3, "pipes gone"), (B[1] + 1.9, "CH4 + LOX feeds"), (B[2] + 2.9, "exploded"),
         (B[3] + 2.2, "pumps x-ray, turbines"), (B[3] + 5.6, "both preburners lit"), (B[4] + 2.6, "hot gas -> chamber"), (B[5] + 2.0, "regen: duct + bands"),
         (B[5] + 4.6, "regen: nozzle + chamber"), (B[6] + 1.2, "ghost pipes back"), (B[6] + 3.0, "paths inside metal"), (B[7] + 2.6, "plume / specs"),
         (B[8] + 1.2, "cluster fading in"), (B[9] - 0.05, "33-engine cluster")]
if len(sys.argv) > 1: SHOTS = [(float(a), "t") for a in sys.argv[1:]]
print(contact("raptor_engine", "hs_010_raptor_engine", SHOTS))
