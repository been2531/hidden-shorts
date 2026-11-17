#!/usr/bin/env python3
"""hs_103 cutaway structure pass (review_1117e).

Two root causes of "every gate green, 3/10 on screen":

1. the three chain nodes were a grey disc, a grey disc and a hatched square -
   nothing said what they are;
2. the detector stayed visible in every beat, so each shot framed the whole
   chain and no part ever got bigger than ~150 px.

This turns the chain into ONE vertical cutaway column under the detector's
left side (camera -> AI -> answer screen), so the camera can cut to a real
close-up of each link while the detector group is hidden:

  camera  | module board: lens barrel (3 machined rings), glass, iris, screws,
            chips + traces, ribbon, status LED, a cut window on the sensor
  AI      | compute module: opened case, board, SoC package with pin rows, a
            glowing die, RAM, heatsink fins, power header, status LED
  screen  | tablet cut open: answer panel (card + lines + check) on the left,
            board / chips / battery / screws on the opened right side

Ids of the existing nodes are kept (they are frame / chain / ping targets).
Internals are prefixed ``x3_`` and rebuilt on every run (idempotent).
"""
from __future__ import annotations

import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
P = ROOT / "assets/2d/exam_ai_uplink/parts.json"

CAM_C = (170.0, 1130.0)
AI_C = (330.0, 1290.0)
SCR_C = (500.0, 1450.0)


def rect(i, box, style, z, r=0.0, **kw):
    d = {"id": i, "kind": "rect", "style": style, "z": z, "box": box, "r": r}
    d.update(kw)
    return d


def circ(i, c, r_, style, z, **kw):
    d = {"id": i, "kind": "circle", "style": style, "z": z, "c": c, "r": r_}
    d.update(kw)
    return d


def line(i, path, z, w=2.0, color="line", **kw):
    d = {"id": i, "kind": "path", "style": "line", "z": z, "path": path, "stroke": {"w": w, "color": color}}
    d.update(kw)
    return d


def chip(i, box, z, r=3.0, style="rubber"):
    """A small IC. No "stroke": in flat2d.render a stroked part draws outline
    only. r>=3 keeps the box out of the formula's "plain rectangle" class."""
    return rect(i, box, style, z, r)


def arc(cx, cy, r, a0, a1, n=22):
    """SVG path for an arc in world units (y down, degrees clockwise)."""
    pts = [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * k / (n - 1))),
            cy + r * math.sin(math.radians(a0 + (a1 - a0) * k / (n - 1)))) for k in range(n)]
    return "M " + " L ".join(f"{x:.1f} {y:.1f}" for x, y in pts)


# ---------------------------------------------------------------- camera
def camera_parts():
    cx, cy = CAM_C
    return [
        # module board (the housing the frame / chain / ping target points at)
        rect("camera_node", [108, 1068, 232, 1192], "rubber", 5.0, 12),
        # lens barrel: three machined rings + glass + iris
        circ("x3_cam_barrel", [cx, cy - 4], 46, "metal", 5.6),
        circ("x3_cam_groove", [cx, cy - 4], 40, "line", 5.65),
        circ("x3_cam_glass", [cx, cy - 4], 32, "metal", 5.7),
        circ("x3_cam_glass2", [cx, cy - 4], 27, "cavity", 5.75),
        circ("x3_cam_iris", [cx, cy - 4], 8, "cavity", 7.25),
        circ("x3_cam_screw1", [116.5, 1076.5], 3.2, "metal", 5.5),
        circ("x3_cam_screw2", [223.5, 1076.5], 3.2, "metal", 5.5),
        circ("x3_cam_screw3", [116.5, 1183.5], 3.2, "metal", 5.5),
        circ("x3_cam_screw4", [223.5, 1183.5], 3.2, "metal", 5.5),
        chip("x3_cam_ic1", [126, 1075, 152, 1091], 5.3),
        chip("x3_cam_ic2", [196, 1075, 222, 1089], 5.3),
        line("x3_cam_trace1", "M 152 1083 L 170 1083 L 176 1090", 5.35, 1.3),
        line("x3_cam_trace2", "M 126 1091 L 126 1098 L 134 1106", 5.35, 1.3),
        line("x3_cam_trace3", "M 222 1089 L 222 1096 L 212 1104", 5.35, 1.3),
        circ("x3_cam_led", [196, 1180], 3.6, "fluid", 5.45, fluid="air", glow=True, glow_gain=1.2),
        # cut window onto the image sensor, lower-left (outside the barrel)
        rect("x3_cam_window", [110, 1136, 140, 1170], "cavity", 5.15, 3),
        rect("x3_cam_die", [116, 1143, 134, 1163], "metal", 5.2, 2),
        line("x3_cam_pads", "M 119 1147 L 131 1147 M 119 1153 L 131 1153 M 119 1159 L 131 1159", 5.25, 1.1, "air"),
        line("x3_cam_ribbon", "M 140 1164 L 152 1174 L 152 1188", 5.28, 2.4),
    ]


# -------------------------------------------------------------------- AI
def ai_parts():
    """AI compute module.  Authored around AI_C so the chain can be re-placed
    by moving one constant (the camera sits up-left of it, the screen down-right)."""
    ax, ay = AI_C
    x0, y0 = ax - 72, ay - 72          # module box, 144 x 144
    x1, y1 = ax + 72, ay + 72
    px0, py0, px1, py1 = x0 + 8, y0 + 9, x1 - 8, y1 - 9      # inner board

    def R(dx0, dy0, dx1, dy1):
        return [x0 + dx0, y0 + dy0, x0 + dx1, y0 + dy1]

    def P(dx, dy):
        return [x0 + dx, y0 + dy]

    return [
        rect("ai_node", [x0, y0, x1, y1], "cut", 5.0, 14),
        rect("x3_ai_pcb", [px0, py0, px1, py1], "cavity", 5.1, 4),
        chip("x3_ai_ram1", R(12, 40, 42, 66), 5.2),
        chip("x3_ai_ram2", R(102, 40, 132, 66), 5.2),
        chip("x3_ai_ram3", R(12, 78, 42, 102), 5.2),
        {"id": "x3_ai_pkg", "kind": "path", "style": "metal", "z": 5.4,
         "path": (f"M {ax - 29} {ay - 34} L {ax + 29} {ay - 34} Q {ax + 34} {ay - 34} {ax + 34} {ay - 29} "
                  f"L {ax + 34} {ay + 29} Q {ax + 34} {ay + 34} {ax + 29} {ay + 34} "
                  f"L {ax - 29} {ay + 34} Q {ax - 34} {ay + 34} {ax - 34} {ay + 29} "
                  f"L {ax - 34} {ay - 29} Q {ax - 34} {ay - 34} {ax - 29} {ay - 34} Z")},
        line("x3_ai_pins_l", " ".join(f"M {ax - 40} {ay + dy} L {ax - 34} {ay + dy}"
                                      for dy in (-26, -14, -2, 10, 22)), 5.3, 1.6),
        line("x3_ai_pins_r", " ".join(f"M {ax + 34} {ay + dy} L {ax + 40} {ay + dy}"
                                      for dy in (-26, -14, -2, 10, 22)), 5.3, 1.6),
        line("x3_ai_pins_t", " ".join(f"M {ax + dx} {ay - 40} L {ax + dx} {ay - 34}"
                                      for dx in (-24, -12, 0, 12, 24)), 5.3, 1.6),
        line("x3_ai_pins_b", " ".join(f"M {ax + dx} {ay + 34} L {ax + dx} {ay + 40}"
                                      for dx in (-24, -12, 0, 12, 24)), 5.3, 1.6),
        rect("x3_ai_fin1", R(48, 14, 56, 34), "metal", 5.5, 1),
        rect("x3_ai_fin2", R(61, 14, 69, 34), "metal", 5.5, 1),
        rect("x3_ai_fin3", R(74, 14, 82, 34), "metal", 5.5, 1),
        rect("x3_ai_fin4", R(87, 14, 95, 34), "metal", 5.5, 1),
        rect("x3_ai_power", R(100, 78, 124, 96), "metal", 5.55, 2),
        circ("x3_ai_screw1", [x0 + 6.5, y0 + 6.5], 3.0, "metal", 5.6),
        circ("x3_ai_screw2", [x1 - 6.5, y0 + 6.5], 3.0, "metal", 5.6),
        circ("x3_ai_screw3", [x0 + 6.5, y1 - 6.5], 3.0, "metal", 5.6),
        circ("x3_ai_screw4", [x1 - 6.5, y1 - 6.5], 3.0, "metal", 5.6),
        line("x3_ai_bus", " ".join(f"M {x0 + 14} {y0 + 46 + k * 8} L {x0 + 30} {y0 + 46 + k * 8}" for k in range(3))
             + f" M {x1 - 28} {y0 + 46} L {x1 - 12} {y0 + 46}", 5.25, 1.2),
        rect("x3_ai_die", [ax - 22, ay - 22, ax + 22, ay + 22], "cavity", 7.0, 3),
        circ("x3_ai_status", [x1 - 24, y0 + 12], 3.0, "fluid", 5.45, fluid="air", glow=True, glow_gain=1.1),
    ]


# ---------------------------------------------------------------- screen
def screen_parts():
    sx, sy = SCR_C
    x0, y0 = sx - 80, sy - 70          # 160 x 140
    x1, y1 = sx + 80, sy + 70
    return [
        rect("screen_node", [x0, y0, x1, y1], "cut", 5.0, 12),
        # answer panel (left) + opened right side
        rect("x3_scr_panel", [x0 + 8, y0 + 8, x0 + 112, y0 + 132], "cavity", 5.5, 5),
        rect("x3_scr_pcb", [x0 + 116, y0 + 10, x1 - 8, y0 + 132], "cavity", 5.2, 3),
        chip("x3_scr_chip1", [x0 + 121, y0 + 16, x0 + 147, y0 + 36], 5.3),
        chip("x3_scr_chip2", [x0 + 121, y0 + 42, x0 + 139, y0 + 58], 5.3),
        rect("x3_scr_batt", [x0 + 120, y0 + 72, x0 + 148, y0 + 126], "metal", 5.3, 3),
        line("x3_scr_batt_tab", f"M {x0 + 124} {y0 + 72} L {x0 + 124} {y0 + 78} "
                               f"M {x0 + 144} {y0 + 72} L {x0 + 144} {y0 + 78}", 5.35, 1.4),
        {"id": "x3_scr_card", "kind": "path", "style": "vessel", "z": 6.2,
         "path": (f"M {x0 + 28} {y0 + 30} L {x0 + 94} {y0 + 30} Q {x0 + 102} {y0 + 30} {x0 + 102} {y0 + 38} "
                  f"L {x0 + 102} {y0 + 102} Q {x0 + 102} {y0 + 110} {x0 + 94} {y0 + 110} "
                  f"L {x0 + 28} {y0 + 110} Q {x0 + 20} {y0 + 110} {x0 + 20} {y0 + 102} "
                  f"L {x0 + 20} {y0 + 38} Q {x0 + 20} {y0 + 30} {x0 + 28} {y0 + 30} Z")},
        line("x3_scr_l1", f"M {x0 + 28} {y0 + 48} L {x0 + 94} {y0 + 48} "
                          f"M {x0 + 28} {y0 + 62} L {x0 + 94} {y0 + 62} "
                          f"M {x0 + 28} {y0 + 76} L {x0 + 76} {y0 + 76}", 6.3, 2.4),
        line("x3_scr_check", f"M {x0 + 56} {y0 + 92} L {x0 + 66} {y0 + 102} L {x0 + 86} {y0 + 80}", 6.35, 2.8, "fuel", glow=True, glow_gain=1.2),
        circ("x3_scr_cam", [sx + 2, y0 + 3.5], 3.2, "cavity", 5.6),
        line("x3_scr_spk", f"M {x0 + 22} {y0 + 3.5} L {x0 + 38} {y0 + 3.5} "
                           f"M {x0 + 46} {y0 + 3.5} L {x0 + 62} {y0 + 3.5}", 5.6, 1.6),
        line("x3_scr_status", f"M {x0 + 118} {y0 + 18} L {x0 + 130} {y0 + 18} "
                              f"M {x0 + 134} {y0 + 18} L {x0 + 140} {y0 + 18}", 5.6, 2.0),
        circ("x3_scr_screw1", [x0 + 5.5, y0 + 5.5], 2.4, "metal", 5.65),
        circ("x3_scr_screw2", [x1 - 5.5, y0 + 5.5], 2.4, "metal", 5.65),
    ]


def wave_parts():
    """Three wave fronts leaving the detector's antenna in the payoff (the
    moment the burst is caught), fanning UP into the empty sky above the
    device: 28 -> 230 world units of radius.  In the camera beat the burst is
    the uplink particle flow, so these are hidden there (var ``wv``)."""
    cx, cy = 623.0, 484.0
    out = []
    for k, (i, a0, a1) in enumerate((("wave1", -140, -40), ("wave2", -132, -48), ("wave3", -124, -56))):
        out.append({"id": i, "kind": "path", "style": "line", "z": 6,
                    "path": arc(cx, cy, 28, a0, a1),
                    "morph": {"var": f"w{k + 1}", "path": arc(cx, cy, 230, a0, a1)},
                    "stroke": {"w": 12.0, "color": "air"},
                    "glow": True, "glow_gain": 1.0,
                    "opacity": {"var": "wv", "lo": 0.0, "hi": 1.0},
                    "note": "radio wave front leaving the uplink antenna"})
    return out


GROUPS = {
    "d": ["detector", "detector_face", "btn1", "btn2", "btn3", "btn4", "btn5", "meter", "alert",
          "antenna", "ant_tip", "rx", "wave1", "wave2", "wave3"],
    "c": ["camera_node", "cam_flash", "camera_lens", "cam_antenna", "cam_ant_tip"],
    "a": ["ai_node", "ai_glow", "ai_core"],
    "s": ["screen_node", "screen_glow"],
}
PREFIX = (("x3_cam", "c"), ("x3_ai", "a"), ("x3_scr", "s"))
DROP = ("ai_antenna", "ai_ant_tip")          # the AI receives through the link now, not a stub
DEFAULT = {"d": 1.0, "c": 1.0, "a": 0.0, "s": 0.0, "wv": 0.0}


def group_of(pid: str):
    for pre, g in PREFIX:
        if pid.startswith(pre):
            return g
    return None


def main():
    d = json.loads(P.read_text())
    d["parts"] = [p for p in d["parts"] if not p["id"].startswith("x3_") and p["id"] not in DROP]
    new = {p["id"]: p for p in camera_parts() + ai_parts() + screen_parts() + wave_parts()}
    for p in d["parts"]:
        pid = p["id"]
        if pid == "camera_node":
            p["note"] = "micro camera module: board + lens barrel cutaway (was an abstract grey disc)"
        elif pid == "ai_node":
            p["note"] = "edge AI compute module: opened case, SoC package + glowing die (was an abstract grey disc)"
        elif pid == "screen_node":
            p["note"] = "answer tablet cut open: panel + card on the left, board/battery on the right"
        elif pid == "camera_lens":
            p["r"] = 22
            p["c"] = [CAM_C[0], CAM_C[1] - 4]
        elif pid == "cam_flash":
            p["r"] = 50
            p["c"] = [CAM_C[0], CAM_C[1] - 4]
        elif pid == "cam_antenna":
            p["box"] = [220, 1040, 232, 1100]
        elif pid == "cam_ant_tip":
            p["c"] = [226.0, 1032.0]
            p["r"] = 10
        elif pid == "ai_core":
            p.update({"kind": "rect", "box": [AI_C[0] - 22, AI_C[1] - 22, AI_C[0] + 22, AI_C[1] + 22], "r": 3})
            p.pop("c", None)
            p.pop("r_", None)
            p["opacity"] = {"var": "think", "lo": 0.0, "hi": 1.0}
        elif pid == "ai_glow":
            p["r"] = 62
            p["c"] = [AI_C[0], AI_C[1]]
            p["opacity"] = {"var": "think", "lo": 0.0, "hi": 0.3}
        elif pid == "screen_glow":
            p["box"] = [SCR_C[0] - 68, SCR_C[1] - 58, SCR_C[0] + 28, SCR_C[1] + 58]
            p["r"] = 3
    # node / wave geometry comes from the new definitions
    d["parts"] = [p for p in d["parts"] if p["id"] not in new] + list(new.values())
    gop = {pid: g for g, ids in GROUPS.items() for pid in ids}
    for p in d["parts"]:
        g = gop.get(p["id"]) or group_of(p["id"])
        if g:
            p["vis"] = {"var": g, "lo": 0.0, "hi": 1.0}
    d["vars"] = {k: v for k, v in d.get("vars", {}).items() if k not in DROP}
    d["vars"] = {**d["vars"], **DEFAULT, "bpath": 0.0}
    d["flows"] = [
        {"id": "uplink", "path": "M 232 1136 L 300 1250", "color": "air", "rate_var": "_one",
         "speed": 420, "spacing": 26, "size": 1.0, "streak": 2.4, "vis_var": "uplink_v"},
        {"id": "downlink", "path": "M 398 1354 L 428 1442", "color": "fuel", "rate_var": "_one",
         "speed": 420, "spacing": 26, "size": 1.0, "streak": 2.4, "vis_var": "uplink_v",
         "hide_below_var": "answer_flow"},
        {"id": "rx_flow", "path": "M 624 626 L 624 500", "color": "air", "rate_var": "_one",
         "speed": 260, "spacing": 22, "size": 1.1, "streak": 2.0, "vis_var": "rx"},
    ]
    d["note"] = (d.get("note", "").rstrip(" .")
                 + " | review_1117e: the chain is one vertical cutaway column under the detector's left side "
                   "(camera module -> AI module -> answer tablet), per-beat groups d/c/a/s, wave fronts fan "
                   "down toward the AI away from the detector body.").strip(" |")
    P.write_text(json.dumps(d, indent=1, ensure_ascii=False))
    print("parts:", len(d["parts"]), "->", P)


if __name__ == "__main__":
    main()
