"""Dry-run tests for rz_stock_watch (no network, no Telegram send)."""
import datetime as dt, importlib, json, os, sys, tempfile, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
FORM4_BIG = """<ownershipDocument><nonDerivativeTable>
<nonDerivativeTransaction>
  <transactionAmounts>
    <transactionShares><value>10000</value></transactionShares>
    <transactionPricePerShare><value>150</value></transactionPricePerShare>
    <transactionAcquiredDisposedCode><value>D</value></transactionAcquiredDisposedCode>
  </transactionAmounts>
</nonDerivativeTransaction>
</nonDerivativeTable></ownershipDocument>"""
FORM4_SMALL = FORM4_BIG.replace("10000", "10").replace("150", "20")


class T(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        os.makedirs(os.path.join(self.d, "state"))
        os.makedirs(os.path.join(self.d, "ai_queue"))
        os.environ["ROUTINIZER_HOME"] = self.d
        self.wl_path = os.path.join(self.d, "state", "stock_watchlist.json")
        json.dump({
            "holdings": ["ONDS", "PLTR"], "watch": ["PL", "BE", "COHR"],
            "rules": {
                "ONDS": {"below": 4.60, "down_pct": 8},
                "PLTR": {"below": 160, "down_pct": 6},
                "PL": {"down_pct": 10}, "BE": {"down_pct": 10}, "COHR": {"down_pct": 10},
            },
            "down_from_5d_high_pct": 15,
            "events": [{"ticker": "ONDS", "kind": "earnings", "at_kst": "2026-11-13T07:00"}],
        }, open(self.wl_path, "w"))
        os.environ["STOCK_WATCHLIST"] = self.wl_path
        self.xp = os.path.join(self.d, "xposts")
        os.makedirs(self.xp)
        os.environ["STOCK_XPOSTS"] = self.xp
        sys.path.insert(0, HERE)
        import rz_common, notify_telegram, rz_stock_watch
        importlib.reload(rz_common)
        importlib.reload(notify_telegram)
        self.SW = importlib.reload(rz_stock_watch)
        self.notices = []

    def fake_notify(self, item, dry_run=False):
        self.notices.append(item)
        return {"sent": False, "dry_run": True, "immediate": True, "kind": item.get("kind")}

    def test_qc(self):
        self.assertTrue(self.SW.qc_post("ONDS held below the line $ONDS").get("ok"))
        self.assertIn("link", self.SW.qc_post("see https://x.com/x").get("reasons"))
        self.assertIn("hashtag", self.SW.qc_post("hello #stocks").get("reasons"))
        self.assertIn("cashtags", self.SW.qc_post("$ONDS $PLTR $PL today").get("reasons"))
        self.assertTrue(self.SW.qc_reply("short $ONDS note").get("ok"))
        self.assertIn("over_280", self.SW.qc_reply("x" * 281).get("reasons"))

    def test_eval_price_rules(self):
        wl = json.load(open(self.wl_path))
        onds = self.SW.eval_price({"ticker": "ONDS", "price": 4.50, "prev_close": 5.0, "change_pct": -10.0, "high_5d": 5.2}, wl)
        conds = {r["condition"] for r in onds}
        self.assertIn("below_4.6", conds)
        self.assertIn("down_8pct", conds)
        pltr = self.SW.eval_price({"ticker": "PLTR", "price": 170, "prev_close": 175, "change_pct": -2.86, "high_5d": 180}, wl)
        self.assertEqual(pltr, [])
        pl = self.SW.eval_price({"ticker": "PL", "price": 10, "prev_close": 12, "change_pct": -16.67, "high_5d": 12}, wl)
        self.assertTrue(any(r["condition"] == "down_10pct" for r in pl))
        dip = self.SW.eval_price({"ticker": "BE", "price": 85, "prev_close": 88, "change_pct": -3.4, "high_5d": 100}, wl)
        self.assertTrue(any(r["condition"] == "down_15pct_5d_high" for r in dip))

    def test_form4_and_forms(self):
        self.assertGreaterEqual(self.SW.form4_sale_value(FORM4_BIG), 1_000_000)
        self.assertLess(self.SW.form4_sale_value(FORM4_SMALL), 1_000_000)
        self.assertTrue(self.SW.match_form("8-K"))
        self.assertTrue(self.SW.match_form("424B5"))
        self.assertFalse(self.SW.match_form("SC 13G/A"))
        self.assertFalse(self.SW.match_form("SCHEDULE 13G/A"))
        self.assertFalse(self.SW.match_form("SC 13G"))
        self.assertTrue(self.SW.match_form("SCHEDULE 13D"))
        self.assertTrue(self.SW.match_form("SCHEDULE 13D/A"))
        self.assertEqual(self.SW.canonical_form("SCHEDULE 13G/A"), "SC 13G/A")
        self.assertFalse(self.SW.match_form("4"))
        recs = self.SW.eval_filings("ONDS", 1646188, {
            "filings": {"recent": {"form": ["4", "8-K"], "accessionNumber": ["0001-26-000001", "0001-26-000002"],
                                   "primaryDocument": ["form4.xml", "a.htm"]}}
        }, fetch_xml=lambda url: FORM4_BIG)
        kinds = {r["condition"] for r in recs}
        self.assertTrue(any(c.startswith("form4_sale_") for c in kinds))
        self.assertIn("form_8-K", kinds)

    def test_once_per_day_and_earnings(self):
        now = dt.datetime(2026, 11, 13, 7, 0, tzinfo=self.SW.KST)
        snaps = {"ONDS": {"ticker": "ONDS", "price": 4.50, "prev_close": 5.0, "change_pct": -10.0, "high_5d": 5.0},
                 "PLTR": {"ticker": "PLTR", "price": 200, "prev_close": 201, "change_pct": -0.5, "high_5d": 202}}
        def fc(t):
            return snaps.get(t)
        def http(url, ua, timeout=30):
            return 200, {}
        r1 = self.SW.tick(dry=True, now=now, notify=self.fake_notify, fetch_chart_fn=fc, http=http,
                          fetch_xml=lambda u: FORM4_SMALL, watchlist_path=self.wl_path, xposts_root=self.xp)
        # dry still records? tick dry does not save state — so second call would re-fire
        # use live state save with dry notify but dry=False would write queue under ROUTINIZER_HOME
        r1 = self.SW.tick(dry=False, now=now, notify=self.fake_notify, fetch_chart_fn=fc, http=http,
                          fetch_xml=lambda u: FORM4_SMALL, watchlist_path=self.wl_path, xposts_root=self.xp)
        n1 = len(self.notices)
        self.assertGreaterEqual(n1, 1)
        self.assertTrue(any(i.get("kind") == "buy_alert" for i in self.notices))
        self.assertTrue(any(i.get("kind") == "earnings" for i in self.notices) or
                        any("earnings" in str(i) for i in self.notices))
        q1 = open(os.path.join(self.d, "ai_queue", "stock_manager.jsonl")).read().splitlines()
        self.assertTrue(q1)
        r2 = self.SW.tick(dry=False, now=now + dt.timedelta(minutes=5), notify=self.fake_notify,
                          fetch_chart_fn=fc, http=http, fetch_xml=lambda u: FORM4_SMALL,
                          watchlist_path=self.wl_path, xposts_root=self.xp)
        self.assertEqual(r2["slot"], None)  # same 07 slot already done
        self.assertEqual(len(self.notices), n1)

    def _write_xpost_day(self, day, n_replies=3, posts=(1, 2)):
        folder = os.path.join(self.xp, day)
        os.makedirs(folder, exist_ok=True)
        if 1 in posts:
            open(os.path.join(folder, "post_1.txt"), "w").write("First $ONDS note")
        if 2 in posts:
            open(os.path.join(folder, "post_2.txt"), "w").write("Second $PLTR note")
        for i in range(1, n_replies + 1):
            open(os.path.join(folder, f"reply{i}.txt"), "w").write(f"Reply {i} $ONDS")
        return folder

    def _planned_ats(self, planned):
        return {it["slot"]: dt.datetime.fromisoformat(it["at"]) for it in planned}

    def test_xposts_early_flag_noon_post2(self):
        day = "2026-11-12"
        folder = self._write_xpost_day(day, n_replies=3)
        now = dt.datetime(2026, 11, 12, 7, 30, tzinfo=self.SW.KST)
        ats = self._planned_ats(self.SW.schedule_xposts(day, folder, now))
        self.assertEqual(ats["post_1"], now)
        self.assertEqual(ats["reply_1"], dt.datetime(2026, 11, 12, 7, 45, tzinfo=self.SW.KST))
        self.assertEqual(ats["reply_2"], dt.datetime(2026, 11, 12, 8, 0, tzinfo=self.SW.KST))
        self.assertEqual(ats["reply_3"], dt.datetime(2026, 11, 12, 8, 15, tzinfo=self.SW.KST))
        self.assertEqual(ats["post_2"], dt.datetime(2026, 11, 12, 12, 30, tzinfo=self.SW.KST))

    def test_xposts_late_flag_post2_after_last_reply(self):
        day = "2026-11-12"
        folder = self._write_xpost_day(day, n_replies=3)
        now = dt.datetime(2026, 11, 12, 12, 10, tzinfo=self.SW.KST)
        ats = self._planned_ats(self.SW.schedule_xposts(day, folder, now))
        self.assertEqual(ats["post_1"], now)
        self.assertEqual(ats["reply_1"], dt.datetime(2026, 11, 12, 12, 25, tzinfo=self.SW.KST))
        self.assertEqual(ats["reply_2"], dt.datetime(2026, 11, 12, 12, 40, tzinfo=self.SW.KST))
        self.assertEqual(ats["reply_3"], dt.datetime(2026, 11, 12, 12, 55, tzinfo=self.SW.KST))
        # last reply 12:55 + 30m = 13:25; 12:30 would land between replies
        self.assertEqual(ats["post_2"], dt.datetime(2026, 11, 12, 13, 25, tzinfo=self.SW.KST))
        self.assertGreater(ats["post_2"], ats["reply_3"])

    def test_xpost_korean_labels(self):
        items = [
            {"slot": "post_1"}, {"slot": "reply_1"}, {"slot": "reply_2"},
            {"slot": "reply_3"}, {"slot": "post_2"},
        ]
        self.assertEqual(self.SW.xpost_label("post_1", items), "원글 1/2")
        self.assertEqual(self.SW.xpost_label("post_2", items), "원글 2/2")
        self.assertEqual(self.SW.xpost_label("reply_1", items), "답글 1/3")
        self.assertEqual(self.SW.xpost_label("reply_3", items), "답글 3/3")

    def test_xposts_schedule_and_once(self):
        day = "2026-11-10"
        folder = self._write_xpost_day(day, n_replies=2)
        now = dt.datetime(2026, 11, 10, 8, 5, tzinfo=self.SW.KST)
        # no done.flag yet
        r = self.SW.tick(dry=False, now=now, notify=self.fake_notify, watchlist_path=self.wl_path, xposts_root=self.xp)
        self.assertEqual(r["xposts_sent"], 0)
        open(os.path.join(folder, "done.flag"), "w").write("ok")
        r = self.SW.tick(dry=False, now=now, notify=self.fake_notify, watchlist_path=self.wl_path, xposts_root=self.xp)
        slots = [i.get("kind") + ":" + str(i.get("result") or i.get("title")) for i in self.notices]
        self.assertTrue(any(i.get("kind") == "x_intent" and i.get("result") == "원글 1/2" for i in self.notices), slots)
        self.assertFalse(any((i.get("result") or "").startswith("원글 2") or i.get("result") == "post_2" for i in self.notices))
        # replies at +15m / +30m; old 3.5h window must not send post_2 early
        n = len(self.notices)
        self.SW.tick(dry=False, now=now + dt.timedelta(minutes=15), notify=self.fake_notify,
                     watchlist_path=self.wl_path, xposts_root=self.xp)
        self.assertTrue(any(i.get("result") == "답글 1/2" for i in self.notices[n:]))
        self.SW.tick(dry=False, now=now + dt.timedelta(minutes=30), notify=self.fake_notify,
                     watchlist_path=self.wl_path, xposts_root=self.xp)
        self.assertTrue(any(i.get("result") == "답글 2/2" for i in self.notices))
        self.assertFalse(any(i.get("result") == "원글 2/2" for i in self.notices))
        self.SW.tick(dry=False, now=now + dt.timedelta(hours=3, minutes=30), notify=self.fake_notify,
                     watchlist_path=self.wl_path, xposts_root=self.xp)
        self.assertFalse(any(i.get("result") == "원글 2/2" for i in self.notices))
        self.SW.tick(dry=False, now=dt.datetime(2026, 11, 10, 12, 30, tzinfo=self.SW.KST),
                     notify=self.fake_notify, watchlist_path=self.wl_path, xposts_root=self.xp)
        results = [i.get("result") for i in self.notices if i.get("kind") == "x_intent"]
        self.assertEqual(results, ["원글 1/2", "답글 1/2", "답글 2/2", "원글 2/2"])
        n2 = len(self.notices)
        # process day once: another done tick must not resend post_1
        self.SW.tick(dry=False, now=dt.datetime(2026, 11, 10, 12, 33, tzinfo=self.SW.KST),
                     notify=self.fake_notify, watchlist_path=self.wl_path, xposts_root=self.xp)
        self.assertEqual(len(self.notices), n2)

    def test_xpost_summary_json_and_fallback(self):
        day = "2026-11-12"
        folder = self._write_xpost_day(day, n_replies=1)
        open(os.path.join(folder, "post_1.txt"), "w").write(
            "First sentence from the body. Second sentence stays out.")
        open(os.path.join(folder, "reply1.txt"), "w").write("Reply body first line\nMore")
        json.dump({"post_1": "한 줄 요약", "post_2": "둘째 원글"},
                  open(os.path.join(folder, "summary.json"), "w"), ensure_ascii=False)
        now = dt.datetime(2026, 11, 12, 7, 30, tzinfo=self.SW.KST)
        planned = {it["slot"]: it for it in self.SW.schedule_xposts(day, folder, now)}
        self.assertEqual(planned["post_1"]["summary"], "한 줄 요약")
        self.assertEqual(planned["post_2"]["summary"], "둘째 원글")
        self.assertEqual(planned["reply_1"]["summary"], "Reply body first line")
        # no summary.json: fall back to first sentence
        os.remove(os.path.join(folder, "summary.json"))
        planned2 = {it["slot"]: it for it in self.SW.schedule_xposts(day, folder, now)}
        self.assertEqual(planned2["post_1"]["summary"], "First sentence from the body.")
        self.assertEqual(self.SW.xpost_first_sentence("Hello world. More"), "Hello world.")
        # send_xpost_item passes summary through and keeps Korean labels
        got = []
        self.SW.send_xpost_item(planned["post_1"], dry=True,
                                notify=lambda item, dry_run=False: got.append(item) or {"ok": True},
                                siblings=list(planned.values()))
        self.assertEqual(got[0]["result"], "원글 1/2")
        self.assertEqual(got[0]["summary"], "한 줄 요약")
        self.assertEqual(got[0]["kind"], "x_intent")

    def test_x_intent_url_and_qc_fail(self):

        day = "2026-11-10"
        folder = os.path.join(self.xp, day)
        os.makedirs(folder)
        open(os.path.join(folder, "post_1.txt"), "w").write("Bad #hashtag post")
        open(os.path.join(folder, "done.flag"), "w").write("ok")
        now = dt.datetime(2026, 11, 10, 8, 0, tzinfo=self.SW.KST)
        self.SW.tick(dry=False, now=now, notify=self.fake_notify, watchlist_path=self.wl_path, xposts_root=self.xp)
        self.assertTrue(any(i.get("kind") == "qa_fail" for i in self.notices))
        self.assertFalse(any(i.get("kind") == "x_intent" for i in self.notices))
        u = self.SW.intent_url("hello world")
        self.assertTrue(u.startswith("https://x.com/intent/tweet?text="))

    def test_edgar_cutoff_accession_and_schedule_forms(self):
        """Offline EDGAR scan: date cutoff, accession fire_key, SCHEDULE 13G/A, filed field."""
        now = dt.datetime(2026, 11, 11, 7, 0, tzinfo=self.SW.KST)
        submissions = {
            "filings": {"recent": {
                "form": ["10-K", "8-K", "8-K", "SCHEDULE 13D/A", "S-1", "8-K"],
                "accessionNumber": [
                    "0000000000-19-000001",
                    "0000000000-26-000111",
                    "0000000000-26-000222",
                    "0000000000-26-000333",
                    "0000000000-20-000444",
                    "0000000000-26-000003",
                ],
                "primaryDocument": ["k.htm", "a.htm", "b.htm", "c.htm", "s.htm", "old.htm"],
                "filingDate": ["2019-03-01", "2026-11-11", "2026-11-11", "2026-11-11", "2020-01-15", "2026-11-03"],
            }}
        }
        table = {
            "0": {"ticker": "ONDS", "cik_str": 1646188},
            "1": {"ticker": "PLTR", "cik_str": 1321655},
            "2": {"ticker": "PL", "cik_str": 1},
            "3": {"ticker": "BE", "cik_str": 2},
            "4": {"ticker": "COHR", "cik_str": 3},
        }
        empty = {"filings": {"recent": {"form": [], "accessionNumber": [], "primaryDocument": [], "filingDate": []}}}

        def http(url, ua, timeout=30):
            if "company_tickers" in url:
                return 200, table
            if "CIK0001646188" in url:
                return 200, submissions
            return 200, empty

        def fc(t):
            return {"ticker": t, "price": 200, "prev_close": 201, "change_pct": -0.5, "high_5d": 202}

        # Seed one already-queued 8-K from a url-only (pre-accession-field) queue line.
        qpath = os.path.join(self.d, "ai_queue", "stock_manager.jsonl")
        seeded_url = "https://www.sec.gov/Archives/edgar/data/1646188/000000000026000111/a.htm"
        with open(qpath, "w", encoding="utf-8") as f:
            f.write(json.dumps({
                "ts": "2026-11-11T01:00:00+09:00", "ticker": "ONDS", "kind": "filing",
                "condition": "form_8-K", "price": None, "change_pct": None, "url": seeded_url,
            }) + "\n")

        self.SW.tick(dry=False, now=now, notify=self.fake_notify, fetch_chart_fn=fc, http=http,
                     fetch_xml=lambda u: FORM4_SMALL, watchlist_path=self.wl_path, xposts_root=self.xp)
        lines = [json.loads(l) for l in open(qpath, encoding="utf-8") if l.strip()]
        filings = [l for l in lines if l.get("kind") == "filing"]
        accns = [l.get("accession") or self.SW.accession_from_url(l.get("url") or "") for l in filings]
        # old 2019/2020 filings and the Nov 3 (outside first-run 7-day window) are skipped
        self.assertNotIn("0000000000-19-000001", accns)
        self.assertNotIn("0000000000-20-000444", accns)
        self.assertNotIn("0000000000-26-000003", accns)
        # seeded accession is not re-queued; the other same-day 8-K and SCHEDULE 13G/A are
        self.assertEqual(accns.count("0000000000-26-000111"), 1)
        self.assertEqual(accns.count("0000000000-26-000222"), 1)
        self.assertEqual(accns.count("0000000000-26-000333"), 1)
        self.assertEqual(len(filings), 3)
        self.assertTrue(any(l.get("condition") == "form_SC 13D/A" for l in filings))
        fresh = [l for l in filings if l.get("accession") in ("0000000000-26-000222", "0000000000-26-000333")]
        self.assertTrue(all("filed" in l and l["filed"] for l in fresh))
        self.assertTrue(all(l["filed"].startswith("2026-11-11") for l in fresh))
        # two same-day 8-Ks: seeded one plus the new 000222 (both dated 2026-11-11)
        eightks = [l for l in filings if l.get("condition") == "form_8-K"]
        self.assertEqual({self.SW.normalize_accession(l.get("accession") or self.SW.accession_from_url(l.get("url") or ""))
                          for l in eightks},
                         {"0000000000-26-000111", "0000000000-26-000222"})

        # Next day: same accessions in-window must not re-queue
        now2 = dt.datetime(2026, 11, 12, 1, 0, tzinfo=self.SW.KST)
        self.SW.tick(dry=False, now=now2, notify=self.fake_notify, fetch_chart_fn=fc, http=http,
                     fetch_xml=lambda u: FORM4_SMALL, watchlist_path=self.wl_path, xposts_root=self.xp)
        lines2 = [json.loads(l) for l in open(qpath, encoding="utf-8") if l.strip()]
        self.assertEqual(len([l for l in lines2 if l.get("kind") == "filing"]), 3)

        # A new same-form 8-K (new accession) still queues once
        submissions["filings"]["recent"]["form"].append("8-K")
        submissions["filings"]["recent"]["accessionNumber"].append("0000000000-26-000555")
        submissions["filings"]["recent"]["primaryDocument"].append("d.htm")
        submissions["filings"]["recent"]["filingDate"].append("2026-11-12")
        now3 = dt.datetime(2026, 11, 12, 7, 0, tzinfo=self.SW.KST)
        self.SW.tick(dry=False, now=now3, notify=self.fake_notify, fetch_chart_fn=fc, http=http,
                     fetch_xml=lambda u: FORM4_SMALL, watchlist_path=self.wl_path, xposts_root=self.xp)
        lines3 = [json.loads(l) for l in open(qpath, encoding="utf-8") if l.strip()]
        filings3 = [l for l in lines3 if l.get("kind") == "filing"]
        accns3 = [l.get("accession") or self.SW.accession_from_url(l.get("url") or "") for l in filings3]
        self.assertEqual(accns3.count("0000000000-26-000555"), 1)
        self.assertEqual(len(filings3), 4)
        # Yahoo price triggers must still fire on a later slot when the rule hits
        def fc_hit(t):
            if t == "ONDS":
                return {"ticker": "ONDS", "price": 4.50, "prev_close": 5.0, "change_pct": -10.0, "high_5d": 5.2}
            return {"ticker": t, "price": 200, "prev_close": 201, "change_pct": -0.5, "high_5d": 202}
        now4 = dt.datetime(2026, 11, 13, 1, 0, tzinfo=self.SW.KST)
        n_before = len(lines3)
        self.SW.tick(dry=False, now=now4, notify=self.fake_notify, fetch_chart_fn=fc_hit, http=http,
                     fetch_xml=lambda u: FORM4_SMALL, watchlist_path=self.wl_path, xposts_root=self.xp)
        lines4 = [json.loads(l) for l in open(qpath, encoding="utf-8") if l.strip()]
        new_lines = lines4[n_before:]
        self.assertTrue(any(l.get("kind") == "price" and l.get("ticker") == "ONDS" for l in new_lines))
        self.assertFalse(any(l.get("kind") == "filing" and l.get("accession") == "0000000000-26-000555" for l in new_lines))


    def test_reply_intent_url_in_reply_to(self):
        """reply_ slots whose first line is a tweet ID -> ?in_reply_to=ID&text=<rest>."""
        import urllib.parse as up
        u = self.SW.intent_url("1857000000000000001\nSecond line here #x", reply=True)
        self.assertTrue(u.startswith("https://x.com/intent/tweet?in_reply_to=1857000000000000001&text="))
        q = up.parse_qs(up.urlparse(u).query)
        self.assertEqual(q["in_reply_to"], ["1857000000000000001"])
        self.assertEqual(q["text"], ["Second line here #x"])
        # no numeric first line -> plain text intent, whole body kept
        u2 = self.SW.intent_url("Not an id\nbody", reply=True)
        self.assertTrue(u2.startswith("https://x.com/intent/tweet?text="))
        self.assertNotIn("in_reply_to", u2)
        self.assertEqual(up.parse_qs(up.urlparse(u2).query)["text"], ["Not an id\nbody"])
        # original posts never get in_reply_to even with a numeric first line
        u3 = self.SW.intent_url("123\nbody")
        self.assertNotIn("in_reply_to", u3)

    def test_send_reply_slot_uses_in_reply_to_and_body_summary(self):
        got = []
        it = {"slot": "reply_1", "qc_ok": True, "text": "1857000000000000002\nFirst sentence. More."}
        self.SW.send_xpost_item(it, notify=lambda item, dry_run=False: got.append(item) or {"ok": True},
                                siblings=[it])
        self.assertIn("in_reply_to=1857000000000000002", got[0]["link"])
        self.assertNotIn("1857000000000000002", got[0]["summary"])
        it2 = {"slot": "post_1", "qc_ok": True, "text": "1857000000000000003\nbody"}
        got2 = []
        self.SW.send_xpost_item(it2, notify=lambda item, dry_run=False: got2.append(item) or {"ok": True},
                                siblings=[it2])
        self.assertNotIn("in_reply_to", got2[0]["link"])


if __name__ == "__main__":
    unittest.main()
