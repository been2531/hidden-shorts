"""1. topic + story: episodes/<ep>.json (topic) -> stories/<ep>.json with sourced facts.

Writing the story (beats, claims, sources) is authoring work: when the story
is missing the module writes runs/<ep>/story_request.json and pauses with one
wake (needs AI). When it exists it is validated mechanically: every claim
cites a source key, every source has a public no-key URL and a quote-able
cite, no fact placeholders, the principle and its chain are present."""
from __future__ import annotations

import json
from pathlib import Path

from ..common import DONE, FAILED, PAUSED, ROOT, Module, rel, run_dir

PLACEHOLDER = "__SOURCED_FACT_REQUIRED__"


def validate_story(st: dict) -> list[str]:
    why = []
    src = st.get("sources") or {}
    if not src:
        why.append("story has no sources")
    for k, s in src.items():
        if not (isinstance(s, dict) and str(s.get("url", "")).startswith("http") and s.get("cite")):
            why.append(f"source {k}: needs cite + public url")
    claims = st.get("claims") or []
    if not claims:
        why.append("story has no claims (facts)")
    for i, c in enumerate(claims):
        if c.get("source") not in src:
            why.append(f"claim {i} cites unknown source {c.get('source')!r}")
        if not c.get("quote"):
            why.append(f"claim {i} has no supporting quote")
    if PLACEHOLDER in json.dumps(st):
        why.append("fact placeholder left in story")
    pr = st.get("principle") or {}
    if not (pr.get("parts") and pr.get("chain") and pr.get("one_line")):
        why.append("principle needs parts, chain, one_line")
    if not st.get("beats"):
        why.append("story has no beats")
    # HS shorts formula (brand/hs_formula.json): title + question-first hook
    # are checked at story time, before any planning or render.
    import re
    from flat2d.formula import gate, load_formula
    F = load_formula()
    g = gate(F, "title")
    title = ((st.get("localization") or {}).get("en") or {}).get("title", "")
    core = re.sub(r"[\U0001F000-\U0001FFFF\u2600-\u27BF\uFE0F\s]+$", "", title)
    if not re.match(g["pattern"], core) or len(title) > g["max_chars"]:
        why.append(f"formula: en title {title!r} must match '<Object>: Why/How ...' (<= {g['max_chars']} chars)")
    hk = st.get("hook") or {}
    if hk.get("pattern", "question_first") == "question_first" and not str(hk.get("text", "")).strip().endswith("?"):
        why.append("formula: question_first hook text must be a question")
    return why


class TopicStory(Module):
    name = "topic_story"
    version = 1

    def inputs(self, ctx):
        return [ctx["spec_path"], ctx["story_path"]]

    def outputs(self, ctx):
        return [ctx["story_path"]]

    def run(self, ctx):
        sp: Path = ctx["story_path"]
        spec = ctx["spec"]
        if not sp.exists():
            req = {"ep": ctx["ep"], "topic": spec.get("topic"), "mechanism": spec.get("mechanism"),
                   "write_to": rel(sp), "format": "hs_story_v1 (mode 2d)",
                   "template_story": spec.get("template_story"),
                   "required": ["beats (hook->payoff->loop, 15 s)", "principle {parts, chain, one_line}",
                                "claims[] each {text, source, quote}", "sources{} each {cite, url} (no-key, public)",
                                "opening_real {} (real_opening fills media/anchors)"]}
            p = run_dir(ctx["ep"]) / "story_request.json"
            p.write_text(json.dumps(req, indent=1, ensure_ascii=False))
            return {"state": PAUSED, "why": ["story missing"], "outputs": [p],
                    "needs": {"who": "ai", "what": "author the story with sourced facts", "request": rel(p)},
                    "wake_reason": "needs story", "brief": f"{ctx['ep']}: write the story from {rel(p)}"}
        why = validate_story(json.loads(sp.read_text()))
        if why:
            return {"state": FAILED, "why": why, "needs": {"who": "ai", "what": "fix story facts/sources"},
                    "wake_reason": "story invalid: " + "; ".join(why)[:200]}
        return {"state": DONE, "why": []}
