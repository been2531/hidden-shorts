#!/usr/bin/env python3
"""Shared Telegram notify for every Routinizer watcher (stdlib only).

Creds are loaded at runtime from /home/box/.telegram/env (TELEGRAM_BOT_TOKEN,
TELEGRAM_CHAT_ID). Backup: /cursor/stores/*/backups/telegram/env. Never printed,
logged, or committed.

  notify_telegram.py --status ✅|⚠️|❌|🙋 --title T --bot B --task T --result R [--link URL] [--todo X] [--immediate]
  notify_telegram.py send ...   # legacy subcommand (same routing)
  notify_telegram.py flush-digest [--dry-run]
  notify_telegram.py weekly [--dry-run]
  notify_telegram.py retry-fallback [--dry-run]

Owner-facing wording (중현 님 2026-11-10): no technical details — no file
paths, commit hashes, logs, commands, stack traces, process ids, JSON keys,
or script names. Results are 1–3 short Korean lines of the key outcome only.
Links are only deliverables 중현 님 opens directly (YouTube / Shorts, Instagram,
X or Twitter posts, TikTok, and X intent). A sanitizer is applied to every
field, including the 21:00 digest and Monday weekly summary, as a safety net.

Send immediately (explicit item["immediate"] or should_send_now):
  every ❌ 실패 and 🙋 결정 필요, except cover-wait kinds below;
  X intent links (x.com/intent) as the single line "X에 바로 올리기: {URL}" (no preview);
  buy alerts; uploaded/scheduled items that carry a video link.
Cover-wait alerts (thumb_needed, cover_needed, thumb_unconfirmed) always go to
the 21:00 KST digest (one per video per day), even when the status is 🙋 or a
video link is present. The 결과 line uses a short video title
(e.g. "Power Bank Recall 커버가 필요해요"). Held videoIds in
state/publish_hold.json are never turned into cover-wait alerts.
✅ 완료 and ⚠️ 주의 with no action (render done, stats) go to the 21:00 KST digest
(one line per bot). Weekly per-channel summary: Monday 21:00 KST.
Bots listed in state/telegram_blocked_bots.json are never sent or digested;
the CLI prints `blocked` and exits 0. Queued items from those bots are marked
`blocked` (not deleted) and stay out of the digest and weekly summary.
"""
from __future__ import annotations

import argparse, datetime as dt, glob, json, os, re, sys, time, urllib.error, urllib.parse, urllib.request

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, HERE)
import rz_common as rz  # noqa: E402

KST = rz.KST
ROOT = rz.ROOT
ENV_PRIMARY = os.environ.get("TELEGRAM_ENV", "/home/box/.telegram/env")
BLOCKED_PATH = os.environ.get("TELEGRAM_BLOCKED", os.path.join(ROOT, "state", "telegram_blocked_bots.json"))
DEFAULT_BLOCKED_BOTS = [
    "Influencer Manager",
    "Posture",
    "Posture (daily25311)",
    "Posture Manager",
    "Would the Legends Buy It?",
    "6대 거장",
    "Legends",
]

DIGEST_HOUR = 21
WEEKLY_WEEKDAY = 1  # Monday
MAX_LEN = 3900
URL_RE = re.compile(r"https?://[^\s>)\]]+")

OK, WARN, FAIL, ASK = "✅ 완료", "⚠️ 주의", "❌ 실패", "🙋 결정 필요"
IMMEDIATE = {FAIL, ASK}
STATUS_ALIASES = {
    "완료": OK, "ok": OK, "done": OK, "✅": OK, OK: OK,
    "주의": WARN, "warn": WARN, "warning": WARN, "⚠️": WARN, WARN: WARN,
    "실패": FAIL, "fail": FAIL, "error": FAIL, "❌": FAIL, FAIL: FAIL,
    "결정": ASK, "ask": ASK, "need": ASK, "🙋": ASK, ASK: ASK, "결정 필요": ASK,
}

FAIL_KINDS = {
    "qa_fail", "upload_failed", "upload_refused", "render_fail", "other_fail", "bad_storyboard",
    "watcher_crashloop", "watcher_restart_failed", "disk_critical", "token_expired", "gmail_token_expired", "gmail_token_missing",
    "gmail_token_refresh_failed", "gmail_token_scope", "webgl_unavailable", "thumb_reset_failed",
    "thumb_set_quota", "rig3d_needs_ai",
}
ASK_KINDS = {
    "thumb_needed", "thumb_changed_needs_reapproval", "approval_stale", "approval_needed",
    "rig3d_ready_for_review",
}
OK_KINDS = {
    "episode_ready", "gf_episode_ready", "auto_uploaded", "scheduled", "published",
    "weekly_stats_ready", "cover_needed",
}
SKIP_KINDS = {"watcher_reloaded"}
# Always immediate, even when the status is ✅/⚠️.
IMMEDIATE_KINDS = {"buy_alert", "buy", "x_intent", "x_post"}
# Immediate only when the item carries a tap-now link (YouTube / shorts / studio / x.com/intent).
LINK_IMMEDIATE_KINDS = {"auto_uploaded", "scheduled", "published", "upload"}
# Cover / thumbnail waiting: digest only (never immediate), one per video per KST day.
COVER_WAIT_KINDS = {"thumb_needed", "cover_needed", "thumb_unconfirmed"}
CHANNEL_BOTS = {
    "hidden": "Hidden Systems",
    "hiddensystems": "Hidden Systems",
    "hidden_systems": "Hidden Systems",
    "globeflip": "GlobeFlip",
    "gymform": "GymForm/Fitness Studio",
    "gymform3d": "GymForm/Fitness Studio",
    "fitness": "GymForm/Fitness Studio",
    "fitness_studio": "GymForm/Fitness Studio",
}
KNOWN_BOTS = {
    "GlobeFlip", "Hidden Systems", "GymForm/Fitness Studio", "Fitness Studio",
    "Routinizer", "Stock Manager",
}
YT_ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")
INTENT_RE = re.compile(r"https?://(?:www\.)?(?:x\.com|twitter\.com)/intent", re.I)
YT_RE = re.compile(r"https?://(?:www\.)?(?:youtu\.be/|youtube\.com/(?:watch|shorts|live))", re.I)
AUTH_RE = re.compile(r"token|auth|oauth|invalid_grant|reauth|credential|unauthori[sz]ed", re.I)
FAIL_HINT = re.compile(r"upload_fail|upload_refused|qa_fail|qc fail|publish_fail|render_fail", re.I)
ASK_HINT = re.compile(r"approval|승인|thumb_needed|결정", re.I)
KO_TITLE = {
    "qa_fail": "QC 실패", "upload_failed": "업로드 실패", "upload_refused": "업로드 거부",
    "render_fail": "렌더 실패", "other_fail": "작업 실패", "bad_storyboard": "스토리보드 거부",
    "watcher_crashloop": "작업 반복 중단", "disk_critical": "디스크 부족",
    "token_expired": "토큰 만료", "gmail_token_expired": "메일 토큰 만료",
    "episode_ready": "에피소드 준비", "gf_episode_ready": "GlobeFlip 준비",
    "auto_uploaded": "업로드", "scheduled": "예약", "weekly_stats_ready": "주간 통계",
    "thumb_needed": "썸네일 필요", "thumb_changed_needs_reapproval": "썸네일 재승인",
    "approval_stale": "승인 만료", "approval_needed": "승인 필요",
    "rig3d_ready_for_review": "GymForm 검토", "rig3d_needs_ai": "GymForm QC 실패",
    "watcher_error": "작업 오류", "watcher_restarted": "작업 재시작",
    "ggt_template_drift": "템플릿 불일치",
    "cover_needed": "커버 필요", "published": "공개", "buy_alert": "매수 알림",
    "x_intent": "X 업로드", "x_post": "X 업로드",
}

# --- owner-facing sanitizer (safety net for every Telegram field) ---
ABS_PATH_RE = re.compile(
    r"(?:(?<=^)|(?<=[\s=:'\"`(\[]))"
    r"(?:"
    r"/(?:home|workspace|cursor|tmp|var|usr|opt|root|etc|proc|data|mnt|media)(?:/[^\s,;:'\")\]]+)+"
    r"|/(?:[\w.-]+/){1,}[\w.-]+"
    r"|[A-Za-z]:\\[^\s,;:'\")\]]+"
    r"|~(?:/[^\s,;:'\")\]]+)+"
    r")"
)
REL_PATH_RE = re.compile(
    r"(?:(?<=^)|(?<=[\s=:'\"`(\[]))"
    r"(?:\.\./|\./)[^\s,;:'\")\]]+"
    r"|(?:state|logs|repos|routinizer|uploads|dryrun|oauth|locks|ai_queue|flipcut)"
    r"/[^\s,;:'\")\]]+"
)
FILE_RE = re.compile(
    r"\b[\w.-]+\.(?:py|sh|bash|zsh|jsonl?|ya?ml|log|cfg|ini|toml|md|txt|csv|xml|html?|pth|pid)\b",
    re.I,
)
# Hashes with at least one hex letter, so CIKs / plain numbers stay.
COMMIT_RE = re.compile(r"\b(?=[0-9a-fA-F]{7,40}\b)(?=[0-9a-fA-F]*[a-fA-F])[0-9a-fA-F]{7,40}\b")
BACKTICK_RE = re.compile(r"`[^`]*`")
PID_RE = re.compile(r"\b(?:pid|PID|process(?:\s+id)?)\s*[=:#]?\s*\d+\b|\bas pid \d+\b", re.I)
JSON_KEY_RE = re.compile(r"""['\"][A-Za-z_][A-Za-z0-9_]*['\"]\s*:""")
TRACE_LINE_RE = re.compile(
    r"^\s*(?:Traceback \(most recent call last\):|"
    r"File \".+\", line \d+|"
    r"Caused by:|"
    r"During handling of the above exception.*|"
    r"(?:The above exception was the direct cause.*)|"
    r"\s*at [\w$.]+\(.*\)|"
    r"[\w.]+(?:Error|Exception|Warning): )"
)
EPISODE_RE = re.compile(r"\b(hs_\d{3,}|gf_[A-Za-z0-9_-]+)\b", re.I)
RESULT_MAX_LINES = 3

DELIVERABLE_HOSTS = {
    "youtu.be": "video",
    "youtube.com": "video",
    "instagram.com": "post",
    "x.com": "post",
    "twitter.com": "post",
    "tiktok.com": "post",
}


def _host(url):
    m = re.match(r"https?://([^/]+)", (url or "").strip(), re.I)
    if not m:
        return ""
    h = m.group(1).split("@")[-1].split(":")[0].lower()
    if h.startswith("www."):
        h = h[4:]
    return h


def is_allowed_link(url):
    """True for deliverable YouTube/Instagram/X/TikTok links (incl. X intent)."""
    url = (url or "").strip()
    if not url.startswith("http://") and not url.startswith("https://"):
        return False
    host = _host(url)
    if host.endswith(".tiktok.com"):
        host = "tiktok.com"
    kind = DELIVERABLE_HOSTS.get(host)
    if not kind:
        return False
    path = url.split("://", 1)[1].split("/", 1)
    path = "/" + (path[1] if len(path) > 1 else "")
    path = path.split("?")[0].split("#")[0]
    if host == "youtube.com":
        return path.startswith(("/watch", "/shorts", "/live", "/embed"))
    if host == "youtu.be":
        return len(path) > 1
    return True


def sanitize_link(url):
    url = (url or "").strip()
    if not url:
        return ""
    url = url.split()[0]
    return url if is_allowed_link(url) else ""


def _is_traceback_line(line):
    if TRACE_LINE_RE.match(line or ""):
        return True
    # Indented traceback frames: '    foo()' after a File line is dropped
    # only when the line looks like a stack frame, not normal Korean text.
    if re.match(r"^ {2,4}File ", line or ""):
        return True
    if re.match(r"^ {4}\S", line or "") and re.search(r"\(|, line \d+", line or ""):
        return True
    return False


def _tidy(text):
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r" *\n *", "\n", text)
    text = re.sub(r"\( *\)", "", text)
    text = re.sub(r"\[ *\]", "", text)
    text = re.sub(r" +([,.;:])", r"\1", text)
    text = re.sub(r",{2,}", ",", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip(" \t,;:-")


def sanitize_text(text):
    """Drop paths, hashes, commands, tracebacks, pids, script names, JSON keys."""
    text = rz.scrub(str(text or ""))
    kept = [ln for ln in text.splitlines() if not _is_traceback_line(ln)]
    text = "\n".join(kept)
    saved = []

    def _hold(m):
        u = m.group(0).rstrip(".,;:)")
        if is_allowed_link(u):
            saved.append(u)
            return f"\x00URL{len(saved) - 1}\x00"
        return " "

    text = URL_RE.sub(_hold, text)
    text = BACKTICK_RE.sub(" ", text)
    text = ABS_PATH_RE.sub(" ", text)
    text = REL_PATH_RE.sub(" ", text)
    text = FILE_RE.sub(" ", text)
    text = PID_RE.sub(" ", text)
    text = COMMIT_RE.sub(" ", text)
    text = JSON_KEY_RE.sub(" ", text)
    for i, u in enumerate(saved):
        text = text.replace(f"\x00URL{i}\x00", u)
    return _tidy(text)


def sanitize_result(text):
    text = sanitize_text(text)
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    if len(lines) > RESULT_MAX_LINES:
        extra = len(lines) - RESULT_MAX_LINES
        lines = lines[:RESULT_MAX_LINES]
        lines[-1] = f"{lines[-1]} 외 {extra}건"
    return "\n".join(lines)


def sanitize_outgoing(text):
    """Last-pass cleaner for a fully formatted message (or X intent line)."""
    text = (text or "").strip()
    if text.startswith("X에 바로 올리기"):
        rest = text.split(":", 1)[1].strip() if ":" in text else ""
        link = sanitize_link(rest.split()[0] if rest else "")
        return f"X에 바로 올리기: {link}" if link else "X에 바로 올리기"
    lines = text.splitlines()
    out, i = [], 0
    while i < len(lines):
        ln = lines[i]
        if ln.startswith("링크:"):
            url = sanitize_link(ln.split(":", 1)[1].strip() if ":" in ln else "")
            if url:
                out.append(f"링크: {url}")
            i += 1
            continue
        if ln.startswith("결과:"):
            block = [ln.split(":", 1)[1] if ":" in ln else ""]
            i += 1
            while i < len(lines) and not lines[i].startswith("링크:") and not lines[i].startswith("할 일:"):
                block.append(lines[i])
                i += 1
            cleaned = sanitize_result("\n".join(block)) or "-"
            first, *rest = cleaned.split("\n")
            out.append(f"결과: {first}")
            out.extend(rest)
            continue
        out.append(sanitize_text(ln))
        i += 1
    return "\n".join(out).strip()


def public_label(rec):
    """A short owner-facing id (hs_016, spain) or '' — never a path or hash."""
    key = str(rec.get("key") or "")
    msg = str(rec.get("message") or rec.get("text") or "")
    blob = f"{key} {msg}"
    m = EPISODE_RE.search(blob)
    if m:
        return m.group(1)
    skip = {"globeflip", "hidden", "gymform", "hs", "hidden_systems", "flipcut", "routinizer"}
    for p in re.split(r"[:/]", key):
        p = p.strip()
        if not p or p.lower() in skip:
            continue
        if COMMIT_RE.fullmatch(p) or FILE_RE.search(p) or "/" in p:
            continue
        if EPISODE_RE.fullmatch(p):
            return p
        if re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{1,40}", p):
            return p
    return ""


def video_id_of(rec):
    """Best-effort YouTube video id from an alert or digest item."""
    if not rec:
        return ""
    for k in ("videoId", "video_id"):
        v = str(rec.get(k) or "").strip()
        if YT_ID_RE.fullmatch(v):
            return v
    key = str(rec.get("key") or "").strip()
    if YT_ID_RE.fullmatch(key):
        return key
    for p in reversed(re.split(r"[:/]", key)):
        if YT_ID_RE.fullmatch(p):
            return p
    blob = " ".join(str(rec.get(k) or "") for k in ("link", "url", "studio_edit", "message", "text", "result"))
    m = re.search(
        r"(?:youtu\.be/|youtube\.com/(?:shorts/|watch\?v=)|studio\.youtube\.com/video/)([A-Za-z0-9_-]{11})",
        blob,
    )
    return m.group(1) if m else ""


def _looks_like_video_title(title):
    """False for Telegram status titles like '썸네일 필요' (not a video name)."""
    t = str(title or "").strip()
    if not t:
        return False
    if t in set(KO_TITLE.values()) or t in ("알림", "일일 알림", "주간 성과"):
        return False
    return True


def short_video_title(title):
    """Owner-facing short title: text before ':' or '|', trailing emoji stripped."""
    title = str(title or "").strip()
    if not title or not _looks_like_video_title(title):
        return ""
    for sep in (":", "|", "·"):
        if sep in title:
            title = title.split(sep, 1)[0]
            break
    title = title.strip()
    title = re.sub(
        r"(?:[\s\u200d\ufe0f\u20e3]|[\U0001F000-\U0001FAFF]|[\u2600-\u27BF]|[\U0001F1E6-\U0001F1FF])+$",
        "",
        title,
    ).strip()
    return title


def _queue_meta(vid):
    """channel + title from the publish queue or an upload record, if present."""
    if not vid:
        return {}
    path = os.path.join(ROOT, "flipcut", "publish_queue.json")
    try:
        it = (json.load(open(path, encoding="utf-8")).get("items") or {}).get(vid) or {}
        if it:
            return {"channel": it.get("channel"), "title": it.get("title")}
    except (OSError, ValueError, TypeError):
        pass
    try:
        for p in glob.glob(os.path.join(ROOT, "uploads", "*", "*.json")):
            try:
                r = json.load(open(p, encoding="utf-8"))
            except (OSError, ValueError):
                continue
            if r.get("video_id") == vid or r.get("videoId") == vid:
                ch = r.get("channel") or os.path.basename(os.path.dirname(p))
                return {"channel": ch, "title": r.get("title")}
    except OSError:
        pass
    return {}


def enrich_alert(rec):
    """Fill channel/title/videoId from the queue when an alert omitted them."""
    rec = dict(rec or {})
    vid = video_id_of(rec)
    meta = _queue_meta(vid) if vid else {}
    if meta.get("channel") and not rec.get("channel"):
        rec["channel"] = meta["channel"]
    if meta.get("title") and not _looks_like_video_title(rec.get("title")):
        rec["title"] = meta["title"]
    if vid and not rec.get("videoId"):
        rec["videoId"] = vid
    return rec


def held_cover_video(rec):
    """True when this alert's videoId is in state/publish_hold.json video_ids."""
    vid = video_id_of(rec)
    if not vid:
        return False
    path = os.path.join(ROOT, "state", "publish_hold.json")
    try:
        h = (json.load(open(path, encoding="utf-8")).get("video_ids") or {}).get(vid) or {}
    except (OSError, ValueError, TypeError):
        return False
    if not h:
        return False
    if h.get("permanent"):
        return True
    try:
        return float(h.get("until") or 0) > time.time()
    except (TypeError, ValueError):
        return True


def humanize_result(rec):

    """1–3 short Korean lines from an alert record, without technical details."""
    kind = str(rec.get("kind") or "")
    label = public_label(rec)
    named = (f"{label} " if label else "")

    def _disk():
        raw = sanitize_text(str(rec.get("message") or ""))
        if "여유" in raw or "디스크" in raw or "가득" in raw:
            return raw if raw else "저장 공간이 부족해요"
        return "저장 공간이 부족해요"

    templates = {
        "episode_ready": f"{named}영상이 준비됐어요".strip(),
        "gf_episode_ready": f"{label} 영상이 준비됐어요" if label else "GlobeFlip 영상이 준비됐어요",
        "auto_uploaded": f"{named}영상을 올렸어요".strip(),
        "scheduled": f"{named}영상을 예약했어요".strip(),
        "published": f"{named}영상이 공개됐어요".strip(),
        "qa_fail": f"{named}QC를 통과하지 못했어요".strip(),
        "render_fail": f"{named}영상 만들기에 실패했어요".strip(),
        "upload_failed": f"{named}업로드에 실패했어요".strip(),
        "upload_refused": f"{named}업로드가 거부됐어요".strip(),
        "bad_storyboard": f"{named}스토리보드가 거부됐어요".strip(),
        "other_fail": "작업에 실패했어요",
        "watcher_crashloop": "작업이 반복해서 멈춰서 재시작을 멈췄어요",
        "watcher_restart_failed": "작업을 다시 시작하지 못했어요",
        "watcher_restarted": "작업을 다시 시작했어요",
        "watcher_error": "작업 중 오류가 났어요",
        "disk_critical": _disk(),
        "token_expired": "로그인이 만료됐어요",
        "gmail_token_expired": "메일 로그인이 만료됐어요",
        "gmail_token_missing": "메일 로그인이 필요해요",
        "gmail_token_refresh_failed": "메일 로그인 갱신에 실패했어요",
        "gmail_token_scope": "메일 로그인 권한이 부족해요",
        "thumb_changed_needs_reapproval": "썸네일이 바뀌어서 다시 승인이 필요해요",
        "approval_stale": f"{named}승인 후 내용이 바뀌었어요".strip(),
        "approval_needed": "승인이 필요해요",
        "rig3d_ready_for_review": "GymForm 결과를 확인할 수 있어요",
        "rig3d_needs_ai": "GymForm QC를 통과하지 못했어요",
        "weekly_stats_ready": "주간 통계가 나왔어요",
        "ggt_template_drift": "템플릿이 달라졌어요",
        "webgl_unavailable": "화면 구성에 문제가 있어요",
        "thumb_reset_failed": "썸네일 설정에 실패했어요",
        "thumb_set_quota": "썸네일 설정 한도를 넘었어요",
        "thumb_set_failed": "썸네일 설정에 실패했어요",
    }
    if kind in COVER_WAIT_KINDS:
        short = short_video_title(rec.get("title")) or public_label(rec)
        return f"{short} 커버가 필요해요".strip() if short else "커버가 필요해요"
    if kind in templates:
        return templates[kind]
    raw = sanitize_result(str(rec.get("message") or rec.get("text") or ""))
    return raw or (KO_TITLE.get(kind) or "알림")


def _state_path(*parts):
    return os.path.join(ROOT, "state", *parts)


def _backup_env_paths():
    return sorted(glob.glob("/cursor/stores/*/backups/telegram/env"))


def load_creds():
    """Return {token, chat_id, source}. Never log the values."""
    paths = [ENV_PRIMARY] + _backup_env_paths()
    extra = os.environ.get("TELEGRAM_ENV_BACKUP")
    if extra:
        paths.append(extra)
    seen = set()
    for path in paths:
        if not path or path in seen or not os.path.isfile(path):
            continue
        seen.add(path)
        data = {}
        for line in open(path, encoding="utf-8"):
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, _, v = line.partition("=")
            data[k.strip()] = v.strip().strip('"').strip("'")
        tok, chat = data.get("TELEGRAM_BOT_TOKEN"), data.get("TELEGRAM_CHAT_ID")
        if tok and chat:
            return {"token": tok, "chat_id": chat, "source": "env-file"}
    raise FileNotFoundError("Telegram creds missing (TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID)")


def normalize_status(s):
    if not s:
        return OK
    s = str(s).strip()
    if s in STATUS_ALIASES:
        return STATUS_ALIASES[s]
    low = s.lower()
    for k, v in STATUS_ALIASES.items():
        if k.lower() == low or k in s:
            return v
    return OK


def bot_name(rec):
    """Prefer the queue item's channel; fall back to watcher / kind / key."""
    rec = rec or {}
    ch = str(rec.get("channel") or "").strip().lower()
    if ch in CHANNEL_BOTS:
        return CHANNEL_BOTS[ch]
    bot = rec.get("bot")
    if bot in KNOWN_BOTS:
        return bot
    blob = " ".join(str(rec.get(k) or "") for k in ("watcher", "kind", "message", "key")).lower()
    if any(x in blob for x in ("globeflip", "flipcut", "ggt", "gf_", "shorts_studio")):
        return "GlobeFlip"
    if any(x in blob for x in ("hidden", "hs_", "hiddensystems")):
        return "Hidden Systems"
    if any(x in blob for x in ("gymform", "rig3d", "fitness")):
        return "GymForm/Fitness Studio"
    return "Routinizer"


def map_status(rec, st=None, now=None):
    """Map an alert record to a status string, or None to skip."""
    kind = str(rec.get("kind") or "")
    sev = rec.get("severity") or "info"
    if rec.get("dry_run") or rec.get("mail") is False or kind in SKIP_KINDS:
        return None
    if kind == "watcher_restarted":
        return WARN
    if kind == "watcher_restart_failed":
        return FAIL
    text = f"{kind} {rec.get('message', '')}"
    if kind in FAIL_KINDS or FAIL_HINT.search(kind) or (sev == "error" and AUTH_RE.search(text)):
        return FAIL
    if kind in ASK_KINDS or ASK_HINT.search(kind):
        return ASK
    if kind in OK_KINDS:
        return OK
    if sev == "error":
        return FAIL
    if sev == "warn":
        return WARN
    return OK


def format_message(status, title, bot, action, when=None, result="", link="", todo=""):
    status = normalize_status(status)
    when = when or dt.datetime.now(KST)
    if when.tzinfo is None:
        when = when.replace(tzinfo=KST)
    when = when.astimezone(KST)
    title = sanitize_text(title)
    bot = sanitize_text(bot) or "Routinizer"
    action = sanitize_text(action)
    result = sanitize_result(result)
    link = sanitize_link(link)
    todo = sanitize_text(todo)
    lines = [
        f"{status} {title}".strip(),
        f"봇: {bot}",
        f"작업: {action}",
        f"시각: {when:%m/%d %H:%M} KST",
        f"결과: {result or '-'}",
    ]
    if link:
        lines.append(f"링크: {link}")
    lines.append(f"할 일: {todo or '없음'}")
    return "\n".join(lines)


def extract_link(rec):
    for k in ("link", "url", "studio_edit"):
        v = rec.get(k)
        if isinstance(v, str) and v.startswith("http"):
            return v.split()[0]
    blob = " ".join(str(rec.get(k) or "") for k in ("message", "text"))
    m = URL_RE.search(blob)
    return m.group(0) if m else ""


def should_send_now(item):
    """True when 중현 님 must see or tap this now (not the 21:00 digest)."""
    kind = str(item.get("kind") or "")
    if kind in COVER_WAIT_KINDS:
        return False
    if item.get("immediate") is True:
        return True
    status = item.get("status")
    stt = normalize_status(status) if status else map_status(item)
    if stt in (FAIL, ASK):
        return True
    if kind in IMMEDIATE_KINDS:
        return True
    link = item.get("link") or extract_link(item)
    blob = " ".join(str(item.get(k) or "") for k in ("link", "url", "message", "result", "text"))
    if INTENT_RE.search(link or "") or INTENT_RE.search(blob):
        return True
    if kind in LINK_IMMEDIATE_KINDS and (link or YT_RE.search(blob)):
        return True
    return False


def is_x_intent_item(item):
    kind = str(item.get("kind") or "")
    if kind in ("x_intent", "x_post") or item.get("x_intent"):
        return True
    link = item.get("link") or extract_link(item)
    return bool(INTENT_RE.search(link or ""))


def format_x_intent(link):
    return f"X에 바로 올리기: {link}"


X_SLOT_KO = {"post_1": "원글 1", "post_2": "원글 2"}


def format_x_intent_html(link, slot="", summary=""):
    """One-line summary + short tappable label instead of the raw intent URL."""
    import html as _h
    slot = (slot or "").strip()
    # Already-Korean labels from rz_stock_watch (e.g. '원글 1/2', '답글 1/3')
    if slot.startswith("원글") or slot.startswith("답글"):
        label = slot
    elif slot.startswith("reply_"):
        label = "답글 " + slot.split("_", 1)[1]
    else:
        label = X_SLOT_KO.get(slot, "X 글")
    summary = (summary or "").strip()
    if not summary:
        try:
            q = urllib.parse.urlparse(link).query
            body = (urllib.parse.parse_qs(q).get("text") or [""])[0]
        except Exception:
            body = ""
        first = body.strip().split("\n", 1)[0]
        summary = re.split(r"(?<=[.?!])\s", first, maxsplit=1)[0]
    if len(summary) > 80:
        summary = summary[:80] + "…"
    kind = "답글 달기" if "in_reply_to=" in link else "올리기"
    return (f"📝 <b>{_h.escape(label)}</b> · {_h.escape(summary)}\n"
            f'👉 <a href="{_h.escape(link, quote=True)}">{kind}</a>')


def item_from_alert(rec, now=None, st=None):
    rec = enrich_alert(rec)
    kind = str(rec.get("kind") or "")
    if kind in COVER_WAIT_KINDS and held_cover_video(rec):
        return None
    status = map_status(rec, st=st, now=now)
    if not status:
        return None
    title = KO_TITLE.get(kind, kind or "알림")
    result = humanize_result(rec)
    todo = ""
    if status == FAIL and AUTH_RE.search(f"{kind} {result}"):
        todo = "토큰 재인증"
    elif status == ASK:
        todo = "승인 또는 확인"
    elif status == FAIL and kind == "disk_critical":
        todo = "디스크 정리"
    item = {
        "status": status, "title": title, "bot": bot_name(rec),
        "action": title, "result": result, "link": extract_link(rec),
        "todo": todo, "kind": kind, "key": rec.get("key"),
        "at": (now or dt.datetime.now(KST)).isoformat(timespec="seconds"),
    }
    item["immediate"] = should_send_now(item)
    if item["immediate"] and not item.get("todo") and item["kind"] in LINK_IMMEDIATE_KINDS:
        item["todo"] = "링크 확인"
    return item



def normalize_bot(name):
    s = " ".join(str(name or "").strip().lower().split())
    return s.rstrip("?.!").strip()


def load_blocked_bots():
    """Editable block list; re-read each call. Seeds defaults only if the file is missing."""
    try:
        data = json.load(open(BLOCKED_PATH, encoding="utf-8"))
        raw = data.get("bots") if isinstance(data, dict) else data
        if isinstance(raw, list):
            return [str(x) for x in raw if str(x).strip()]
    except FileNotFoundError:
        try:
            os.makedirs(os.path.dirname(BLOCKED_PATH), exist_ok=True)
            rz.atomic_write_json(BLOCKED_PATH, {"bots": list(DEFAULT_BLOCKED_BOTS)})
        except OSError:
            pass
    except (OSError, ValueError):
        pass
    return list(DEFAULT_BLOCKED_BOTS)


def is_blocked(bot):
    target = normalize_bot(bot)
    if not target:
        return False
    return any(normalize_bot(n) == target for n in load_blocked_bots())


def purge_blocked_digest():
    """Mark queued items from blocked bots; never delete them."""
    d = _load_digest()
    n = 0
    for it in d.get("items") or []:
        if it.get("blocked"):
            continue
        if is_blocked(it.get("bot")):
            it["blocked"] = True
            it["blocked_at"] = dt.datetime.now(KST).isoformat(timespec="seconds")
            n += 1
    if n:
        _save_digest(d)
    return n


def active_digest_items(items=None):
    purge_blocked_digest()
    if items is None:
        items = (_load_digest().get("items") or [])
    out = []
    for it in items:
        if it.get("blocked") or it.get("skipped_hold") or is_blocked(it.get("bot")):
            continue
        out.append(it)
    return out


def digest_result_lines(items):
    """One line per bot, in first-seen order."""
    order, by = [], {}
    for it in items:
        if it.get("blocked") or it.get("skipped_hold") or is_blocked(it.get("bot")):
            continue
        bot = it.get("bot") or "Routinizer"
        if bot not in by:
            order.append(bot)
            by[bot] = []
        bit = f"{it.get('status', OK).split()[0]} {it.get('title') or it.get('action') or ''}".strip()
        res = (it.get("result") or "").strip()
        if res and res not in bit:
            bit = f"{bit} {res}" if len(bit) + len(res) < 180 else bit
        by[bot].append(bit)
    return [f"{bot}: " + " · ".join(by[bot]) for bot in order]


def format_digest(items, when=None):
    when = when or dt.datetime.now(KST)
    visible = [it for it in items if not (it.get("blocked") or it.get("skipped_hold") or is_blocked(it.get("bot")))]
    lines = digest_result_lines(visible)
    status = WARN if any(normalize_status(it.get("status")) == WARN for it in visible) else OK
    todos = [it.get("todo") for it in visible if it.get("todo")]
    return format_message(status, "일일 알림", "Routinizer", "일일 다이제스트",
                          when=when, result="\n".join(lines) or "오늘 알림 없음",
                          todo="; ".join(dict.fromkeys(todos)) if todos else "")


def _http(req, timeout=30):
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        try:
            body = json.loads(e.read() or b"{}")
        except ValueError:
            body = {}
        return e.code, body
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        return 0, {"error": type(e).__name__}


def send_text(text, dry_run=False, creds=None, disable_preview=False, html=False):
    """POST sendMessage. Never logs token or chat_id. Retries 429/5xx; else queues."""
    text = (text or "").strip() if html else sanitize_outgoing((text or "").strip())
    if len(text) > MAX_LEN and not html:
        text = text[:MAX_LEN - 20] + "\n…(잘림)"
    if dry_run:
        return {"sent": False, "dry_run": True, "chars": len(text), "disable_preview": bool(disable_preview)}
    try:
        creds = creds or load_creds()
    except FileNotFoundError as e:
        _fallback({"text": text, "reason": "creds_missing"})
        return {"sent": False, "error": "creds_missing", "queued": True}
    url = f"https://api.telegram.org/bot{creds['token']}/sendMessage"
    body = {"chat_id": creds["chat_id"], "text": text}
    if html:
        body["parse_mode"] = "HTML"
    if disable_preview:
        body["disable_web_page_preview"] = True
    payload = json.dumps(body).encode()
    wait = 1.0
    last = {}
    for attempt in range(5):
        req = urllib.request.Request(url, data=payload, method="POST",
                                     headers={"Content-Type": "application/json"})
        code, body = _http(req, 30)
        if code == 200 and body.get("ok"):
            return {"sent": True, "id": ((body.get("result") or {}).get("message_id"))}
        last = {"http": code, "error": (body.get("description") or body.get("error") or "")[:120]}
        if code == 429:
            retry = ((body.get("parameters") or {}).get("retry_after")) or wait
            time.sleep(min(float(retry), 30))
            wait = min(wait * 2, 30)
            continue
        if code >= 500 or code == 0:
            time.sleep(wait)
            wait = min(wait * 2, 30)
            continue
        break
    _fallback({"text": text, "reason": last.get("error") or f"http {last.get('http')}"})
    return {"sent": False, "queued": True, **last}


def _fallback(rec):
    path = _state_path("telegram_fallback.jsonl")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    rec = dict(rec, at=dt.datetime.now(KST).isoformat(timespec="seconds"))
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")


def retry_fallback(dry_run=False):
    path = _state_path("telegram_fallback.jsonl")
    try:
        lines = [l for l in open(path, encoding="utf-8") if l.strip()]
    except FileNotFoundError:
        return {"retried": 0}
    left, n = [], 0
    for line in lines:
        try:
            rec = json.loads(line)
        except ValueError:
            continue
        text = rec.get("text") or ""
        if not text:
            continue
        r = send_text(text, dry_run=dry_run)
        if r.get("sent") or dry_run:
            n += 1
        else:
            left.append(rec)
    if not dry_run:
        with open(path, "w", encoding="utf-8") as f:
            for rec in left:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return {"retried": n, "remaining": len(left)}


def _load_digest():
    p = _state_path("telegram_digest.json")
    return json.load(open(p, encoding="utf-8")) if os.path.isfile(p) else {"items": []}


def _save_digest(d):
    rz.atomic_write_json(_state_path("telegram_digest.json"), d)


def _cover_day_key(item, now=None):
    """kind:videoId:YYYY-MM-DD in KST, for one cover-wait alert per video per day."""
    now = now or dt.datetime.now(KST)
    day = None
    at = (item or {}).get("at")
    if at:
        try:
            t = dt.datetime.fromisoformat(str(at).replace("Z", "+00:00"))
            if t.tzinfo is None:
                t = t.replace(tzinfo=KST)
            day = t.astimezone(KST).strftime("%Y-%m-%d")
        except ValueError:
            day = None
    if not day:
        if now.tzinfo is None:
            now = now.replace(tzinfo=KST)
        day = now.astimezone(KST).strftime("%Y-%m-%d")
    vid = video_id_of(item) or str((item or {}).get("key") or "")
    return f"{(item or {}).get('kind')}:{vid}:{day}"


def queue_digest(item):
    if is_blocked((item or {}).get("bot")):
        return None
    if (item or {}).get("kind") in COVER_WAIT_KINDS and held_cover_video(item):
        return None
    d = _load_digest()
    items = d.setdefault("items", [])
    if (item or {}).get("kind") in COVER_WAIT_KINDS:
        key = _cover_day_key(item)
        for it in items:
            if it.get("skipped_hold") or it.get("blocked"):
                continue
            if it.get("kind") in COVER_WAIT_KINDS and _cover_day_key(it) == key:
                return it
    items.append(item)
    _save_digest(d)
    return item


def repair_cover_digest():
    """Rewrite queued cover-wait items (bot + wording) and skip held videoIds. Never deletes."""
    d = _load_digest()
    changed = 0
    for it in d.get("items") or []:
        kind = str(it.get("kind") or "")
        res = str(it.get("result") or "")
        looks = kind in COVER_WAIT_KINDS or res == "썸네일이 필요해요" or it.get("title") in ("썸네일 필요", "커버 필요")
        if not looks:
            continue
        it2 = enrich_alert(it)
        if kind not in COVER_WAIT_KINDS:
            it2["kind"] = kind or "thumb_needed"
        if held_cover_video(it2):
            if not it.get("skipped_hold"):
                it["skipped_hold"] = True
                it["skipped_hold_at"] = dt.datetime.now(KST).isoformat(timespec="seconds")
                changed += 1
            continue
        new_bot = bot_name(it2)
        new_res = humanize_result(it2)
        if it.get("bot") != new_bot or it.get("result") != new_res:
            it["bot"] = new_bot
            it["result"] = new_res
            if it2.get("channel"):
                it["channel"] = it2["channel"]
            changed += 1
    if changed:
        _save_digest(d)
    return changed


def flush_digest(dry_run=False, now=None):
    now = now or dt.datetime.now(KST)
    purge_blocked_digest()
    d = _load_digest()
    all_items = list(d.get("items") or [])
    items = active_digest_items(all_items)
    kept = [it for it in all_items if it.get("blocked") or it.get("skipped_hold") or is_blocked(it.get("bot"))]
    for it in kept:
        if it.get("blocked") or is_blocked(it.get("bot")):
            it["blocked"] = True
    if not items:
        if kept and not dry_run:
            _save_digest({"items": kept, "last_flush": d.get("last_flush")})
        return {"sent": False, "empty": True, "blocked_kept": len(kept)}
    text = format_digest(items, when=now)
    r = send_text(text, dry_run=dry_run)
    if r.get("sent") or dry_run:
        if not dry_run:
            _save_digest({"items": kept, "last_flush": now.isoformat(timespec="seconds")})
        r["count"] = len(items)
        r["bots"] = sorted({it.get("bot") for it in items})
        r["blocked_kept"] = len(kept)
    return r


def notify(item, dry_run=False, force=False):
    """Send immediately if should_send_now/force; X intent is a single-line message."""
    status = normalize_status(item.get("status"))
    item = dict(item, status=status)
    if is_blocked(item.get("bot")):
        return {"sent": False, "blocked": True, "queued": False}
    if is_x_intent_item(item):
        link = item.get("link") or extract_link(item)
        link = sanitize_link(link)
        text = format_x_intent_html(link, item.get("result") or "", item.get("summary") or "")
        r = send_text(text, dry_run=dry_run, disable_preview=True, html=True)
        r["immediate"] = True
        r["x_intent"] = True
        r["text"] = text if dry_run else None
        return r
    text = format_message(status, item.get("title") or item.get("action") or "알림",
                          item.get("bot") or "Routinizer", item.get("action") or item.get("title") or "알림",
                          result=item.get("result") or "", link=item.get("link") or "",
                          todo=item.get("todo") or "")
    if force or should_send_now(item):
        r = send_text(text, dry_run=dry_run)
        r["immediate"] = True
        r["text"] = text if dry_run else None
        return r
    queue_digest(item)
    return {"sent": False, "queued": True, "digest": True, "text": text if dry_run else None}


def _latest_weekly_summary():
    paths = sorted(glob.glob("/workspace/next6/weekly_summary_*.json"))
    return json.load(open(paths[-1], encoding="utf-8")) if paths else None, (paths[-1] if paths else None)


def _short_date(s):
    s = str(s or "")
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})", s)
    if m:
        return f"{int(m.group(2))}/{int(m.group(3))}"
    return s


def _pct(v):
    try:
        n = float(v)
    except (TypeError, ValueError):
        return ""
    if n > 0:
        return f"+{n:g}%"
    return f"{n:g}%"


def compose_weekly(now=None):
    now = now or dt.datetime.now(KST)
    parts = []
    summary, _path = _latest_weekly_summary()
    if summary:
        t = (summary.get("totals") or {})
        cur, pct = t.get("this") or {}, t.get("change_pct") or {}
        week = summary.get("week") or {}
        top = (summary.get("top_videos_this_week") or [{}])[0]
        span = f"{_short_date(week.get('startDate'))}~{_short_date(week.get('endDate'))}".strip("~")
        line = f"GlobeFlip {span} 조회 {cur.get('views', 0)}"
        ch = _pct(pct.get("views"))
        if ch:
            line += f" (전주 대비 {ch})"
        bits = []
        if cur.get("subscribersGained") is not None:
            bits.append(f"구독 {cur.get('subscribersGained'):+d}" if isinstance(cur.get("subscribersGained"), int)
                        else f"구독 {cur.get('subscribersGained')}")
        if cur.get("likes") is not None:
            bits.append(f"좋아요 {cur.get('likes')}")
        if cur.get("averageViewPercentage") is not None:
            bits.append(f"평균 시청 {cur.get('averageViewPercentage')}%")
        if bits:
            line += ", " + ", ".join(bits)
        parts.append(line)
        title = sanitize_text((top.get("title") or "").strip())
        if title:
            views = top.get("week_views")
            parts.append(f"이번 주 상위: {title[:40]}" + (f" {views}회" if views is not None else ""))
    hs = {}
    try:
        hs = json.load(open(os.path.join(ROOT, "state", "hidden_slot_stats.json"), encoding="utf-8"))
    except (OSError, ValueError):
        hs = {}
    if hs.get("summary"):
        s = sanitize_text(hs["summary"])
        if s:
            parts.append(s)
    else:
        vids = hs.get("videos") or {}
        n_pub = sum(1 for v in vids.values() if v.get("privacyStatus") == "public")
        parts.append(f"Hidden Systems 추적 {len(vids)}편, 공개 {n_pub}편")
    if not parts:
        parts.append("이번 주 통계가 아직 없어요")
    return format_message(OK, "주간 성과", "Routinizer", "채널 주간 요약",
                          when=now, result="\n".join(parts))


def send_weekly(dry_run=False, now=None):
    return send_text(compose_weekly(now=now), dry_run=dry_run)


def maybe_flush(now=None, dry_run=False, st=None):
    """If local time is past 21:00 KST and today's digest is pending, flush. Weekly on Monday after 21:00."""
    now = now or dt.datetime.now(KST)
    st = st if st is not None else {}
    out = {}
    day = now.strftime("%Y-%m-%d")
    if now.hour >= DIGEST_HOUR and st.get("last_digest_day") != day:
        items = active_digest_items()
        if items:
            out["digest"] = flush_digest(dry_run=dry_run, now=now)
            if out["digest"].get("sent") or dry_run:
                st["last_digest_day"] = day
        else:
            st["last_digest_day"] = day
            out["digest"] = {"empty": True}
    week = now.strftime("%G-W%V")
    if now.isoweekday() == WEEKLY_WEEKDAY and now.hour >= DIGEST_HOUR and st.get("last_weekly") != week:
        out["weekly"] = send_weekly(dry_run=dry_run, now=now)
        if out["weekly"].get("sent") or dry_run:
            st["last_weekly"] = week
    return out


def _cli_report(item, dry_run=False, force=False):
    r = notify(item, dry_run=dry_run, force=force)
    if r.get("blocked"):
        print("blocked")
        return 0
    word = "sent" if (r.get("immediate") or r.get("sent")) else "queued"
    print(word)
    return 0


def main():
    # Subcommands kept for Routinizer internals (flush-digest / weekly / retry-fallback / send).
    if len(sys.argv) > 1 and sys.argv[1] in ("send", "flush-digest", "weekly", "retry-fallback"):
        ap = argparse.ArgumentParser()
        sub = ap.add_subparsers(dest="cmd", required=True)
        s = sub.add_parser("send")
        s.add_argument("--status", default="완료")
        s.add_argument("--title", required=True)
        s.add_argument("--bot", default="Routinizer")
        s.add_argument("--action", default="")
        s.add_argument("--task", default="")
        s.add_argument("--result", default="")
        s.add_argument("--link", default="")
        s.add_argument("--todo", default="")
        s.add_argument("--now", action="store_true")
        s.add_argument("--immediate", action="store_true")
        s.add_argument("--dry-run", action="store_true")
        sub.add_parser("flush-digest").add_argument("--dry-run", action="store_true")
        sub.add_parser("weekly").add_argument("--dry-run", action="store_true")
        sub.add_parser("retry-fallback").add_argument("--dry-run", action="store_true")
        a = ap.parse_args()
        if a.cmd == "send":
            item = dict(status=normalize_status(a.status), title=a.title, bot=a.bot,
                        action=a.task or a.action or a.title, result=a.result, link=a.link, todo=a.todo)
            sys.exit(_cli_report(item, dry_run=a.dry_run, force=a.now or a.immediate or bool(a.link)))
        if a.cmd == "flush-digest":
            print(json.dumps(flush_digest(dry_run=a.dry_run), ensure_ascii=False)); return
        if a.cmd == "weekly":
            print(json.dumps(send_weekly(dry_run=a.dry_run), ensure_ascii=False)); return
        print(json.dumps(retry_fallback(dry_run=a.dry_run), ensure_ascii=False)); return

    ap = argparse.ArgumentParser(description="Notify 중현 님 via the shared Telegram bot.")
    ap.add_argument("--status", required=True, help="✅ 완료 | ⚠️ 주의 | ❌ 실패 | 🙋 결정 필요")
    ap.add_argument("--title", required=True)
    ap.add_argument("--bot", default="Routinizer", help="GlobeFlip | Hidden Systems | GymForm/Fitness Studio | Influencer Manager | Routinizer")
    ap.add_argument("--task", default="")
    ap.add_argument("--action", default="", help=argparse.SUPPRESS)
    ap.add_argument("--result", default="")
    ap.add_argument("--link", default="")
    ap.add_argument("--todo", default="")
    ap.add_argument("--immediate", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    item = dict(status=normalize_status(a.status), title=a.title, bot=a.bot,
                action=a.task or a.action or a.title, result=a.result, link=a.link, todo=a.todo)
    sys.exit(_cli_report(item, dry_run=a.dry_run, force=a.immediate or bool(a.link)))


if __name__ == "__main__":
    main()
