#!/usr/bin/env python3
"""Routinizer stock watcher (does not modify Stock Manager).

Reads /home/box/routinizer/state/stock_watchlist.json every run.
Price + EDGAR + earnings: 01:00 and 07:00 KST. Yahoo chart only (no Toss):
  https://query1.finance.yahoo.com/v8/finance/chart/{T}?interval=1d&range=10d
New events go to ai_queue/stock_manager.jsonl. There is no in-process SendToAgent;
a relay line is also appended to state/notify_stock_manager.jsonl (same pattern as
notify_globeflip.jsonl). The parent must wake Stock Manager when new lines appear.

X posts: poll /workspace/xposts/YYYY-MM-DD/ every few minutes. Process a day only
after done.flag exists, once. Send post_1 immediately, then replies every 15 min,
and post_2 at 12:30 KST the same day (or last reply + 30 min if 12:30 is not
later than that, so post_2 never precedes or interleaves replies). Each
Telegram message is a one-line summary plus a short "올리기/답글 달기" link
(no preview). QC: posts fail on a link, a hashtag, or ≥3 cashtags; replies
fail on those plus >280 characters.

CLI: rz_stock_watch.py [--interval 180] [--once] [--dry-run]
"""
from __future__ import annotations

import argparse, datetime as dt, json, os, re, sys, time, urllib.error, urllib.parse, urllib.request, xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, HERE)
import rz_common as rz  # noqa: E402
import notify_telegram as NT  # noqa: E402

NAME = "rz_stock_watch"
KST = rz.KST
ROOT = rz.ROOT
WATCHLIST = os.environ.get("STOCK_WATCHLIST", os.path.join(ROOT, "state", "stock_watchlist.json"))
XPOSTS = os.environ.get("STOCK_XPOSTS", "/workspace/xposts")
QUEUE = os.path.join(ROOT, "ai_queue", "stock_manager.jsonl")
NOTIFY_SM = os.path.join(ROOT, "state", "notify_stock_manager.jsonl")
TICKERS_URL = "https://www.sec.gov/files/company_tickers.json"
YAHOO_CHART = "https://query1.finance.yahoo.com/v8/finance/chart/{ticker}?interval=1d&range=10d"
SEC_UA = (os.environ.get("SEC_UA") or "Routinizer/1.0 (daily25310@gmail.com)").strip()
YH_UA = "Mozilla/5.0 (compatible; Routinizer/1.0; +https://finance.yahoo.com)"
FORM_KEEP = {
    "8-K", "8-K/A", "10-Q", "10-Q/A", "10-K", "10-K/A", "S-1", "S-1/A", "S-3", "S-3/A",
    "SC 13D", "SC 13D/A",
}
FORM4_TICKERS = {"ONDS", "PLTR"}
FORM4_MIN = 1_000_000.0
XPOST_GAP_H = 3.5  # unused by new schedule; kept for call compatibility
XPOST_REPLY_GAP_MIN = 15
XPOST_POST2_AFTER_REPLY_MIN = 30
XPOST_POST2_CLOCK = dt.time(12, 30)
DAY_DIR_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
LINK_RE = re.compile(r"https?://|www\.", re.I)
HASH_RE = re.compile(r"(?<![A-Za-z0-9_])#[A-Za-z0-9_]+")
CASH_RE = re.compile(r"(?<![A-Za-z0-9])\$[A-Z]{1,5}\b")


def qc_post(text):
    text = text or ""
    reasons = []
    if LINK_RE.search(text):
        reasons.append("link")
    if HASH_RE.search(text):
        reasons.append("hashtag")
    if len(CASH_RE.findall(text)) >= 3:
        reasons.append("cashtags")
    return {"ok": not reasons, "reasons": reasons}


def qc_reply(text):
    r = qc_post(text)
    if len(text or "") > 280:
        r["reasons"] = list(r["reasons"]) + ["over_280"]
        r["ok"] = False
    return r


def intent_url(text, reply=False):
    text = text or ""
    if reply:
        first, _, rest = text.partition("\n")
        tid = first.strip()
        if tid.isdigit():
            return ("https://x.com/intent/tweet?in_reply_to=" + tid + "&text="
                    + urllib.parse.quote(rest.strip(), safe=""))
    return "https://x.com/intent/tweet?text=" + urllib.parse.quote(text, safe="")


def load_watchlist(path=None):
    path = path or WATCHLIST
    return json.load(open(path, encoding="utf-8"))


def tickers_of(wl):
    out, seen = [], set()
    for t in list(wl.get("holdings") or []) + list(wl.get("watch") or []) + list((wl.get("rules") or {})):
        t = str(t).upper().strip()
        if t and t not in seen:
            seen.add(t)
            out.append(t)
    return out


def _http_json(url, ua, timeout=30):
    req = urllib.request.Request(url, headers={"User-Agent": ua, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.status, json.loads(r.read() or b"{}")


def _http_text(url, ua=None, timeout=30):
    req = urllib.request.Request(url, headers={"User-Agent": ua or SEC_UA, "Accept": "application/xml,text/xml,*/*"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")


def fetch_chart(ticker, http=_http_json):
    url = YAHOO_CHART.format(ticker=urllib.parse.quote(ticker))
    code, body = http(url, YH_UA, 30)
    res = ((body.get("chart") or {}).get("result") or [None])[0]
    if code != 200 or not res:
        return None
    meta = res.get("meta") or {}
    quote = ((res.get("indicators") or {}).get("quote") or [{}])[0]
    closes = [c for c in (quote.get("close") or []) if c is not None]
    highs = [h for h in (quote.get("high") or []) if h is not None]
    if not closes:
        px = meta.get("regularMarketPrice")
        if px is None:
            return None
        closes = [px]
    price = float(closes[-1])
    prev = float(closes[-2]) if len(closes) >= 2 else float(meta.get("chartPreviousClose") or meta.get("previousClose") or price)
    window = highs[-5:] if highs else closes[-5:]
    high_5d = max(window) if window else price
    chg = (price / prev - 1.0) * 100.0 if prev else 0.0
    return {"ticker": ticker, "price": price, "prev_close": prev, "change_pct": chg, "high_5d": float(high_5d)}


def eval_price(snap, wl):
    """-> list of {ticker, condition, price, change_pct, url}."""
    if not snap:
        return []
    t = snap["ticker"]
    rule = (wl.get("rules") or {}).get(t) or {}
    price, chg, high = snap["price"], snap["change_pct"], snap["high_5d"]
    url = f"https://finance.yahoo.com/quote/{t}"
    out = []
    if rule.get("below") is not None and price < float(rule["below"]):
        out.append({"ticker": t, "kind": "price", "condition": f"below_{rule['below']}", "price": price, "change_pct": round(chg, 2), "url": url})
    down = rule.get("down_pct")
    if down is not None and chg <= -float(down):
        out.append({"ticker": t, "kind": "price", "condition": f"down_{int(down) if float(down)==int(down) else down}pct",
                    "price": price, "change_pct": round(chg, 2), "url": url})
    lim = float(wl.get("down_from_5d_high_pct") or 15)
    if high and (price / high - 1.0) * 100.0 <= -lim:
        out.append({"ticker": t, "kind": "price", "condition": f"down_{int(lim)}pct_5d_high",
                    "price": price, "change_pct": round(chg, 2), "url": url})
    return out


def _local(tag):
    return tag.rsplit("}", 1)[-1]


def _child_val(el, name):
    for c in el.iter():
        if _local(c.tag) == name:
            inner = None
            for v in list(c):
                if _local(v.tag) == "value" and (v.text or "").strip():
                    inner = v.text.strip()
            return inner or ((c.text or "").strip() or None)
    return None


def form4_sale_value(xml_text):
    """Sum of non-derivative sale (code D) share * price in a Form 4 XML body."""
    root = ET.fromstring(xml_text)
    total = 0.0
    for el in root.iter():
        if _local(el.tag) != "nonDerivativeTransaction":
            continue
        code = (_child_val(el, "transactionAcquiredDisposedCode") or "").strip().upper()
        if code != "D":
            continue
        try:
            shares = float(_child_val(el, "transactionShares") or 0)
            px = float(_child_val(el, "transactionPricePerShare") or 0)
        except ValueError:
            continue
        total += shares * px
    return total


def normalize_form(form):
    """Canonical SEC form id: 'SCHEDULE 13G/A' -> 'SC 13G/A'. Compare both sides with this."""
    s = re.sub(r"\s+", " ", (form or "").strip())
    s = re.sub(r"(?i)^SCHEDULE\s+", "SC ", s)
    return s


def canonical_form(form):
    n = normalize_form(form)
    if n.upper().startswith("424B"):
        return n.upper()
    for keep in FORM_KEEP:
        if normalize_form(keep).casefold() == n.casefold():
            return keep
    return n


def match_form(form):
    n = normalize_form(form)
    if n.upper().startswith("424B"):
        return True
    return any(normalize_form(k).casefold() == n.casefold() for k in FORM_KEEP)


def normalize_accession(accn):
    s = (accn or "").strip()
    if re.fullmatch(r"\d{18}", s):
        return f"{s[:10]}-{s[10:12]}-{s[12:]}"
    return s


def accession_from_url(url):
    m = re.search(r"/edgar/data/\d+/(\d{18})(?:/|$)", url or "")
    if m:
        return normalize_accession(m.group(1))
    m = re.search(r"/edgar/data/\d+/(\d{10}-\d{2}-\d{6})(?:/|$)", url or "")
    if m:
        return m.group(1)
    return ""


def edgar_cutoff_date(now, st):
    """Inclusive filingDate floor: last successful EDGAR check's date, or now-7 days on first run."""
    raw = st.get("last_edgar_check")
    if raw:
        try:
            when = dt.datetime.fromisoformat(str(raw))
            if when.tzinfo is None:
                when = when.replace(tzinfo=KST)
            return when.astimezone(KST).date()
        except ValueError:
            pass
    return now.astimezone(KST).date() - dt.timedelta(days=7)


def seed_seen_filings(st, queue_path=None, notify_path=None):
    """Mark accessions already in the queue (or notify log) as fired so they are not re-queued."""
    if st.get("fired_accessions_seeded"):
        return st
    fired = st.setdefault("fired", {})
    for path in (queue_path or QUEUE, notify_path or NOTIFY_SM):
        try:
            fh = open(path, encoding="utf-8")
        except OSError:
            continue
        with fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    rec = json.loads(line)
                except ValueError:
                    continue
                if rec.get("kind") != "filing":
                    continue
                accn = normalize_accession(rec.get("accession") or "") or accession_from_url(rec.get("url") or "")
                if accn:
                    fired[f"filing:{accn}"] = True
    st["fired_accessions_seeded"] = True
    return st


def cik_for(ticker, table):
    t = ticker.upper()
    for rec in (table.values() if isinstance(table, dict) else table):
        if isinstance(rec, dict) and str(rec.get("ticker") or "").upper() == t:
            return int(rec["cik_str"])
    return None


def filing_url(cik, accn, doc):
    accn_fs = (accn or "").replace("-", "")
    return f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{accn_fs}/{doc}"


def eval_filings(ticker, cik, submissions, fetch_xml=None, cutoff_date=None):
    recent = (submissions or {}).get("filings", {}).get("recent") or {}
    forms = recent.get("form") or []
    accns = recent.get("accessionNumber") or []
    docs = recent.get("primaryDocument") or []
    dates = recent.get("filingDate") or []
    out = []
    for i, form in enumerate(forms):
        accn = normalize_accession(accns[i] if i < len(accns) else "")
        doc = docs[i] if i < len(docs) else ""
        filed = dates[i] if i < len(dates) else ""
        if cutoff_date is not None:
            try:
                fd = dt.date.fromisoformat(str(filed)[:10])
            except ValueError:
                continue
            if fd < cutoff_date:
                continue
        url = filing_url(cik, accn, doc)
        rec_extra = {"filed": filed or None, "accession": accn or None}
        if normalize_form(form) == "4" or (form or "").strip() == "4":
            if ticker.upper() not in FORM4_TICKERS or not fetch_xml:
                continue
            try:
                xml = fetch_xml(url)
                val = form4_sale_value(xml)
            except Exception:
                continue
            if val >= FORM4_MIN:
                out.append({"ticker": ticker, "kind": "filing", "condition": f"form4_sale_{int(val)}",
                            "price": None, "change_pct": None, "url": url, **rec_extra})
            continue
        if match_form(form):
            canon = canonical_form(form)
            out.append({"ticker": ticker, "kind": "filing", "condition": f"form_{canon}",
                        "price": None, "change_pct": None, "url": url, **rec_extra})
    return out


def eval_earnings(wl, now):
    out = []
    for ev in wl.get("events") or []:
        if (ev.get("kind") or "") != "earnings":
            continue
        at = ev.get("at_kst") or ""
        try:
            when = dt.datetime.fromisoformat(at)
        except ValueError:
            continue
        if when.tzinfo is None:
            when = when.replace(tzinfo=KST)
        if now.astimezone(KST).date() == when.astimezone(KST).date() and now.hour >= when.hour:
            t = str(ev.get("ticker") or "").upper()
            out.append({"ticker": t, "kind": "earnings", "condition": "earnings",
                        "price": None, "change_pct": None,
                        "url": f"https://finance.yahoo.com/quote/{t}"})
    return out


def fire_key(now, rec):
    if rec.get("kind") == "filing":
        accn = normalize_accession(rec.get("accession") or "") or accession_from_url(rec.get("url") or "")
        if accn:
            return f"filing:{accn}"
    return f"{now:%Y-%m-%d}:{rec['ticker']}:{rec['kind']}:{rec['condition']}"


def enqueue(rec, now, dry=False):
    line = {
        "ts": now.isoformat(timespec="seconds"),
        "ticker": rec["ticker"], "kind": rec["kind"], "condition": rec["condition"],
        "price": rec.get("price"), "change_pct": rec.get("change_pct"), "url": rec.get("url"),
    }
    if rec.get("kind") == "filing":
        line["filed"] = rec.get("filed")
        line["accession"] = rec.get("accession") or accession_from_url(rec.get("url") or "") or None
    if not dry:
        os.makedirs(os.path.dirname(QUEUE), exist_ok=True)
        with open(QUEUE, "a", encoding="utf-8") as f:
            f.write(json.dumps(line, ensure_ascii=False) + "\n")
        if rec.get("kind") == "filing":
            return line  # 11/11 owner: filings are queue-only (no Telegram, no Stock Manager relay)
        os.makedirs(os.path.dirname(NOTIFY_SM), exist_ok=True)
        relay = dict(at=line["ts"], to="Stock Manager", **line,
                     text=f"{line['ticker']} {line['kind']} {line['condition']}")
        with open(NOTIFY_SM, "a", encoding="utf-8") as f:
            f.write(json.dumps(relay, ensure_ascii=False) + "\n")
    return line


def describe_condition(cond):
    cond = str(cond or "")
    if cond == "earnings":
        return "실적 발표일이에요"
    m = re.fullmatch(r"below_([0-9.]+)", cond)
    if m:
        return f"{m.group(1)}달러 아래로 떨어졌어요"
    m = re.fullmatch(r"down_([0-9.]+)pct_5d_high", cond)
    if m:
        return f"5일 고점 대비 {m.group(1)}% 이상 하락했어요"
    m = re.fullmatch(r"down_([0-9.]+)pct", cond)
    if m:
        return f"전일 대비 {m.group(1)}% 이상 하락했어요"
    m = re.fullmatch(r"form4_sale_.*", cond)
    if m:
        return "내부자 매도 공시가 나왔어요"
    m = re.fullmatch(r"form_(.+)", cond)
    if m:
        return f"{m.group(1)} 공시가 나왔어요"
    return cond


def event_result(rec):
    ticker = rec.get("ticker") or ""
    line = f"{ticker}, {describe_condition(rec.get('condition'))}" if ticker else describe_condition(rec.get("condition"))
    if rec.get("price") is not None:
        ch = rec.get("change_pct")
        chs = f" ({ch}%)" if ch is not None else ""
        line += f" 현재 {rec['price']:.2f}달러{chs}"
    return line


def notify_event(rec, now, dry=False, notify=None):
    title = {"price": "매수 알림", "filing": "공시", "earnings": "실적"}.get(rec["kind"], rec["kind"])
    item = {
        "status": NT.WARN, "title": title, "bot": "Routinizer", "action": title,
        "result": event_result(rec), "link": "", "todo": "확인",
        "kind": "buy_alert" if rec["kind"] == "price" else rec["kind"],
        "immediate": True,
    }
    fn = notify or NT.notify
    return fn(item, dry_run=dry)


def read_xpost_text(path):
    raw = open(path, encoding="utf-8").read()
    if path.endswith(".json"):
        try:
            d = json.loads(raw)
            return (d.get("text") or d.get("body") or raw).strip()
        except ValueError:
            pass
    return raw.strip()


def list_day_items(folder):
    posts, replies = {}, []
    for name in sorted(os.listdir(folder)):
        if name == "done.flag" or name.endswith(".log") or name.endswith(".png") or name.endswith(".jpg"):
            continue
        path = os.path.join(folder, name)
        if not os.path.isfile(path):
            continue
        low = name.lower()
        if low.startswith("post_1") or low.startswith("post1."):
            posts["post_1"] = path
        elif low == "post.txt":
            posts.setdefault("post_1", path)
        if low.startswith("post_2") or low.startswith("post2."):
            posts["post_2"] = path
        if low.startswith("reply"):
            replies.append(path)
    return posts, replies



def xpost_first_sentence(text, limit=80):
    """First line, first sentence, capped — used when summary.json has no slot."""
    first = (text or "").strip().split("\n", 1)[0].strip()
    summary = re.split(r"(?<=[.?!])\s", first, maxsplit=1)[0].strip() if first else ""
    if len(summary) > limit:
        return summary[:limit] + "…"
    return summary


def load_xpost_summaries(folder):
    try:
        with open(os.path.join(folder, "summary.json"), encoding="utf-8") as f:
            raw = json.load(f) or {}
    except (OSError, ValueError):
        raw = {}
    if not isinstance(raw, dict):
        return {}
    return {str(k): str(v or "").strip() for k, v in raw.items()}


def xpost_label(slot, items):
    """Telegram result label: '원글 1/2', '답글 1/3' (n/total by type)."""
    slot = str(slot or "")
    posts = [it for it in items if str(it.get("slot") or "").startswith("post_")]
    replies = [it for it in items if str(it.get("slot") or "").startswith("reply")]
    if slot.startswith("post_"):
        try:
            idx = int(slot.split("_", 1)[1])
        except (IndexError, ValueError):
            idx = 1
        return f"원글 {idx}/{len(posts) or 1}"
    if slot.startswith("reply"):
        rest = slot[5:]
        if rest.startswith("_"):
            rest = rest[1:]
        try:
            idx = int(rest)
        except ValueError:
            idx = 1
        return f"답글 {idx}/{len(replies) or 1}"
    return slot


def xpost_post2_at(now, last_reply_at=None):
    """12:30 KST same day, or last reply + 30 min if 12:30 is not later than that.

    If there are no replies and 12:30 has already passed (or is now), use now + 30 min
    so post_2 does not go out at the same instant as post_1.
    """
    if now.tzinfo is None:
        now = now.replace(tzinfo=KST)
    noon = now.replace(hour=XPOST_POST2_CLOCK.hour, minute=XPOST_POST2_CLOCK.minute,
                       second=0, microsecond=0)
    if last_reply_at is not None:
        if last_reply_at.tzinfo is None:
            last_reply_at = last_reply_at.replace(tzinfo=now.tzinfo)
        earliest = last_reply_at + dt.timedelta(minutes=XPOST_POST2_AFTER_REPLY_MIN)
        return noon if noon > earliest else earliest
    if noon > now:
        return noon
    return now + dt.timedelta(minutes=XPOST_POST2_AFTER_REPLY_MIN)


def schedule_xposts(day, folder, now, gap_h=XPOST_GAP_H):
    # gap_h is accepted for compatibility; timing no longer uses the 3.5 h window.
    posts, replies = list_day_items(folder)
    if now.tzinfo is None:
        now = now.replace(tzinfo=KST)
    t0 = now
    items = []
    if posts.get("post_1"):
        items.append({"slot": "post_1", "path": posts["post_1"], "at": t0, "qc": "post"})
    last_reply = None
    for i, path in enumerate(replies):
        when = t0 + dt.timedelta(minutes=XPOST_REPLY_GAP_MIN * (i + 1))
        last_reply = when
        items.append({"slot": f"reply_{i+1}", "path": path, "at": when, "qc": "reply"})
    if posts.get("post_2"):
        t2 = xpost_post2_at(now, last_reply)
        items.append({"slot": "post_2", "path": posts["post_2"], "at": t2, "qc": "post"})
    summaries = load_xpost_summaries(folder)
    out = []
    for it in items:
        text = read_xpost_text(it["path"])
        gate = qc_post(text) if it["qc"] == "post" else qc_reply(text)
        summary = summaries.get(it["slot"]) or xpost_first_sentence(text)
        out.append({
            "id": f"{day}:{it['slot']}", "day": day, "slot": it["slot"],
            "at": it["at"].isoformat(timespec="seconds"), "text": text,
            "qc_ok": gate["ok"], "qc_reasons": gate["reasons"], "sent": False,
            "summary": summary[:80] if len(summary) > 80 else summary,
        })
    return out


QC_KO = {"hashtag": "해시태그", "link": "링크", "cashtags": "캐시태그", "over_280": "글자 수"}


def x_qc_result(it):
    reasons = ", ".join(QC_KO.get(r, r) for r in (it.get("qc_reasons") or []) if r)
    line = "오늘 올릴 X 글이 규칙을 어겼어요"
    return f"{line} ({reasons})" if reasons else line


def send_xpost_item(it, dry=False, notify=None, siblings=None):
    if it.get("sent"):
        return {"skipped": True}
    if not it.get("qc_ok"):
        item = {
            "status": NT.FAIL, "title": "X QC 실패", "bot": "Routinizer",
            "action": "X QC", "result": x_qc_result(it),
            "kind": "qa_fail", "immediate": True, "todo": "본문 수정",
        }
        (notify or NT.notify)(item, dry_run=dry)
        it["sent"] = True
        it["qc_failed"] = True
        return {"qc_failed": True, "reasons": it.get("qc_reasons")}
    is_reply = str(it.get("slot") or "").startswith("reply_")
    url = intent_url(it.get("text") or "", reply=is_reply)
    body = it.get("text") or ""
    if is_reply:
        first, _, rest = body.partition("\n")
        if first.strip().isdigit():
            body = rest.strip()
    item = {"status": NT.OK, "title": "X 업로드", "bot": "Routinizer", "action": "X 업로드",
            "result": xpost_label(it.get("slot"), siblings or [it]),
            "summary": it.get("summary") or xpost_first_sentence(body),
            "link": url, "kind": "x_intent", "immediate": True}
    r = (notify or NT.notify)(item, dry_run=dry)
    it["sent"] = True
    it["url"] = url
    return r


def due_scan_slot(now, st):
    if now.hour not in (1, 7):
        return None
    slot = f"{now:%Y-%m-%d}T{now.hour:02d}"
    if st.get("last_scan_slot") == slot:
        return None
    return slot


def process_xposts(now, st, root=None, dry=False, notify=None, gap_h=XPOST_GAP_H):
    root = root or XPOSTS
    sent = []
    if os.path.isdir(root):
        today = now.date()
        for name in sorted(os.listdir(root)):
            if not DAY_DIR_RE.match(name):
                continue
            day = dt.date.fromisoformat(name)
            if day < today - dt.timedelta(days=1):
                continue
            folder = os.path.join(root, name)
            if not os.path.isfile(os.path.join(folder, "done.flag")):
                continue
            done = set(st.get("processed_xpost_days") or [])
            if name in done:
                continue
            planned = schedule_xposts(name, folder, now, gap_h=gap_h)
            st.setdefault("xpost_sends", []).extend(planned)
            st.setdefault("processed_xpost_days", []).append(name)
    sends = st.get("xpost_sends") or []
    for it in sends:
        if it.get("sent"):
            continue
        try:
            when = dt.datetime.fromisoformat(it["at"])
        except (KeyError, ValueError):
            continue
        if when.tzinfo is None:
            when = when.replace(tzinfo=KST)
        if when <= now:
            day_items = [x for x in sends if x.get("day") == it.get("day")] or sends
            sent.append(send_xpost_item(it, dry=dry, notify=notify, siblings=day_items))
    return sent


def scan_markets(now, st, wl, dry=False, fetch_chart_fn=fetch_chart, http=_http_json, fetch_xml=None, notify=None):
    fired = st.setdefault("fired", {})
    new = []
    for rec in eval_earnings(wl, now):
        k = fire_key(now, rec)
        if k in fired:
            continue
        fired[k] = True
        enqueue(rec, now, dry=dry)
        notify_event(rec, now, dry=dry, notify=notify)
        new.append(rec)
    table = None
    cutoff = edgar_cutoff_date(now, st)
    edgar_ok = False
    for t in tickers_of(wl):
        snap = fetch_chart_fn(t)
        for rec in eval_price(snap, wl):
            k = fire_key(now, rec)
            if k in fired:
                continue
            fired[k] = True
            enqueue(rec, now, dry=dry)
            notify_event(rec, now, dry=dry, notify=notify)
            new.append(rec)
        try:
            if table is None:
                code, table = http(TICKERS_URL, SEC_UA, 30)
                if code != 200:
                    table = {}
            cik = cik_for(t, table)
            if not cik:
                continue
            scode, submissions = http(f"https://data.sec.gov/submissions/CIK{cik:010d}.json", SEC_UA, 30)
            if scode != 200:
                continue
            edgar_ok = True
            for rec in eval_filings(t, cik, submissions, fetch_xml=fetch_xml or _http_text, cutoff_date=cutoff):
                k = fire_key(now, rec)
                if k in fired:
                    continue
                fired[k] = True
                enqueue(rec, now, dry=dry)  # queue only, no notify
                new.append(rec)
        except Exception as e:
            rz.log(NAME, f"edgar {t} {type(e).__name__}: {str(e)[:160]}")
    if edgar_ok:
        st["last_edgar_check"] = now.isoformat(timespec="seconds")
    return new


def tick(dry=False, now=None, notify=None, fetch_chart_fn=None, http=None, fetch_xml=None,
         watchlist_path=None, xposts_root=None, gap_h=XPOST_GAP_H):
    now = now or dt.datetime.now(KST)
    if now.tzinfo is None:
        now = now.replace(tzinfo=KST)
    st = {}
    state_path = os.path.join(ROOT, "state", "rz_stock_watch.json")
    try:
        st = json.load(open(state_path, encoding="utf-8"))
    except (OSError, ValueError):
        st = {}
    seed_seen_filings(st)
    xsent = process_xposts(now, st, root=xposts_root or XPOSTS, dry=dry, notify=notify, gap_h=gap_h)
    scanned = []
    slot = due_scan_slot(now, st)
    if slot:
        try:
            wl = load_watchlist(watchlist_path or WATCHLIST)
        except (OSError, ValueError) as e:
            rz.log(NAME, f"watchlist unreadable: {type(e).__name__}")
            wl = None
        if wl:
            scanned = scan_markets(now, st, wl, dry=dry,
                                   fetch_chart_fn=fetch_chart_fn or fetch_chart,
                                   http=http or _http_json, fetch_xml=fetch_xml, notify=notify)
            st["last_scan_slot"] = slot
    if not dry:
        rz.atomic_write_json(state_path, st)
    return {
        "slot": slot, "events": len(scanned), "xposts_sent": len(xsent),
        "wake": "no_sendtoagent: write ai_queue/stock_manager.jsonl + state/notify_stock_manager.jsonl; parent must SendToAgent",
        "new_queue": len(scanned),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--interval", type=int, default=180)
    ap.add_argument("--once", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    with rz.SingleInstance(NAME + ("_dry" if a.dry_run else "")):
        while True:
            try:
                r = tick(dry=a.dry_run)
                print(rz.iso(), json.dumps(r, ensure_ascii=False), flush=True)
            except Exception as e:
                print(rz.iso(), "ERROR", type(e).__name__, rz.scrub(str(e))[:300], flush=True)
            if not a.dry_run:
                rz.atomic_write_json(os.path.join(ROOT, "state", f"{NAME}.heartbeat.json"),
                                     {"at": rz.iso(), "pid": os.getpid()})
            if a.once:
                break
            time.sleep(a.interval)


if __name__ == "__main__":
    main()
