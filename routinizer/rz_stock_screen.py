#!/usr/bin/env python3
"""Weekly first-pass US stock screen for Stock Manager (Saturday ~22:00 KST).

Two kinds are written to the same file, each tagged `kind`:
  growth  — original (A)+(B) screen with (C) score bonus.
  preboom — off-high compounders (mcap $300M–$10B, price <= 70% of 52-week high,
            revenue YoY >= +30%, backlog or RPO jump, cash runway).

Uses SEC EDGAR XBRL frames for the universe (revenue, RPO, shares, annual OCF/FCF/NI),
then companyfacts for candidates that need RPO/cash detail,
then 8-K Item 2.02 / EX-99.1 text only when growth (A) passed and RPO did not rise.
Yahoo chart v8 (same host as rz_stock_watch; range=1y for 52-week high, range=10d fallback)
supplies prices and the 52-week high. Market cap prefers Yahoo marketCap, else shares × price.

growth pass = (A) AND (B):
  (A) latest-quarter revenue YoY >= +20% AND (accelerated vs prior quarter OR two
      consecutive quarters >= +25% YoY). Latest-quarter revenue must be >= $20M.
  (B) RPO/backlog up QoQ, OR an 8-K earnings release in the last 90 days has
      guidance-raise language.
  (C) bonus: annual OCF or FCF positive, or turned profitable (NI or FCF) within 1 year.

preboom pass (revenue floor also $20M):
  mcap $300M–$10B; close / 52-week high <= 0.70 (strong <= 0.50);
  latest quarter YoY >= +30% on 75–110 day facts (ASC 606 Revenues tags);
  RPO / trailing-4Q revenue >= 0.5 OR RPO up >= 15% QoQ;
  cash+STI >= 4× quarterly OCF burn OR >= 15% of mcap OR quarterly OCF >= 0.
  Flags only (never exclusions): 8-K Item 1.01 or 8.01 in 180 days; shares +25% YoY.

Output: /home/box/routinizer/state/stock_screen_YYYY-MM-DD.json (run date KST),
top 10–15 per kind. Stock Manager's Sunday 10:00 routine reads that file. This
watcher does not write state/notify_stock_manager.jsonl (that queue is for
immediate price/filing wakes).

CLI: rz_stock_screen.py [--interval 3600] [--once] [--dry-run] [--no-notify]
"""
from __future__ import annotations

import argparse, datetime as dt, html as htmlmod, json, os, re, sys, time, urllib.error, urllib.parse, urllib.request

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, HERE)
import rz_common as rz  # noqa: E402
import rz_loadgate as gate  # noqa: E402
import notify_telegram as NT  # noqa: E402
import rz_stock_watch as SW  # noqa: E402

NAME = "rz_stock_screen"
KST = rz.KST
ROOT = rz.ROOT
EXCLUDE_PATH = os.path.join(ROOT, "state", "stock_screen_exclude.json")
WATCHLIST = os.environ.get("STOCK_WATCHLIST", os.path.join(ROOT, "state", "stock_watchlist.json"))
TICKERS_URL = "https://www.sec.gov/files/company_tickers_exchange.json"
SEC_UA = SW.SEC_UA
YH_UA = SW.YH_UA
FRAME = "https://data.sec.gov/api/xbrl/frames/{tax}/{tag}/{unit}/{period}.json"
FACTS = "https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json"
SUBS = "https://data.sec.gov/submissions/CIK{cik:010d}.json"
INDEX = "https://www.sec.gov/Archives/edgar/data/{cik}/{accn_fs}/index.json"

US_EXCHANGES = {"NYSE", "NASDAQ", "CBOE", "NYSE AMERICAN", "NYSEAMER", "AMEX", "NYSE MKT"}
REVENUE_TAGS = (
    "RevenueFromContractWithCustomerExcludingAssessedTax",
    "Revenues",
    "RevenueFromContractWithCustomerIncludingAssessedTax",
)
RPO_TAGS = ("RevenueRemainingPerformanceObligation",)
SHARE_TAG = "EntityCommonStockSharesOutstanding"
OCF_TAG = "NetCashProvidedByUsedInOperatingActivities"
CAPEX_TAG = "PaymentsToAcquirePropertyPlantAndEquipment"
NI_TAG = "NetIncomeLoss"
RPO_SKIP = ("ExpectedTiming", "Percentage", "PeriodStart", "PeriodEnd", "Translation", "Axis", "Member")

DEFAULT_HARD = ["NVDA"]
DEFAULT_REJECTED = [
    "GEV", "LEU", "TEM", "CRCL", "BWXT", "SYM", "AVAV", "XE", "CEG", "S",
    "IOT", "CAI", "ABCL", "QSI", "NAUT", "OSS",
    "NET", "KTOS", "KRMN",
]
PREBOOM_REV_TAGS = (
    "RevenueFromContractWithCustomerExcludingAssessedTax",
    "Revenues",
)
CASH_COMBINED = "CashCashEquivalentsAndShortTermInvestments"
CASH_ONLY = "CashAndCashEquivalentsAtCarryingValue"
STI_TAGS = (
    "ShortTermInvestments",
    "MarketableSecuritiesCurrent",
    "AvailableForSaleSecuritiesCurrent",
    "DebtSecuritiesCurrent",
)
MIN_REV = 20_000_000
MIN_MCAP = 1_000_000_000
YOY_MIN = 0.20
YOY_STRONG = 0.25
TOP_N = 15
RPS = 5.0
GUIDANCE_DAYS = 90
YAHOO_1Y = "https://query1.finance.yahoo.com/v8/finance/chart/{ticker}?interval=1d&range=1y"
PREBOOM_YOY = 0.30
PREBOOM_MCAP_MIN = 300_000_000
PREBOOM_MCAP_MAX = 10_000_000_000
PREBOOM_PRICE = 0.70
PREBOOM_STRONG = 0.50
PREBOOM_RPO_RATIO = 0.50
PREBOOM_RPO_QOQ = 15.0
PREBOOM_CASH_BURN_X = 4.0
PREBOOM_CASH_MCAP = 0.15
PREBOOM_DILUTION = 0.25
PREBOOM_ACCEL_PP = 10.0
PREBOOM_DAYS = (75, 110)

GUIDANCE_RE = re.compile(
    r"(?:"
    r"rais(?:e|ed|ing)\s+(?:(?:its|our|the|full[\s-]?year|fy|full[\s-]?yr|annual|q[1-4]|quarterly|financial)\s+)*"
    r"(?:guidance|outlook|forecast|view)"
    r"|"
    r"(?:guidance|outlook|forecast)\s+(?:is\s+|has\s+been\s+|was\s+)?(?:being\s+)?"
    r"(?:raised|increased|lifted|revised\s+upward|revised\s+higher)"
    r"|"
    r"(?:increas(?:e|ed|ing)|lift(?:ed|ing))\s+(?:(?:its|our|the|full[\s-]?year|fy|annual|financial)\s+)*"
    r"(?:guidance|outlook|forecast)"
    r"|"
    r"upward(?:ly)?\s+revis(?:ed|ion|ing)\s+(?:(?:its|our|the)\s+)?(?:guidance|outlook|forecast)"
    r"|"
    r"revis(?:ed|ing)\s+(?:(?:its|our|the)\s+)?(?:guidance|outlook|forecast)\s+(?:upward|higher|above)"
    r")",
    re.I,
)
EX99_RE = re.compile(r"(ex[-_]?99(?:[-._]?1)?|exhibit[-_]?99(?:[-._]?1)?)", re.I)
CYQ_RE = re.compile(r"^CY(\d{4})Q([1-4])I?$")


# ---------------------------------------------------------------------------
# Pure helpers (unit-tested, no I/O)
# ---------------------------------------------------------------------------

def last_complete_quarter(now):
    d = now.date() if hasattr(now, "date") else now
    q = (d.month - 1) // 3 + 1
    return (d.year - 1, 4) if q == 1 else (d.year, q - 1)


def prev_quarter(y, q):
    return (y - 1, 4) if q == 1 else (y, q - 1)


def walk_quarters(y, q, n):
    out = []
    for _ in range(n):
        out.append((y, q))
        y, q = prev_quarter(y, q)
    return out


def cy_label(y, q, instant=False):
    return f"CY{y}Q{q}" + ("I" if instant else "")


def parse_cy(label):
    m = CYQ_RE.match(label or "")
    return (int(m.group(1)), int(m.group(2))) if m else None


def period_minus(label, n):
    pq = parse_cy(label)
    if not pq:
        return None
    y, q = pq
    for _ in range(n):
        y, q = prev_quarter(y, q)
    return cy_label(y, q, instant=label.endswith("I"))


def duration_days(start, end):
    try:
        a = dt.date.fromisoformat(start[:10])
        b = dt.date.fromisoformat(end[:10])
    except (TypeError, ValueError):
        return None
    return (b - a).days


def is_quarterly(start, end, lo=60, hi=120):
    days = duration_days(start, end)
    return days is not None and lo <= days <= hi


def is_us_exchange(ex):
    return bool(ex) and str(ex).strip().upper() in US_EXCHANGES


def ticker_rank(t):
    t = (t or "").upper()
    penalty = 0
    if t.endswith(("WS", "WT", "UN")) or (len(t) > 1 and t.endswith(("W", "U")) and "." not in t):
        penalty += 10
    if any(c in t for c in ".-/"):
        penalty += 1
    return (penalty, len(t), t)


def pick_primary(rows):
    return min(rows, key=lambda r: ticker_rank(r.get("ticker")))


def yahoo_symbol(ticker):
    return (ticker or "").replace(".", "-").replace("/", "-")


def yoy(curr, prior):
    if curr is None or prior is None or prior <= 0:
        return None
    return curr / prior - 1.0


def pass_growth_A(yoy_latest, yoy_prior, latest_rev, min_rev=MIN_REV):
    if latest_rev is None or latest_rev < min_rev:
        return False
    if yoy_latest is None or yoy_latest < YOY_MIN:
        return False
    accel = yoy_prior is not None and yoy_latest > yoy_prior
    two = yoy_latest >= YOY_STRONG and yoy_prior is not None and yoy_prior >= YOY_STRONG
    return accel or two


def yoy_windows(series, periods_newest_first, n=3, min_days=60, max_days=120):
    """series: {CYxxxxQx: {val, accn, ...}} -> up to n YoY rows (newest first)."""
    out = []
    for p in periods_newest_first:
        ago = period_minus(p, 4)
        if not ago or p not in series or ago not in series:
            continue
        curr = series[p].get("val")
        prior = series[ago].get("val")
        if curr is None or prior is None or prior <= 0:
            continue
        if not is_quarterly(series[p].get("start"), series[p].get("end"), min_days, max_days):
            continue
        if not is_quarterly(series[ago].get("start"), series[ago].get("end"), min_days, max_days):
            continue
        out.append({
            "quarter": p.replace("CY", "").replace("I", ""),
            "frame": p,
            "yoy_pct": round((curr / prior - 1.0) * 100.0, 2),
            "revenue": int(curr) if abs(curr) >= 1 else curr,
            "revenue_prior_year": int(prior) if abs(prior) >= 1 else prior,
            "accn": series[p].get("accn"),
            "end": series[p].get("end"),
        })
        if len(out) == n:
            break
    return out


def rpo_delta(curr, prior):
    if curr is None or prior is None:
        return None
    pct = None if prior == 0 else round((curr / prior - 1.0) * 100.0, 2)
    return {
        "abs": int(curr - prior) if abs(curr - prior) >= 1 else curr - prior,
        "pct": pct,
        "current": int(curr) if abs(curr) >= 1 else curr,
        "prior": int(prior) if abs(prior) >= 1 else prior,
    }


def compute_fcf(ocf, capex):
    if ocf is None or capex is None:
        return None
    return ocf + capex if capex < 0 else ocf - capex


def estimate_mcap(shares, price):
    if not shares or not price or shares <= 0 or price <= 0:
        return None
    if shares < 1000 or shares > 1e12:
        return None
    return float(shares) * float(price)


def guidance_raised(text):
    return bool(GUIDANCE_RE.search(text or ""))


def html_to_text(raw):
    raw = raw or ""
    raw = re.sub(r"(?is)<script[^>]*>.*?</script>", " ", raw)
    raw = re.sub(r"(?is)<style[^>]*>.*?</style>", " ", raw)
    raw = re.sub(r"(?is)<[^>]+>", " ", raw)
    raw = htmlmod.unescape(raw)
    return re.sub(r"\s+", " ", raw).strip()


def pass_preboom_rev(yoy_latest, latest_rev, min_rev=MIN_REV):
    return latest_rev is not None and latest_rev >= min_rev and yoy_latest is not None and yoy_latest >= PREBOOM_YOY


def accel_vs_2q(yoy_latest_pct, yoy_2q_ago_pct, thresh=PREBOOM_ACCEL_PP):
    if yoy_latest_pct is None or yoy_2q_ago_pct is None:
        return False
    return (yoy_latest_pct - yoy_2q_ago_pct) >= thresh


def price_to_high(price, high_52w):
    if not price or not high_52w or high_52w <= 0:
        return None
    return float(price) / float(high_52w)


def pass_preboom_price(ratio):
    return ratio is not None and ratio <= PREBOOM_PRICE


def pass_preboom_mcap(mcap):
    return mcap is not None and PREBOOM_MCAP_MIN <= mcap <= PREBOOM_MCAP_MAX


def pass_preboom_backlog(rpo_ratio, rpo_qoq_pct):
    if rpo_ratio is not None and rpo_ratio >= PREBOOM_RPO_RATIO:
        return True
    return rpo_qoq_pct is not None and rpo_qoq_pct >= PREBOOM_RPO_QOQ


def pass_preboom_cash(cash, q_ocf, mcap):
    if q_ocf is not None and q_ocf >= 0:
        return True, "ocf_positive"
    if cash is None:
        return False, None
    if q_ocf is not None and q_ocf < 0:
        burn = -q_ocf
        if burn > 0 and cash >= PREBOOM_CASH_BURN_X * burn:
            return True, "cash_vs_burn"
    if mcap and mcap > 0 and cash / mcap >= PREBOOM_CASH_MCAP:
        return True, "cash_to_mcap"
    return False, None


def dilution_yoy(shares_now, shares_ago, thresh=PREBOOM_DILUTION):
    if not shares_now or not shares_ago or shares_ago <= 0:
        return False
    return (shares_now / shares_ago - 1.0) >= thresh


def trailing_n(series, periods_newest_first, n=4):
    vals = []
    for p in periods_newest_first:
        rec = (series or {}).get(p)
        if rec and rec.get("val") is not None:
            vals.append(rec["val"])
        if len(vals) == n:
            return sum(vals)
    return None


def score_preboom(yoy_rows, rpo, rpo_ratio, price_ratio, strong, cash_ok, flags, accel):
    latest = yoy_rows[0]["yoy_pct"] if yoy_rows else 0.0
    score = latest
    if accel:
        score += 15.0
    if rpo_ratio:
        score += min(float(rpo_ratio), 3.0) * 20.0
    elif rpo and rpo.get("pct") is not None and rpo["pct"] > 0:
        score += min(float(rpo["pct"]), 100.0) * 0.3
    if price_ratio is not None:
        score += max(0.0, PREBOOM_PRICE - price_ratio) * 50.0
    if strong:
        score += 10.0
    if cash_ok:
        score += 5.0
    flags = flags or []
    if "dilution" in flags:
        score -= 5.0
    if any(str(f).startswith("item_") for f in flags):
        score += 5.0
    return round(score, 2)


def score_row(yoy_rows, rpo, fcf_val, ocf_positive, turned_profitable, guidance):
    latest = yoy_rows[0]["yoy_pct"] if yoy_rows else 0.0
    prior = yoy_rows[1]["yoy_pct"] if len(yoy_rows) > 1 else None
    accel = (latest - prior) if prior is not None else 0.0
    rpo_pct = 0.0
    if rpo and rpo.get("pct") is not None and rpo["pct"] > 0:
        rpo_pct = rpo["pct"]
    bonus = 0.0
    if fcf_val is not None and fcf_val > 0:
        bonus += 20.0
    elif ocf_positive:
        bonus += 15.0
    if turned_profitable:
        bonus += 10.0
    if guidance:
        bonus += 5.0
    return round(latest + max(0.0, accel) * 0.5 + rpo_pct * 0.3 + bonus, 2)


def due_week(now, last_week):
    """Saturday >= 22:00 KST, with Sunday < 10:00 catch-up. Once per ISO week."""
    if now.tzinfo is None:
        now = now.replace(tzinfo=KST)
    now = now.astimezone(KST)
    wk = now.strftime("%G-W%V")
    if last_week == wk:
        return None
    wd = now.weekday()
    if wd == 5 and now.hour >= 22:
        return wk
    if wd == 6 and now.hour < 10:
        return wk
    return None


def default_exclude():
    return {
        "hard": list(DEFAULT_HARD),
        "rejected": list(DEFAULT_REJECTED),
        "notes": "Stock Manager: append tickers to rejected (shared by growth and preboom). holdings/watch come from stock_watchlist.json.",
    }


def merge_exclusions(file_doc, watchlist):
    hard = {str(t).upper().strip() for t in (file_doc or {}).get("hard") or []}
    rejected = {str(t).upper().strip() for t in (file_doc or {}).get("rejected") or []}
    hard.update(DEFAULT_HARD)
    rejected.update(DEFAULT_REJECTED)
    watched = set()
    if watchlist:
        for key in ("holdings", "watch"):
            for t in watchlist.get(key) or []:
                watched.add(str(t).upper().strip())
        for t in (watchlist.get("rules") or {}):
            watched.add(str(t).upper().strip())
    watched.discard("")
    hard.discard("")
    rejected.discard("")
    return hard | rejected | watched


def index_url(cik, accn):
    if not accn or cik is None:
        return None
    return f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{accn.replace('-', '')}/{accn}-index.htm"


def doc_url(cik, accn, doc):
    if not accn or cik is None or not doc:
        return None
    return f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{accn.replace('-', '')}/{doc}"


def rpo_tag_ok(name):
    if "RemainingPerformanceObligation" not in (name or "") and "OrderBacklog" not in (name or "") and name not in (
        "Backlog", "ContractBacklog",
    ):
        if "Backlog" not in (name or ""):
            return False
    return not any(s in name for s in RPO_SKIP)


# ---------------------------------------------------------------------------
# HTTP
# ---------------------------------------------------------------------------

class Http:
    def __init__(self, ua=SEC_UA, rps=RPS, hook=None):
        self.ua = ua
        self.min_interval = 1.0 / max(0.2, rps)
        self.last = 0.0
        self.hook = hook

    def wait(self):
        now = time.monotonic()
        gap = self.last + self.min_interval - now
        if gap > 0:
            time.sleep(gap)
        self.last = time.monotonic()
        if self.hook:
            try:
                self.hook()
            except Exception:
                pass

    def _open(self, url, timeout, accept):
        self.wait()
        req = urllib.request.Request(url, headers={"User-Agent": self.ua, "Accept": accept})
        return urllib.request.urlopen(req, timeout=timeout)

    def json(self, url, timeout=90, missing_ok=True):
        last_err = None
        for attempt in range(5):
            try:
                with self._open(url, timeout, "application/json") as r:
                    return json.loads(r.read() or b"{}")
            except urllib.error.HTTPError as e:
                body = b""
                try:
                    body = e.read() or b""
                except Exception:
                    pass
                if e.code == 404 and missing_ok:
                    return None
                if e.code == 429:
                    retry = 2.0 * (attempt + 1)
                    try:
                        retry = float(e.headers.get("Retry-After") or retry)
                    except (TypeError, ValueError):
                        pass
                    time.sleep(min(max(retry, 1.0), 30))
                    last_err = e
                    continue
                if e.code >= 500:
                    time.sleep(min(2.0 * (attempt + 1), 20))
                    last_err = e
                    continue
                raise
            except (urllib.error.URLError, TimeoutError, OSError) as e:
                last_err = e
                time.sleep(min(2.0 * (attempt + 1), 20))
        if last_err:
            raise last_err
        return None

    def text(self, url, timeout=90, missing_ok=True, max_bytes=6_000_000):
        last_err = None
        for attempt in range(4):
            try:
                with self._open(url, timeout, "text/html,application/xhtml+xml,text/plain,*/*") as r:
                    data = r.read(max_bytes + 1)
                    return data[:max_bytes].decode("utf-8", "replace")
            except urllib.error.HTTPError as e:
                try:
                    e.read()
                except Exception:
                    pass
                if e.code == 404 and missing_ok:
                    return None
                if e.code in (429,) or e.code >= 500:
                    time.sleep(min(2.0 * (attempt + 1), 20))
                    last_err = e
                    continue
                raise
            except (urllib.error.URLError, TimeoutError, OSError) as e:
                last_err = e
                time.sleep(min(2.0 * (attempt + 1), 20))
        if last_err:
            raise last_err
        return None


def ingest_duration_frame(frame):
    out = {}
    for rec in (frame or {}).get("data") or []:
        cik, val = rec.get("cik"), rec.get("val")
        if cik is None or val is None or not rec.get("start") or not rec.get("end"):
            continue
        if not is_quarterly(rec["start"], rec["end"]):
            continue
        cik = int(cik)
        old = out.get(cik)
        if old is None:
            out[cik] = rec
            continue
        d_new = abs((duration_days(rec["start"], rec["end"]) or 91) - 91)
        d_old = abs((duration_days(old["start"], old["end"]) or 91) - 91)
        if d_new < d_old:
            out[cik] = rec
    return out


def ingest_instant_frame(frame):
    out = {}
    for rec in (frame or {}).get("data") or []:
        cik, val = rec.get("cik"), rec.get("val")
        if cik is None or val is None:
            continue
        cik = int(cik)
        old = out.get(cik)
        if old is None or (rec.get("end") or "") >= (old.get("end") or ""):
            out[cik] = rec
    return out


def latest_instant(period_maps):
    """period_maps: list of {cik: rec} newest-first -> {cik: rec}."""
    out = {}
    for mp in period_maps:
        for cik, rec in (mp or {}).items():
            if cik not in out:
                out[cik] = rec
    return out


# ---------------------------------------------------------------------------
# Domain loading / screening
# ---------------------------------------------------------------------------

def load_exclude_file(path=None, write_if_missing=True):
    path = path or EXCLUDE_PATH
    try:
        doc = json.load(open(path, encoding="utf-8"))
    except (OSError, ValueError):
        doc = default_exclude()
        if write_if_missing:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            rz.atomic_write_json(path, doc)
        return doc
    changed = False
    for key, defaults in (("hard", DEFAULT_HARD), ("rejected", DEFAULT_REJECTED)):
        cur = [str(t).upper().strip() for t in (doc.get(key) or [])]
        for t in defaults:
            if t not in cur:
                cur.append(t)
                changed = True
        doc[key] = cur
    if changed and write_if_missing:
        rz.atomic_write_json(path, doc)
    return doc


def load_watchlist(path=None):
    path = path or WATCHLIST
    try:
        return json.load(open(path, encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def load_universe(http):
    doc = http.json(TICKERS_URL)
    rows = (doc or {}).get("data") or []
    fields = (doc or {}).get("fields") or ["cik", "name", "ticker", "exchange"]
    idx = {name: i for i, name in enumerate(fields)}
    by_cik = {}
    n_us = 0
    for row in rows:
        try:
            ex = row[idx["exchange"]]
            if not is_us_exchange(ex):
                continue
            cik = int(row[idx["cik"]])
            ticker = str(row[idx["ticker"]] or "").upper().strip()
            name = row[idx["name"]]
        except (IndexError, TypeError, ValueError):
            continue
        if not ticker:
            continue
        n_us += 1
        by_cik.setdefault(cik, []).append({"ticker": ticker, "name": name, "exchange": ex, "cik": cik})
    primary = {cik: pick_primary(rs) for cik, rs in by_cik.items()}
    return primary, n_us


def fetch_frames(http, tax, tag, unit, periods, instant=False):
    out = {}
    for p in periods:
        url = FRAME.format(tax=tax, tag=tag, unit=unit, period=p)
        frame = http.json(url)
        if not frame:
            rz.log(NAME, f"frame miss {tag} {p}")
            out[p] = {}
            continue
        out[p] = ingest_instant_frame(frame) if instant else ingest_duration_frame(frame)
        rz.log(NAME, f"frame {tag} {p} n={len(out[p])}")
    return out


def best_revenue_series(cik, rev_frames, periods, tags=REVENUE_TAGS, min_days=60, max_days=120):
    """Pick the revenue tag with the most usable recent quarters (priority on ties)."""
    tags = tuple(tags)
    best = None
    for tag in tags:
        series = {}
        for p in periods:
            rec = (rev_frames.get(tag) or {}).get(p, {}).get(cik)
            if rec:
                series[p] = rec
        windows = yoy_windows(series, periods, n=3, min_days=min_days, max_days=max_days)
        key = (len(windows), len(series), -tags.index(tag))
        if best is None or key > best[0]:
            best = (key, tag, series, windows)
    if not best:
        return None, {}, []
    return best[1], best[2], best[3]


def two_latest_values(cik, period_maps, periods):
    found = []
    for p in periods:
        rec = (period_maps.get(p) or {}).get(cik)
        if rec and rec.get("val") is not None:
            found.append(rec)
        if len(found) == 2:
            break
    if len(found) < 2:
        return None
    return rpo_delta(found[0]["val"], found[1]["val"])


def annual_val(cik, frames_by_period, prefer_periods):
    """Return (val, period, end) for the latest available annual frame."""
    best = None
    for p in prefer_periods:
        rec = (frames_by_period.get(p) or {}).get(cik)
        if rec and rec.get("val") is not None:
            end = rec.get("end") or ""
            if best is None or end > best[2]:
                best = (rec["val"], p, end)
    return best


def extract_rpo_from_facts(facts):
    gaap = ((facts or {}).get("facts") or {}).get("us-gaap") or {}
    best = None
    for name, obj in gaap.items():
        if not rpo_tag_ok(name):
            continue
        entries = []
        for _u, recs in (obj.get("units") or {}).items():
            if _u not in ("USD",):
                continue
            for e in recs or []:
                if e.get("val") is None or not e.get("end"):
                    continue
                if e.get("start") and duration_days(e.get("start"), e["end"]) not in (None,) and e.get("start"):
                    # RPO is instantaneous; skip duration rows
                    if duration_days(e.get("start"), e["end"]) and duration_days(e["start"], e["end"]) >= 20:
                        continue
                entries.append(e)
        if len(entries) < 2:
            continue
        by_end = {}
        for e in entries:
            old = by_end.get(e["end"])
            if old is None or (e.get("filed") or "") >= (old.get("filed") or ""):
                by_end[e["end"]] = e
        ends = sorted(by_end)
        if len(ends) < 2:
            continue
        a, b = by_end[ends[-1]], by_end[ends[-2]]
        delta = rpo_delta(a["val"], b["val"])
        if delta:
            delta["tag"] = name
            delta["ends"] = [ends[-1], ends[-2]]
            delta["accn"] = a.get("accn")
        if best is None or ends[-1] > (best.get("ends") or [""])[0]:
            best = delta
    return best


def extract_shares_from_facts(facts):
    dei = ((facts or {}).get("facts") or {}).get("dei") or {}
    obj = dei.get(SHARE_TAG) or {}
    entries = (obj.get("units") or {}).get("shares") or []
    best = None
    for e in entries:
        if e.get("val") is None or not e.get("end"):
            continue
        if best is None or (e["end"], e.get("filed") or "") > (best["end"], best.get("filed") or ""):
            best = e
    return None if best is None else best["val"]


def latest_instant_usd(concept):
    if not concept:
        return None
    entries = (concept.get("units") or {}).get("USD") or []
    best = None
    for e in entries:
        if e.get("val") is None or not e.get("end"):
            continue
        if e.get("start"):
            days = duration_days(e["start"], e["end"])
            if days is not None and days >= 20:
                continue
        if best is None or (e["end"], e.get("filed") or "") > (best["end"], best.get("filed") or ""):
            best = e
    return None if best is None else best["val"]


def extract_cash_from_facts(facts):
    gaap = ((facts or {}).get("facts") or {}).get("us-gaap") or {}
    combined = latest_instant_usd(gaap.get(CASH_COMBINED))
    if combined is not None:
        return combined
    cash = latest_instant_usd(gaap.get(CASH_ONLY))
    sti = None
    for tag in STI_TAGS:
        v = latest_instant_usd(gaap.get(tag))
        if v is not None:
            sti = v if sti is None else max(sti, v)
    if cash is None and sti is None:
        return None
    return (cash or 0) + (sti or 0)


def extract_quarterly_ocf(facts):
    gaap = ((facts or {}).get("facts") or {}).get("us-gaap") or {}
    entries = ((gaap.get(OCF_TAG) or {}).get("units") or {}).get("USD") or []

    def collect(lo, hi):
        out = {}
        for e in entries:
            if e.get("val") is None or not e.get("start") or not e.get("end"):
                continue
            if not is_quarterly(e["start"], e["end"], lo, hi):
                continue
            old = out.get(e["end"])
            if old is None or (e.get("filed") or "") >= (old.get("filed") or ""):
                out[e["end"]] = e
        return out

    by_end = collect(PREBOOM_DAYS[0], PREBOOM_DAYS[1]) or collect(60, 120)
    if not by_end:
        return None
    return by_end[max(by_end)]["val"]


def shares_ago_from_facts(facts, latest_end=None):
    """Shares outstanding from about a year before latest_end (or the oldest if needed)."""
    dei = ((facts or {}).get("facts") or {}).get("dei") or {}
    entries = ((dei.get(SHARE_TAG) or {}).get("units") or {}).get("shares") or []
    dated = [e for e in entries if e.get("val") is not None and e.get("end")]
    if not dated:
        return None
    dated.sort(key=lambda e: e["end"])
    if not latest_end:
        latest_end = dated[-1]["end"]
    try:
        target = dt.date.fromisoformat(latest_end[:10]) - dt.timedelta(days=365)
        target_s = target.isoformat()
    except ValueError:
        return dated[0]["val"]
    # pick the entry whose end is closest to one year earlier, preferring not after target+60d
    best = min(dated, key=lambda e: abs((dt.date.fromisoformat(e["end"][:10]) - target).days))
    return best["val"]


def catalyst_flags(submissions, now, days=180):
    recent = ((submissions or {}).get("filings") or {}).get("recent") or {}
    forms = recent.get("form") or []
    accns = recent.get("accessionNumber") or []
    dates = recent.get("filingDate") or []
    items = recent.get("items") or []
    cutoff = (now.date() - dt.timedelta(days=days)).isoformat()
    flags, urls, seen = [], [], set()
    cik = (submissions or {}).get("cik")
    for i, form in enumerate(forms):
        if form not in ("8-K", "8-K/A"):
            continue
        day = dates[i] if i < len(dates) else ""
        if day and day < cutoff:
            continue
        parts = [p.strip() for p in str(items[i] if i < len(items) else "").split(",") if p.strip()]
        hit = [c for c in ("1.01", "8.01") if c in parts]
        if not hit:
            continue
        for c in hit:
            key = f"item_{c.replace('.', '_')}"
            if key not in seen:
                seen.add(key)
                flags.append(key)
        accn = accns[i] if i < len(accns) else ""
        u = index_url(cik, accn) if cik and accn else None
        if u and u not in urls:
            urls.append(u)
    return flags, urls


def fetch_chart_1y(ticker, http_json=None):
    """Yahoo chart v8 range=1y: last close, 52-week high, optional marketCap."""
    fn = http_json or SW._http_json
    url = YAHOO_1Y.format(ticker=urllib.parse.quote(yahoo_symbol(ticker)))
    code, body = fn(url, YH_UA, 30)
    res = ((body or {}).get("chart") or {}).get("result") or [None]
    res = res[0]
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
    high_52w = max(highs) if highs else None
    meta_high = meta.get("fiftyTwoWeekHigh")
    if meta_high:
        high_52w = max(float(high_52w or 0), float(meta_high)) or high_52w
    mcap = meta.get("marketCap")
    try:
        mcap = float(mcap) if mcap not in (None, 0, "0") else None
    except (TypeError, ValueError):
        mcap = None
    return {"ticker": ticker, "price": price, "high_52w": high_52w, "market_cap": mcap}


def filing_8ks(submissions, now, days=GUIDANCE_DAYS):
    recent = ((submissions or {}).get("filings") or {}).get("recent") or {}
    forms = recent.get("form") or []
    accns = recent.get("accessionNumber") or []
    docs = recent.get("primaryDocument") or []
    dates = recent.get("filingDate") or []
    items = recent.get("items") or []
    cutoff = (now.date() - dt.timedelta(days=days)).isoformat()
    out = []
    for i, form in enumerate(forms):
        if form not in ("8-K", "8-K/A"):
            continue
        day = dates[i] if i < len(dates) else ""
        if day and day < cutoff:
            continue
        item = items[i] if i < len(items) else ""
        if "2.02" not in str(item):
            continue
        out.append({
            "accn": accns[i] if i < len(accns) else "",
            "doc": docs[i] if i < len(docs) else "",
            "date": day,
        })
    return out[:3]


def pick_exhibit(index_doc):
    directory = (index_doc or {}).get("directory") or {}
    items = directory.get("item") or []
    if isinstance(items, dict):
        items = [items]
    names = [it.get("name") or "" for it in items if isinstance(it, dict)]
    scored = []
    for name in names:
        low = name.lower()
        if not low.endswith((".htm", ".html", ".txt")):
            continue
        if EX99_RE.search(name):
            scored.append((0, name))
    if scored:
        scored.sort()
        return scored[0][1]
    return None


def check_guidance(http, cik, filings):
    urls = []
    hit = False
    for fil in filings:
        accn = fil.get("accn")
        if not accn:
            continue
        idx = http.json(INDEX.format(cik=int(cik), accn_fs=accn.replace("-", "")))
        exhibit = pick_exhibit(idx) if idx else None
        doc = exhibit or fil.get("doc")
        url = doc_url(cik, accn, doc) or index_url(cik, accn)
        if url:
            urls.append(url)
        if not url or url.endswith("-index.htm"):
            continue
        raw = http.text(url)
        if raw and guidance_raised(html_to_text(raw)):
            hit = True
            break
    return hit, urls


def owner_result_line(payload):
    """Plain Korean 1–3 line screen summary for Telegram (no paths or counts jargon)."""
    results = (payload or {}).get("results") or []
    meta = (payload or {}).get("meta") or {}
    growth = [r.get("ticker") for r in results if r.get("kind") == "growth" and r.get("ticker")]
    preboom = [r.get("ticker") for r in results if r.get("kind") == "preboom" and r.get("ticker")]
    n_g = meta.get("growth_count", len(growth))
    n_p = meta.get("preboom_count", len(preboom))
    lines = [f"성장주 {n_g}개, 프리붐 {n_p}개를 추렸어요."]
    if growth:
        lines.append("상위 성장주: " + ", ".join(growth[:5]))
    if preboom:
        lines.append("상위 프리붐: " + ", ".join(preboom[:5]))
    return "\n".join(lines)


def notify_result(ok, result, link="", todo="", dry=False, notify=None):
    item = {
        "status": NT.OK if ok else NT.FAIL,
        "title": "주간 종목 스크리닝",
        "bot": "Routinizer",
        "action": "주간 종목 스크리닝",
        "result": result,
        "link": link or "",
        "todo": todo if todo else ("" if ok else "다시 확인"),
        "kind": "stock_screen_ready" if ok else "other_fail",
        "immediate": not ok,
    }
    return (notify or NT.notify)(item, dry_run=dry)


def heartbeat(extra=None):
    rec = {"at": rz.iso(), "pid": os.getpid()}
    if extra:
        rec.update(extra)
    rz.atomic_write_json(os.path.join(ROOT, "state", f"{NAME}.heartbeat.json"), rec)


def screen(now, http, dry=False, notify=None, fetch_chart_fn=None):
    t0 = time.time()
    exclude_doc = load_exclude_file(write_if_missing=not dry)
    watchlist = load_watchlist()
    excluded = merge_exclusions(exclude_doc, watchlist)
    primary, n_us = load_universe(http)
    y, q = last_complete_quarter(now)
    q_periods = [cy_label(*pq) for pq in walk_quarters(y, q, 8)]
    i_periods = [cy_label(*pq, instant=True) for pq in walk_quarters(y, q, 5)]
    cal_year = now.year if now.month >= 3 else now.year - 1
    annual_periods = [f"CY{cal_year}", f"CY{cal_year - 1}", f"CY{cal_year - 2}"]

    rev_frames = {}
    for tag in REVENUE_TAGS:
        rev_frames[tag] = fetch_frames(http, "us-gaap", tag, "USD", q_periods, instant=False)
    rpo_frames = {}
    for tag in RPO_TAGS:
        rpo_frames[tag] = fetch_frames(http, "us-gaap", tag, "USD", i_periods, instant=True)
    share_frames = fetch_frames(http, "dei", SHARE_TAG, "shares", i_periods, instant=True)
    shares_latest = latest_instant([share_frames.get(p) for p in i_periods])
    # Annual frames last ~365 days, so they must not go through ingest_duration_frame.
    def fetch_annual(tag):
        out = {}
        for p in annual_periods:
            frame = http.json(FRAME.format(tax="us-gaap", tag=tag, unit="USD", period=p))
            mp = {}
            for rec in (frame or {}).get("data") or []:
                cik, val = rec.get("cik"), rec.get("val")
                if cik is None or val is None:
                    continue
                cik = int(cik)
                old = mp.get(cik)
                if old is None or (rec.get("end") or "") >= (old.get("end") or ""):
                    mp[cik] = rec
            out[p] = mp
            rz.log(NAME, f"frame {tag} {p} n={len(mp)}")
        return out

    ocf_frames = fetch_annual(OCF_TAG)
    capex_frames = fetch_annual(CAPEX_TAG)
    ni_frames = fetch_annual(NI_TAG)

    rows = []
    for cik, ident in primary.items():
        ticker = ident["ticker"]
        if ticker in excluded:
            continue
        tag, series, windows = best_revenue_series(cik, rev_frames, q_periods)
        pb_tag, pb_series, pb_windows = best_revenue_series(
            cik, rev_frames, q_periods, tags=PREBOOM_REV_TAGS,
            min_days=PREBOOM_DAYS[0], max_days=PREBOOM_DAYS[1],
        )
        growth_ok = len(windows) >= 2 and pass_growth_A(
            windows[0]["yoy_pct"] / 100.0, windows[1]["yoy_pct"] / 100.0, windows[0]["revenue"])
        pb_rev_ok = bool(pb_windows) and pass_preboom_rev(
            pb_windows[0]["yoy_pct"] / 100.0, pb_windows[0]["revenue"])
        if not growth_ok and not pb_rev_ok:
            continue
        latest = (windows[0] if windows else (pb_windows[0] if pb_windows else {}))
        rpo = two_latest_values(cik, rpo_frames.get(RPO_TAGS[0]) or {}, i_periods)
        share_rec = shares_latest.get(cik)
        shares = share_rec.get("val") if share_rec else None
        share_ago = None
        ago_p = period_minus(i_periods[0], 4) if i_periods else None
        if ago_p:
            rec_ago = (share_frames.get(ago_p) or {}).get(cik)
            if rec_ago:
                share_ago = rec_ago.get("val")
        ocf_now = annual_val(cik, ocf_frames, annual_periods)
        ocf_old = annual_val(cik, ocf_frames, [p for p in annual_periods if not ocf_now or p != ocf_now[1]]) if ocf_now else None
        capex_now = annual_val(cik, capex_frames, annual_periods)
        capex_old = annual_val(cik, capex_frames, [p for p in annual_periods if not capex_now or p != capex_now[1]]) if capex_now else None
        ni_now = annual_val(cik, ni_frames, annual_periods)
        ni_old = annual_val(cik, ni_frames, [p for p in annual_periods if not ni_now or p != ni_now[1]]) if ni_now else None
        fcf_now = compute_fcf(ocf_now[0], capex_now[0]) if ocf_now and capex_now else None
        fcf_prev = compute_fcf(ocf_old[0], capex_old[0]) if ocf_old and capex_old else None
        ocf_positive = bool(ocf_now and ocf_now[0] > 0)
        turned = False
        if fcf_now is not None and fcf_now > 0 and fcf_prev is not None and fcf_prev <= 0:
            turned = True
        if ni_now and ni_now[0] > 0 and ni_old and ni_old[0] <= 0:
            turned = True
        fcf_label = f"{ocf_now[1]} FCF" if (fcf_now is not None and ocf_now) else ("FCF" if fcf_now is not None else None)
        evidence = []
        u = index_url(cik, latest.get("accn"))
        if u:
            evidence.append(u)
        use_series = pb_series or series
        rows.append({
            "ticker": ticker,
            "name": ident["name"],
            "cik": cik,
            "exchange": ident["exchange"],
            "revenue_tag": tag or pb_tag,
            "revenue_yoy": [{k: w[k] for k in ("quarter", "yoy_pct", "revenue")} for w in windows],
            "preboom_yoy": [{k: w[k] for k in ("quarter", "yoy_pct", "revenue")} for w in pb_windows],
            "rpo_change": rpo,
            "ttm_revenue": trailing_n(use_series, q_periods, 4),
            "shares": shares,
            "shares_ago": share_ago,
            "fcf": {"value": int(fcf_now) if fcf_now is not None and abs(fcf_now) >= 1 else fcf_now,
                    "label": fcf_label} if fcf_now is not None else None,
            "ocf_positive": ocf_positive,
            "turned_profitable": turned,
            "guidance_raise": False,
            "evidence_urls": list(evidence),
            "mcap": None,
            "pass_C": bool((fcf_now is not None and fcf_now > 0) or ocf_positive or turned),
            "growth_ok": growth_ok,
            "pb_rev_ok": pb_rev_ok,
        })

    passed_a = sum(1 for r in rows if r["growth_ok"])
    rz.log(NAME, f"passed A: {passed_a}; preboom-rev: {sum(1 for r in rows if r['pb_rev_ok'])} (us_listed {n_us}, excluded tickers {len(excluded)})")

    chart_1y = fetch_chart_fn or fetch_chart_1y
    mcap_excluded = 0
    for i, row in enumerate(rows):
        if i % 10 == 0:
            heartbeat({"phase": "yahoo", "i": i, "n": len(rows)})
        try:
            time.sleep(0.2)
            snap = chart_1y(yahoo_symbol(row["ticker"]))
        except Exception as e:
            rz.log(NAME, f"yahoo {row['ticker']} {type(e).__name__}: {str(e)[:120]}")
            snap = None
        price = (snap or {}).get("price") if snap else None
        high_52w = (snap or {}).get("high_52w") if snap else None
        yh_mcap = (snap or {}).get("market_cap") if snap else None
        row["price"] = price
        row["high_52w"] = high_52w
        row["price_to_52w_high"] = price_to_high(price, high_52w)
        mcap = yh_mcap if yh_mcap else estimate_mcap(row.get("shares"), price)
        row["mcap"] = int(mcap) if mcap is not None else None
        row["mcap_source"] = "yahoo" if yh_mcap else ("shares_x_price" if mcap is not None else None)

    growth_kept = []
    for row in rows:
        if not row["growth_ok"]:
            continue
        if row.get("mcap") is not None and row["mcap"] < MIN_MCAP:
            mcap_excluded += 1
            continue
        growth_kept.append(row)
    rz.log(NAME, f"growth after mcap: {len(growth_kept)} (dropped {mcap_excluded})")

    pb_pool = []
    for row in rows:
        if not row["pb_rev_ok"]:
            continue
        if not pass_preboom_mcap(row.get("mcap")):
            continue
        if not pass_preboom_price(row.get("price_to_52w_high")):
            continue
        pb_pool.append(row)
    rz.log(NAME, f"preboom after mcap+price: {len(pb_pool)}")

    facts_cache, subs_cache = {}, {}

    def get_facts(cik):
        if cik not in facts_cache:
            try:
                facts_cache[cik] = http.json(FACTS.format(cik=int(cik)))
            except Exception as e:
                rz.log(NAME, f"facts {cik} {type(e).__name__}: {str(e)[:120]}")
                facts_cache[cik] = None
        return facts_cache[cik]

    def get_subs(cik):
        if cik not in subs_cache:
            try:
                subs_cache[cik] = http.json(SUBS.format(cik=int(cik)))
            except Exception as e:
                rz.log(NAME, f"subs {cik} {type(e).__name__}: {str(e)[:120]}")
                subs_cache[cik] = None
        return subs_cache[cik]

    need_b = [row for row in growth_kept if not (row.get("rpo_change") and row["rpo_change"].get("abs") is not None and row["rpo_change"]["abs"] > 0)]
    rz.log(NAME, f"need RPO-fallback or 8-K: {len(need_b)}")
    for i, row in enumerate(need_b):
        if i % 5 == 0:
            heartbeat({"phase": "facts_8k", "i": i, "n": len(need_b)})
        facts = get_facts(row["cik"])
        if facts:
            alt = extract_rpo_from_facts(facts)
            if alt:
                row["rpo_change"] = {k: alt[k] for k in ("abs", "pct", "current", "prior") if k in alt}
                if alt.get("accn"):
                    u = index_url(row["cik"], alt["accn"])
                    if u and u not in row["evidence_urls"]:
                        row["evidence_urls"].append(u)
            if row.get("shares") is None:
                row["shares"] = extract_shares_from_facts(facts)
                if row["mcap"] is None and row.get("price"):
                    mcap = estimate_mcap(row["shares"], row["price"])
                    row["mcap"] = int(mcap) if mcap is not None else None
        if row.get("rpo_change") and row["rpo_change"].get("abs") is not None and row["rpo_change"]["abs"] > 0:
            continue
        if row.get("mcap") is not None and row["mcap"] < MIN_MCAP:
            continue
        try:
            subs = get_subs(row["cik"])
            filings = filing_8ks(subs, now)
            hit, urls = check_guidance(http, row["cik"], filings)
            row["guidance_raise"] = bool(hit)
            for u in urls:
                if u not in row["evidence_urls"]:
                    row["evidence_urls"].append(u)
        except Exception as e:
            rz.log(NAME, f"8-K {row['ticker']} {type(e).__name__}: {str(e)[:120]}")

    survivors = []
    for row in growth_kept:
        if row.get("mcap") is not None and row["mcap"] < MIN_MCAP:
            mcap_excluded += 1
            continue
        survivors.append(row)
    growth_kept = survivors

    passed_ab = []
    for row in growth_kept:
        rpo_up = bool(row.get("rpo_change") and row["rpo_change"].get("abs") is not None and row["rpo_change"]["abs"] > 0)
        if rpo_up or row.get("guidance_raise"):
            item = {
                "kind": "growth",
                "ticker": row["ticker"], "name": row["name"], "cik": row["cik"],
                "exchange": row["exchange"],
                "revenue_yoy": row["revenue_yoy"],
                "rpo_change": row.get("rpo_change"),
                "fcf": row.get("fcf"),
                "guidance_raise": bool(row.get("guidance_raise")),
                "evidence_urls": list(row.get("evidence_urls") or []),
                "mcap": row.get("mcap"),
                "pass_C": row.get("pass_C"),
            }
            item["score"] = score_row(
                item["revenue_yoy"], item.get("rpo_change"),
                (item.get("fcf") or {}).get("value") if item.get("fcf") else None,
                row.get("ocf_positive"), row.get("turned_profitable"), item.get("guidance_raise"),
            )
            passed_ab.append(item)

    passed_ab.sort(key=lambda r: (-r["score"], r["ticker"]))
    growth_top = passed_ab[:TOP_N]

    # Preboom enrichment: companyfacts for cash/RPO/OCF + submissions flags (no exhibit download).
    pb_pass = []
    for i, row in enumerate(pb_pool):
        if i % 5 == 0:
            heartbeat({"phase": "preboom", "i": i, "n": len(pb_pool)})
        facts = get_facts(row["cik"])
        if facts:
            alt = extract_rpo_from_facts(facts)
            if alt and (not row.get("rpo_change") or row["rpo_change"].get("current") is None):
                row["rpo_change"] = {k: alt[k] for k in ("abs", "pct", "current", "prior") if k in alt}
            elif alt and alt.get("current") and not (row.get("rpo_change") or {}).get("current"):
                row["rpo_change"] = {k: alt[k] for k in ("abs", "pct", "current", "prior") if k in alt}
            if alt and alt.get("accn"):
                u = index_url(row["cik"], alt["accn"])
                if u and u not in row["evidence_urls"]:
                    row["evidence_urls"].append(u)
            if row.get("shares") is None:
                row["shares"] = extract_shares_from_facts(facts)
            if row.get("shares_ago") is None:
                row["shares_ago"] = shares_ago_from_facts(facts)
            cash = extract_cash_from_facts(facts)
            q_ocf = extract_quarterly_ocf(facts)
        else:
            cash, q_ocf = None, None
        rpo = row.get("rpo_change") or {}
        ttm = row.get("ttm_revenue")
        rpo_ratio = None
        if rpo.get("current") and ttm:
            rpo_ratio = round(float(rpo["current"]) / float(ttm), 3)
        rpo_qoq = rpo.get("pct")
        if not pass_preboom_backlog(rpo_ratio, rpo_qoq):
            continue
        cash_ok, cash_why = pass_preboom_cash(cash, q_ocf, row.get("mcap"))
        if not cash_ok:
            continue
        flags = []
        if dilution_yoy(row.get("shares"), row.get("shares_ago")):
            flags.append("dilution")
        try:
            subs = get_subs(row["cik"])
            cat, urls = catalyst_flags(subs, now, 180)
            flags.extend(cat)
            for u in urls:
                if u not in row["evidence_urls"]:
                    row["evidence_urls"].append(u)
        except Exception as e:
            rz.log(NAME, f"preboom 8-K {row['ticker']} {type(e).__name__}: {str(e)[:120]}")
        yoy_rows = row.get("preboom_yoy") or row.get("revenue_yoy") or []
        accel = accel_vs_2q(
            yoy_rows[0]["yoy_pct"] if yoy_rows else None,
            yoy_rows[2]["yoy_pct"] if len(yoy_rows) > 2 else None,
        )
        ratio = row.get("price_to_52w_high")
        strong = bool(ratio is not None and ratio <= PREBOOM_STRONG)
        coverage_x = None
        if cash is not None and q_ocf is not None and q_ocf < 0:
            coverage_x = round(cash / (-q_ocf), 2)
        cash_to_mcap = round(cash / row["mcap"], 4) if cash is not None and row.get("mcap") else None
        item = {
            "kind": "preboom",
            "ticker": row["ticker"], "name": row["name"], "cik": row["cik"],
            "exchange": row["exchange"],
            "price": row.get("price"),
            "high_52w": row.get("high_52w"),
            "price_to_52w_high": round(ratio, 4) if ratio is not None else None,
            "strong": strong,
            "revenue_yoy": yoy_rows,
            "rpo_change": rpo or None,
            "rpo_ratio": rpo_ratio,
            "cash_coverage": {
                "cash": int(cash) if cash is not None and abs(cash) >= 1 else cash,
                "quarterly_ocf": int(q_ocf) if q_ocf is not None and abs(q_ocf) >= 1 else q_ocf,
                "coverage_x": coverage_x,
                "cash_to_mcap": cash_to_mcap,
                "pass_reason": cash_why,
            },
            "flags": flags,
            "guidance_raise": False,
            "evidence_urls": list(row.get("evidence_urls") or []),
            "mcap": row.get("mcap"),
        }
        item["score"] = score_preboom(yoy_rows, rpo, rpo_ratio, ratio, strong, cash_ok, flags, accel)
        pb_pass.append(item)

    pb_pass.sort(key=lambda r: (-r["score"], r["ticker"]))
    pb_top = pb_pass[:TOP_N]
    top = growth_top + pb_top
    elapsed = round(time.time() - t0, 1)
    run_date = now.astimezone(KST).strftime("%Y-%m-%d")
    out_name = f"stock_screen_{run_date}.json"
    out_dir = os.path.join(ROOT, "dryrun") if dry else os.path.join(ROOT, "state")
    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, out_name)
    payload = {
        "meta": {
            "run_at_kst": now.astimezone(KST).isoformat(timespec="seconds"),
            "run_date": run_date,
            "universe_size": len(primary),
            "us_listed": n_us,
            "passed_A": passed_a,
            "passed_A_and_B": len(passed_ab),
            "growth_count": len(growth_top),
            "preboom_count": len(pb_top),
            "preboom_passed": len(pb_pass),
            "output_count": len(top),
            "elapsed_s": elapsed,
            "latest_frame": q_periods[0] if q_periods else None,
            "excluded": len(excluded),
            "mcap_excluded": mcap_excluded,
            "frames": q_periods,
            "limitations": [
                "Latest calendar-quarter frames are incomplete until most 10-Qs are filed; each name uses its latest YoY pair.",
                "Growth revenue universe uses us-gaap frames (RevenueFromContractWithCustomerExcludingAssessedTax, Revenues, RevenueFromContractWithCustomerIncludingAssessedTax), duration 60–120 days.",
                "Preboom revenue uses the first two tags only, duration 75–110 days, YoY >= +30%, and the same $20M latest-quarter floor.",
                "Market cap prefers Yahoo chart meta marketCap when present, else dei:EntityCommonStockSharesOutstanding × last close. Multi-class structures can be off. Growth keeps missing mcap; preboom requires a $300M–$10B estimate.",
                "52-week high is the max daily high on Yahoo chart v8 range=1y (plus meta.fiftyTwoWeekHigh if larger).",
                "Growth FCF bonus uses annual XBRL frames (OCF − capex). Preboom cash uses companyfacts cash+STI vs quarterly OCF.",
                "Guidance-raise is a regex over Item 2.02 / EX-99.1 text from the last 90 days (growth only).",
                "Preboom 8-K Item 1.01/8.01 (180 days) and share-count +25% YoY are flags only, never exclusions.",
                "preboom_signals_2026-11-10.md had no section c at implementation time; criteria came from Stock Manager's 11/10 brief.",
            ],
        },
        "results": top,
    }
    rz.atomic_write_json(out_path, payload)
    result_line = (
        f"{len(growth_top)}개 growth, {len(pb_top)}개 preboom "
        f"(universe {len(primary)}, A {passed_a}, A&B {len(passed_ab)}, {elapsed}s)"
    )
    rz.log(NAME, f"{result_line} -> {out_path}")
    for rec in growth_top[:5]:
        rz.log(NAME, f"  growth {rec['ticker']} score={rec['score']} yoy={rec['revenue_yoy'][0]['yoy_pct']}%")
    for rec in pb_top[:5]:
        y = rec["revenue_yoy"][0]["yoy_pct"] if rec.get("revenue_yoy") else None
        rz.log(NAME, f"  preboom {rec['ticker']} score={rec['score']} yoy={y}% px/52w={rec.get('price_to_52w_high')}")
    return {"path": out_path, "payload": payload, "result_line": result_line}


def tick(dry=False, once=False, no_notify=False, now=None, notify=None, http=None, fetch_chart_fn=None, wait_fn=None):
    now = now or dt.datetime.now(KST)
    if now.tzinfo is None:
        now = now.replace(tzinfo=KST)
    state_path = os.path.join(ROOT, "state", f"{NAME}.json")
    try:
        st = json.load(open(state_path, encoding="utf-8"))
    except (OSError, ValueError):
        st = {}
    wk = due_week(now, st.get("last_week"))
    if not once and not wk:
        heartbeat({"result": "not_due", "last_week": st.get("last_week")})
        return {"due": False, "last_week": st.get("last_week")}
    wait_fn = wait_fn or (lambda: gate.wait(timeout=1800, poll=30))
    rz.log(NAME, "waiting on loadgate")
    ok_gate, why = wait_fn()
    if not ok_gate:
        rz.log(NAME, f"loadgate busy: {why}")
        heartbeat({"result": "loadgate", "why": why})
        return {"due": True, "skipped": "loadgate", "why": why}
    http = http or Http(SEC_UA, RPS, hook=lambda: heartbeat({"phase": "http"}))
    try:
        rec = screen(now, http, dry=dry, notify=notify, fetch_chart_fn=fetch_chart_fn)
    except Exception as e:
        msg = rz.scrub(f"{type(e).__name__}: {str(e)[:200]}")
        rz.log(NAME, "ERROR", msg)
        heartbeat({"result": "error", "error": msg})
        if not no_notify:
            notify_result(False, "주간 종목 스크리닝에 실패했어요.", todo="다시 확인", dry=dry, notify=notify)
        raise
    if not dry and wk:
        st["last_week"] = wk
        st["last_run"] = now.isoformat(timespec="seconds")
        st["last_file"] = rec["path"]
        rz.atomic_write_json(state_path, st)
    heartbeat({"result": "ok", "file": rec["path"], "count": rec["payload"]["meta"]["output_count"]})
    if not no_notify:
        notify_result(True, owner_result_line(rec["payload"]), dry=dry, notify=notify)
    return rec


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--interval", type=int, default=3600)
    ap.add_argument("--once", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--no-notify", action="store_true")
    a = ap.parse_args()
    with rz.SingleInstance(NAME + ("_dry" if a.dry_run else "")):
        while True:
            try:
                r = tick(dry=a.dry_run, once=a.once, no_notify=a.no_notify)
                print(rz.iso(), json.dumps({k: r[k] for k in r if k != "payload"}, ensure_ascii=False, default=str), flush=True)
            except Exception as e:
                print(rz.iso(), "ERROR", type(e).__name__, rz.scrub(str(e))[:300], flush=True)
            heartbeat({"result": "loop"})
            if a.once:
                break
            time.sleep(a.interval)


if __name__ == "__main__":
    main()
