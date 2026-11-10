"""Word-timed ASS captions: 1-3 word chunks, active word highlighted. Measures text width
with the real font so overflow is caught before render (QA: text clipping)."""
import re
from PIL import ImageFont
from .config import W, H, FONT_BODY, CAPTION_FONT_NAME

SIZE, MARGIN_X, MARGIN_V = 76, 90, 540   # MarginV: text bottom at y=1380 (upper lower-third)
MARGIN_R = 200   # keep lines left of the Shorts button rail (x 888 on 1080)
# Organic Shorts overlay on 1080×1920: title/Subscribe from ~y 1520, right rail 192 px.
# Google vertical-ad box is stricter (bottom 672 → y 1248); we target the organic chrome
# so captions stay in the lower third (text bottom ≈ 1360–1400) without sitting under the title.
SAFE_ZONE = {"top": 288, "bottom": 1520, "left": 48, "right": 888}  # 1080×1920
HILITE = "&H0000D7FF&"  # BGR -> amber

def _t(s):
    s = max(0.0, s); h = int(s // 3600); m = int(s % 3600 // 60); return f"{h}:{m:02d}:{s % 60:05.2f}"

def chunk(words, max_words=3, max_chars=20, fits=None):
    """fits(text)->bool: optional real-font width check (used by build_ass) so chunks never overflow."""
    out, cur = [], []
    for w in words:
        nxt = " ".join(x["w"] for x in cur + [w])
        if cur and (len(cur) >= max_words or len(nxt) > max_chars or (fits and not fits(nxt.upper()))):
            out.append(cur); cur = []
        cur.append(w)
        if re.search(r"[.,!?;:]$", w["w"]): out.append(cur); cur = []
    if cur: out.append(cur)
    return out

ZACK = {"size": 92, "margin_v": 700, "outline": 6, "shadow": 4, "upper": False, "max_chars": 16}  # 1-3 words, white bold, black edge + drop shadow, no highlight

# "pen": same chunking/pop as zack, but dark ink text with a thick paper-coloured edge (for look "pen" on off-white paper)
PEN = {"primary": "&H00221E1C", "outline_c": "&H00F2F6F7", "back": "&H00F2F6F7", "outline": 9, "shadow": 0}

# "premium" (assembly default since 2026-11-03 21:15 KST): phrase-aware chunks (clause boundaries, never end a chunk on a
# function word), <= 2 balanced lines, Pretendard ExtraBold ink text with a thin paper edge, fixed size, lower third
# (bottom of text at ~82 % of frame height, 345 px above the bottom = clear of Shorts UI), gentle fade/scale-in.
PREMIUM = {"font": "Pretendard ExtraBold", "size": 66, "margin_v": 540, "line_chars": 22, "chunk_chars": 44, "max_px": 820, "outline": 3,
           "primary": "&H00221E1C", "outline_c": "&H00EAF0F3"}
_FUNC = set("a an the of to in on at by for and or but so with into onto from that this it its is as".split())
_PRONOUNS = set("i you he she we they me him us them my your his her our their myself yourself".split())
# Never end a keyword card on these (function words plus the dangling tails the owner flagged).
DANGLING_ENDS = frozenset(_FUNC | _PRONOUNS | {
    "just", "can", "about", "each", "again", "every", "any", "than", "if",
    "be", "been", "being", "was", "were", "are", "will", "would", "should",
    "could", "may", "might", "do", "does", "did", "got", "get", "vs", "per",
    "who", "which", "what", "when", "where", "how", "there", "here",
    "very", "really", "also", "then",
})
_VERBS = frozenset("""
is are was were be being been have has had do does did
get got gets make makes made run runs ran running
ignite ignites ignited issue issued cover covered sell sold
report reports reported recall recalled ban banned treat treated
hand hands handing see sees saw speak void voided lose lost
refuse refuses check bring brings sit sits know knows
can could will would should may might
dim dims dimmed borrow borrowed switch switches post posted
stay stays come came light lights cut blink blinks
answer answers overheat overheats catch catching store stores
move moving moved leave left open opened count counts
recommend recommended talk talks stays dims brightens
treats sits voids loses
""".split())
_ADVERBS = frozenset("just about each again very really too also then even still already only almost nearly now so why how when where".split())


def caption_tokens(text):
    """Words for caption QA: keep hyphenated compounds and simple possessives together."""
    return re.findall(r"[A-Za-z0-9]+(?:['’][A-Za-z0-9]+)?(?:-[A-Za-z0-9]+)?", text or "")


def _norm_word(w):
    return re.sub(r"[^a-z0-9']", "", (w or "").lower().replace("’", "'"))


def caption_has_noun_or_verb(tokens):
    words = [_norm_word(t) for t in tokens if _norm_word(t)]
    if not words:
        return False
    has_verb = any(
        w in _VERBS or (len(w) > 3 and w.endswith(("ed", "ing")) and w not in _FUNC)
        for w in words
    )
    has_noun = any(
        w not in _FUNC and w not in DANGLING_ENDS and w not in _ADVERBS
        for w in words
    )
    return has_noun or has_verb


def caption_quality_errors(text, label="caption"):
    """Fail a card that is not a standalone 2–5-word phrase, ends on a function word, or has no noun/verb."""
    toks = caption_tokens(text)
    n = len(toks)
    errs = []
    if n < 2 or n > 5:
        errs.append(f"{label} has {n} words (need 2–5): {text!r}")
    if toks and _norm_word(toks[-1]) in DANGLING_ENDS:
        errs.append(f"{label} ends on dangling word {toks[-1]!r}: {text!r}")
    if toks and not caption_has_noun_or_verb(toks):
        errs.append(f"{label} lacks a noun or verb: {text!r}")
    return errs


def authored_phrases(sc):
    """Explicit scene captions, preferring a `captions` list when present."""
    phrases = []
    caps = sc.get("captions") if isinstance(sc, dict) else None
    if isinstance(caps, list):
        phrases = [str(c).strip() for c in caps if str(c).strip()]
    elif isinstance(caps, str) and caps.strip():
        phrases = [caps.strip()]
    cap = ""
    if isinstance(sc, dict):
        cap = str(sc.get("caption") or "").strip()
    if cap and cap not in phrases:
        if phrases:
            return phrases
        phrases = [cap]
    return phrases


def coherent_caption(text, lo=2, hi=5):
    """Pick a 2–5-word window that reads on its own; never strip grammar words first."""
    toks = caption_tokens(text)
    if not toks:
        return ""
    for length in range(min(hi, len(toks)), lo - 1, -1):
        for start in range(0, len(toks) - length + 1):
            win = toks[start:start + length]
            if start and _norm_word(win[0]) in _FUNC:
                continue
            if _norm_word(win[-1]) in DANGLING_ENDS:
                continue
            if caption_has_noun_or_verb(win):
                return " ".join(win)
    win = toks[:min(hi, len(toks))]
    while len(win) > lo and _norm_word(win[-1]) in DANGLING_ENDS:
        win = win[:-1]
    return " ".join(win)

def phrase_chunks(words, chunk_chars=44):
    """Split at clause punctuation first; long clauses are cut into balanced pieces at word gaps whose left word is not a
    function word (no 'two clicks every' / 'of the' fragments)."""
    clauses, cur = [], []
    for w in words:
        cur.append(w)
        if re.search(r"[.,!?;:]$", w["w"]): clauses.append(cur); cur = []
    if cur: clauses.append(cur)
    out = []
    for c in clauses:
        n = len(" ".join(x["w"] for x in c))
        k = max(1, -(-n // chunk_chars))
        while k > 1:
            target = n / k; acc, best, bi = 0, 1e9, None
            for i, w in enumerate(c[:-1]):
                acc += len(w["w"]) + 1
                bad = re.sub(r"[^a-z]", "", w["w"].lower()) in _FUNC
                score = abs(acc - target) + (12 if bad else 0) + (8 if i == 0 or i == len(c) - 2 else 0)
                if score < best: best, bi = score, i
            out.append(c[:bi + 1]); c = c[bi + 1:]; n = len(" ".join(x["w"] for x in c)); k -= 1
        out.append(c)
    return out

def two_lines(text, line_chars=22, fits=None):
    if (fits(text) if fits else len(text) <= line_chars): return text
    ws = text.split(); best, bi = 1e9, 1
    for i in range(1, len(ws)):
        a, b = " ".join(ws[:i]), " ".join(ws[i:]); sc = max(len(a), len(b)) + (6 if ws[i - 1].lower().strip(",.") in _FUNC else 0)
        if sc < best: best, bi = sc, i
    return " ".join(ws[:bi]) + "\\N" + " ".join(ws[bi:])

def _build_premium(words, out_path, total_dur):
    P = PREMIUM; from .config import FONT_TITLE
    font = ImageFont.truetype(FONT_TITLE, P["size"]); events, overflow = [], []
    chunks = phrase_chunks(words, P["chunk_chars"])
    for ci, ch in enumerate(chunks):
        text = two_lines(" ".join(x["w"] for x in ch), P["line_chars"], fits=lambda t: font.getlength(t) <= P["max_px"])
        for line in text.split("\\N"):
            if font.getlength(line) > W - MARGIN_X - MARGIN_R: overflow.append({"text": line, "px": round(font.getlength(line))})
        end = min(ch[-1]["e"] + 0.25, chunks[ci + 1][0]["s"] if ci + 1 < len(chunks) else total_dur)
        events.append(f"Dialogue: 0,{_t(ch[0]['s'])},{_t(end)},Cap,,0,0,0,,{{\fscx96\fscy96\t(0,120,\fscx100\fscy100)}}" + text)
    head = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,{P["font"]},{P["size"]},{P["primary"]},&H00FFFFFF,{P["outline_c"]},&H00000000,0,0,0,0,100,100,0.5,0,1,{P["outline"]},0,2,{MARGIN_X},{MARGIN_R},{P["margin_v"]},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    out_path.write_text(head + "\n".join(events) + "\n")
    return {"events": len(events), "chunks": len(chunks), "overflow": overflow, "style": "premium"}

# "keywords" (owner 2026-11-03 22:01 KST: visuals first, captions = only key words / numbers, large): one short keyword
# card per idea (scene "keywords": [{"text": "TEARDROP", "cue": "teardrop", "sub"?: "< 4 mm"}]), shown from its cue word
# to the next keyword (or scene end), big Pretendard ExtraBold ink + optional smaller second line, same lower-third band.
# Light fill + soft dark outline/shadow so cards read on any background
# (including a dark battery). Text bottom is pinned at y=1376; fit_keyword_text
# keeps the box inside y 1282-1376.
KEYWORDS = {"font": "Pretendard ExtraBold", "size": 118, "sub_size": 64, "margin_v": 544, "max_px": 780,
            "outline": 5, "shadow": 3,
            "primary": "&H00F4F0EA", "accent": "&H00C8E0FF", "outline_c": "&H00141010",
            "back": "&H80100806"}

def keyword_events(sb, windows, words):
    """[(text, sub, start, end)] from scene keywords + word timings (cue = first word in the scene window starting with it)."""
    ev = []
    for i, sc in enumerate(sb["scenes"]):
        a, b = windows[i]; prev = a - 1e-3
        for kw in sc.get("keywords", []):
            c = re.sub(r"[^a-z0-9]", "", (kw.get("cue") or "").lower()); t = None
            for w in words:
                if a <= w["s"] < b and w["s"] > prev and (not c or re.sub(r"[^a-z0-9]", "", w["w"].lower()).startswith(c[:6])): t = w["s"]; break
            t = a + 0.05 if t is None else t; prev = t
            ev.append([kw["text"], kw.get("sub"), t, b, kw.get("hold")])
    for k, e in enumerate(ev):
        nxt = ev[k + 1][2] if k + 1 < len(ev) else e[3]
        e[3] = min(e[3] if e[4] is None else e[2] + e[4], max(nxt - 0.02, e[2] + 0.6)) if k + 1 < len(ev) else (e[3] if e[4] is None else min(e[3], e[2] + e[4]))
    return [tuple(e[:4]) for e in ev]

def _build_keywords(events_in, out_path, total_dur):
    P = KEYWORDS; from .config import FONT_TITLE
    font = ImageFont.truetype(FONT_TITLE, P["size"]); events, overflow = [], []
    max_px = _caption_max_px()
    fitted = []
    for text, sub, s, e in events_in:
        text, fs = fit_keyword_text(text, P["size"])
        font = ImageFont.truetype(FONT_TITLE, fs) if text else None
        width = max((font.getlength(ln) for ln in _caption_lines(text)), default=0) if font else 0
        if width > max_px:
            overflow.append({"text": text, "px": round(width)})
        fitted.append((text, sub, s, e))
        body = f"{{\\fs{fs}}}" + text + (f"\\N{{\\fs{P['sub_size']}\\c{P['accent']}}}" + sub if sub else "")
        events.append(f"Dialogue: 0,{_t(s)},{_t(min(e, total_dur))},Key,,0,0,0,,{{\\fscx92\\fscy92\\t(0,140,\\fscx100\\fscy100)}}" + body)
    head = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Key,{P["font"]},{P["size"]},{P["primary"]},&H00FFFFFF,{P["outline_c"]},{P.get("back", "&H80100806")},0,0,0,0,100,100,1,0,1,{P["outline"]},{P.get("shadow", 3)},2,{MARGIN_X},{MARGIN_R},{P["margin_v"]},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    out_path.write_text(head + "\n".join(events) + "\n")
    safe = check_safe_zone(fitted)
    return {"events": len(events), "chunks": len(events), "overflow": overflow, "style": "keywords", "safe_zone": safe}

def pick_keyword_chunk(text, lo=2, hi=5):
    """Standalone 2–5-word phrase. Kept for callers; does not strip grammar words."""
    return coherent_caption(text, lo=lo, hi=hi)


def _caption_max_px():
    """Widest card that stays inside SAFE_ZONE when bottom-centered with MarginL/R."""
    return min(KEYWORDS["max_px"], W - MARGIN_X - MARGIN_R, SAFE_ZONE["right"] - MARGIN_X)


def _caption_lines(text):
    return [ln for ln in str(text or "").split("\\N") if ln]


def fit_keyword_text(text, size=None):
    """Shrink the font (and wrap if needed) until the card fits. Never drop words.

    Captions live in y 1282-1376: prefer a single line (shrink first) and only
    wrap when a long phrase still overflows the width at the floor.
    """
    from .config import FONT_TITLE
    P = KEYWORDS
    max_px = _caption_max_px()
    fs = size or P["size"]
    words = [w for w in (text or "").split() if w]
    if not words:
        return "", fs
    trial = " ".join(words)
    floor = 40
    outline = P.get("outline", 4)
    band_h = 1376 - 1282  # 94 px

    def _height(txt, fsz):
        n = max(1, len(_caption_lines(txt)))
        return n * fsz + outline * 2

    while fs > floor and ImageFont.truetype(FONT_TITLE, fs).getlength(trial) > max_px:
        fs -= 2
    if ImageFont.truetype(FONT_TITLE, fs).getlength(trial) <= max_px:
        while fs > floor and _height(trial, fs) > band_h:
            fs -= 2
        return trial, fs
    if len(words) >= 4:
        for split in (2, 3, len(words) // 2):
            if split < 1 or split >= len(words):
                continue
            if _norm_word(words[split - 1]) in DANGLING_ENDS:
                continue
            a, b = " ".join(words[:split]), " ".join(words[split:])
            font = ImageFont.truetype(FONT_TITLE, fs)
            if max(font.getlength(a), font.getlength(b)) <= max_px:
                trial = a + "\\N" + b
                while fs > floor and (
                    max(ImageFont.truetype(FONT_TITLE, fs).getlength(a),
                        ImageFont.truetype(FONT_TITLE, fs).getlength(b)) > max_px
                    or _height(trial, fs) > band_h
                ):
                    fs -= 2
                return trial, fs
    while fs > floor and _height(trial, fs) > band_h:
        fs -= 2
    return trial, fs
CAPTION_PHRASE_LO = 1.0
CAPTION_PHRASE_HI = 1.55


def _group_words(scene_words, lo=CAPTION_PHRASE_LO, hi=CAPTION_PHRASE_HI):
    """Split timed words into spoken phrases of about 1–1.5 s."""
    if not scene_words:
        return []
    groups, cur = [], [scene_words[0]]
    start = scene_words[0]["s"]
    for w in scene_words[1:]:
        dur = w["e"] - start
        gap = w["s"] - cur[-1]["e"]
        punct = str(cur[-1].get("w") or "").endswith((".", ",", ";", ":", "?", "!"))
        if dur >= hi or (dur >= lo and (gap > 0.18 or punct)):
            groups.append(cur)
            cur = [w]
            start = w["s"]
        else:
            cur.append(w)
    if cur:
        groups.append(cur)
    return groups


def chunk_events(sb, windows, words):
    """[(text, sub, start, end)] keyword cards from authored captions, never from stripped speech."""
    ev = []
    words = words or []
    for i, sc in enumerate(sb.get("scenes") or []):
        a, b = windows[i]
        phrases = authored_phrases(sc)
        if phrases:
            span = max(0.01, b - a)
            n = len(phrases)
            for j, text in enumerate(phrases):
                s = a + span * j / n
                e = a + span * (j + 1) / n
                if j == 0:
                    s = min(e - 0.35, a + 0.04)
                ev.append((text, None, s, e))
            continue
        scene_words = [w for w in words if w.get("e", 0) > a and w.get("s", 0) < b]
        groups = _group_words(scene_words)
        if not groups:
            text = coherent_caption(sc.get("narration") or "")
            if text:
                ev.append((text, None, a + 0.04, b))
            continue
        for g in groups:
            phrase = " ".join(str(w.get("w") or "") for w in g)
            text = coherent_caption(phrase) or coherent_caption(sc.get("narration") or "")
            if not text:
                continue
            s = max(a, float(g[0]["s"]))
            e = min(b, float(g[-1]["e"]) + 0.06)
            e = max(e, s + 0.70)
            ev.append((text, None, s, e))
    ev.sort(key=lambda x: x[2])
    fixed = []
    for i, (text, sub, s, e) in enumerate(ev):
        nxt = ev[i + 1][2] if i + 1 < len(ev) else e
        e = min(e, max(s + 0.65, nxt - 0.04))
        if e > s + 0.35:
            fixed.append((text, sub, s, e))
    return fixed


def build_ass(words, out_path, total_dur, style="default", keywords=None):
    if style == "keywords": return _build_keywords(keywords or [], out_path, total_dur)
    if style in {"keyword_chunks", "chunks"}: return _build_keywords(keywords or [], out_path, total_dur)
    if style == "premium": return _build_premium(words, out_path, total_dur)
    pen = style == "pen"; z = style in ("zack", "pen"); size = ZACK["size"] if z else SIZE; mv = ZACK["margin_v"] if z else MARGIN_V
    up = (lambda x: x) if z else str.upper
    font = ImageFont.truetype(FONT_BODY, size, index=1)  # KR face in ttc
    overflow, events = [], []
    chunks = chunk(words, max_chars=ZACK["max_chars"] if z else 20, fits=lambda txt: font.getlength(txt) <= W - MARGIN_X - MARGIN_R)
    for ci, ch in enumerate(chunks):
        text = up(" ".join(x["w"] for x in ch))
        width = font.getlength(text)
        if width > W - MARGIN_X - MARGIN_R: overflow.append({"text": text, "px": round(width)})
        end_chunk = min(ch[-1]["e"] + 0.15, chunks[ci + 1][0]["s"] if ci + 1 < len(chunks) else total_dur)
        if z:
            events.append(f"Dialogue: 0,{_t(ch[0]['s'])},{_t(end_chunk)},Cap,,0,0,0,,{{\\fscx92\\fscy92\\t(0,90,\\fscx100\\fscy100)}}" + text); continue
        for wi, w in enumerate(ch):
            a = ch[0]["s"] if wi == 0 else w["s"]
            b = ch[wi + 1]["s"] if wi + 1 < len(ch) else end_chunk
            parts = [(f"{{\\c{HILITE}}}{x['w'].upper()}{{\\c&H00FFFFFF&}}" if k == wi else x["w"].upper()) for k, x in enumerate(ch)]
            events.append(f"Dialogue: 0,{_t(a)},{_t(b)},Cap,,0,0,0,," + " ".join(parts))
    head = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,{CAPTION_FONT_NAME},{size},{PEN["primary"] if pen else "&H00FFFFFF"},&H00FFFFFF,{PEN["outline_c"] if pen else "&H00000000"},{PEN["back"] if pen else "&H80000000"},1,0,0,0,100,100,0,0,1,{PEN["outline"] if pen else ZACK["outline"] if z else 7},{PEN["shadow"] if pen else ZACK["shadow"] if z else 2},2,{MARGIN_X},{MARGIN_R},{mv},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    out_path.write_text(head + "\n".join(events) + "\n")
    return {"events": len(events), "chunks": len(chunks), "overflow": overflow}


def estimate_bboxes(events_in, size=None, margin_v=None):
    """[(text, x0, y0, x1, y1)] in 1080×1920 from keyword/chunk events."""
    from .config import FONT_TITLE
    P = KEYWORDS
    size = size or P["size"]
    mv = margin_v if margin_v is not None else P["margin_v"]
    font = ImageFont.truetype(FONT_TITLE, size)
    out = []
    bottom = H - mv
    for ev in events_in or []:
        text = ev[0] if isinstance(ev, (list, tuple)) else ev
        if not text:
            continue
        text, fs = fit_keyword_text(text, size)
        font = ImageFont.truetype(FONT_TITLE, fs) if text else None
        lines = _caption_lines(text)
        width = max((font.getlength(ln) for ln in lines), default=0) if font else 0
        height = max(1, len(lines)) * fs + P.get("outline", 4) * 2
        # Alignment 2 (bottom-center), clamped by MarginL / MarginR
        x0 = max(MARGIN_X, min((W - width) / 2, W - MARGIN_R - width))
        x1 = x0 + width
        y1 = bottom
        y0 = y1 - height
        out.append({"text": text, "bbox": [round(x0), round(y0), round(x1), round(y1)]})
    return out


def check_safe_zone(events_in, size=None, margin_v=None):
    """Fail if any caption bbox enters the Shorts title bar, top chrome, or right rail."""
    z = SAFE_ZONE
    boxes = estimate_bboxes(events_in, size=size, margin_v=margin_v)
    violations = []
    for row in boxes:
        x0, y0, x1, y1 = row["bbox"]
        why = []
        if y0 < z["top"]:
            why.append(f"top {y0} < {z['top']}")
        if y1 > z["bottom"]:
            why.append(f"bottom {y1} > {z['bottom']} (title/subscribe overlay)")
        if x0 < z["left"]:
            why.append(f"left {x0} < {z['left']}")
        if x1 > z["right"]:
            why.append(f"right {x1} > {z['right']} (button rail)")
        if why:
            violations.append({"text": row["text"], "bbox": row["bbox"], "why": why})
    return {"ok": not violations, "boxes": boxes, "violations": violations, "safe_zone": z}
