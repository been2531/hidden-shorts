"""Offline tests for rz_mail_digest (no network: notify is a fake; Telegram flush is dry)."""
import datetime as dt, importlib, json, os, sys, tempfile, unittest


class T(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(); os.makedirs(os.path.join(self.d, "state"))
        os.environ["ROUTINIZER_HOME"] = self.d
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import rz_common, rz_mail_digest, notify_telegram
        importlib.reload(rz_common)
        self.NT = importlib.reload(notify_telegram)
        self.M = importlib.reload(rz_mail_digest)
        self.items = []; self.now = dt.datetime(2026, 11, 5, 9, 0, tzinfo=self.M.C.KST)
        open(os.path.join(self.d, "alerts.jsonl"), "w").close(); open(os.path.join(self.d, "state", "alerts_for_routinizer.jsonl"), "w").close()
        self.M.tick(now=self.now, notify=self.fake)

    def fake(self, item, dry_run=False):
        self.items.append(item); return {"sent": item.get("status") in self.NT.IMMEDIATE, "queued": item.get("status") not in self.NT.IMMEDIATE}

    def add(self, **r):
        with open(os.path.join(self.d, "alerts.jsonl"), "a") as f: f.write(json.dumps(r) + "\n")

    def test_queue_until_2100_dedupe(self):
        self.add(kind="auto_uploaded", key="a", severity="info", message="uploaded", watcher="rz_auto_upload")
        self.add(kind="auto_uploaded", key="a", severity="info", message="uploaded", watcher="rz_auto_upload")
        self.add(kind="watcher_reloaded", key="b", severity="info", message="x")
        self.add(kind="rig3d_ready_for_review", key="r", severity="info", message="QC FAIL", mail=False)
        r = self.M.tick(now=self.now, notify=self.fake)
        queued = [i for i in self.items if i["status"] not in self.NT.IMMEDIATE]
        immediate = [i for i in self.items if i["status"] in self.NT.IMMEDIATE]
        self.assertEqual(len(queued), 1); self.assertEqual(queued[0]["title"], "업로드")
        self.assertEqual(immediate, [])
        self.assertEqual(r["queued"], 1)
        self.add(kind="scheduled", key="c", severity="info", message="slot set", watcher="hidden")
        self.M.tick(now=self.now + dt.timedelta(minutes=10), notify=self.fake)
        n = len(self.items)
        self.M.tick(now=self.now + dt.timedelta(minutes=31), notify=self.fake)
        self.assertEqual(len(self.items), n)  # still queued, no 30-min mail
        evening = self.now.replace(hour=21)
        r2 = self.M.tick(now=evening, notify=self.fake)
        self.assertIn("digest", r2["flush"])
        text = self.NT.format_digest(self.NT._load_digest()["items"], when=evening)
        self.assertIn("일일 알림", text)
        self.assertIn("업로드", text)

    def test_fail_and_ask_immediate_no_chat_file(self):
        slot = (self.now + dt.timedelta(hours=20)).isoformat()
        self.add(kind="upload_failed", key="u", severity="error", message="upload failed", intended_publishAt=slot, watcher="hidden")
        self.add(kind="gmail_token_expired", key="g", severity="error", message="token refresh failed", watcher="x")
        self.add(kind="thumb_needed", key="t", severity="warn", message="need thumb", watcher="globeflip_render")
        for _ in range(3): self.add(kind="watcher_restarted", key="w", severity="warn", message="r")
        self.M.tick(now=self.now, notify=self.fake)
        kinds = [i["kind"] for i in self.items]
        self.assertIn("upload_failed", kinds)
        self.assertIn("gmail_token_expired", kinds)
        self.assertIn("thumb_needed", kinds)
        self.assertIn("watcher_restarted", kinds)
        self.assertEqual([i["status"] for i in self.items if i["kind"] == "upload_failed"][0], self.NT.FAIL)
        self.assertEqual([i["status"] for i in self.items if i["kind"] == "thumb_needed"][0], self.NT.ASK)
        self.assertFalse(os.path.exists(os.path.join(self.d, "state", "serious_for_chat.jsonl")))

    def test_far_slot_upload_still_fail(self):
        slot = (self.now + dt.timedelta(days=5)).isoformat()
        self.add(kind="upload_failed", key="u", severity="error", message="upload failed", publishAt=slot, watcher="hidden")
        self.M.tick(now=self.now, notify=self.fake)
        self.assertEqual(self.items[0]["status"], self.NT.FAIL)
        self.assertFalse(os.path.exists(os.path.join(self.d, "state", "serious_for_chat.jsonl")))

    def test_scrub(self):
        self.add(kind="auto_uploaded", key="s", severity="info", message="Bearer ya29.abcdefghijklmnopqrstuvwxyz0123456789")
        self.M.tick(now=self.now, notify=self.fake)
        self.assertNotIn("ya29.abcdefghij", self.items[0]["result"])



    def test_upload_and_cover_with_link_immediate(self):
        self.add(kind="auto_uploaded", key="a", severity="info", message="uploaded https://youtu.be/abcdefghijk",
                 watcher="rz_auto_upload", url="https://youtu.be/abcdefghijk")
        self.add(kind="cover_needed", key="c", severity="info", message="set cover",
                 watcher="rz_auto_upload", url="https://youtube.com/shorts/abcdefghijk")
        self.add(kind="episode_ready", key="e", severity="info", message="rendered", watcher="hidden_render")
        r = self.M.tick(now=self.now, notify=self.fake)
        kinds = {i["kind"]: i for i in self.items}
        self.assertTrue(self.NT.should_send_now(kinds["auto_uploaded"]))
        self.assertFalse(self.NT.should_send_now(kinds["cover_needed"]))
        self.assertFalse(self.NT.should_send_now(kinds["episode_ready"]))
        self.assertGreaterEqual(r["immediate"], 1)
        self.assertGreaterEqual(r["queued"], 2)


if __name__ == "__main__":
    unittest.main()
