"""Offline tests for rz_stock_screen (no network, no Telegram send)."""
import datetime as dt, importlib, json, os, sys, tempfile, unittest

HERE = os.path.dirname(os.path.abspath(__file__))


class T(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        os.makedirs(os.path.join(self.d, "state"))
        os.environ["ROUTINIZER_HOME"] = self.d
        sys.path.insert(0, HERE)
        import rz_common, notify_telegram, rz_stock_watch, rz_stock_screen
        importlib.reload(rz_common)
        importlib.reload(notify_telegram)
        importlib.reload(rz_stock_watch)
        self.S = importlib.reload(rz_stock_screen)

    def test_pass_growth_A(self):
        S = self.S
        self.assertTrue(S.pass_growth_A(0.30, 0.20, 50_000_000))  # accel
        self.assertTrue(S.pass_growth_A(0.26, 0.25, 50_000_000))  # two strong, slight decel
        self.assertFalse(S.pass_growth_A(0.22, 0.25, 50_000_000))  # decel, not 25/25
        self.assertFalse(S.pass_growth_A(0.18, 0.10, 50_000_000))  # below 20%
        self.assertFalse(S.pass_growth_A(0.50, 0.10, 10_000_000))  # tiny base
        self.assertFalse(S.pass_growth_A(0.50, None, 50_000_000))  # cannot confirm accel or streak

    def test_net_like_yoy_windows(self):
        S = self.S
        series = {
            "CY2026Q3": {"val": 782513000, "start": "2026-07-01", "end": "2026-09-30", "accn": "a"},
            "CY2026Q2": {"val": 696061000, "start": "2026-04-01", "end": "2026-06-30", "accn": "b"},
            "CY2026Q1": {"val": 639755000, "start": "2026-01-01", "end": "2026-03-31", "accn": "c"},
            "CY2025Q3": {"val": 562027000, "start": "2025-07-01", "end": "2025-09-30", "accn": "a"},
            "CY2025Q2": {"val": 512316000, "start": "2025-04-01", "end": "2025-06-30", "accn": "b"},
            "CY2025Q1": {"val": 479087000, "start": "2025-01-01", "end": "2025-03-31", "accn": "c"},
        }
        periods = ["CY2026Q3", "CY2026Q2", "CY2026Q1", "CY2025Q4", "CY2025Q3", "CY2025Q2", "CY2025Q1"]
        w = S.yoy_windows(series, periods)
        self.assertEqual([x["quarter"] for x in w], ["2026Q3", "2026Q2", "2026Q1"])
        self.assertAlmostEqual(w[0]["yoy_pct"], 39.23, places=2)
        self.assertTrue(S.pass_growth_A(w[0]["yoy_pct"] / 100, w[1]["yoy_pct"] / 100, w[0]["revenue"]))
        # YTD 270-day value must not count as a quarter
        ytd = dict(series)
        ytd["CY2026Q3"] = {"val": 2_000_000_000, "start": "2026-01-01", "end": "2026-09-30", "accn": "z"}
        w2 = S.yoy_windows(ytd, periods)
        self.assertNotEqual(w2[0]["quarter"], "2026Q3")

    def test_guidance_language(self):
        S = self.S
        self.assertTrue(S.guidance_raised("We are raising our full-year guidance"))
        self.assertTrue(S.guidance_raised("The company raised guidance for FY2026"))
        self.assertTrue(S.guidance_raised("raising its outlook for the year"))
        self.assertTrue(S.guidance_raised("guidance is being raised to $1.20"))
        self.assertFalse(S.guidance_raised("we plan to raise capital next quarter"))
        self.assertFalse(S.guidance_raised("to raise awareness of the product"))
        html = "<html><body>We are <b>raising</b> our full-year guidance.</body></html>"
        self.assertTrue(S.guidance_raised(S.html_to_text(html)))

    def test_fcf_rpo_mcap_score(self):
        S = self.S
        self.assertEqual(S.compute_fcf(100, 30), 70)
        self.assertEqual(S.compute_fcf(100, -30), 70)
        self.assertIsNone(S.compute_fcf(100, None))
        d = S.rpo_delta(110, 100)
        self.assertEqual(d["abs"], 10)
        self.assertEqual(d["pct"], 10.0)
        self.assertGreater(S.estimate_mcap(20_000_000, 60), 1_000_000_000)
        self.assertIsNone(S.estimate_mcap(50, 100))  # implausibly few shares
        yoy = [{"yoy_pct": 40.0}, {"yoy_pct": 30.0}]
        high = S.score_row(yoy, d, 10, True, True, True)
        low = S.score_row(yoy, None, None, False, False, False)
        self.assertGreater(high, low)

    def test_exclusions_and_ticker_pick(self):
        S = self.S
        wl = {"holdings": ["ONDS", "PLTR"], "watch": ["PL", "BE", "COHR"]}
        ex = S.merge_exclusions({"rejected": ["FOO"]}, wl)
        self.assertIn("NVDA", ex)
        self.assertIn("GEV", ex)
        self.assertIn("ONDS", ex)
        self.assertIn("FOO", ex)
        self.assertIn("NET", ex)
        self.assertIn("KTOS", ex)
        self.assertIn("KRMN", ex)
        rows = [
            {"ticker": "ABCW", "name": "warrants"},
            {"ticker": "ABC", "name": "common"},
            {"ticker": "ABC.B", "name": "class B"},
        ]
        self.assertEqual(S.pick_primary(rows)["ticker"], "ABC")
        self.assertTrue(S.is_us_exchange("Nasdaq"))
        self.assertTrue(S.is_us_exchange("NYSE"))
        self.assertTrue(S.is_us_exchange("CBOE"))
        self.assertFalse(S.is_us_exchange("OTC"))
        self.assertFalse(S.is_us_exchange(None))

    def test_due_week(self):
        S = self.S
        sat = dt.datetime(2026, 11, 14, 22, 5, tzinfo=S.KST)
        self.assertEqual(S.due_week(sat, None), "2026-W46")
        self.assertIsNone(S.due_week(sat, "2026-W46"))
        self.assertIsNone(S.due_week(dt.datetime(2026, 11, 14, 21, 0, tzinfo=S.KST), None))
        self.assertEqual(S.due_week(dt.datetime(2026, 11, 15, 9, 0, tzinfo=S.KST), None), "2026-W46")
        self.assertIsNone(S.due_week(dt.datetime(2026, 11, 15, 10, 0, tzinfo=S.KST), None))
        self.assertIsNone(S.due_week(dt.datetime(2026, 11, 10, 11, 0, tzinfo=S.KST), None))

    def test_index_url(self):
        S = self.S
        self.assertEqual(
            S.index_url(1477333, "0001477333-26-000061"),
            "https://www.sec.gov/Archives/edgar/data/1477333/000147733326000061/0001477333-26-000061-index.htm",
        )

    def test_preboom_rules(self):
        S = self.S
        self.assertTrue(S.pass_preboom_rev(0.31, 50_000_000))
        self.assertFalse(S.pass_preboom_rev(0.29, 50_000_000))
        self.assertFalse(S.pass_preboom_rev(0.50, 10_000_000))
        self.assertTrue(S.accel_vs_2q(45.0, 30.0))
        self.assertFalse(S.accel_vs_2q(35.0, 30.0))
        self.assertEqual(round(S.price_to_high(70, 100), 2), 0.70)
        self.assertTrue(S.pass_preboom_price(0.70))
        self.assertTrue(S.pass_preboom_price(0.50))
        self.assertFalse(S.pass_preboom_price(0.71))
        self.assertTrue(S.pass_preboom_mcap(300_000_000))
        self.assertTrue(S.pass_preboom_mcap(10_000_000_000))
        self.assertFalse(S.pass_preboom_mcap(299_000_000))
        self.assertFalse(S.pass_preboom_mcap(10_000_000_001))
        self.assertTrue(S.pass_preboom_backlog(0.5, 0))
        self.assertTrue(S.pass_preboom_backlog(0.1, 15))
        self.assertFalse(S.pass_preboom_backlog(0.4, 14))
        ok, why = S.pass_preboom_cash(10, 5, 100)
        self.assertTrue(ok)
        self.assertEqual(why, "ocf_positive")
        ok, why = S.pass_preboom_cash(20, -3, 100)
        self.assertTrue(ok)  # 20 >= 4*3
        self.assertEqual(why, "cash_vs_burn")
        ok, why = S.pass_preboom_cash(20, -10, 100)
        self.assertTrue(ok)  # 20/100 = 20% >= 15%
        self.assertEqual(why, "cash_to_mcap")
        ok, why = S.pass_preboom_cash(10, -10, 200)
        self.assertFalse(ok)
        self.assertTrue(S.dilution_yoy(125, 100))
        self.assertFalse(S.dilution_yoy(124, 100))
        flags, urls = S.catalyst_flags({
            "cik": 1,
            "filings": {"recent": {
                "form": ["8-K", "8-K", "10-Q"],
                "accessionNumber": ["0001-26-000001", "0001-26-000002", "0001-26-000003"],
                "filingDate": ["2026-10-01", "2026-09-01", "2026-08-01"],
                "items": ["1.01,9.01", "2.02", ""],
            }},
        }, __import__("datetime").datetime(2026, 11, 10))
        self.assertIn("item_1_01", flags)
        self.assertNotIn("item_8_01", flags)
        high = S.score_preboom([{"yoy_pct": 40}], {"pct": 20}, 0.8, 0.45, True, True, ["item_1_01"], True)
        low = S.score_preboom([{"yoy_pct": 40}], None, None, 0.70, False, True, ["dilution"], False)
        self.assertGreater(high, low)
        ytd = S.yoy_windows({
            "CY2026Q3": {"val": 80_000_000, "start": "2026-07-01", "end": "2026-09-30"},
            "CY2025Q3": {"val": 50_000_000, "start": "2025-07-01", "end": "2025-09-30"},
            "CY2026Q2": {"val": 70_000_000, "start": "2026-01-01", "end": "2026-06-30"},
            "CY2025Q2": {"val": 40_000_000, "start": "2025-01-01", "end": "2025-06-30"},
        }, ["CY2026Q3", "CY2026Q2"], min_days=75, max_days=110)
        self.assertEqual([w["quarter"] for w in ytd], ["2026Q3"])  # 180-day H1 dropped


if __name__ == "__main__":
    unittest.main()
