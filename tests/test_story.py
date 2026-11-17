"""Story engine (spec 2026-11-17) unit tests - no render. Run: python3 tests/test_story.py"""
import json
import struct
import sys
import tempfile
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from explainer import asset_normalizer as AN  # noqa: E402
from explainer import camera as CAM  # noqa: E402
from overlay_qc import labels as LB  # noqa: E402
from overlay_qc import qc as QC  # noqa: E402
from overlay_qc.config import OverlayConfig, QCConfig  # noqa: E402
from tools.episode_fix_rules import FixState, classify  # noqa: E402


def _tiny_glb(path: Path):
    """Two boxes (body 0.2 m cube at y 0..0.2, plate 1 x 0.02 x 1 below) as a GLB."""
    def box(lo, hi):
        return np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])], "<f4")
    a, b = box((-0.1, 0.0, -0.1), (0.1, 0.2, 0.1)), box((-0.5, -0.04, -0.5), (0.5, -0.02, 0.5))
    binb = a.tobytes() + b.tobytes()
    g = {"asset": {"version": "2.0"}, "scene": 0, "scenes": [{"nodes": [0, 1]}],
         "nodes": [{"name": "body", "mesh": 0}, {"name": "plate", "mesh": 1, "translation": [0, 0, 0]}],
         "meshes": [{"name": "m0", "primitives": [{"attributes": {"POSITION": 0}}]},
                    {"name": "m1", "primitives": [{"attributes": {"POSITION": 1}}]}],
         "accessors": [{"bufferView": 0, "componentType": 5126, "count": 8, "type": "VEC3",
                        "min": a.min(0).tolist(), "max": a.max(0).tolist()},
                       {"bufferView": 1, "componentType": 5126, "count": 8, "type": "VEC3",
                        "min": b.min(0).tolist(), "max": b.max(0).tolist()}],
         "bufferViews": [{"buffer": 0, "byteOffset": 0, "byteLength": 96}, {"buffer": 0, "byteOffset": 96, "byteLength": 96}],
         "buffers": [{"byteLength": len(binb)}]}
    js = json.dumps(g).encode()
    js += b" " * (-len(js) % 4)
    body = struct.pack("<II", len(js), 0x4E4F534A) + js + struct.pack("<II", len(binb), 0x004E4942) + binb
    path.write_bytes(struct.pack("<III", 0x46546C67, 2, 12 + len(body)) + body)


def _story(**kw):
    s = {"format": "hs_story_v1", "id": "t", "duration_s": 12.0, "fps": 30,
         "camera": {"fov": 30, "burst_s": 0.7}, "explode": {"plate": [0, 0, -0.3]},
         "beats": [{"id": "hook", "t": [0, 3], "focus": ["body", "plate"], "fill": 0.7, "az": -20, "el": 12,
                    "cutaway": {"body": 0.5}},
                   {"id": "plate", "t": [3, 6.5], "focus": ["plate"], "fill": 0.7, "az": 20, "el": 25, "explode": 1,
                    "label": {"text": "Base plate", "target": "plate"}},
                   {"id": "body", "t": [6.5, 9], "focus": ["body"], "fill": 0.65, "explode": 1,
                    "opacity": {"plate": 0.0}},
                   {"id": "loop", "t": [9, 12], "focus": ["body", "plate"], "fill": 0.7, "az": -20, "el": 12}]}
    s.update(kw)
    return s


def _index(tmp):
    p = Path(tmp) / "m.glb"
    _tiny_glb(p)
    return AN.normalize(p, "+Y", "+Z", 1000, "CC0", "me", "src", "tiny")


def test_normalizer_axis_origin_scale_and_parts():
    with tempfile.TemporaryDirectory() as d:
        idx = _index(d)
    lo = np.min([v["bbox"][0] for v in idx["parts"].values()], 0)
    hi = np.max([v["bbox"][1] for v in idx["parts"].values()], 0)
    assert np.allclose((lo + hi) / 2, 0, atol=1e-4)          # centred
    assert abs((hi - lo).max() - 1.0) < 1e-4                 # longest side = 1 unit
    body = idx["parts"]["body"]
    assert body["size"][2] > body["size"][1] * 0.99           # source +Y (0.2 tall) -> world +Z
    assert idx["parts"]["plate"]["centre"][2] < body["centre"][2]
    assert len(body["hull"]) == 8 and idx["license"]["license"] == "CC0"


def test_normalizer_rejects_non_cc_license():
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "m.glb"
        _tiny_glb(p)
        try:
            AN.normalize(p, license="CC-BY-NC-4.0")
        except ValueError:
            return
    raise AssertionError("NC license accepted")


def test_frame_part_hits_fill_aim():
    bb = [[-0.5, -0.5, -0.1], [0.5, 0.5, 0.1]]
    for aim in (0.5, 0.65, 0.8):
        k = CAM.frame_part(bb, -20, 15, aim, 30, 9 / 16)
        f = CAM.fill_of(CAM.screen_box(bb, k["eye"], k["target"], 30, 9 / 16))
        assert abs(f - aim) < 0.01, (aim, f)


def test_eases_and_burst_window():
    assert CAM.smootherstep(0) == 0 and abs(CAM.smootherstep(1) - 1) < 1e-9
    assert abs(CAM.expo_out(1) - 1) < 1e-9 and CAM.expo_out(0.2) > 0.2
    with tempfile.TemporaryDirectory() as d:
        idx = _index(d)
    pl = CAM.plan_story(_story(), idx, 540, 960)
    bursts = {}
    for f in pl["frames"]:
        if f["phase"] == "burst":
            bursts[f["beat"]] = bursts.get(f["beat"], 0) + 1
    assert 0 not in bursts                                      # hook starts framed at 0.0 s
    assert all(0.6 * 30 - 1 <= n <= 0.8 * 30 + 1 for n in bursts.values()), bursts
    assert CAM.static_runs(pl["frames"], 30) < 2.0             # micro-creep: never static >= 2 s


def test_plan_has_cutaway_from_zero_and_seamless_loop():
    with tempfile.TemporaryDirectory() as d:
        idx = _index(d)
    pl = CAM.plan_story(_story(), idx, 540, 960)
    fr = pl["frames"]
    assert fr[0]["parts"]["body"]["cut"] == 0 and fr[6]["parts"]["body"]["cut"] > 0   # cutaway opens from 0.0 s
    a, b = np.array(fr[-1]["cam"]["eye"]), np.array(fr[0]["cam"]["eye"])
    step = np.linalg.norm(np.array(fr[1]["cam"]["eye"]) - b)
    assert np.linalg.norm(a - b) < 3 * step + 1e-6             # last frame is one creep step from frame 0


def test_plan_gates_pass_and_catch_low_occupancy():
    with tempfile.TemporaryDirectory() as d:
        idx = _index(d)
    g = QC.plan_gates(CAM.plan_story(_story(), idx, 540, 960))
    assert g["ok"], g["why"]
    s = _story()
    s["beats"][2]["fill"] = 0.2                              # clamps to 0.50 -> still fine
    assert QC.plan_gates(CAM.plan_story(s, idx, 540, 960))["ok"]
    pl = CAM.plan_story(_story(), idx, 540, 960)
    for f in pl["frames"]:
        if f["beat_id"] == "body":
            b = f["focus_box"]
            f["focus_box"] = [b[0], b[1], b[0] + 0.2, b[1] + 0.2]
    w = QC.plan_gates(pl)["why"]
    assert any("occupancy" in x and "body" in x for x in w), w


def test_product_stays_out_of_bottom_band_or_gate_fires():
    with tempfile.TemporaryDirectory() as d:
        idx = _index(d)
    pl = CAM.plan_story(_story(), idx, 540, 960)
    for f in pl["frames"]:
        if f["phase"] == "creep" and f["product_box"]:
            assert f["product_box"][3] <= 0.85 + 1e-3, (f["i"], f["product_box"])
    # Plate left visible under a close body shot: taller than the clear band
    # even at the fill floor -> the product-bottom gate fires, mapped to a rule.
    s = _story()
    s["beats"][2].pop("opacity")
    w = QC.plan_gates(CAM.plan_story(s, idx, 540, 960))["why"]
    hit = [x for x in w if "product bottom band" in x and "body" in x]
    assert hit, w
    from tools.episode_fix_rules import classify
    c = classify([hit[0]])[0]
    assert c["fix"] == "story_clear_bottom" and c["kind"] == "product_bottom", c
    # Pixel truth: product pixels inside the bottom band fail the frame gate.
    stats = [{"bg_missing": 0, "content": 0.2, "delta": 1.0, "bottom": 0.0} for _ in range(60)]
    stats[30]["bottom"] = 0.05
    fw = QC.frame_gates(stats, {"fps": 30, "frames": [{"beat": 0, "beat_id": "a"}] * 60})["why"]
    assert any("product bottom band pixels" in x for x in fw), fw


def test_label_layout_locks_clamps_and_keeps_bottom_empty():
    oc = OverlayConfig()
    W, H, fps, n = 540, 960, 30, 90
    lab = {"id": "a", "text": "Extraordinarily long label text", "t0": 0.2, "t1": 2.8,
           "anchor": [(270 + i, 500 + i * 0.37) for i in range(n)], "avoid": [[150, 400, 390, 620]] * n}
    lay = LB.layout(lab, W, H, oc, fps)
    x0, y0, x1, y1 = lay["box"]
    assert x1 - x0 <= 0.88 * W + 0.5 and y1 <= 0.85 * H and x0 >= 0.05 * W - 0.5
    recs = LB.frame_records([lay], n, fps, W, H, oc, {"a": lab["anchor"]})
    boxes = {tuple(r[0]["box"]) for r in recs if r}
    assert len(boxes) == 1                                    # TEXT_LOCK
    far = LB.clamp_point(-50, 2000, W, H, oc)
    assert far[0] > 0 and far[1] <= 0.85 * H                  # edge clamp, never in bottom band


def test_label_gates_flag_words_dwell_and_overlap():
    oc = OverlayConfig()
    W, H, fps = 540, 960, 30
    with tempfile.TemporaryDirectory() as d:
        idx = _index(d)
    pl = CAM.plan_story(_story(), idx, W, H)
    n = pl["n"]
    lab = {"id": "x", "text": "three word label", "t0": 3.5, "t1": 4.2, "anchor": [(270, 400)] * n,
           "avoid": [None] * n, "slot": 3}
    lay = LB.layout(lab, W, H, oc, fps)
    recs = LB.frame_records([lay], n, fps, W, H, oc, {"x": lab["anchor"]})
    why = QC.label_gates([lay], recs, pl, W, H)["why"]
    assert any("label words" in w for w in why) and any("text dwell" in w for w in why), why


def test_frame_gates_jolt_frozen_and_background():
    fps = 30
    frames = [{"beat": 0, "beat_id": "hook"} for _ in range(120)]
    plan = {"fps": fps, "frames": frames}
    st = [{"bg_missing": 0.0, "content": 0.2, "delta": 1.0} for _ in range(120)]
    st[50]["delta"] = 12.0                                    # one-frame snap
    for i in range(60, 120):
        st[i]["delta"] = 0.0                                  # 2 s frozen
    st[-1]["seam"] = 1.0
    g = QC.frame_gates(st, plan)
    assert any("jolt" in w for w in g["why"]) and any("frozen" in w for w in g["why"])
    st2 = [{"bg_missing": 0.0, "content": 0.2, "delta": 1.0 + 0.1 * (i % 3)} for i in range(120)]
    st2[-1]["seam"] = 1.0
    assert QC.frame_gates(st2, plan)["ok"]
    st2[10]["bg_missing"] = 0.01
    assert any("background missing" in w for w in QC.frame_gates(st2, plan)["why"])


def test_plan_zoom_spike_is_a_jolt():
    fr = []
    d = 5.0
    for i in range(60):
        if i == 30:
            d *= 0.5                                          # one-frame 2x zoom snap
        else:
            d *= 0.999
        fr.append({"beat": 1 if i >= 30 else 0, "beat_id": "b" if i >= 30 else "a",
                   "cam": {"eye": [0, -d, 0], "target": [0, 0, 0]}})
    sp = QC.zoom_spikes(fr, QCConfig())
    assert len(sp) == 1 and sp[0][1] == "b"


def test_story_failures_map_to_clamped_rules():
    why = ["qc: beat 2 rotor occupancy 0.310 < 0.40", "qc: beat 1 blades label overlap 12 frames > 0",
           "qc: beat 3 stator jolt frame delta 9.10 > 4.0x local median (frame 255)",
           "qc: beat 0 hook frozen 2.30 s > 2.00", "qc: beat 1 blades text dwell 1.00 s < 1.20",
           "qc: beat 1 blades text lock moved 3 frames > 0"]
    cs = {c["name"]: c for c in classify(why)}
    assert cs["rotor:occupancy"]["fix"] == "story_closer" and cs["stator:jolt"]["metric"] == 9.1
    assert cs["blades:label_struct"]["fix"] is None           # structural -> AI
    st = FixState(["hook", "blades", "rotor", "stator", "loop"])
    st.overrides = {"rotor": {"story_fill_aim": 0.78}}
    st.seen = [st._snapshot()]
    cont, did = st.step(list(cs.values()), 1)
    assert cont and st.overrides["rotor"]["story_fill_aim"] == 0.8   # clamped to 0.80
    assert st.overrides["stator"]["story_ease_smooth"] == 1


def test_audio_mix_hits_minus_14_lufs():
    from overlay_qc.audio import mix
    with tempfile.TemporaryDirectory() as d:
        r = mix(12.0, [{"t": 0, "kind": "whoosh"}, {"t": 1, "kind": "clunk"}, {"t": 2, "kind": "servo", "dur": 2}],
                Path(d) / "a.wav", {"base_hz": 55, "level_db": -20})
    assert abs(r["lufs"] + 14) <= 1.0 and r["true_peak"] <= -1.0 and r["narration"] is False
    assert QC.audio_gates(r)["ok"]


def test_legacy_push_and_pacing_gates_retired():
    from tools import rising_bar as rb
    assert "push_rate_max" in rb.ADVISORY and "pacing_distance" in rb.ADVISORY
    from tools.finish_episode import truth_scores

    class A:
        no_truth = False
        legacy_camera_gates = False
        no_likeness_render = True
        skip_render = True
    res = truth_scores(Path("x"), {}, {"spans": [[0, 1, "hook"]]}, None, Path("/tmp"), A(), 0)
    assert res["why"] == [] and res["pacing"] == {"retired": True}


def test_ceiling_fan_story_is_valid_and_localized():
    from tools.story_episode import load_story
    p = Path(__file__).resolve().parent.parent / "stories" / "hs_101_ceiling_fan.json"
    s = load_story(p)
    assert set(s["localization"]) >= {"en", "hi", "es", "pt"}
    assert 12 <= s["duration_s"] <= 18 and s["beats"][0]["t"][0] == 0.0 and s["hook"]["t"][0] == 0.0
    for b in s["beats"]:
        if b.get("label"):
            assert 1 <= len(b["label"]["text"].split()) <= 2


if __name__ == "__main__":
    import traceback
    fs = [v for k, v in dict(globals()).items() if k.startswith("test_")]
    failed = []
    for f in fs:
        try:
            f()
            print("PASS", f.__name__)
        except Exception:
            failed.append(f.__name__)
            print("FAIL", f.__name__)
            traceback.print_exc(limit=-3)
    print(f"{len(fs) - len(failed)} passed, {len(failed)} failed {failed if failed else ''}")
    sys.exit(1 if failed else 0)
