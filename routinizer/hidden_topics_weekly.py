#!/usr/bin/env python3
"""Hidden Systems weekly topic scout (Mondays 09:00 KST). Free sources only, read-only:
  - Wikipedia/Wikimedia REST: 30-day pageviews per seed article (interest + 7-day trend) and the last 7 days of
    "most read" articles (fresh Failure Autopsy incidents matching failure_keywords)
  - YouTube Data API search (read-only) with ~/.hiddensystems tokens: median views of the top Shorts for each query
    (demand) - skipped (and noted) if the token refresh fails (Testing-mode app) or quota is exhausted
  - pytrends if installed (skipped otherwise)
  - benchmark.json / BENCHMARK_DATABASE.md: format fit (keyword overlap with the benchmark's top videos)
Seeds live in hidden_topics_config.json. Covered topics (storyboards/*.json + research/fa_001) are excluded.
Output: research/topics/candidates_YYYYMMDD.json (~20 scored candidates with evidence links) + alert topics_ready.

  hidden_topics_weekly.py --once --dry-run   # run now, write to /home/box/routinizer/dryrun/, no alert file
  hidden_topics_weekly.py --interval 3600    # LIVE loop (collects once per ISO week, Monday >= 09:00 KST)
"""
import argparse
import datetime as dt
import glob
import json
import math
import os
import re
import statistics
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rz_common as rz  # noqa: E402

NAME = "hidden_topics"
REPO = os.environ.get("HS_REPO", "/workspace/autonomous-media-pipeline")
CONFIG = os.environ.get("HS_TOPICS_CONFIG", os.path.join(os.path.dirname(os.path.abspath(__file__)), "hidden_topics_config.json"))
HS_HOME = os.path.expanduser("~/.hiddensystems")
UA = {"User-Agent": "HiddenSystemsTopicScout/1.0 (been2531@users.noreply.github.com; weekly, low volume)"}


def http_json(url, headers=None, data=None, timeout=30, tries=3):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={**UA, **(headers or {})}, data=data)
            return json.load(urllib.request.urlopen(req, timeout=timeout))
        except urllib.error.HTTPError as e:
            if e.code in (404, 400, 401, 403):
                raise
            if i == tries - 1:
                raise
        except (urllib.error.URLError, OSError):
            if i == tries - 1:
                raise
        time.sleep(2 * (i + 1))


# ---------------------------------------------------------------- Wikipedia
def pageviews(title, days):
    end = dt.date.today() - dt.timedelta(days=1)
    start = end - dt.timedelta(days=days - 1)
    t = urllib.parse.quote(title.replace(" ", "_"), safe="")
    u = (f"https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/en.wikipedia.org/all-access/user/{t}/daily/"
         f"{start:%Y%m%d}/{end:%Y%m%d}")
    try:
        items = http_json(u)["items"]
    except urllib.error.HTTPError:
        return None
    v = [i["views"] for i in items]
    last7, before = v[-7:], v[:-7] or [0]
    return dict(article=title, url="https://en.wikipedia.org/wiki/" + t, avg_daily=round(sum(v) / max(1, len(v))),
                last7_avg=round(sum(last7) / max(1, len(last7))), trend=round((sum(last7) / max(1, len(last7))) / max(1, sum(before) / len(before)), 2))


def mostread(days, keywords):
    hits = {}
    kw_re = re.compile(r"\b(" + "|".join(re.escape(k) for k in keywords) + r")s?\b")
    for d in range(1, days + 1):
        day = dt.date.today() - dt.timedelta(days=d)
        try:
            j = http_json(f"https://en.wikipedia.org/api/rest_v1/feed/featured/{day:%Y/%m/%d}")
        except Exception:  # noqa: BLE001
            continue
        for a in (j.get("mostread") or {}).get("articles", []):
            # title + short description only (extracts produce false positives); whole-word match
            text = (a.get("normalizedtitle", "") + " " + (a.get("description") or "")).lower()
            if kw_re.search(text):
                t = a.get("normalizedtitle") or a.get("title")
                h = hits.setdefault(t, dict(article=t, url=a.get("content_urls", {}).get("desktop", {}).get("page"),
                                            description=a.get("description"), days=0, views=0))
                h["days"] += 1
                h["views"] += a.get("views", 0)
    return sorted(hits.values(), key=lambda x: -x["views"])


# ---------------------------------------------------------------- YouTube (read-only)
class YT:
    def __init__(self):
        self.at, self.note, self.searches = None, None, 0
        try:
            c = json.load(open(os.path.join(HS_HOME, "client_secret.json")))
            c = c.get("installed") or c.get("web") or c
            rt = json.load(open(os.path.join(HS_HOME, "youtube_token.json")))["refresh_token"]
            body = urllib.parse.urlencode(dict(client_id=c["client_id"], client_secret=c["client_secret"], refresh_token=rt,
                                               grant_type="refresh_token")).encode()
            self.at = json.load(urllib.request.urlopen(urllib.request.Request("https://oauth2.googleapis.com/token", data=body), timeout=30))["access_token"]
        except urllib.error.HTTPError as e:
            try:
                err = json.loads(e.read().decode()).get("error", e.code)
            except ValueError:
                err = e.code
            self.note = f"YouTube skipped: token refresh failed ({err}; Testing-mode tokens expire after 7 days, re-run tools/youtube_auth.py)"
        except (OSError, KeyError, ValueError) as e:
            self.note = f"YouTube skipped: credentials unavailable ({type(e).__name__})"

    def demand(self, q):
        if not self.at:
            return None
        base = "https://www.googleapis.com/youtube/v3/"
        try:
            s = http_json(base + "search?" + urllib.parse.urlencode(dict(part="id", q=q, type="video", videoDuration="short", order="viewCount",
                                                                          maxResults=10, relevanceLanguage="en")),
                          headers={"Authorization": "Bearer " + self.at})
            self.searches += 1
            ids = [i["id"]["videoId"] for i in s.get("items", [])]
            if not ids:
                return dict(query=q, median_views=0, top=[])
            v = http_json(base + "videos?" + urllib.parse.urlencode(dict(part="snippet,statistics", id=",".join(ids))),
                          headers={"Authorization": "Bearer " + self.at})
        except urllib.error.HTTPError as e:
            self.note = f"YouTube stopped after {self.searches} searches: HTTP {e.code} ({'quota' if e.code == 403 else 'error'})"
            self.at = None
            return None
        vids = sorted(((int(x["statistics"].get("viewCount", 0)), x) for x in v.get("items", [])), key=lambda t: -t[0])
        return dict(query=q, median_views=int(statistics.median([n for n, _ in vids])) if vids else 0,
                    top=[dict(title=x["snippet"]["title"][:80], channel=x["snippet"]["channelTitle"], views=n,
                              url=f"https://www.youtube.com/shorts/{x['id']}") for n, x in vids[:3]])


def trends(topics):
    try:
        from pytrends.request import TrendReq  # noqa: F401
    except ImportError:
        return None, "pytrends not installed (skipped)"
    try:
        from pytrends.request import TrendReq
        tr, out = TrendReq(hl="en-US", tz=0), {}
        for i in range(0, len(topics), 5):
            tr.build_payload(topics[i:i + 5], timeframe="today 3-m")
            df = tr.interest_over_time()
            for t in topics[i:i + 5]:
                if t in df:
                    out[t] = int(df[t].tail(4).mean())
            time.sleep(2)
        return out, None
    except Exception as e:  # noqa: BLE001
        return None, f"pytrends failed ({type(e).__name__}), skipped"


# ---------------------------------------------------------------- covered + benchmark
def covered_text():
    parts = []
    for p in glob.glob(os.path.join(REPO, "storyboards", "*.json")):
        if p.endswith(".approved.json"):
            continue
        parts.append(os.path.basename(p).replace("_", " "))
        try:
            d = json.load(open(p, encoding="utf-8"))
            parts += [str(d.get("id", "")).replace("_", " "), str(d.get("title", "")), json.dumps(d.get("sources", ""))[:2000]]
            for sc in d.get("scenes", [])[:40]:
                parts.append(str(sc.get("narration") or sc.get("vo") or sc.get("text") or "")[:300])
        except (ValueError, AttributeError):
            pass
    for p in glob.glob(os.path.join(REPO, "research", "fa_*", "*.md")):
        parts.append(open(p, encoding="utf-8", errors="replace").read()[:3000])
    return " ".join(parts).lower()


def benchmark_titles():
    try:
        return [(v.get("title", ""), v.get("views", 0), v.get("url")) for v in json.load(open(os.path.join(REPO, "benchmark.json")))["videos"]]
    except (OSError, ValueError, KeyError):
        return []


STOP = set("how the a an of in on to and is it works work why what does your inside explained".split())


def bench_fit(seed, bench):
    words = {w for w in re.findall(r"[a-z0-9]+", (seed["topic"] + " " + seed.get("yt", "")).lower()) if w not in STOP and len(w) > 2}
    hits = [b for b in bench if words & set(re.findall(r"[a-z0-9]+", b[0].lower()))]
    return hits[:3]


# ---------------------------------------------------------------- scoring
def score(c, has_yt):
    w = c["wiki"]
    wiki = min(1.0, math.log10((w or {}).get("avg_daily", 0) + 1) / 4.0)          # 10k/day -> 1.0
    trend = min(1.0, max(0.0, ((w or {}).get("trend", 1.0) or 1.0) - 1.0))         # +100% last week -> 1.0
    yt = min(1.0, math.log10((c["youtube"] or {}).get("median_views", 0) + 1) / 7.0) if c.get("youtube") else None  # 10M -> 1.0
    fresh = 1.0 if c.get("fresh") else 0.0
    bench = 1.0 if c["benchmark_matches"] else 0.0
    if has_yt and yt is not None:
        s = 0.35 * wiki + 0.15 * trend + 0.35 * yt + 0.10 * bench + 0.05 * fresh
    else:
        s = 0.55 * wiki + 0.20 * trend + 0.15 * bench + 0.10 * fresh
    c["score_parts"] = dict(wiki_interest=round(wiki, 3), trend=round(trend, 3), youtube_demand=None if yt is None else round(yt, 3),
                            benchmark_fit=bench, fresh=fresh)
    c["score"] = round(100 * s, 1)


def collect(cfg):
    notes = []
    cov = covered_text()
    bench = benchmark_titles()
    cands, covered = [], []
    for brand, seeds in cfg["brands"].items():
        for s in seeds:
            hit = [k for k in s.get("dedup", []) if k in cov]
            if hit:
                covered.append(dict(brand=brand, topic=s["topic"], matched=hit))
                continue
            pv = [p for p in (pageviews(a, cfg["pageview_days"]) for a in s.get("wiki", [])) if p]
            best = max(pv, key=lambda p: p["avg_daily"]) if pv else None
            cands.append(dict(brand=brand, topic=s["topic"], yt_query=s.get("yt"), wiki=best, wiki_all=pv, official=s.get("official"),
                              benchmark_matches=[dict(title=t, views=v, url=u) for t, v, u in bench_fit(s, bench)], youtube=None))
    known = " ".join(c["topic"].lower() + " " + " ".join(p["article"].lower() for p in c["wiki_all"]) for c in cands) + " " + cov
    for m in mostread(cfg["mostread_days"], cfg["failure_keywords"])[:8]:
        if m["article"].lower() in known:
            continue
        cands.append(dict(brand="failure_autopsy", topic=f"{m['article']} (fresh, most-read {m['days']} of last {cfg['mostread_days']} days)",
                          yt_query=f"{m['article']} explained", fresh=True, description=m.get("description"),
                          wiki=dict(article=m["article"], url=m["url"], avg_daily=round(m["views"] / max(1, m["days"])), trend=2.0),
                          wiki_all=[], official=None, benchmark_matches=[], youtube=None,
                          caution="fresh event: check for an official investigation report before scripting"))
    for c in cands:
        score(c, False)
    yt = YT()
    if yt.note:
        notes.append(yt.note)
    for c in sorted(cands, key=lambda c: -c["score"])[: cfg["youtube_max_searches"]]:
        if not yt.at:
            break
        c["youtube"] = yt.demand(c["yt_query"])
    has_yt = any(c.get("youtube") for c in cands)
    if yt.note and has_yt:
        notes.append(yt.note)
    for c in cands:
        score(c, has_yt and c.get("youtube") is not None)
    tr, tnote = trends([c["topic"][:90] for c in sorted(cands, key=lambda c: -c["score"])[:15]])
    if tnote:
        notes.append(tnote)
    if tr:
        for c in cands:
            c["google_trends_3m"] = tr.get(c["topic"][:90])
    ranked = sorted(cands, key=lambda c: -c["score"])
    n, fa_min = cfg["output_count"], cfg["min_failure_autopsy"]
    fa = [c for c in ranked if c["brand"] == "failure_autopsy"][:fa_min]
    rest = [c for c in ranked if c not in fa][: max(0, n - len(fa))]
    pick = sorted(fa + rest, key=lambda c: -c["score"])
    for i, c in enumerate(pick, 1):
        c["rank"] = i
        c["evidence"] = [x for x in ([c["wiki"]["url"]] if c.get("wiki") else []) + ([c["official"]] if c.get("official") else [])
                         + [t["url"] for t in (c.get("youtube") or {}).get("top", [])] + [b["url"] for b in c["benchmark_matches"]] if x]
        c.pop("wiki_all", None)
    return dict(generated_at=rz.iso(), sources=dict(wikipedia="pageviews + most-read (Wikimedia REST)", youtube=bool(has_yt), youtube_searches=yt.searches,
                                                    pytrends=bool(tr), benchmark="benchmark.json"),
                notes=notes, covered_excluded=covered, scoring="0.35 wiki interest + 0.15 trend + 0.35 YouTube Shorts demand + 0.10 benchmark fit + 0.05 fresh "
                "(without YouTube: 0.55/0.20/0.15/0.10)", candidates=pick)


def run(st, args):
    cfg = json.load(open(CONFIG, encoding="utf-8"))
    t = rz.now().astimezone(rz.KST)
    wk = t.strftime("%G-W%V")
    sch = cfg.get("schedule", {})
    due = (t.isoweekday() > sch.get("weekday", 1) or (t.isoweekday() == sch.get("weekday", 1) and t.hour >= sch.get("hour", 9))) and st.data.get("last_week") != wk
    if not (due or args.once):
        st.heartbeat(result="not_due", last_week=st.data.get("last_week"))
        return
    res = collect(cfg)
    d = os.path.join(rz.ROOT, "dryrun") if args.dry_run else os.path.join(REPO, "research", "topics")
    os.makedirs(d, exist_ok=True)
    out = os.path.join(d, f"candidates_{t:%Y%m%d}.json")
    rz.atomic_write_json(out, res)
    top = [(c["rank"], c["brand"][:2], c["topic"][:45], c["score"]) for c in res["candidates"][:8]]
    rz.log(NAME, f"{len(res['candidates'])} candidates -> {out}; excluded covered: {[c['topic'] for c in res['covered_excluded']]}")
    for x in top:
        rz.log(NAME, "  #%d [%s] %s  score %.1f" % x)
    for n in res["notes"]:
        rz.log(NAME, "note:", n)
    rz.alert(st, "topics_ready", wk, f"{len(res['candidates'])} topic candidates: {out}" + (f" | notes: {'; '.join(res['notes'])}" if res["notes"] else ""),
             severity="info", repeat_hours=24 * 8, dry_run=args.dry_run, file=out, top5=[c["topic"] for c in res["candidates"][:5]])
    if not args.dry_run:
        st.data["last_week"] = wk
    st.heartbeat(result="collected", file=out, dry_run=args.dry_run)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--once", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--interval", type=int, default=3600)
    a = ap.parse_args()
    with rz.SingleInstance(NAME + ("_dry" if a.dry_run else "")):
        st = rz.State(NAME + ("_dry" if a.dry_run else ""))
        while True:
            try:
                run(st, a)
            except Exception as ex:  # noqa: BLE001
                rz.alert(st, "watcher_error", "cycle", rz.scrub(f"{type(ex).__name__}: {str(ex)[:300]}"), severity="error", dry_run=a.dry_run)
                st.heartbeat(result="error", error=rz.scrub(str(ex)[:300]))
            st.save()
            if a.once:
                break
            time.sleep(a.interval)


if __name__ == "__main__":
    main()
