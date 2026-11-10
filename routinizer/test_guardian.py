"""Dry-run tests for rz_guardian (no network, no Telegram send)."""
import datetime as dt, importlib, json, os, sys, tempfile, unittest

HERE = os.path.dirname(os.path.abspath(__file__))


class T(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        os.makedirs(os.path.join(self.d, "state"))
        os.makedirs(os.path.join(self.d, "ai_queue"))
        os.environ["ROUTINIZER_HOME"] = self.d
        sys.path.insert(0, HERE)
        import rz_common, notify_telegram, rz_guardian
        importlib.reload(rz_common)
        self.NT = importlib.reload(notify_telegram)
        self.G = importlib.reload(rz_guardian)
        self.G.ROOT = self.d
        self.G.STATE = os.path.join(self.d, "state", "rz_guardian.json")
        self.G.HB = os.path.join(self.d, "state", "rz_guardian.heartbeat.json")
        self.G.QDIR = os.path.join(self.d, "ai_queue")
        self.G.NOTIFY_GLOB = os.path.join(self.d, "state", "notify_*.jsonl")
        self.notices = []

    def fake(self, item, dry_run=False, force=False):
        self.notices.append(item)
        return {"sent": False, "dry_run": True, "immediate": bool(force or item.get("immediate")), "queued": not (force or item.get("immediate"))}

    def test_usage_week_boundary(self):
        tue_morning = dt.datetime(2026, 11, 10, 10, 0, tzinfo=self.G.KST)  # before 11:40
        self.assertEqual(self.G.usage_week_id(tue_morning), "2026-11-03T11:40")
        tue_noon = dt.datetime(2026, 11, 10, 11, 40, tzinfo=self.G.KST)
        self.assertEqual(self.G.usage_week_id(tue_noon), "2026-11-10T11:40")
        wed = dt.datetime(2026, 11, 11, 12, 0, tzinfo=self.G.KST)
        self.assertEqual(self.G.usage_week_id(wed), "2026-11-10T11:40")

    def test_stale_notify_and_one_notice_per_week(self):
        path = os.path.join(self.d, "state", "notify_stock_manager.jsonl")
        old = (dt.datetime(2026, 11, 10, 12, 0, tzinfo=self.G.KST)).isoformat()
        with open(path, "w") as f:
            f.write(json.dumps({"ts": old, "ticker": "ONDS", "kind": "price", "condition": "below_4.6"}) + "\n")
        # no .relayed yet — ensure_relayed would set cursor to 1 and ignore this line
        # write cursor 0 so the line counts as unrelayed
        self.G.ensure_relayed(path)
        open(os.path.join(self.d, "state", "notify_stock_manager.relayed"), "w").write("0\n")
        now = dt.datetime(2026, 11, 10, 22, 0, tzinfo=self.G.KST)  # 10h after 11:40, line age 10h
        st = {}
        # first call seeds? scan uses cursor 0, ts 12:00, now 22:00 → 10h stale
        r = self.G.usage_tick(now, st, dry=True, notify=self.fake)
        self.assertTrue(r["warned"], r)
        self.assertIn("사용량 소진, 리셋 후 재시도", self.notices[0]["title"])
        self.assertEqual(self.notices[0]["todo"], "없음")
        self.assertTrue(self.notices[0].get("immediate"))
        n = len(self.notices)
        r2 = self.G.usage_tick(now + dt.timedelta(hours=1), st, dry=True, notify=self.fake)
        self.assertFalse(r2["warned"])
        self.assertEqual(len(self.notices), n)

    def test_relayed_cursor_skips_old_lines(self):
        path = os.path.join(self.d, "state", "notify_globeflip.jsonl")
        old = (dt.datetime(2026, 11, 1, 12, 0, tzinfo=self.G.KST)).isoformat()
        with open(path, "w") as f:
            f.write(json.dumps({"at": old, "kind": "cover_needed"}) + "\n")
        self.G.ensure_relayed(path)  # cursor = 1
        now = dt.datetime(2026, 11, 10, 22, 0, tzinfo=self.G.KST)
        found = self.G.stale_report(now, {})
        self.assertNotIn("state/notify_globeflip.jsonl", found)

    def test_nudge_after_reset_not_spam(self):
        path = os.path.join(self.d, "state", "notify_stock_manager.jsonl")
        ts = dt.datetime(2026, 11, 10, 11, 50, tzinfo=self.G.KST).isoformat()
        with open(path, "w") as f:
            f.write(json.dumps({"ts": ts, "ticker": "PLTR", "kind": "price", "condition": "x"}) + "\n")
        open(os.path.join(self.d, "state", "notify_stock_manager.relayed"), "w").write("0\n")
        # 12:30 = 50 min after reset; item only 40 min old — not yet 8h stale, so found empty, no nudge
        early = dt.datetime(2026, 11, 10, 12, 30, tzinfo=self.G.KST)
        r = self.G.usage_tick(early, {}, dry=True, notify=self.fake)
        self.assertFalse(r["nudged"])
        self.assertFalse(r["warned"])
        # make it look old
        ts = dt.datetime(2026, 11, 10, 3, 0, tzinfo=self.G.KST).isoformat()
        with open(path, "w") as f:
            f.write(json.dumps({"ts": ts, "ticker": "PLTR", "kind": "price", "condition": "x"}) + "\n")
        r = self.G.usage_tick(early, {}, dry=True, notify=self.fake)
        self.assertTrue(r["nudged"], r)
        self.assertEqual(self.notices[-1]["title"], "리셋 후 대기열 확인")

    def test_pending_baseline_ignored(self):
        q = os.path.join(self.d, "ai_queue", "hidden_systems.jsonl")
        created = dt.datetime(2026, 11, 8, 12, 0, tzinfo=self.G.KST).isoformat()
        rec = {"id": "hidden:hs_016", "status": "pending", "created_at": created, "needs": ["script"]}
        with open(q, "w") as f:
            f.write(json.dumps(rec) + "\n")
        now = dt.datetime(2026, 11, 10, 22, 0, tzinfo=self.G.KST)
        st = {"baseline_pending_ids": ["hidden:hs_016"]}
        found = self.G.stale_report(now, st)
        self.assertEqual(found, {})


if __name__ == "__main__":
    unittest.main()
