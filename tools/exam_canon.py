"""Canonical 2D sources for the exam-hall device episodes (hs_103, hs_104).

Writes hs_pipeline/templates/<topic>.canon.json. trace_2d registers the
housing (a rounded rectangle) to the opening photo and maps every part with
"dock": true from the housing's unit frame (u right, v down, 0..1) to world.
Parts without "dock" are world coordinates (world 1000 x 1778).

review_1117c: the payoff (the detector catching the burst) must be on screen:
an antenna, waves radiating from the uplink, a meter that spikes and an alert
that lights. Readout parts carry "readout": true (the formula causal gate
accepts only those as the payoff part).
"""
from __future__ import annotations

import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LIC = {"license": "CC0", "author": "Hidden Systems (original vector drawing)", "credit_required": False}


def P(pts, closed=False):
    return "M " + " L ".join(f"{x:.3f} {y:.3f}" for x, y in pts) + (" Z" if closed else "")


def arc(c, r, a0, a1, n=24):
    return [(c[0] + r * math.cos(math.radians(a0 + (a1 - a0) * i / n)),
             c[1] + r * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]


def waves(prefix, c, r0, r1, a0, a1, vars_, z=6):
    """Travelling wave fronts: arcs whose radius morphs r0 -> r1 with var w<k>,
    visible while var 'burst' is on."""
    out = []
    for k, v in enumerate(vars_):
        out.append({"id": f"{prefix}{k + 1}", "kind": "path", "style": "line", "z": z,
                    "path": P(arc(c, r0, a0, a1)), "morph": {"var": v, "path": P(arc(c, r1, a0, a1))},
                    "stroke": {"w": 15, "color": "air"}, "glow": True, "glow_gain": 1.4,
                    "opacity": {"var": "burst", "lo": 0.0, "hi": 1.0},
                    "note": "radio wave front leaving the uplink antenna"})
    return out


def meter(pid, u0, u1, vb, vpk, var, w=12.0, z=10, uc=None):
    uc = 0.5 * (u0 + u1) if uc is None else uc
    us = [u0, uc - 0.14 * (u1 - u0), uc - 0.04 * (u1 - u0), uc, uc + 0.04 * (u1 - u0), uc + 0.14 * (u1 - u0), u1]
    flat = [(u, vb) for u in us]
    spike = [(us[0], vb), (us[1], vb - 0.004), (us[2], vb - 0.03), (us[3], vpk), (us[4], vb - 0.03),
             (us[5], vb - 0.004), (us[6], vb)]
    return {"id": pid, "kind": "path", "style": "line", "z": z, "dock": True, "path": P(flat),
            "morph": {"var": var, "path": P(spike)}, "stroke": {"w": w, "color": "air"}, "glow": True,
            "glow_gain": 1.8, "readout": True, "note": "signal meter trace: flat baseline -> sharp spike (var %s)" % var}


def handheld_detector(prefix, box, var_meter, var_alert, var_rx, z=8):
    """A small world-space RF detector (rounded body, antenna, screen, meter, LED)."""
    x0, y0, x1, y1 = box
    w, h = x1 - x0, y1 - y0
    ax = x0 + 0.80 * w
    return [
        {"id": f"{prefix}antenna", "kind": "rect", "style": "metal", "z": z - 1,
         "box": [ax - 0.045 * w, y0 - 0.30 * h, ax + 0.045 * w, y0 + 0.05 * h], "r": 0.04 * w},
        {"id": f"{prefix}ant_tip", "kind": "circle", "style": "metal", "z": z - 1, "c": [ax, y0 - 0.32 * h], "r": 0.075 * w},
        {"id": f"{prefix}rx", "kind": "circle", "style": "key", "z": z + 2, "c": [ax, y0 - 0.32 * h], "r": 0.13 * w,
         "opacity": {"var": var_rx, "lo": 0.0, "hi": 1.0}, "glow_gain": 2.2, "note": "antenna catches the burst"},
        {"id": f"{prefix}detector", "kind": "rect", "style": "metal", "z": z, "box": [x0, y0, x1, y1], "r": 0.12 * w,
         "convex": True},
        {"id": f"{prefix}screen", "kind": "rect", "style": "cavity", "z": z + 1,
         "box": [x0 + 0.12 * w, y0 + 0.10 * h, x1 - 0.12 * w, y0 + 0.46 * h], "r": 0.04 * w},
        {"id": f"{prefix}meter", "kind": "path", "style": "line", "z": z + 2,
         "path": P([(x0 + (0.18 + 0.64 * f) * w, y0 + 0.40 * h) for f in (0, .3, .44, .5, .56, .7, 1)]),
         "morph": {"var": var_meter, "path": P([(x0 + 0.18 * w, y0 + 0.40 * h), (x0 + 0.372 * w, y0 + 0.397 * h),
                                                (x0 + 0.462 * w, y0 + 0.37 * h), (x0 + 0.5 * w, y0 + 0.15 * h),
                                                (x0 + 0.538 * w, y0 + 0.37 * h), (x0 + 0.628 * w, y0 + 0.397 * h),
                                                (x0 + 0.82 * w, y0 + 0.40 * h)])},
         "stroke": {"w": 15, "color": "air"}, "glow": True, "glow_gain": 1.8, "readout": True},
        {"id": f"{prefix}alert", "kind": "circle", "style": "key", "z": z + 2, "c": [x0 + 0.78 * w, y0 + 0.62 * h],
         "r": 0.07 * w, "opacity": {"var": var_alert, "lo": 0.12, "hi": 1.0}, "glow_gain": 2.6, "readout": True},
        {"id": f"{prefix}btn1", "kind": "rect", "style": "rubber", "z": z + 1,
         "box": [x0 + 0.18 * w, y0 + 0.58 * h, x0 + 0.40 * w, y0 + 0.67 * h], "r": 0.03 * w},
        {"id": f"{prefix}btn2", "kind": "rect", "style": "rubber", "z": z + 1,
         "box": [x0 + 0.45 * w, y0 + 0.58 * h, x0 + 0.67 * w, y0 + 0.67 * h], "r": 0.03 * w},
    ]


def uplink():
    cam_c, tip = (170.0, 1130.0), (170.0, 985.0)
    parts = [
        # detector registered to the photo (housing + docked details)
        {"id": "detector", "kind": "rect", "style": "metal", "z": 8, "box": [0, 0, 1, 1]},
        {"id": "antenna", "kind": "rect", "style": "metal", "z": 7, "dock": True, "box": [0.775, -0.20, 0.865, 0.03], "r": 6},
        {"id": "ant_tip", "kind": "circle", "style": "metal", "z": 7, "dock": True, "c": [0.82, -0.215], "r": 0.04},
        {"id": "rx", "kind": "circle", "style": "key", "z": 11, "dock": True, "c": [0.82, -0.215], "r": 0.075,
         "opacity": {"var": "rx", "lo": 0.0, "hi": 1.0}, "glow_gain": 2.2, "note": "the antenna catches the burst"},
        {"id": "detector_face", "kind": "rect", "style": "cavity", "z": 9, "dock": True, "box": [0.13, 0.08, 0.87, 0.54], "r": 8},
        meter("meter", 0.18, 0.82, 0.435, 0.18, "meter", uc=0.58),
        {"id": "alert", "kind": "circle", "style": "key", "z": 10, "dock": True, "c": [0.82, 0.70], "r": 0.035,
         "opacity": {"var": "alert", "lo": 0.12, "hi": 1.0}, "glow_gain": 2.6, "readout": True, "note": "warning LED"},
        {"id": "btn1", "kind": "rect", "style": "rubber", "z": 9, "dock": True, "box": [0.21, 0.66, 0.35, 0.74], "r": 6},
        {"id": "btn2", "kind": "rect", "style": "rubber", "z": 9, "dock": True, "box": [0.41, 0.66, 0.55, 0.74], "r": 6},
        {"id": "btn3", "kind": "rect", "style": "rubber", "z": 9, "dock": True, "box": [0.62, 0.66, 0.76, 0.74], "r": 6},
        {"id": "btn4", "kind": "rect", "style": "rubber", "z": 9, "dock": True, "box": [0.27, 0.77, 0.44, 0.85], "r": 6},
        {"id": "btn5", "kind": "rect", "style": "rubber", "z": 9, "dock": True, "box": [0.52, 0.77, 0.70, 0.85], "r": 6},
        # abstract hidden kit (news-level; no device model, placement or wiring)
        {"id": "camera_node", "kind": "circle", "style": "cut", "z": 5, "c": list(cam_c), "r": 62},
        {"id": "cam_flash", "kind": "circle", "style": "fluid", "fluid": "air", "z": 6, "c": list(cam_c), "r": 56,
         "opacity": {"var": "snap", "lo": 0.0, "hi": 0.85}, "glow": True, "note": "shutter flash"},
        {"id": "camera_lens", "kind": "circle", "style": "key", "z": 7, "c": list(cam_c), "r": 24,
         "opacity": {"var": "snap", "lo": 0.35, "hi": 1.0}, "glow_gain": 2.2, "note": "flashes when it photographs the question"},
        {"id": "cam_antenna", "kind": "rect", "style": "metal", "z": 4, "box": [164, 992, 176, 1070], "r": 4},
        {"id": "cam_ant_tip", "kind": "circle", "style": "metal", "z": 4, "c": list(tip), "r": 11},
        {"id": "ai_node", "kind": "circle", "style": "cut", "z": 5, "c": [500, 1390], "r": 72},
        {"id": "ai_glow", "kind": "circle", "style": "fluid", "fluid": "vacuum", "z": 6, "c": [500, 1390], "r": 66,
         "opacity": {"var": "think", "lo": 0.0, "hi": 0.6}, "glow": True, "note": "the AI working"},
        {"id": "ai_core", "kind": "circle", "style": "key", "z": 7, "c": [500, 1390], "r": 36,
         "opacity": {"var": "think", "lo": 0.35, "hi": 1.0}, "note": "lights while the AI computes the answer"},
        {"id": "ai_antenna", "kind": "rect", "style": "metal", "z": 4, "box": [494, 1262, 506, 1322], "r": 4},
        {"id": "ai_ant_tip", "kind": "circle", "style": "metal", "z": 4, "c": [500, 1255], "r": 10},
        {"id": "screen_node", "kind": "rect", "style": "cut", "z": 5, "box": [790, 900, 950, 1040], "r": 12},
        {"id": "screen_glow", "kind": "rect", "style": "fluid", "fluid": "air", "z": 6, "box": [806, 916, 934, 1024], "r": 6,
         "opacity": {"var": "answer", "lo": 0.0, "hi": 1.0}, "glow": True, "note": "the answer arrives on the screen"},
    ] + waves("wave", tip, 30, 690, -72, 52, ["w1", "w2", "w3"])
    flows = [
        {"id": "uplink", "path": "M 180 994 L 492 1248", "color": "air", "rate_var": "_one", "speed": 420, "spacing": 34,
         "size": 1.0, "streak": 2.4, "hide_below_var": "burst"},
        {"id": "downlink", "path": "M 574 1390 L 870 1390 L 870 1044", "color": "fuel", "rate_var": "_one", "speed": 420, "spacing": 34,
         "size": 1.0, "streak": 2.4, "hide_below_var": "answer_flow"},
    ]
    vars_ = {"meter": 1.0, "alert": 1.0, "rx": 0.0, "snap": 0.0, "burst": 0.0, "w1": 0.0, "w2": 0.0, "w3": 0.0,
             "think": 0.0, "answer": 0.0, "answer_flow": 0.0, "_one": 1.0}
    return {"format": "hs_parts2d_v1", "topic": "exam_ai_uplink_detect", "world": [1000.0, 1778.0],
            "housing_shape": "rounded_rect", "corner_r_frac": 0.10, "source": "tools/exam_canon.py",
            "license": {**LIC, "title": "Exam-hall hidden uplink and RF detector, abstract schematic",
                        "source": "assets/2d/exam_ai_uplink/parts.json"},
            "note": "Abstract news-level schematic, not a product and not a how-to: camera -> radio uplink -> AI -> answer "
                    "screen, and a handheld RF detector whose antenna catches the uplink burst (meter spikes, LED lights). "
                    "Housing = canonical rounded rect registered to the opening photo; no device models, concealment or wiring.",
            "vars": vars_, "parts": parts, "flows": flows}


def countermeasures():
    src = (236.0, 1245.0)
    parts = [
        {"id": "thermal_cam", "kind": "rect", "style": "metal", "z": 8, "box": [0, 0, 1, 1]},
        {"id": "thermal_screen", "kind": "rect", "style": "cavity", "z": 9, "dock": True, "box": [0.10, 0.10, 0.90, 0.90], "r": 8},
        {"id": "th_body", "kind": "path", "style": "fluid", "fluid": "vacuum", "z": 10, "dock": True,
         "path": P([(0.14, 0.875), (0.17, 0.60), (0.28, 0.48), (0.42, 0.45), (0.58, 0.45), (0.72, 0.48), (0.83, 0.60),
                    (0.86, 0.875)], True), "note": "thermal view of a back (cool = violet)"},
        {"id": "th_head", "kind": "circle", "style": "fluid", "fluid": "vacuum", "z": 10, "dock": True, "c": [0.51, 0.31], "r": 0.13},
        {"id": "th_spot", "kind": "circle", "style": "fluid", "fluid": "fuel", "z": 11, "dock": True, "c": [0.70, 0.575], "r": 0.10,
         "opacity": {"var": "heat", "lo": 0.12, "hi": 1.0}, "glow": True, "glow_gain": 2.6, "readout": True,
         "note": "warm patch on the outer cloth (var heat)"},
        {"id": "th_alert", "kind": "rect", "style": "key", "z": 11, "dock": True, "box": [0.15, 0.15, 0.36, 0.20], "r": 4,
         "opacity": {"var": "alert", "lo": 0.0, "hi": 1.0}, "glow_gain": 2.4, "readout": True, "note": "on-screen alert tag"},
        # cross-section of a jacket over a generic warm block (no placement guide)
        {"id": "skin", "kind": "rect", "style": "vessel", "z": 1, "box": [150, 1140, 190, 1350], "r": 8},
        {"id": "device_generic", "kind": "rect", "style": "key", "z": 3, "box": [194, 1205, 234, 1285], "r": 6,
         "note": "generic powered block (warm, transmits)"},
        {"id": "fabric", "kind": "rect", "style": "cut", "z": 2, "box": [238, 1130, 302, 1360], "r": 8},
        {"id": "heat_spot", "kind": "circle", "style": "fluid", "fluid": "fuel", "z": 4, "c": [302, 1245], "r": 24,
         "opacity": {"var": "heat2", "lo": 0.1, "hi": 1.0}, "glow": True, "glow_gain": 2.4,
         "note": "the block's heat reaches the outer cloth"},
    ] + handheld_detector("rf_", [670, 1110, 860, 1360], "rfm", "rfalert", "rx") + \
        waves("wave", src, 30, 640, -34, 30, ["w1", "w2", "w3"], z=5)
    flows = [
        {"id": "heat", "path": "M 234 1245 L 300 1245", "color": "fuel", "rate_var": "_one", "speed": 160, "spacing": 22,
         "size": 1.0, "streak": 2.0, "hide_below_var": "heat2"},
    ]
    vars_ = {"heat": 1.0, "alert": 0.0, "heat2": 0.0, "burst": 0.0, "w1": 0.0, "w2": 0.0, "w3": 0.0, "rfm": 0.0,
             "rfalert": 0.0, "rx": 0.0, "_one": 1.0}
    return {"format": "hs_parts2d_v1", "topic": "exam_countermeasures", "world": [1000.0, 1778.0],
            "housing_shape": "rounded_rect", "corner_r_frac": 0.09, "source": "tools/exam_canon.py",
            "license": {**LIC, "title": "Exam-hall countermeasures (thermal, RF), schematic",
                        "source": "assets/2d/exam_countermeasures/parts.json"},
            "note": "Schematic of two detection layers, not a concealment guide: a generic warm block shows as a heat patch "
                    "on the outer cloth (thermal camera), and its radio burst makes a handheld RF detector's meter spike. "
                    "Housing = canonical rounded rect registered to the opening photo.",
            "vars": vars_, "parts": parts, "flows": flows}


if __name__ == "__main__":
    for name, fn in (("exam_ai_uplink", uplink), ("exam_countermeasures", countermeasures)):
        p = ROOT / "hs_pipeline" / "templates" / f"{name}.canon.json"
        p.write_text(json.dumps(fn(), indent=1))
        print(p.relative_to(ROOT))
