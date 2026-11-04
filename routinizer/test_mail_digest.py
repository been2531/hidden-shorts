"""Offline tests for rz_mail_digest (no network: send is a fake)."""
import datetime as dt, importlib, json, os, sys, tempfile, unittest


class T(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(); os.makedirs(os.path.join(self.d, "state"))
        os.environ["ROUTINIZER_HOME"] = self.d
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import rz_common, rz_mail_digest
        importlib.reload(rz_common); self.M = importlib.reload(rz_mail_digest)
        self.sent = []; self.now = dt.datetime(2026, 11, 5, 9, 0, tzinfo=self.M.C.KST)
        open(os.path.join(self.d, "alerts.jsonl"), "w").close(); open(os.path.join(self.d, "state", "alerts_for_routinizer.jsonl"), "w").close()
        self.M.tick(now=self.now, send=self.fake)   # init cursors at end

    def fake(self, subject, body, att, dry_run=False):
        self.sent.append((subject, body)); return {"sent": True, "id": "x"}

    def add(self, **r):
        with open(os.path.join(self.d, "alerts.jsonl"), "a") as f: f.write(json.dumps(r) + "\n")

    def test_batch_dedupe_and_30min(self):
        self.add(kind="auto_uploaded", key="a", severity="info", message="uploaded")
        self.add(kind="auto_uploaded", key="a", severity="info", message="uploaded")
        self.add(kind="watcher_reloaded", key="b", severity="info", message="x")
        self.add(kind="rig3d_ready_for_review", key="r", severity="info", message="QC FAIL", mail=False)
        self.M.tick(now=self.now, send=self.fake)
        self.assertEqual(len(self.sent), 1); self.assertEqual(self.sent[0][1].count("uploaded"), 1)
        self.add(kind="scheduled", key="c", severity="info", message="slot set")
        self.M.tick(now=self.now + dt.timedelta(minutes=10), send=self.fake); self.assertEqual(len(self.sent), 1)
        self.M.tick(now=self.now + dt.timedelta(minutes=31), send=self.fake); self.assertEqual(len(self.sent), 2)

    def test_serious(self):
        slot = (self.now + dt.timedelta(hours=20)).isoformat()
        self.add(kind="upload_failed", key="u", severity="error", message="upload failed", intended_publishAt=slot)
        self.add(kind="gmail_token_expired", key="g", severity="error", message="token refresh failed", watcher="x")
        for _ in range(3): self.add(kind="watcher_restarted", key="w", severity="warn", message="r")
        self.M.tick(now=self.now, send=self.fake)
        lines = open(os.path.join(self.d, "state", "serious_for_chat.jsonl")).read().splitlines()
        self.assertEqual(len(lines), 3); self.assertIn("긴급", self.sent[0][0])

    def test_far_slot_not_serious(self):
        slot = (self.now + dt.timedelta(days=5)).isoformat()
        self.add(kind="upload_failed", key="u", severity="error", message="upload failed", publishAt=slot)
        self.M.tick(now=self.now, send=self.fake)
        self.assertFalse(os.path.exists(os.path.join(self.d, "state", "serious_for_chat.jsonl")))

    def test_scrub(self):
        self.add(kind="auto_uploaded", key="s", severity="info", message="Bearer ya29.abcdefghijklmnopqrstuvwxyz0123456789")
        self.M.tick(now=self.now, send=self.fake); self.assertNotIn("ya29.abcdefghij", self.sent[0][1])


if __name__ == "__main__":
    unittest.main()
