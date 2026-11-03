"""Word-timed ASS captions: 1-3 word chunks, active word highlighted. Measures text width
with the real font so overflow is caught before render (QA: text clipping)."""
import re
from PIL import ImageFont
from .config import W, H, FONT_BODY, CAPTION_FONT_NAME

SIZE, MARGIN_X, MARGIN_V = 76, 90, 560   # MarginV keeps captions above Shorts/Reels/TikTok bottom UI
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

def build_ass(words, out_path, total_dur, style="default"):
    pen = style == "pen"; z = style in ("zack", "pen"); size = ZACK["size"] if z else SIZE; mv = ZACK["margin_v"] if z else MARGIN_V
    up = (lambda x: x) if z else str.upper
    font = ImageFont.truetype(FONT_BODY, size, index=1)  # KR face in ttc
    overflow, events = [], []
    chunks = chunk(words, max_chars=ZACK["max_chars"] if z else 20, fits=lambda txt: font.getlength(txt) <= W - 2 * MARGIN_X)
    for ci, ch in enumerate(chunks):
        text = up(" ".join(x["w"] for x in ch))
        width = font.getlength(text)
        if width > W - 2 * MARGIN_X: overflow.append({"text": text, "px": round(width)})
        end_chunk = min(ch[-1]["e"] + 0.15, chunks[ci + 1][0]["s"] if ci + 1 < len(chunks) else total_dur)
        if z:
            events.append(f"Dialogue: 0,{_t(ch[0]['s'])},{_t(end_chunk)},Cap,,0,0,0,,{{\\fscx92\\fscy92\\t(0,90,\\fscx100\\fscy100)}}" + text); continue
        for wi, w in enumerate(ch):
            a = ch[0]["s"] if wi == 0 else w["s"]
            b = ch[wi + 1]["s"] if wi + 1 < len(ch) else end_chunk
            parts = [(f"{{\\c{HILITE}}}{x['w'].upper()}{{\\c&H00FFFFFF&}}" if k == wi else x["w"].upper()) for k, x in enumerate(ch)]
            events.append(f"Dialogue: 0,{_t(a)},{_t(b)},Cap,,0,0,0,," + ("{\\fad(60,0)}" if wi == 0 else "") + " ".join(parts))
    head = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,{CAPTION_FONT_NAME},{size},{PEN["primary"] if pen else "&H00FFFFFF"},&H00FFFFFF,{PEN["outline_c"] if pen else "&H00000000"},{PEN["back"] if pen else "&H80000000"},1,0,0,0,100,100,0,0,1,{PEN["outline"] if pen else ZACK["outline"] if z else 7},{PEN["shadow"] if pen else ZACK["shadow"] if z else 2},2,{MARGIN_X},{MARGIN_X},{mv},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    out_path.write_text(head + "\n".join(events) + "\n")
    return {"events": len(events), "chunks": len(chunks), "overflow": overflow}
