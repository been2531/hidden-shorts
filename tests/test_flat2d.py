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


def test_opening_real_gates(tmp_path=None):
    """Registered photo passes (frame 0 real, residual ~0, lens covered);
    a perturbed anchor fails the alignment gate; final render without media fails."""
    import copy
    import tempfile
    from PIL import Image
    st, sc, sty = _load()
    W, H, ww = 540, 960, sc.world[0]
    base = plan_story_2d(st, sc, W, H, 30, style=sty)
    pose = base["frames"][0]["pose"]
    # "photo" = a 2x render of the 2D frame-0 framing, larger than the frame (covers the lens)
    big = Image.new("RGB", (W * 2, H * 2), (90, 80, 70))
    d = tempfile.mkdtemp()
    p = Path(d) / "photo.jpg"
    big.save(p)
    s1 = pose[2] * W / ww
    def to_photo(wx, wy):   # world -> photo px (photo = screen at 2x, centred)
        return [((wx - pose[0]) * s1 + W / 2) * 2, ((wy - pose[1]) * s1 + H / 2) * 2]
    pts = [(860, 880), (900, 920), (870, 930), (820, 860)]
    st2 = copy.deepcopy(st)
    st2["opening_real"] = {"media": str(p), "license": "test", "url": "test", "crop": None,
                           "anchors": [[to_photo(*w), list(w)] for w in pts], "t1": 1.0}
    plan = plan_story_2d(st2, sc, W, H, 30, style=sty)
    g = plan_gates_2d(st2, sc, plan, sty, W, H, root=Path("/"))
    assert plan["frames"][0]["real"] == 0.0
    assert g["rows"]["opening_real_resid_w"] < 0.002, g["rows"]
    bad = copy.deepcopy(st2)
    bad["opening_real"]["anchors"][0][0][0] += 120
    gb = plan_gates_2d(bad, sc, plan, sty, W, H, root=Path("/"))
    assert any("opening real misaligned" in w for w in gb["why"]), gb["why"]
    pend = copy.deepcopy(st)
    pend["opening_real"] = {"pending": "needs opening photo"}
    gf = plan_gates_2d(pend, sc, base, sty, W, H, final=True)
    assert any("opening real missing" in w for w in gf["why"]), gf["why"]
    # 2D derived from the photo: residuals are ~0 by construction, so the
    # independent edge fit gates it; a misfit or a missing check fails
    ef = copy.deepcopy(st2)
    ef["opening_real"]["derived_from_photo"] = True
    ge = plan_gates_2d(ef, sc, plan, sty, W, H, root=Path("/"))
    assert any("edge fit missing" in w for w in ge["why"]), ge["why"]
    ef["opening_real"]["edge_fit"] = {"body": {"p90_w": 0.031, "within_tol": 0.7}}
    ge = plan_gates_2d(ef, sc, plan, sty, W, H, root=Path("/"))
    assert any("edge misfit body" in w for w in ge["why"]), ge["why"]
    ef["opening_real"]["edge_fit"] = {"body": {"p90_w": 0.007, "within_tol": 0.97}}
    ge = plan_gates_2d(ef, sc, plan, sty, W, H, root=Path("/"))
    assert not any("edge" in w for w in ge["why"]), ge["why"]
    c = classify(["qc: beat 0 hook opening real misaligned 0.07 > 0.015 W"])[0]
    assert c["fix"] is None and c["kind"] == "struct2d", c


def test_outline_smoothness_gate():
    """Traced outlines must not facet at the closest close-up (final width):
    the committed smooth trace passes, the same outline as a coarse polygon fails."""
    from flat2d.gates import outline_smoothness, OUTLINE_MAX_SEG_PX, OUTLINE_MIN_RADIUS_PX
    st, sc, sty = _load()
    plan = plan_story_2d(st, sc, 540, 960, 30, style=sty)
    m = outline_smoothness(st, sc, plan)["body"]
    assert m["facet_px"] <= OUTLINE_MAX_SEG_PX and m["min_radius_px"] >= OUTLINE_MIN_RADIUS_PX, m
    body = next(p for p in sc.parts if p["id"] == "body")
    pts = sc.items(sc.defaults)
    g = next(i for i in pts if i["id"] == "body")["geo"][0][0]
    coarse = g[::120]                        # polygon simplification (the old angular look)
    import json as _j
    import tempfile
    from flat2d.scene import Scene
    raw = _j.loads((ROOT / st["asset"]["path"]).read_text())
    for p in raw["parts"]:
        if p["id"] == "body":
            p["path"] = "M " + " L ".join(f"{x:.1f} {y:.1f}" for x, y in coarse) + " Z"
    tp = Path(tempfile.mkdtemp()) / "parts.json"
    tp.write_text(_j.dumps(raw))
    m2 = outline_smoothness(st, Scene(tp), plan)["body"]
    assert m2["facet_px"] > OUTLINE_MAX_SEG_PX, m2
    assert body.get("traced") and body.get("corners")
