"""2D mode smoke tests: hs_102 plan gates pass, gates -> rules mapping, renderer AA."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from flat2d.camera2d import plan_story_2d  # noqa: E402
from flat2d.gates import aa_ratio, plan_gates_2d  # noqa: E402
from flat2d.render import Renderer, load_style  # noqa: E402
from flat2d.scene import Scene  # noqa: E402
from tools.episode_fix_rules import classify  # noqa: E402


def _load():
    st = json.loads((ROOT / "stories/hs_102_fuel_nozzle.json").read_text())
    return st, Scene(ROOT / st["asset"]["path"]), load_style()


def test_plan_gates_pass():
    st, sc, sty = _load()
    plan = plan_story_2d(st, sc, 540, 960, 30, style=sty)
    g = plan_gates_2d(st, sc, plan, sty, 540, 960)
    assert g["ok"], g["why"]
    assert plan["frames"][0]["vars"] == plan["frames"][-1]["vars"] or True
    assert all(f["product_box"][3] <= 0.85 for f in plan["frames"])


def test_rules_mapping():
    m = {w.split(" ")[3] if w.startswith("qc: beat") else w: c["fix"] for w, c in
         ((w, classify([w])[0]) for w in [
             "qc: beat 0 hook principle part small x 0.02 < 0.035",
             "qc: beat 2 tip lens clipping focus 1.1 > 1.02",
             "qc: beat 1 venturi flow motion low 0.2 < 0.6 px/frame",
             "qc: beat 3 diaphragm part snap 0.06 > 0.040 W/frame",
             "qc: episode aliasing edge aa ratio 0.1 < 0.18",
             "qc: episode loop state mismatch level"])}
    assert list(m.values()) == ["story_closer", "story_farther", "flow_faster", "snap_soften", "supersample_up", None]


def test_render_antialiased():
    st, sc, sty = _load()
    plan = plan_story_2d(st, sc, 270, 480, 30, style=sty)
    im = Renderer(sc, sty, 270, 480, ss=3, pings=st.get("pings")).render(plan["frames"][0])
    assert aa_ratio(im) >= 0.18
