"""Storyboard / publish checks for the 2026-11-10 benchmark defaults.

  python3 tools/storyboard_check.py storyboards/hs_003_ballpoint_pen.json
  python3 tools/storyboard_check.py publish/hs_014.json

Fails if the first beat has no action tag. READY storyboards must include a
likeness checklist (reference images in the storyboard folder + checked=true).
Title, caption and hook-SFX rules are also applied. Does not call TTS.
"""
from __future__ import annotations

import json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT))
from titles import check_title, kind_from_meta  # noqa: E402
from amp.captions import authored_phrases, caption_quality_errors  # noqa: E402

ACTION_TAGS = {
    "click", "key_insert", "key_turn", "crack", "fold", "cutaway", "xray",
    "explode", "in_use", "press", "peel", "cut_face",
}
HOOK_SFX = ("click", "switch", "key", "crack", "fold", "hit", "press")


def _load(path: Path) -> dict:
    return json.loads(path.read_text())


def first_action(sb: dict) -> str | None:
    scenes = sb.get("scenes") or []
    if not scenes:
        return None
    s0 = scenes[0]
    for key in ("action", "hook"):
        v = s0.get(key) or (s0.get("visual") or {}).get(key)
        if v:
            return str(v).lower().strip()
    return None


def caption_chunks_ok(sb: dict):
    errors, warns = [], []
    style = sb.get("caption_style") or ""
    if style and style not in {"keyword_chunks", "keywords", "premium", "zack", "pen", "default"}:
        warns.append(f"unknown caption_style {style!r}")
    if style in {"premium", "default", ""}:
        warns.append("caption_style should be 'keyword_chunks' (2–5 words, lower third, no box/underline)")
    for i, sc in enumerate(sb.get("scenes") or []):
        phrases = authored_phrases(sc)
        cap = str(sc.get("caption") or "").strip()
        caps = sc.get("captions")
        seen = list(phrases)
        if cap and cap not in seen:
            seen.append(cap)
        if isinstance(caps, list):
            for c in caps:
                c = str(c).strip()
                if c and c not in seen:
                    seen.append(c)
        if not seen:
            continue
        for text in seen:
            errors.extend(caption_quality_errors(text, label=f"scene {i} caption"))
    return errors, warns


def hook_sfx_ok(sb: dict):
    errors, warns = [], []
    scenes = sb.get("scenes") or []
    if not scenes:
        return ["no scenes"], warns
    def gains(sc, pred):
        out = []
        for s in sc.get("sfx") or []:
            f = str(s.get("file") or "").lower()
            if pred(f):
                out.append(float(s.get("gain_db", 0)))
        return out
    hook = gains(scenes[0], lambda f: any(k in f for k in HOOK_SFX) or f.startswith("assets/sfx"))
    later = []
    for sc in scenes[1:]:
        later += gains(sc, lambda f: "whoosh" in f or "synth:whoosh" in f)
    if not hook:
        warns.append("first scene has no hook SFX (click/key/crack/fold)")
    elif later:
        if max(hook) <= max(later):  # dB: louder = less negative
            errors.append(
                f"hook SFX ({max(hook):+.1f} dB) should be louder than later whooshes ({max(later):+.1f} dB)"
            )
    return errors, warns


def last_line_loops(sb: dict):
    scenes = sb.get("scenes") or []
    if not scenes:
        return ["no scenes"], []
    last = (scenes[-1].get("narration") or "").strip()
    if not last:
        return ["last scene has empty narration"], []
    if last.endswith((".", "!", "…")):
        return ["last narration line is a finished sentence — leave it open so it loops into line 1"], []
    return [], []


def likeness_ok(sb: dict, path: Path):
    errors, warns = [], []
    status = sb.get("status") or ""
    ready = bool(re.match(r"^\s*READY\b", status, re.I))
    lik = sb.get("likeness") or {}
    refs = [Path(r) for r in (lik.get("references") or [])]
    folder = path.parent / path.stem
    if folder.is_dir():
        refs += [p for p in folder.iterdir() if p.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp"}]
    existing = []
    for r in refs:
        cand = r if r.is_absolute() else (ROOT / r)
        if not cand.exists():
            cand = path.parent / r
        if cand.exists():
            existing.append(cand)
    if ready:
        if not existing:
            errors.append("READY requires likeness reference images in the storyboard folder (or likeness.references)")
        if not lik.get("checked"):
            errors.append("READY requires likeness.checked = true (compare stills with those references)")
    elif not existing:
        warns.append("no likeness references yet — required before READY")
    return errors, warns


def first_comment_ok(doc):
    """Every publish JSON (and new storyboard) needs a question-style pinned comment."""
    text = (doc.get("firstComment") or "").strip()
    if not text:
        return ["missing firstComment (a question that invites a reply, posted and pinned after publish)"], []
    if "?" not in text:
        return ["firstComment must be a question (include '?')"], []
    low = text.lower()
    if any(bad in low for bad in ("subscribe", "like and", "comment below", "comment / like")):
        return ["firstComment should not ask for likes/subscribes/comments"], []
    return [], []


def ending_surprise(sb):
    """Last 2–3 s: leftover fact + a question, while the last line still loops into line 1."""
    scenes = sb.get("scenes") or []
    if not scenes:
        return ["no scenes"], []
    last = scenes[-1]
    narr = (last.get("narration") or "").strip()
    errors, warns = [], []
    # leftover fact: more than a short loop fragment
    if len(narr) < 40:
        errors.append("last scene needs a leftover fact in the last 2–3 s (more than the loop fragment)")
    q = last.get("ending_question") or last.get("question") or ""
    if isinstance(q, dict):
        q = q.get("text") or ""
    blob = " ".join([narr, str(q), str(sb.get("firstComment") or ""), str(last.get("ending") or "")])
    if "?" not in blob:
        errors.append("last 2–3 s need a question (? in last narration, ending_question, or firstComment)")
    return errors, warns



def check_storyboard(path: Path):
    sb = _load(path)
    errors, warns = [], []
    act = first_action(sb)
    if not act:
        errors.append("first beat has no action tag (click, key_insert, key_turn, crack, fold, cutaway, explode, …)")
    elif act not in ACTION_TAGS:
        errors.append(f"first-beat action {act!r} is not a known hook action")
    explode_at = sb.get("explode_starts_s")
    if explode_at is None:
        explode_at = (sb.get("scenes") or [{}])[0].get("explode_starts_s")
    if explode_at is not None and float(explode_at) > 1.5:
        errors.append(f"explode/x-ray starts at {explode_at}s (must start by 1.0–1.5 s)")
    title = sb.get("title") or ""
    kind = kind_from_meta(sb)
    te, tw = check_title(title, kind=kind, keywords=sb.get("title_keywords"))
    errors += [f"title: {e}" for e in te]
    warns += [f"title: {w}" for w in tw]
    ce, cw = caption_chunks_ok(sb)
    errors += ce; warns += cw
    se, sw = hook_sfx_ok(sb)
    errors += se; warns += sw
    le, lw = last_line_loops(sb)
    errors += le; warns += lw
    ke, kw = likeness_ok(sb, path)
    errors += ke; warns += kw
    fe, fw = first_comment_ok(sb)
    errors += fe; warns += fw
    ee, ew = ending_surprise(sb)
    errors += ee; warns += ew
    return errors, warns


def check_publish(path: Path):
    meta = _load(path)
    kind = kind_from_meta(meta)
    err, warn = check_title(meta.get("title") or "", kind=kind, keywords=meta.get("title_keywords"))
    fe, fw = first_comment_ok(meta)
    return err + fe, warn + fw


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv:
        print("usage: python3 tools/storyboard_check.py storyboards/<id>.json [publish/<id>.json]", file=sys.stderr)
        return 2
    failed = False
    for a in argv:
        path = Path(a)
        if not path.is_absolute():
            path = (ROOT / path) if (ROOT / path).exists() else path
        if "publish" in path.parts and path.suffix == ".json" and "scenes" not in json.loads(path.read_text()):
            err, warn = check_publish(path)
        else:
            err, warn = check_storyboard(path)
        status = "FAIL" if err else "PASS"
        if err:
            failed = True
        print(f"{path.name}: {status}")
        for e in err:
            print(f"  ERROR  {e}")
        for w in warn:
            print(f"  WARN   {w}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
