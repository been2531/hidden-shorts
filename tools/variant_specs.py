"""Variant generator: one product model + its model-library entries -> N episode SPECS.

    python3 tools/variant_specs.py ebike_battery --n 5

Specs only: no renders, no uploads. Each spec picks a different focus part
group and story angle, and carries __SOURCED_FACT_REQUIRED__ placeholders that
must be replaced with sourced facts before it can become a storyboard
(tools/finish_episode.py refuses to render while any placeholder remains).
Every spec waits with status "awaiting_owner_pick".
Output: research/variants/<object>_<YYYYMMDD>.json
"""
from __future__ import annotations

import argparse
import json
import re
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OBJECTS = ROOT / "shotlib" / "objects"
LIBRARY_JS = ROOT / "shotlib" / "core" / "model_library.js"
OUT = ROOT / "research" / "variants"
FACT = "__SOURCED_FACT_REQUIRED__"

# story angle -> (hook pattern, beat skeleton). Text in <> is filled by the writer from sources.
ANGLES = {
    "how_it_works": ("What's inside {product}'s {focus}?",
                     ["hook: in-use action", "open: shell fades", "focus: {focus} isolate",
                      "mechanism: {focus} doing its job", "consequence", "loop: reassembled"]),
    "failure_mode": ("What happens when {product}'s {focus} fails?",
                     ["hook: in-use action", "open: shell fades", "focus: {focus} isolate",
                      "failure: what goes wrong (sourced)", "protection / prevention", "loop: reassembled"]),
    "by_the_numbers": ("One number explains {product}'s {focus}.",
                       ["hook: number on screen", "open: shell fades", "focus: {focus} isolate",
                        "scale: the number in context (sourced)", "why it matters", "loop: reassembled"]),
    "myth_check": ("Is this {product} myth about the {focus} true?",
                   ["hook: common claim", "open: shell fades", "focus: {focus} isolate",
                    "evidence (sourced)", "verdict", "loop: reassembled"]),
    "design_tradeoff": ("Why is {product}'s {focus} built like this?",
                        ["hook: in-use action", "open: shell fades", "focus: {focus} isolate",
                         "alternative design", "trade-off (sourced)", "loop: reassembled"]),
}

# part-name prefix -> (readable focus name, model-library category or None)
GROUPS = (
    (re.compile(r"^cell\d+$"), "cells", "cell"),
    (re.compile(r"^(pcm|bms|pcb)"), "protection board", "bms"),
    (re.compile(r"^strip\d*$"), "nickel strips", None),
    (re.compile(r"^(latch|rail|foot)"), "latch and rail", None),
    (re.compile(r"^(led|led_window)"), "charge LEDs", None),
    (re.compile(r"^contact\d*$"), "contacts", None),
    (re.compile(r"^(housing|handle|top_deck|shell|case)"), "housing", None),
)


def library_categories() -> dict:
    txt = LIBRARY_JS.read_text() if LIBRARY_JS.is_file() else ""
    out, cur = {}, None
    for line in txt.splitlines():
        m = re.match(r"\s{2}([a-z0-9_]+): \{", line)
        if m:
            cur = m.group(1)
        m = re.search(r"category:\s*'([a-z_]+)'", line)
        if m and cur:
            out[cur] = m.group(1)
    return out


def focus_groups(obj: dict) -> list[dict]:
    names = [p.get("name") for p in obj.get("parts") or [] if p.get("name")]
    groups = []
    for rx, label, cat in GROUPS:
        parts = [n for n in names if rx.match(n)]
        if parts:
            groups.append({"focus": label, "focus_parts": parts, "category": cat})
    return groups


def make_specs(obj_name: str, n: int = 5, product: str | None = None) -> dict:
    obj = json.loads((OBJECTS / f"{obj_name}.json").read_text())
    cats = library_categories()
    groups = focus_groups(obj)
    if not groups:
        raise SystemExit(f"{obj_name}: no focusable part groups")
    product = product or obj_name.replace("_", " ")
    angles = list(ANGLES)
    specs, used = [], set()
    k = 0
    # Walk focus x angle so consecutive specs differ in both.
    while len(specs) < n and k < len(groups) * len(angles):
        g = groups[k % len(groups)]
        a = angles[(k + k // len(groups)) % len(angles)]
        k += 1
        if (g["focus"], a) in used:
            continue
        used.add((g["focus"], a))
        hook, beats = ANGLES[a]
        lib = [lid for lid, c in cats.items() if g["category"] and c == g["category"]]
        idx = len(specs) + 1
        specs.append({
            "id": f"{obj_name}_v{idx:02d}_{re.sub(r'[^a-z0-9]+', '_', g['focus'].lower())}_{a}",
            "status": "awaiting_owner_pick",
            "render": False, "upload": False,
            "object": obj_name,
            "focus": g["focus"], "focus_parts": g["focus_parts"],
            "model_library": {"category": g["category"], "entries": lib},
            "story_angle": a,
            "hook_draft": hook.format(product=product, focus=g["focus"]),
            "beats": [
                {"label": b.split(":")[0], "plan": b.format(focus=g["focus"]),
                 "narration": f"{FACT}: <one sentence for '{b.format(focus=g['focus'])}' backed by a source>",
                 "source": f"{FACT}"}
                for b in beats
            ],
            "sources": [{"id": "SRC1", "url": FACT, "accessed": FACT,
                         "used_for": f"{FACT}: the claim behind the {a.replace('_', ' ')} beat"}],
            "fact_notes": [f"{FACT}: every spoken number/claim maps to a source id"],
            "checks_before_render": [
                "replace every __SOURCED_FACT_REQUIRED__",
                "focus part category matches the caption subject (model library)",
                "owner picked this topic",
            ],
        })
    return {"generated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "object": obj_name,
            "n": len(specs), "note": "Specs only. No renders or uploads until the owner picks one and facts are sourced.",
            "variants": specs}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("object", help="shotlib/objects/<name>.json")
    ap.add_argument("--n", type=int, default=5)
    ap.add_argument("--product", help="readable product name for hook drafts")
    ap.add_argument("--out", type=Path)
    a = ap.parse_args(argv)
    data = make_specs(a.object, a.n, a.product)
    dest = a.out or OUT / f"{a.object}_{time.strftime('%Y%m%d')}.json"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(data, indent=1, ensure_ascii=False))
    print(f"{data['n']} specs -> {dest}")
    for v in data["variants"]:
        print(f"  {v['id']}: {v['hook_draft']}")


if __name__ == "__main__":
    main()
