#!/usr/bin/env python3
"""Offline tests for rz_backup: state/uploads/symlinks mirrored, rollback guard, secrets store-only."""
import importlib, json, os, sys, tempfile, time, unittest

HERE = os.path.dirname(os.path.realpath(__file__))


class T(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.R = os.path.join(self.d, "rz"); self.S = os.path.join(self.d, "store", "routinizer"); self.H = os.path.join(self.d, "home")
        for p in ("state", "uploads/hidden", "approvals/hidden", "ai_queue", "repos/x/routinizer", "flipcut"):
            os.makedirs(os.path.join(self.R, p))
        os.makedirs(os.path.join(self.H, ".telegram"))
        open(os.path.join(self.H, ".bashrc"), "w").write("x # routinizer supervisor\ny # routinizer guardian\n")
        fake = "123456789" + ":" + "A" * 35
        open(os.path.join(self.H, ".telegram", "env"), "w").write("TELEGRAM_BOT_TOKEN=" + fake + "\n")
        w = lambda rel, s: open(os.path.join(self.R, rel), "w").write(s)
        w("repos/x/routinizer/rz_common_stub.py", "x=1\n")
        w("state/hidden_render_hold", "{}")
        w("state/publish_hold.json", '{"topics":{},"video_ids":{}}')
        w("state/notify_stock_manager.relayed", "3\n")
        w("state/foo.heartbeat.json", "{}")
        w("uploads/hidden/abc.json", '{"video_id":"V1"}')
        w("ai_queue/stock_manager.jsonl", "{}\n")
        os.symlink(os.path.join(self.R, "repos/x/routinizer/rz_common_stub.py"), os.path.join(self.R, "rz_common_stub.py"))
        os.environ.update(RZ_BACKUP_DIR=self.S, RZ_BACKUP_ROOT=self.R, HOME=self.H)
        sys.path.insert(0, HERE)
        import rz_backup
        self.B = importlib.reload(rz_backup)

    def test_mirror_state_symlinks_and_secrets(self):
        self.B.sync()
        man = json.load(open(os.path.join(self.S, "MANIFEST.json")))
        files = man["files"]
        box = "box" + self.R
        for rel in ("state/hidden_render_hold", "state/publish_hold.json", "state/notify_stock_manager.relayed",
                    "uploads/hidden/abc.json", "ai_queue/stock_manager.jsonl", "repos/x/routinizer/rz_common_stub.py"):
            self.assertIn(f"{box}/{rel}", files, rel)
        self.assertNotIn(f"{box}/state/foo.heartbeat.json", files)
        self.assertEqual(man["symlinks"]["rz_common_stub.py"], os.path.join(self.R, "repos/x/routinizer/rz_common_stub.py"))
        # secret goes only to the store-only dir, never under box/
        self.assertTrue(os.path.isfile(os.path.join(os.path.dirname(self.S), "telegram", "env")))
        for root, _, fs in os.walk(os.path.join(self.S, "box")):
            for f in fs:
                self.assertNotIn("123456789" + ":AAAA", open(os.path.join(root, f), errors="ignore").read())
        self.assertNotIn("TELEGRAM_BOT_TOKEN", json.dumps(man))

    def test_rollback_guard_keeps_newer_store_copy(self):
        self.B.sync()
        dst = os.path.join(self.S, "box" + self.R, "state/publish_hold.json")
        src = os.path.join(self.R, "state/publish_hold.json")
        open(dst, "w").write('{"topics":{"hs_016":{}},"video_ids":{}}')
        old = time.time() - 7 * 86400
        open(src, "w").write('{"topics":{},"video_ids":{}}'); os.utime(src, (old, old))   # rolled-back box file
        self.B.sync()
        self.assertIn("hs_016", open(dst).read())
        man = json.load(open(os.path.join(self.S, "MANIFEST.json")))
        self.assertIn("box" + self.R + "/state/publish_hold.json", man["store_newer"])
        # a genuinely newer box edit wins
        open(src, "w").write('{"topics":{"hs_099":{}},"video_ids":{}}'); os.utime(src, (time.time() + 5, time.time() + 5))
        self.B.sync()
        self.assertIn("hs_099", open(dst).read())

    def test_removed_box_file_not_in_files(self):
        self.B.sync()
        os.remove(os.path.join(self.R, "state/hidden_render_hold"))
        self.B.sync()
        man = json.load(open(os.path.join(self.S, "MANIFEST.json")))
        k = "box" + self.R + "/state/hidden_render_hold"
        self.assertNotIn(k, man["files"])
        self.assertIn(k, man["not_on_box"])


if __name__ == "__main__":
    unittest.main()
