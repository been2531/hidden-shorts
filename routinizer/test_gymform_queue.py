"""Dry-run / fake-slug tests for the GymForm queue runner and Fitness Studio relay.

No Blender, no Telegram, no writes under /workspace/daily_info_reels.
"""
import importlib
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))


def write(path, text=""):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


class T(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="rz_gfq_")
        self.repo = os.path.join(self.d, "daily_info_reels")
        os.makedirs(os.path.join(self.repo, "exercises"))
        os.makedirs(os.path.join(self.repo, "tools", "rig3d"))
        os.makedirs(os.path.join(self.d, "state"))
        os.makedirs(os.path.join(self.d, "ai_queue"))
        os.makedirs(os.path.join(self.d, "locks"))
        # Minimal git repo so cleanup can see tracked files.
        subprocess.check_call(["git", "init", "-q", self.repo], stdout=subprocess.DEVNULL)
        tracked = os.path.join(self.repo, "exercises", "keep_me.txt")
        write(tracked, "tracked\n")
        subprocess.check_call(["git", "-C", self.repo, "add", "exercises/keep_me.txt"],
                              stdout=subprocess.DEVNULL)
        subprocess.check_call(
            ["git", "-C", self.repo, "config", "user.email", "test@example.com"],
            stdout=subprocess.DEVNULL,
        )
        subprocess.check_call(
            ["git", "-C", self.repo, "config", "user.name", "test"],
            stdout=subprocess.DEVNULL,
        )
        subprocess.check_call(
            ["git", "-C", self.repo, "commit", "-q", "-m", "init"],
            stdout=subprocess.DEVNULL,
        )
        os.environ["ROUTINIZER_HOME"] = self.d
        os.environ["GYMFORM_REPO"] = self.repo
        sys.path.insert(0, HERE)
        import rz_common
        import rz_gymform_queue
        import rz_fitness_studio_relay
        importlib.reload(rz_common)
        self.Q = importlib.reload(rz_gymform_queue)
        self.R = importlib.reload(rz_fitness_studio_relay)
        self.assertTrue(self.Q.QUEUE.startswith(self.d))
        self.assertTrue(self.Q.AIQ.startswith(self.d))
        self.assertEqual(self.Q.REPO, self.repo)
        self.st = rz_common.State("rz_gymform_queue_test")

    def qpath(self):
        return self.Q.QUEUE

    def test_validate_slug(self):
        self.assertEqual(self.Q.validate_slug("db_row"), "db_row")
        with self.assertRaises(ValueError):
            self.Q.validate_slug("../etc")
        with self.assertRaises(ValueError):
            self.Q.validate_slug("db row")
        with self.assertRaises(ValueError):
            self.Q.validate_slug("exercises/db_row")

    def test_enqueue_and_held(self):
        recs = self.Q.enqueue_slugs(["fake_a", "fake_b"], held=False)
        self.assertEqual([r["status"] for r in recs], ["queued", "queued"])
        held = self.Q.enqueue_slugs(["fake_b"], held=True)
        self.assertEqual(held[0]["status"], "held")
        data = self.Q.load_queue()
        slug, it = self.Q.next_queued(data)
        self.assertEqual(slug, "fake_a")
        self.assertEqual(it["status"], "queued")
        # held slug is not picked
        data["items"] = [x for x in data["items"] if x["slug"] != "fake_a"]
        slug, _ = self.Q.next_queued(data)
        self.assertIsNone(slug)

    def test_missing_spec_does_not_run_and_appends_queue(self):
        self.Q.enqueue_slugs(["fake_nospec"])
        ran = []
        result = self.Q.cycle(
            self.st, dry=False, repo=self.repo,
            busy_fn=lambda: (False, "ok"),
            run_fn=lambda s: ran.append(s) or (True, 0, True, ""),
        )
        self.assertEqual(result, "needs_spec")
        self.assertEqual(ran, [])
        data = self.Q.load_queue()
        self.assertEqual(data["items"][0]["status"], "needs_spec")
        lines = open(self.Q.AIQ, encoding="utf-8").read().splitlines()
        self.assertEqual(len(lines), 1)
        item = json.loads(lines[0])
        self.assertEqual(item["step"], "needs_spec")
        self.assertEqual(item["topic_id"], "fake_nospec")
        self.assertEqual(item["status"], "pending")
        self.assertEqual(item["bot"], "fitness_studio")
        self.assertIn("exercises/fake_nospec.spec.yaml", item["brief"])

    def test_held_and_empty_idle(self):
        self.Q.enqueue_slugs(["fake_held"], held=True)
        # even with a spec present, held is not run
        write(os.path.join(self.repo, "exercises", "fake_held.spec.yaml"), "qc: {}\n")
        ran = []
        result = self.Q.cycle(
            self.st, dry=False, repo=self.repo,
            busy_fn=lambda: (False, "ok"),
            run_fn=lambda s: ran.append(s) or (True, 0, True, ""),
        )
        self.assertEqual(result, "idle")
        self.assertEqual(ran, [])

    def test_yields_when_busy(self):
        write(os.path.join(self.repo, "exercises", "fake_ok.spec.yaml"), "qc: {}\n")
        self.Q.enqueue_slugs(["fake_ok"])
        ran = []
        result = self.Q.cycle(
            self.st, dry=False, repo=self.repo,
            busy_fn=lambda: (True, "loadgate: load 9.00 >= 4.8"),
            run_fn=lambda s: ran.append(s) or (True, 0, True, ""),
        )
        self.assertEqual(result, "yielded")
        self.assertEqual(ran, [])
        self.assertEqual(self.Q.load_queue()["items"][0]["status"], "queued")

    def test_pipeline_pass_and_cleanup_keeps_mp4_and_tracked(self):
        slug = "fake_ok"
        write(os.path.join(self.repo, "exercises", f"{slug}.spec.yaml"), "qc: {}\n")
        self.Q.enqueue_slugs([slug])
        work = os.path.join(self.repo, "output", "_rig3d", slug)
        frame = os.path.join(work, "render", "f_0001.png")
        old_frame = os.path.join(work, "render", "f_0099.png")
        mp4 = os.path.join(work, "reel", f"{slug}_rig3d_v2.mp4")
        sheet = os.path.join(work, "sheet.png")
        # A git-tracked file sitting in the render dir must be kept.
        tracked_in_render = os.path.join(self.repo, "output", "_rig3d", slug, "render", "keep_tracked.png")
        # Place files after enqueue; started_ts is captured inside cycle, so
        # create them inside the stub runner (mtime >= start).
        def runner(s):
            write(frame, "FRAME")
            write(mp4, "MP4")
            write(sheet, "SHEET")
            write(tracked_in_render, "TRACKED-FRAME")
            # old leftover: mtime well before the run
            write(old_frame, "OLD")
            past = time.time() - 3600
            os.utime(old_frame, (past, past))
            # track the keep_tracked.png (not a typical frame name — use FRAME_RE name)
            tracked_frame = os.path.join(work, "render", "f_0002.png")
            write(tracked_frame, "TRACKED")
            subprocess.check_call(["git", "-C", self.repo, "add", "-f", tracked_frame],
                                  stdout=subprocess.DEVNULL)
            subprocess.check_call(
                ["git", "-C", self.repo, "commit", "-q", "-m", "keep frame"],
                stdout=subprocess.DEVNULL,
            )
            return True, 0, True, json.dumps({"pipeline_pass": True, "qc_pass": True})

        result = self.Q.cycle(
            self.st, dry=False, repo=self.repo,
            busy_fn=lambda: (False, "ok"),
            run_fn=runner,
        )
        self.assertEqual(result, "passed")
        self.assertEqual(self.Q.load_queue()["items"][0]["status"], "passed")
        self.assertFalse(os.path.exists(frame), "this-run intermediate frame should be deleted")
        self.assertTrue(os.path.exists(old_frame), "frame older than run start must be kept")
        self.assertTrue(os.path.exists(mp4), "final mp4 must be kept")
        self.assertTrue(os.path.exists(sheet), "sheet must be kept")
        self.assertTrue(os.path.exists(os.path.join(work, "render", "f_0002.png")),
                        "git-tracked file must be kept")
        # real GymForm tree must be untouched
        self.assertFalse(self.repo.startswith("/workspace/daily_info_reels"))

    def test_pipeline_fail_appends_unless_already_queued(self):
        slug = "fake_fail"
        write(os.path.join(self.repo, "exercises", f"{slug}.spec.yaml"), "qc: {}\n")
        self.Q.enqueue_slugs([slug])
        result = self.Q.cycle(
            self.st, dry=False, repo=self.repo,
            busy_fn=lambda: (False, "ok"),
            run_fn=lambda s: (False, 0, False, json.dumps({"pipeline_pass": False, "qc_pass": False})),
        )
        self.assertEqual(result, "failed")
        item = json.loads(open(self.Q.AIQ, encoding="utf-8").read().splitlines()[0])
        self.assertEqual(item["step"], "pipeline_failed")
        self.assertEqual(item["topic_id"], slug)
        # Second failure of the same brief is deduped by id; a pipeline-style
        # rig3d_qc_review line written during the run suppresses our duplicate.
        self.Q.enqueue_slugs([slug])  # back to queued
        already = {
            "id": "gymform3d:rig3d:fake_fail:already",
            "bot": "fitness_studio",
            "topic_id": slug,
            "step": "rig3d_qc_review",
            "status": "pending",
            "created_at": self.Q.now_iso(),
            "brief": "already from pipeline",
        }
        def runner(_s):
            with open(self.Q.AIQ, "a", encoding="utf-8") as f:
                f.write(json.dumps(already) + "\n")
            return False, 0, False, json.dumps({"pipeline_pass": False})
        before = open(self.Q.AIQ, encoding="utf-8").read()
        result = self.Q.cycle(
            self.st, dry=False, repo=self.repo,
            busy_fn=lambda: (False, "ok"),
            run_fn=runner,
        )
        self.assertEqual(result, "failed")
        after_lines = open(self.Q.AIQ, encoding="utf-8").read().splitlines()
        steps = [json.loads(l)["step"] for l in after_lines]
        self.assertEqual(steps.count("pipeline_failed"), 1)
        self.assertEqual(steps.count("rig3d_qc_review"), 1)
        self.assertIn(already["id"], before + json.dumps(already))

    def test_parse_pipeline_result(self):
        ok, pp, payload = self.Q.parse_pipeline_result(
            'log line\n{"qc_pass": true, "pipeline_pass": true}\n', 0)
        self.assertTrue(ok)
        self.assertTrue(pp)
        self.assertTrue(payload["pipeline_pass"])
        ok, pp, _ = self.Q.parse_pipeline_result(
            '{"qc_pass": false, "pipeline_pass": false}\n', 0)
        self.assertFalse(ok)
        self.assertFalse(pp)
        ok, pp, _ = self.Q.parse_pipeline_result("no json", 1)
        self.assertFalse(ok)
        self.assertIsNone(pp)

    def test_pipeline_cmd_no_telegram(self):
        cmd = self.Q.pipeline_cmd("fake_ok", no_telegram=True)
        self.assertEqual(cmd[:3], ["nice", "-n", "19"])
        self.assertIn("tools/rig3d/pipeline.py", cmd)
        self.assertIn("--exercise", cmd)
        self.assertIn("fake_ok", cmd)
        self.assertIn("--no-telegram", cmd)
        live = self.Q.pipeline_cmd("fake_ok", no_telegram=False)
        self.assertNotIn("--no-telegram", live)

    def test_dry_run_does_not_run_or_write(self):
        write(os.path.join(self.repo, "exercises", "fake_ok.spec.yaml"), "qc: {}\n")
        self.Q.enqueue_slugs(["fake_ok"])
        ran = []
        result = self.Q.cycle(
            self.st, dry=True, repo=self.repo,
            busy_fn=lambda: (False, "ok"),
            run_fn=lambda s: ran.append(s) or (True, 0, True, ""),
        )
        self.assertEqual(result, "dry_run")
        self.assertEqual(ran, [])
        self.assertEqual(self.Q.load_queue()["items"][0]["status"], "queued")
        self.assertFalse(os.path.isfile(self.Q.AIQ))

    def test_cli_enqueue_status_once_dry(self):
        # CLI must honor ROUTINIZER_HOME already set in setUp (module reloaded).
        env = dict(os.environ)
        env["ROUTINIZER_HOME"] = self.d
        env["GYMFORM_REPO"] = self.repo
        script = os.path.join(HERE, "rz_gymform_queue.py")
        r = subprocess.run(
            [sys.executable, script, "enqueue", "fake_cli"],
            capture_output=True, text=True, env=env,
        )
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("fake_cli", r.stdout)
        st = subprocess.run(
            [sys.executable, script, "status"],
            capture_output=True, text=True, env=env,
        )
        self.assertIn("fake_cli", st.stdout)
        self.assertIn("queued", st.stdout)
        dry = subprocess.run(
            [sys.executable, script, "--once", "--dry-run"],
            capture_output=True, text=True, env=env,
        )
        self.assertEqual(dry.returncode, 0, dry.stderr)
        # no spec -> dry-run still reports needs_spec? wait: dry-run with missing
        # spec currently hits needs_spec path and would write unless dry=True
        # is honored. mark_needs_spec is called BEFORE the dry short-circuit
        # if there is no spec. Check current behavior...
        # Looking at cycle(): missing spec is handled before `if dry`, and
        # mark_needs_spec(..., dry=dry) so with --dry-run it must not write.
        data = json.load(open(self.Q.QUEUE, encoding="utf-8"))
        self.assertEqual(data["items"][0]["status"], "queued")
        self.assertFalse(os.path.isfile(self.Q.AIQ))

    def test_once_dry_empty_queue(self):
        env = dict(os.environ)
        env["ROUTINIZER_HOME"] = self.d
        env["GYMFORM_REPO"] = self.repo
        script = os.path.join(HERE, "rz_gymform_queue.py")
        r = subprocess.run(
            [sys.executable, script, "--once", "--dry-run"],
            capture_output=True, text=True, env=env,
        )
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("idle", r.stdout.lower() + r.stderr.lower())

    def test_relay_inits_cursor_then_prints_only_new(self):
        jsonl = os.path.join(self.d, "ai_queue", "fitness_studio.jsonl")
        cursor = os.path.join(self.d, "ai_queue", "fitness_studio.relayed")
        write(jsonl, json.dumps({"id": "old", "brief": "already pending"}) + "\n")
        first = self.R.new_lines(jsonl=jsonl, cursor=cursor, dry=False)
        self.assertEqual(first, [])
        self.assertEqual(open(cursor).read().strip(), "1")
        with open(jsonl, "a", encoding="utf-8") as f:
            f.write(json.dumps({"id": "new", "brief": "needs a spec"}) + "\n")
        dry = self.R.new_lines(jsonl=jsonl, cursor=cursor, dry=True)
        self.assertEqual(len(dry), 1)
        self.assertIn("needs a spec", dry[0])
        self.assertEqual(open(cursor).read().strip(), "1")  # dry did not advance
        fresh = self.R.new_lines(jsonl=jsonl, cursor=cursor, dry=False)
        self.assertEqual(fresh, dry)
        self.assertEqual(open(cursor).read().strip(), "2")
        self.assertEqual(self.R.new_lines(jsonl=jsonl, cursor=cursor, dry=False), [])

    def test_relay_cli(self):
        env = dict(os.environ)
        env["ROUTINIZER_HOME"] = self.d
        jsonl = os.path.join(self.d, "ai_queue", "fitness_studio.jsonl")
        cursor = os.path.join(self.d, "ai_queue", "fitness_studio.relayed")
        write(jsonl, '{"id":"old"}\n{"id":"new"}\n')
        write(cursor, "1\n")
        script = os.path.join(HERE, "rz_fitness_studio_relay.py")
        r = subprocess.run(
            [sys.executable, script, "--jsonl", jsonl, "--cursor", cursor],
            capture_output=True, text=True, env=env,
        )
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn('"id":"new"', r.stdout.replace(" ", ""))
        self.assertNotIn('"id":"old"', r.stdout.replace(" ", ""))
        self.assertEqual(open(cursor).read().strip(), "2")


if __name__ == "__main__":
    unittest.main()
