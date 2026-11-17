"""review_1117d (hs_104: "gate green, 3/10" again) structural fixes:

  * structure      - a framed cutaway must be a mechanism: enough parts, shape
                     variety, no wall of plain rectangles, and every framed
                     housing holds drawn internals (a grey box has none)
  * label size     - the measured text height at 1080 W sits in 54-64 px
                     (30-45 px labels were the review finding)
  * label ink      - a plate may not sit on the drawing (SIGNAL BURST over the
                     housing, ENTRY CHECK on a grey box)
  * morph culling  - a morphing arc is not culled as a "stray line" while its
                     base state is still a thin line
"""
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from flat2d import formula  # noqa: E402
from flat2d.scene import Scene  # noqa: E402
from overlay_qc import QCConfig  # noqa: E402
from overlay_qc.config import OverlayConfig  # noqa: E402
from overlay_qc import qc as QC  # noqa: E402

F = formula.load_formula()


def _mini_scene(tmp: Path, internal: int):
    """One housing (a 400x400 box) with `internal` parts inside it, plus a dot."""
    parts = [{"id": "housing", "kind": "rect", "style": "cut", "z": 1, "box": [100, 100, 500, 500], "r": 6},
             {"id": "dot", "kind": "circle", "style": "fluid", "z": 3, "c": [60, 250], "r": 18},
             {"id": "wire", "kind": "path", "style": "line", "z": 3, "path": "M 20 600 L 60 580 L 90 620"}]
    for k in range(internal):
        parts.append({"id": f"inner{k}", "kind": "rect", "style": "metal", "z": 2,
                      "box": [140 + 60 * k, 160, 190 + 60 * k, 240], "r": 3})
    tmp.write_text(json.dumps({"world": [1000, 1778], "vars": {}, "parts": parts, "flows": []}))
    return Scene(tmp)


def _story(frame_parts):
    return {"beats": [{"id": "heat", "t": [0.0, 3.0], "frame": {"parts": frame_parts}}]}


def _plan():
    return {"world": [1000, 1778], "fps": 30, "frames": [
        {"i": 0, "t": 1.8, "beat": 0, "beat_id": "heat", "vars": {}, "pose": [300, 300, 2.0],
         "focus_box": [0.0, 0.0, 1.0, 0.85], "hide": []}]}


def test_grey_box_cutaway_fails_structure():
    with tempfile.TemporaryDirectory() as d:
        sc = _mini_scene(Path(d) / "parts.json", internal=0)
        r = formula.structure_gate(_story(["housing", "dot"]), sc, _plan(), 1080, 1920, formula.gate(F, "structure"))
        why = " ".join(r["why"])
        assert "no inner structure" in why, why
        assert "too abstract" in why, why


def test_housing_with_internals_passes_structure():
    with tempfile.TemporaryDirectory() as d:
        sc = _mini_scene(Path(d) / "parts.json", internal=4)
        r = formula.structure_gate(_story(["housing"]), sc, _plan(), 1080, 1920, formula.gate(F, "structure"))
        assert r["why"] == [], r["why"]
        assert r["rows"]["heat_housing_internals"] == 4


def test_hs104_real_asset_has_structure_and_the_old_flat_asset_does_not():
    d = json.loads((ROOT / "assets/2d/exam_countermeasures/parts.json").read_text())
    ids = {p["id"] for p in d["parts"]}
    # the cloth layers and the opened block internals must exist
    for pid in ("x4_cloth_lining", "x4_cloth_pad", "x4_cloth_outer", "x4_dev_pcb", "x4_dev_batt", "x4_rf_pcb"):
        assert pid in ids, pid
    fabric = next(p for p in d["parts"] if p["id"] == "fabric")
    assert fabric["style"] == "line", "the cloth block must be a cross-section outline, not a filled box"


def _lay(text_h, box, text="SURFACE HEAT"):
    return {"id": "b1_heat", "text": text, "title": False, "t0": 0.0, "t1": 2.0, "f0": 0, "f1": 60,
            "box": box, "font_px": 76, "text_w": 200, "text_h": text_h, "pad_x": 50, "pad_y": 26,
            "slot": 0, "overlap": 0.0, "inside": True}


def test_label_text_height_band():
    W, H = 1080, 1920
    plan = {"fps": 30, "frames": [{"beat": 0, "beat_id": "heat", "focus_box": None}] * 60}
    rec = [{"id": "b1_heat", "title": False, "box": [100, 200, 700, 320], "alpha": 1.0, "tip": None, "ink": []}]
    good = QC.label_gates([_lay(57, [100, 200, 700, 320])], [rec] * 60, plan, W, H)
    assert good["ok"], good["why"]
    small = QC.label_gates([_lay(44, [100, 200, 700, 320])], [rec] * 60, plan, W, H)
    assert any("text height" in w for w in small["why"]), small["why"]


def test_label_may_not_cover_the_drawing():
    W, H = 1080, 1920
    plan = {"fps": 30, "frames": [{"beat": 0, "beat_id": "heat", "focus_box": None}] * 60}
    ink = [[0.0, 0.0, 1.0, 1.0]]                       # drawing everywhere
    recs = [[{"id": "b1_heat", "title": False, "box": [100, 200, 700, 320], "alpha": 1.0, "tip": None, "ink": ink}]] * 60
    r = QC.label_gates([_lay(57, [100, 200, 700, 320])], recs, plan, W, H)
    assert any("covers drawing" in w for w in r["why"]), r["why"]
    recs2 = [[{"id": "b1_heat", "title": False, "box": [100, 200, 700, 320], "alpha": 1.0, "tip": None,
               "ink": [[0.0, 0.9, 1.0, 1.0]]}]] * 60      # drawing far below the plate
    r2 = QC.label_gates([_lay(57, [100, 200, 700, 320])], recs2, plan, W, H)
    assert not any("covers drawing" in w for w in r2["why"]), r2["why"]


def test_morphing_arc_is_not_culled_as_a_stray_line():
    d = json.loads((ROOT / "assets/2d/exam_countermeasures/parts.json").read_text())
    waves = [p for p in d["parts"] if p["id"].startswith("wave")]
    assert waves and all(p.get("morph") for p in waves), "RF arcs must morph, not appear from nowhere"
    from flat2d.visibility import morph_collapsed
    sc = Scene(ROOT / "assets/2d/exam_countermeasures/parts.json")
    frame = {"vars": {**sc.defaults, "w1": 0.0, "w2": 0.0, "w3": 0.0}}
    assert {"wave1", "wave2", "wave3"} <= morph_collapsed(sc, frame)
    frame["vars"].update({"w1": 1.0, "w2": 1.0, "w3": 1.0})
    assert not ({"wave1", "wave2", "wave3"} & morph_collapsed(sc, frame))


if __name__ == "__main__":
    for k, v in list(globals().items()):
        if k.startswith("test_"):
            v()
            print("ok", k)
