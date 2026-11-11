"""Automated video-review checklist written from frame metrics.

No paid API. The hook reads encoded-motion / post-render numbers and
writes a pass/fail checklist an editor can scan.
"""
from __future__ import annotations

from pathlib import Path


def _item(name, ok, detail=""):
    mark = "PASS" if ok else "FAIL"
    extra = f" — {detail}" if detail else ""
    return f"- [{mark}] {name}{extra}"


def checklist(metrics: dict) -> str:
    """Build a markdown checklist from prerender/postrender/qa metrics."""
    lines = ["# Video review checklist", ""]
    post = metrics.get("postrender") or {}
    pre = metrics.get("prerender") or {}
    encoded = (post.get("encoded_motion") or metrics.get("encoded_motion") or {})
    qa = metrics.get("qa") or {}
    checks = qa.get("checks") or {}

    lines.append(_item("Pre-render stills continuity", bool(pre.get("ok", True)),
                       "; ".join(pre.get("why") or [])[:200]))
    lines.append(_item("Encoded-frame drift ≤ 3%", not any("drifts" in w for w in encoded.get("why") or []),
                       "; ".join(w for w in encoded.get("why") or [] if "drift" in w)[:200]))
    lines.append(_item("Cut scale ≤ 1.5× inside an angle block",
                       not any("scale changes" in w for w in encoded.get("why") or []),
                       "; ".join(w for w in encoded.get("why") or [] if "scale" in w)[:200]))
    lines.append(_item("No clipping", not (post.get("clip") or []),
                       ", ".join(r.get("label", "") for r in (post.get("clip") or []))))
    lines.append(_item("Haze under 25%", not any("haze" in w for w in post.get("why") or []),
                       "; ".join(w for w in post.get("why") or [] if "haze" in w)[:200]))
    lines.append(_item("Layout unchanged inside hold shots",
                       not any("layout" in w for w in post.get("why") or []),
                       "; ".join(w for w in post.get("why") or [] if "layout" in w)[:200]))
    encoded_why = list(encoded.get("why") or []) + list(post.get("why") or [])
    lines.append(_item("Focus scale monotonic non-decreasing within a shot (1%)",
                       not any("scale decreases" in w for w in encoded_why),
                       "; ".join(w for w in encoded_why if "scale decreases" in w)[:200]))
    lines.append(_item("Focus fill ≥ 0.65 of the safe box",
                       not any("focus fill" in w for w in encoded_why),
                       "; ".join(w for w in encoded_why if "focus fill" in w)[:200]))
    lines.append(_item("Heat story intent (hot cell ≥60% emissive, neighbor warm tint)",
                       not any(("hot-cell emissive" in w or "warm tint" in w) for w in encoded_why),
                       "; ".join(w for w in encoded_why if "hot-cell emissive" in w or "warm tint" in w)[:200]))
    lines.append(_item("Focus contrast/saturation against cream",
                       not any("washed-out" in w for w in encoded_why),
                       "; ".join(w for w in encoded_why if "washed-out" in w)[:200]))
    lines.append(_item("Hook-to-next-shot scale, position, and grade",
                       not any("hook-to-next" in w for w in encoded_why),
                       "; ".join(w for w in encoded_why if "hook-to-next" in w)[:200]))
    lines.append(_item("Hook realism: lighting, specular, contact shadow, seamless backdrop",
                       not any(("hook realism" in w or "hook background" in w) for w in encoded_why),
                       "; ".join(w for w in encoded_why if "hook realism" in w or "hook background" in w)[:200]))
    lines.append(_item("In-plane rotation / orbit ≤ 1° within a shot",
                       not any("in-plane rotation" in w for w in encoded_why),
                       "; ".join(w for w in encoded_why if "in-plane" in w)[:200]))
    lines.append(_item("Product stays above the caption band (y 1282)",
                       not any("caption" in w for w in encoded_why),
                       "; ".join(w for w in encoded_why if "caption" in w)[:200]))
    lines.append(_item("Isolate focus has top contrast and largest unoccluded area",
                       not any(("unoccluded" in w or "focus contrast" in w or "readable solid" in w) for w in encoded_why),
                       "; ".join(w for w in encoded_why if "unoccluded" in w or "focus contrast" in w or "readable solid" in w)[:200]))
    lines.append(_item("Camera path / one excursion", bool(checks.get("camera_path_ok", True)),
                       "; ".join((qa.get("camera") or {}).get("why") or [])[:200]))
    lines.append(_item("Story: assembled hook, explode, reassembled end",
                       bool(checks.get("story_hook_assembled", True)
                            and checks.get("story_has_explode", True)
                            and checks.get("story_end_reassembled", True))))
    lines.append("")
    lines.append(f"Overall: {'PASS' if post.get('ok', checks.get('encoded_motion_ok', qa.get('pass'))) else 'FAIL'}")
    if metrics.get("publish_status"):
        lines.append(f"Publish status: {metrics['publish_status']}")
    if encoded.get("strip"):
        lines.append(f"Scrub strip: {encoded['strip']}")
    lines.append("")
    return "\n".join(lines)


def write_review(metrics: dict, out_path) -> str:
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    text = checklist(metrics)
    out_path.write_text(text)
    return str(out_path)
