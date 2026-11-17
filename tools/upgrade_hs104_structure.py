#!/usr/bin/env python3
"""hs_104 cutaway structure pass (review_1117d).

The heat beat framed three grey rectangles and a dot: no cloth layers, nothing
inside the powered block, no inner structure in the RF detector - so a viewer
learned nothing and the old gates still passed.  This turns the schematic
blocks into a real cross-section:

  skin   | epidermis + tissue lines
  block  | opened case: PCB, chip, antenna trace, battery cell
  cloth  | lining / padding / outer shell + weave, with the heat path through
  RF     | opened detector: PCB, battery, chip, coil, speaker grille, screws
  camera | screws, speaker grille, status LED on the housing

and gives the camera / cloth stack / RF detector their own opacity groups so
the beat's subject is the only mechanism in frame.  Idempotent: parts whose id
starts with ``x4_`` are replaced on every run.
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
P = ROOT / "assets/2d/exam_countermeasures/parts.json"


def rect(i, box, style, z, r=0.0, **kw):
    d = {"id": i, "kind": "rect", "style": style, "z": z, "box": box, "r": r}
    d.update(kw)
    return d


def circ(i, c, r_, style, z, **kw):
    d = {"id": i, "kind": "circle", "style": style, "z": z, "c": c, "r": r_}
    d.update(kw)
    return d


def line(i, path, z, w=2.0, color="air", **kw):
    d = {"id": i, "kind": "path", "style": "line", "z": z, "path": path, "stroke": {"w": w, "color": color}}
    d.update(kw)
    return d


HEAT_LINES = [
    "M 230 1236 Q 262 1222 286 1240 Q 304 1252 316 1244",
    "M 230 1252 Q 264 1246 288 1258 Q 306 1266 316 1258",
    "M 230 1268 Q 262 1278 286 1266 Q 304 1256 316 1264",
]


def parts():
    out = []
    # bright bezel around the screen, bridging the dark body and the dark screen
    out += [
        {"id": "x4_cam_bezel", "kind": "rect", "style": "line", "z": 8.6, "box": [314, 575, 618, 1079], "r": 10,
         "stroke": {"w": 3.5, "color": "line"}},
    ]
    # ---- thermal viewfinder: corner brackets, reticle, scale ------------
    out += [
        line("x4_view_tl", "M 332 596 L 332 620 M 332 596 L 356 596", 11.3, 2.2, "air"),
        line("x4_view_tr", "M 600 596 L 600 620 M 600 596 L 576 596", 11.3, 2.2, "air"),
        line("x4_view_bl", "M 332 1058 L 332 1034 M 332 1058 L 356 1058", 11.3, 2.2, "air"),
        line("x4_view_br", "M 600 1058 L 600 1034 M 600 1058 L 576 1058", 11.3, 2.2, "air"),
        line("x4_reticle_h", "M 512 873 L 566 873", 11.3, 1.6, "air"),
        line("x4_reticle_v", "M 539 846 L 539 900", 11.3, 1.6, "air"),
        line("x4_scale", "M 594 640 L 594 1010", 11.3, 1.6, "air"),
        line("x4_scale_t", "M 588 680 L 594 680 M 588 760 L 594 760 M 588 840 L 594 840 M 588 920 L 594 920", 11.3, 1.6, "air"),
    ]
    # ---- camera housing detail (frame around the screen) -----------------
    out += [
        circ("x4_cam_screw1", [294, 530], 2.6, "metal", 11.2),
        circ("x4_cam_screw2", [638, 530], 2.6, "metal", 11.2),
        circ("x4_cam_screw3", [294, 1124], 2.6, "metal", 11.2),
        circ("x4_cam_led", [628, 1118], 3.4, "fluid", 11.2, fluid="air"),
        line("x4_cam_grille", "M 606 540 L 606 566", 11.2, 2.0),
        line("x4_cam_grille2", "M 618 540 L 618 566", 11.2, 2.0),
        line("x4_cam_grille3", "M 630 540 L 630 566", 11.2, 2.0),
    ]
    # neck between the thermal head and torso (the view is a person from behind)
    out += [rect("x4_neck", [446, 748, 496, 806], "fluid", 10.05, 4, fluid="vacuum")]
    # ---- body side: skin with an epidermis and tissue -------------------
    out += [
        rect("x4_skin_epi", [178, 1130, 190, 1360], "cut", 1.2, 3),
        line("x4_skin_t1", "M 148 1164 Q 158 1176 149 1188 Q 140 1200 150 1212", 1.3, 1.5, "line"),
        line("x4_skin_t2", "M 158 1214 Q 168 1226 159 1238 Q 150 1250 160 1262", 1.3, 1.5, "line"),
        line("x4_skin_t3", "M 148 1292 Q 158 1304 149 1316 Q 140 1328 150 1340", 1.3, 1.5, "line"),
    ]
    # ---- the powered block, opened: board, chip, antenna, cell ----------
    out += [
        rect("x4_dev_pcb", [199, 1204, 239, 1218], "cut", 3.1, 1.5),
        rect("x4_dev_chip", [203, 1206, 215, 1216], "rubber", 3.2, 1),
        rect("x4_dev_chip2", [220, 1207, 228, 1215], "rubber", 3.2, 1),
        line("x4_dev_ant", "M 231 1211 L 234 1206 L 237 1211 L 240 1206", 3.3, 1.6, "air"),
        rect("x4_dev_batt", [199, 1244, 239, 1286], "metal", 3.1, 4),
        line("x4_dev_batt_tab", "M 205 1244 L 205 1250 M 233 1244 L 233 1250", 3.2, 1.6),
        line("x4_dev_trace", "M 205 1222 L 205 1242 M 212 1222 L 212 1242 M 227 1222 L 227 1242", 3.2, 1.4),
        rect("x4_dev_hot", [204, 1262, 234, 1278], "fluid", 3.2, 3, fluid="fuel", glow=True, glow_gain=1.3),
    ]
    # ---- cloth: lining / padding / outer shell + weave ------------------
    out += [
        rect("x4_cloth_lining", [248, 1120, 256, 1370], "vessel", 2.05, 2),
        rect("x4_cloth_pad", [256, 1128, 306, 1362], "cut", 2.1, 2),
        rect("x4_cloth_outer", [306, 1120, 318, 1370], "vessel", 2.2, 2),
    ]
    k = 0
    for y in range(1146, 1360, 22):          # short diagonal fibres: texture, not graphic
        for x in (260, 276, 292):
            out.append(line(f"x4_weave{k}", f"M {x} {y} L {x + 9} {y + 6}", 2.3, 1.1, "line"))
            k += 1
    for k, y in enumerate((1150, 1210, 1270, 1330)):
        out.append(line(f"x4_seam{k}", f"M 306 {y} L 318 {y + 6}", 2.35, 1.4, "line"))
    # heat path: block -> surface
    for k, d in enumerate(HEAT_LINES):
        out.append(line(f"x4_heat{k}", d, 3.9, 2.2, "fuel", opacity={"var": "heat2", "lo": 0.0, "hi": 1.0}, glow=True,
                        glow_gain=1.2))
    # ---- RF detector internals ------------------------------------------
    out += [
        rect("x4_rf_pcb", [406, 1388, 554, 1444], "cut", 8.05, 3),
        rect("x4_rf_batt", [410, 1392, 468, 1440], "metal", 8.1, 4),
        line("x4_rf_batt_tab", "M 416 1392 L 416 1398 M 462 1392 L 462 1398", 8.15, 1.6),
        rect("x4_rf_chip", [476, 1396, 506, 1420], "rubber", 8.2, 2),
        rect("x4_rf_chip2", [510, 1396, 524, 1410], "rubber", 8.2, 1.5),
        line("x4_rf_coil", "M 480 1432 L 488 1426 L 496 1432 L 504 1426 L 512 1432", 8.25, 1.6, "air"),
        line("x4_rf_grille", "M 512 1418 L 546 1418 M 512 1426 L 546 1426 M 512 1434 L 546 1434", 8.3, 1.8),
        circ("x4_rf_screw1", [405, 1386], 2.2, "metal", 8.4),
        circ("x4_rf_screw2", [555, 1446], 2.2, "metal", 8.4),
    ]
    return out


GROUPS = {
    # prefix rules: every part added by this pass inherits its beat group by id
    "cam": ["thermal_cam", "thermal_screen", "th_body", "th_head", "th_spot", "th_alert", "x4_neck"],
    "cut": ["skin", "device_generic", "fabric", "heat_spot"],
    "rfd": ["rf_detector", "rf_screen", "rf_meter", "rf_alert", "rf_btn1", "rf_btn2", "rf_antenna", "rf_ant_tip",
            "rf_rx", "wave1", "wave2", "wave3"],
}
PREFIX = (("x4_cam", "cam"), ("x4_skin", "cut"), ("x4_dev", "cut"), ("x4_cloth", "cut"), ("x4_weave", "cut"),
          ("x4_seam", "cut"), ("x4_heat", "cut"), ("x4_rf", "rfd"))


def group_of(pid: str):
    for pre, g in PREFIX:
        if pid.startswith(pre):
            return g
    return None


DEFAULT = {"cam": 1.0, "cut": 0.0, "rfd": 0.0}


def main():
    d = json.loads(P.read_text())
    d["parts"] = [p for p in d["parts"] if not p["id"].startswith("x4_")]
    # the cloth block is the cross-section outline (line style draws no fill),
    # the block is a dark opened case so its internals read
    for p in d["parts"]:
        if p["id"] == "fabric":
            p["style"] = "line"
            p["box"] = [248, 1120, 318, 1370]
            p["r"] = 0
        if p["id"] == "thermal_cam":
            # the photo's camera is a dark rubberised body with a bright bezel;
            # a light grey slab read as "a phone" next to it
            p["style"] = "rubber"
        if p["id"] == "thermal_screen":
            pass
        if p["id"] == "device_generic":
            p["style"] = "cavity"
            p["box"] = [194, 1200, 244, 1290]
            p["r"] = 4
            p["note"] = "generic powered block, opened: board + cell + antenna (never a brand, never a hide point)"
    d["parts"] += parts()
    gop = {pid: g for g, ids in GROUPS.items() for pid in ids}
    for p in d["parts"]:
        g = gop.get(p["id"]) or group_of(p["id"])
        if g:
            p["vis"] = {"var": g, "lo": 0.0, "hi": 1.0}
    d["vars"] = {**d.get("vars", {}), **DEFAULT}
    d["note"] = (d.get("note", "") + " | review_1117d: cutaway structure (cloth layers, opened block, opened RF "
                 "detector, camera hardware) + per-beat opacity groups cam/cut/rfd.").strip(" |")
    P.write_text(json.dumps(d, indent=1, ensure_ascii=False))
    print("parts:", len(d["parts"]), "->", P)


if __name__ == "__main__":
    main()
