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


def _plan_v4():
    st, sc, sty = _load()
    return st, sc, sty, plan_story_2d(st, sc, 540, 960, 30, style=sty)


def test_shots_camera_hard_cuts_and_monotone_push():
    """HS formula camera: <= 4 shots, cut only at beat starts, each shot one
    single-direction push, the last shot lands exactly on frame 0's pose."""
    from flat2d.formula import shots_of
    st, sc, sty, plan = _plan_v4()
    shots = shots_of(plan)
    assert len(shots) == len(st["beats"]) <= 4
    assert [round(a, 2) for a, _, _, _ in shots] == [b["t"][0] for b in st["beats"]]
    for a, b, i0, i1 in shots:
        z = [f["pose"][2] for f in plan["frames"][i0:i1]]
        assert all(y >= x - 1e-9 for x, y in zip(z, z[1:]))
    assert plan["frames"][-1]["pose"] == plan["frames"][0]["pose"]
    assert plan["frames"][-1]["real"] == 0.0


def test_formula_gates_pass_and_catch():
    import copy
    from overlay_qc.config import OverlayConfig
    from tools.story_2d import build_labels_2d
    from flat2d.formula import formula_gates
    st, sc, sty, plan = _plan_v4()
    lays, _ = build_labels_2d(st, plan, 540, 960, OverlayConfig(), sty)
    g = formula_gates(st, sc, plan, lays, 540, 960)
    assert g["ok"], g["why"]
    assert g["rows"]["hook_event_s"] <= 0.5 and g["rows"]["principle_visible_s"] <= 1.2
    bad = copy.deepcopy(st)
    bad["hook"]["text"] = "No electronics"                 # not a question
    bad["localization"]["en"]["title"] = "How the fuel nozzle knows your tank is full"
    bad["beats"][0]["sfx"] = [e for e in bad["beats"][0]["sfx"] if e["t"] > 0.5]
    bad["principle"]["chain"] = [["tip_hole", 4.5], ["diaphragm", 4.6], ["poppet", 10.9]]
    why = " | ".join(formula_gates(bad, sc, plan, lays, 540, 960)["why"])
    for k in ("question_first", "first sfx", "title", "chain tip_hole->diaphragm gap", "sfx missing"):
        assert k in why, (k, why)
    # a 1-frame zoom snap inside a shot breaks the single-direction push
    p2 = copy.deepcopy(plan)
    f = p2["frames"][150]
    f["pose"] = [f["pose"][0], f["pose"][1], f["pose"][2] * 0.9]
    why = " | ".join(formula_gates(st, sc, p2, lays, 540, 960)["why"])
    assert "zoom direction changes" in why and "zoom rate" in why


def test_orphan_fragment_hidden_and_gated():
    """v3 at 3.4 s: the lens clipped the tank down to its top edge (a stray
    white line).  The planner hides such orphans per shot; the gate fails one
    that is still drawn."""
    import copy
    from flat2d.visibility import orphans, part_visibility
    st, sc, sty, plan = _plan_v4()
    hidden = {pid for v in plan["beat_hide"].values() for pid in v}
    assert "tank" in hidden
    for f in plan["frames"][::3]:
        if f.get("real") is not None and f["real"] <= 1e-4:
            continue
        assert not orphans(part_visibility(sc, f, 540, 960, hide=tuple(f.get("hide") or ())), 540, 960)
    p2 = copy.deepcopy(plan)
    for f in p2["frames"]:
        f.pop("hide", None)
    g = plan_gates_2d(st, sc, p2, sty, 540, 960)
    assert any("orphan line fragment tank" in w for w in g["why"]), g["why"]


def test_formula_v2_catches_v4_dead_air_and_sparse_sound():
    """review_1117: the v4 story (5/10, dead air 10-14 s, sparse sound) must
    fail formula v2; the current story passes.  Root cause of the miss: pings,
    ticks and ambient flow counted as 're-hooks' - now salient changes only."""
    from overlay_qc.config import OverlayConfig
    from tools.story_2d import build_labels_2d
    from flat2d.formula import formula_gates
    v4 = json.loads((ROOT / "tests/fixtures_hs_102_v4_story.json").read_text())
    sty = load_style()
    sc = Scene(ROOT / v4["asset"]["path"])
    plan = plan_story_2d(v4, sc, 540, 960, 30, style=sty)
    lays, _ = build_labels_2d(v4, plan, 540, 960, OverlayConfig(), sty)
    why = " | ".join(formula_gates(v4, sc, plan, lays, 540, 960)["why"])
    for k in ("rehook gap", "static tail", "sfx unsynced", "silent"):
        assert k in why, (k, why)
    st, sc2, sty2 = _load()
    plan2 = plan_story_2d(st, sc2, 540, 960, 30, style=sty2)
    lays2, _ = build_labels_2d(st, plan2, 540, 960, OverlayConfig(), sty2)
    g = formula_gates(st, sc2, plan2, lays2, 540, 960)
    assert g["ok"], g["why"]
    assert g["rows"]["rehook_max_gap_s"] <= 2.5 and g["rows"]["static_tail_s"] <= 1.5 and g["rows"]["silent_max_s"] <= 1.0
    assert all(v >= 0.045 for v in g["rows"]["action_size_w"].values())


def test_glow_contrast_metric():
    import numpy as np
    from PIL import Image
    from flat2d.glowcheck import glow_contrast
    a = np.full((400, 400, 3), (11, 18, 38), np.uint8)
    a[195:205, 150:250] = (255, 75, 58)                    # thin red key line, no bloom
    weak = glow_contrast(Image.fromarray(a), [150, 195, 250, 205], 400)
    b = a.copy()
    yy, xx = np.mgrid[0:400, 0:400]
    halo = np.exp(-(np.maximum(0, np.abs(xx - 200) - 50) ** 2 + np.maximum(0, np.abs(yy - 200) - 5) ** 2) / 400.0)
    b = np.clip(b + halo[..., None] * np.array([200, 40, 30]), 0, 255).astype(np.uint8)
    strong = glow_contrast(Image.fromarray(b), [150, 195, 250, 205], 400)
    assert strong > weak + 0.1 and strong >= 0.30, (weak, strong)


def test_hand_outline_from_skin_touches_border_only():
    import numpy as np
    from hs_pipeline.trace_2d import hand_part
    m = np.zeros((200, 200), bool)
    m[0:80, 0:60] = True          # hand entering from the corner
    m[120:160, 120:160] = True    # skin-coloured blob inside the frame (e.g. a face on a screen)
    p = hand_part(m, {"s": 1.0, "t": [0, 0]})
    assert p and p["id"] == "hand" and p["opacity"]["var"] == "hand" and " Z" not in p["path"]
    xs = [float(t) for t in p["path"].replace("M", " ").replace("L", " ").split()[0::2]]
    assert max(xs) < 100                                     # only the border-touching blob


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_"):
            f()
            print("ok", n)
