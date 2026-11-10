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
        self.assertTrue(self.SW.match_form("SC 13G/A"))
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

    def test_xposts_schedule_and_once(self):
        day = "2026-11-10"
        folder = os.path.join(self.xp, day)
        os.makedirs(folder)
        open(os.path.join(folder, "post_1.txt"), "w").write("First $ONDS note")
        open(os.path.join(folder, "post_2.txt"), "w").write("Second $PLTR note")
        open(os.path.join(folder, "reply1.txt"), "w").write("Reply one $ONDS")
        open(os.path.join(folder, "reply2.txt"), "w").write("Reply two $PLTR")
        now = dt.datetime(2026, 11, 10, 8, 5, tzinfo=self.SW.KST)
        # no done.flag yet
        r = self.SW.tick(dry=False, now=now, notify=self.fake_notify, watchlist_path=self.wl_path, xposts_root=self.xp)
        self.assertEqual(r["xposts_sent"], 0)
        open(os.path.join(folder, "done.flag"), "w").write("ok")
        r = self.SW.tick(dry=False, now=now, notify=self.fake_notify, watchlist_path=self.wl_path, xposts_root=self.xp)
        slots = [i.get("kind") + ":" + str(i.get("result") or i.get("title")) for i in self.notices]
        self.assertTrue(any(i.get("kind") == "x_intent" and i.get("result") == "post_1" for i in self.notices), slots)
        self.assertFalse(any(i.get("result") == "post_2" for i in self.notices))
        # midway: first reply (~1.166h), not yet second / post_2
        later = now + dt.timedelta(hours=1, minutes=20)
        n = len(self.notices)
        self.SW.tick(dry=False, now=later, notify=self.fake_notify, watchlist_path=self.wl_path, xposts_root=self.xp)
        self.assertTrue(any(i.get("result") == "reply_1" for i in self.notices[n:]))
        self.assertFalse(any(i.get("result") == "post_2" for i in self.notices))
        end = now + dt.timedelta(hours=3, minutes=30)
        self.SW.tick(dry=False, now=end, notify=self.fake_notify, watchlist_path=self.wl_path, xposts_root=self.xp)
        results = [i.get("result") for i in self.notices if i.get("kind") == "x_intent"]
        self.assertIn("post_2", results)
        self.assertIn("reply_2", results)
        n2 = len(self.notices)
        # process day once: another done tick must not resend post_1
        self.SW.tick(dry=False, now=end + dt.timedelta(minutes=3), notify=self.fake_notify,
                     watchlist_path=self.wl_path, xposts_root=self.xp)
        self.assertEqual(len(self.notices), n2)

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


if __name__ == "__main__":
    unittest.main()
