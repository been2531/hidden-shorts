"""Hidden Systems title rules (benchmark 2026-11-10).

Everyday: 'How [Thing] Works 🤔' or 'What's Inside A [Thing]? 🤔', about 40 characters.
News: keyword first, then one question, then 🤔.
Always keyword-first and ending in 🤔. Do not add extra clauses.
"""
from __future__ import annotations

import re

EMOJI = "🤔"
EVERYDAY_HOW = re.compile(r"^How .+ Works$")
EVERYDAY_INSIDE = re.compile(r"^What's Inside A .+\?$")


def kind_from_meta(meta: dict | None) -> str:
    meta = meta or {}
    if meta.get("title_kind") in {"everyday", "news"}:
        return meta["title_kind"]
    pl = meta.get("playlist") or meta.get("playlists") or []
    if isinstance(pl, str):
        pl = [pl]
    names = [str(x).lower() for x in pl]
    if any("news" in n for n in names):
        return "news"
    if any("everyday" in n for n in names):
        return "everyday"
    return "everyday"


def check_title(title: str, kind: str = "everyday", keywords=None):
    """Return (errors, warnings)."""
    errors, warns = [], []
    title = title or ""
    if not title.strip():
        return ["title empty"], warns
    if not title.endswith(EMOJI):
        errors.append("title must end with 🤔")
    core = title[: -len(EMOJI)].rstrip() if title.endswith(EMOJI) else title.rstrip()
    n = len(title)
    kind = (kind or "everyday").lower()
    if kind == "everyday":
        if not (EVERYDAY_HOW.match(core) or EVERYDAY_INSIDE.match(core)):
            errors.append(
                "everyday title must be 'How [Thing] Works 🤔' or \"What's Inside A [Thing]? 🤔\""
            )
        if n > 44:
            errors.append(f"everyday title {n} chars (keep ~40)")
        elif n > 40:
            warns.append(f"everyday title {n} chars (target ~40)")
    else:
        if core.count("?") > 1:
            errors.append("news title should ask one question, not several")
        if n > 60:
            warns.append(f"news title {n} chars > 60; keep the keyword and one short question")
        # keyword first
        kws = [k for k in (keywords or []) if k]
        if kws:
            first = kws[0]
            p = title.lower().find(first.lower())
            if p < 0 or p + len(first) > 30:
                warns.append(f"title keyword {first!r} should sit in the first 30 characters")
    return errors, warns
