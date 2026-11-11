"""Formatter + digest-batching tests for notify_telegram (dry-run, no network)."""
import datetime as dt, importlib, os, sys, tempfile, unittest

HERE = os.path.dirname(os.path.abspath(__file__))


class T(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(); os.makedirs(os.path.join(self.d, "state"))
        os.environ["ROUTINIZER_HOME"] = self.d
        sys.path.insert(0, HERE)
        import rz_common, notify_telegram
        importlib.reload(rz_common)
        self.NT = importlib.reload(notify_telegram)
        self.now = dt.datetime(2026, 11, 10, 10, 37, tzinfo=self.NT.KST)

    def test_format_omits_missing_link(self):
        t = self.NT.format_message(self.NT.OK, "알림 전환 완료", "Routinizer", "알림 전환",
                                   when=self.now, result="Routinizer 알림 → 텔레그램 전환")
        self.assertEqual(t.splitlines()[0], "✅ 완료 알림 전환 완료")
        self.assertIn("봇: Routinizer", t)
        self.assertIn("작업: 알림 전환", t)
        self.assertIn("시각: 11/10 10:37 KST", t)
        self.assertIn("결과: Routinizer 알림 → 텔레그램 전환", t)
        self.assertIn("할 일: 없음", t)
        self.assertNotIn("링크:", t)

    def test_format_includes_link(self):
        t = self.NT.format_message(self.NT.FAIL, "업로드 실패", "Hidden Systems", "업로드",
                                   when=self.now, result="hs_016", link="https://youtu.be/x", todo="확인")
        self.assertIn("❌ 실패 업로드 실패", t)
        self.assertIn("봇: Hidden Systems", t)
        self.assertIn("링크: https://youtu.be/x", t)
        self.assertIn("할 일: 확인", t)

    def test_digest_one_line_per_bot(self):
        items = [
            {"status": self.NT.OK, "title": "업로드", "bot": "Hidden Systems", "result": "hs_016"},
            {"status": self.NT.WARN, "title": "템플릿", "bot": "GlobeFlip", "result": "drift"},
            {"status": self.NT.OK, "title": "예약", "bot": "Hidden Systems", "result": "hs_017"},
        ]
        lines = self.NT.digest_result_lines(items)
        self.assertEqual(len(lines), 2)
        self.assertTrue(lines[0].startswith("Hidden Systems:"))
        self.assertIn("업로드", lines[0]); self.assertIn("예약", lines[0]); self.assertIn("hs_016", lines[0])
        self.assertTrue(lines[1].startswith("GlobeFlip:"))
        text = self.NT.format_digest(items, when=self.now.replace(hour=21, minute=0))
        self.assertIn("⚠️ 주의 일일 알림", text)
        self.assertIn("Hidden Systems:", text)
        self.assertIn("GlobeFlip:", text)
        self.assertIn("시각: 11/10 21:00 KST", text)

    def test_map_status(self):
        self.assertEqual(self.NT.map_status({"kind": "upload_failed", "severity": "error"}), self.NT.FAIL)
        self.assertEqual(self.NT.map_status({"kind": "qa_fail"}), self.NT.FAIL)
        self.assertEqual(self.NT.map_status({"kind": "gmail_token_expired", "severity": "error", "message": "token"}), self.NT.FAIL)
        self.assertEqual(self.NT.map_status({"kind": "thumb_needed"}), self.NT.ASK)
        self.assertEqual(self.NT.map_status({"kind": "auto_uploaded"}), self.NT.OK)
        self.assertEqual(self.NT.map_status({"kind": "ggt_template_drift", "severity": "warn"}), self.NT.WARN)
        self.assertIsNone(self.NT.map_status({"kind": "auto_uploaded", "mail": False}))
        self.assertIsNone(self.NT.map_status({"kind": "watcher_reloaded"}))

    def test_notify_dry_queues_ok_sends_fail(self):
        sent = []
        self.NT.send_text = lambda text, dry_run=False, creds=None: sent.append(text) or {"sent": False, "dry_run": dry_run}
        r = self.NT.notify({"status": self.NT.OK, "title": "업로드", "bot": "Hidden Systems",
                            "action": "업로드", "result": "hs_016"}, dry_run=True)
        self.assertTrue(r.get("queued")); self.assertEqual(sent, [])
        self.assertEqual(len(self.NT._load_digest()["items"]), 1)
        r = self.NT.notify({"status": self.NT.FAIL, "title": "업로드 실패", "bot": "Hidden Systems",
                            "action": "업로드", "result": "boom"}, dry_run=True)
        self.assertTrue(r.get("immediate")); self.assertEqual(len(sent), 1)
        self.assertIn("❌ 실패 업로드 실패", sent[0])
        flush = self.NT.flush_digest(dry_run=True, now=self.now.replace(hour=21))
        self.assertTrue(flush.get("dry_run")); self.assertEqual(flush.get("count"), 1)
        self.assertEqual(len(self.NT._load_digest()["items"]), 1)  # dry does not clear

    def test_bot_name(self):
        self.assertEqual(self.NT.bot_name({"watcher": "globeflip_render"}), "GlobeFlip")
        self.assertEqual(self.NT.bot_name({"watcher": "hidden_render", "kind": "hs_016"}), "Hidden Systems")
        self.assertEqual(self.NT.bot_name({"kind": "rig3d_needs_ai"}), "GymForm/Fitness Studio")
        self.assertEqual(self.NT.bot_name({"watcher": "rz_backup"}), "Routinizer")
        # Channel wins over a flipcut_* watcher (shared publish gate).
        self.assertEqual(self.NT.bot_name({"watcher": "flipcut_publish_gate", "channel": "hidden"}),
                         "Hidden Systems")
        self.assertEqual(self.NT.bot_name({"watcher": "flipcut_publish_gate", "channel": "globeflip"}),
                         "GlobeFlip")
        self.assertEqual(self.NT.bot_name({"watcher": "flipcut_publish_gate"}), "GlobeFlip")
        self.assertEqual(self.NT.bot_name({"channel": "gymform", "watcher": "flipcut_publish_gate"}),
                         "GymForm/Fitness Studio")



    def test_should_send_now_kinds(self):
        NT = self.NT
        self.assertTrue(NT.should_send_now({"status": NT.FAIL, "kind": "qa_fail"}))
        self.assertFalse(NT.should_send_now({"status": NT.ASK, "kind": "thumb_needed"}))
        self.assertFalse(NT.should_send_now({"status": NT.ASK, "kind": "thumb_needed", "immediate": True}))
        self.assertTrue(NT.should_send_now({"status": NT.OK, "kind": "buy_alert", "result": "ONDS below_4.6"}))
        self.assertTrue(NT.should_send_now({"status": NT.OK, "kind": "auto_uploaded",
                                            "link": "https://youtu.be/abcdefghijk"}))
        self.assertFalse(NT.should_send_now({"status": NT.OK, "kind": "cover_needed",
                                             "url": "https://youtube.com/shorts/abcdefghijk"}))
        self.assertFalse(NT.should_send_now({"status": NT.WARN, "kind": "thumb_unconfirmed"}))
        self.assertTrue(NT.should_send_now({"status": NT.OK, "kind": "scheduled",
                                            "message": "set https://youtube.com/watch?v=abcdefghijk"}))
        self.assertTrue(NT.should_send_now({"status": NT.OK, "link": "https://x.com/intent/tweet?text=hi"}))
        self.assertFalse(NT.should_send_now({"status": NT.OK, "kind": "auto_uploaded", "message": "uploaded"}))
        self.assertFalse(NT.should_send_now({"status": NT.OK, "kind": "episode_ready"}))
        self.assertFalse(NT.should_send_now({"status": NT.OK, "kind": "weekly_stats_ready"}))
        self.assertFalse(NT.should_send_now({"status": NT.WARN, "kind": "ggt_template_drift"}))
        item = NT.item_from_alert({"kind": "auto_uploaded", "message": "up", "url": "https://youtu.be/abcdefghijk",
                                   "watcher": "rz_auto_upload"})
        self.assertTrue(item["immediate"])

    def test_x_intent_dry_run_format(self):
        sent = []
        def capture(text, dry_run=False, creds=None, disable_preview=False, html=False):
            sent.append((text, disable_preview, html))
            return {"sent": False, "dry_run": dry_run}
        self.NT.send_text = capture
        url = "https://x.com/intent/tweet?text=First%20sentence.%20Second"
        r = self.NT.notify({"status": self.NT.OK, "kind": "x_intent", "link": url,
                            "title": "should not appear", "bot": "Routinizer",
                            "result": "원글 2/2", "summary": "한 줄 요약"}, dry_run=True)
        self.assertTrue(r.get("immediate")); self.assertTrue(r.get("x_intent"))
        self.assertEqual(len(sent), 1)
        text, preview, html = sent[0]
        self.assertTrue(preview); self.assertTrue(html)
        self.assertIn("📝 <b>원글 2/2</b> · 한 줄 요약", text)
        self.assertIn('👉 <a href=', text)
        self.assertIn(">올리기</a>", text)
        self.assertNotIn("봇:", text)
        self.assertNotIn("should not appear", text)
        # long raw intent URL is only the href target, not shown as the message body
        self.assertIn('👉 <a href="https://x.com/intent/tweet?text=First%20sentence.%20Second">올리기</a>', text)

    def test_format_x_intent_html_fallback_and_no_truncate(self):
        NT = self.NT
        # slot names map; missing summary falls back to first sentence in the intent text
        import urllib.parse as _up
        url = "https://x.com/intent/tweet?text=" + _up.quote(
            "First sentence here. Second stays out.\nThird line")
        text = NT.format_x_intent_html(url, slot="post_2")
        self.assertIn("📝 <b>원글 2</b> · First sentence here.", text)
        self.assertNotIn("Second stays out", text)
        reply = "https://x.com/intent/tweet?text=hi&in_reply_to=123"
        rtext = NT.format_x_intent_html(reply, slot="답글 1/3", summary="짧은 답글")
        self.assertIn("📝 <b>답글 1/3</b> · 짧은 답글", rtext)
        self.assertIn(">답글 달기</a>", rtext)
        # HTML mode must not cut a long intent URL at MAX_LEN
        long_body = "A" * (NT.MAX_LEN + 200)
        long_url = "https://x.com/intent/tweet?text=" + long_body
        html = NT.format_x_intent_html(long_url, slot="post_1", summary="요약")
        # summary is capped, but the href keeps the full URL
        self.assertIn("📝 <b>원글 1</b> · 요약", html)
        self.assertGreater(len(html), NT.MAX_LEN)
        self.assertIn(long_url, html)
        dry = NT.send_text(html, dry_run=True, disable_preview=True, html=True)
        self.assertEqual(dry["chars"], len(html.strip()))
        self.assertNotIn("잘림", html)
        cut = NT.send_text("x" * (NT.MAX_LEN + 50), dry_run=True, html=False)
        self.assertLessEqual(cut["chars"], NT.MAX_LEN)

    def test_notify_upload_link_immediate_dry(self):
        sent = []
        self.NT.send_text = lambda text, dry_run=False, creds=None, disable_preview=False: (
            sent.append(text) or {"sent": False, "dry_run": dry_run})
        r = self.NT.notify({"status": self.NT.OK, "kind": "auto_uploaded", "title": "업로드",
                            "bot": "Hidden Systems", "action": "업로드", "result": "hs_016",
                            "link": "https://youtu.be/abcdefghijk"}, dry_run=True)
        self.assertTrue(r.get("immediate")); self.assertEqual(len(sent), 1)
        self.assertIn("https://youtu.be/abcdefghijk", sent[0])
        r2 = self.NT.notify({"status": self.NT.OK, "kind": "episode_ready", "title": "에피소드 준비",
                             "bot": "Hidden Systems", "action": "렌더", "result": "hs_016"}, dry_run=True)
        self.assertTrue(r2.get("queued")); self.assertEqual(len(sent), 1)



    def test_cli_prints_sent_or_queued(self):
        import subprocess
        exe = os.path.join(HERE, "notify_telegram.py")
        env = dict(os.environ)
        env["ROUTINIZER_HOME"] = self.d
        def run(*args):
            return subprocess.run([sys.executable, exe, *args], capture_output=True, text=True, env=env, cwd=self.d)
        r = run("--status", "⚠️", "--title", "렌더 완료", "--bot", "Hidden Systems", "--task", "렌더", "--result", "hs_016", "--dry-run")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout.strip(), "queued")
        r = run("--status", "❌", "--title", "QC 실패", "--bot", "Hidden Systems", "--task", "QC", "--result", "hs_016", "--dry-run")
        self.assertEqual(r.returncode, 0)
        self.assertEqual(r.stdout.strip(), "sent")
        r = run("--status", "✅", "--title", "업로드", "--bot", "GlobeFlip", "--task", "업로드",
                "--result", "ok", "--link", "https://youtu.be/abcdefghijk", "--dry-run")
        self.assertEqual(r.returncode, 0)
        self.assertEqual(r.stdout.strip(), "sent")

    def test_watcher_restarted_is_warn(self):
        self.assertEqual(self.NT.map_status({"kind": "watcher_restarted"}), self.NT.WARN)
        self.assertEqual(self.NT.map_status({"kind": "watcher_restart_failed", "severity": "error"}), self.NT.FAIL)

    def test_blocked_bots_aliases(self):
        for name in (
            "Influencer Manager", "influencer manager",
            "Posture", "POSTURE", "Posture (daily25311)", "Posture Manager",
            "Would the Legends Buy It?", "Would the Legends Buy It",
            "6대 거장", "Legends",
        ):
            self.assertTrue(self.NT.is_blocked(name), name)
        self.assertFalse(self.NT.is_blocked("Hidden Systems"))
        self.assertFalse(self.NT.is_blocked("GlobeFlip"))
        self.assertFalse(self.NT.is_blocked("GymForm/Fitness Studio"))
        self.assertFalse(self.NT.is_blocked("Routinizer"))

    def test_notify_blocked_never_sends_or_queues(self):
        sent = []
        self.NT.send_text = lambda text, dry_run=False, creds=None, disable_preview=False: (
            sent.append(text) or {"sent": True})
        r = self.NT.notify({"status": self.NT.FAIL, "title": "실패", "bot": "Influencer Manager",
                            "action": "업로드", "result": "x"}, dry_run=True)
        self.assertTrue(r.get("blocked"))
        self.assertFalse(r.get("sent")); self.assertFalse(r.get("queued"))
        self.assertEqual(sent, [])
        r2 = self.NT.notify({"status": self.NT.OK, "title": "완료", "bot": "Posture Manager",
                             "action": "업로드", "result": "x", "immediate": True}, dry_run=True)
        self.assertTrue(r2.get("blocked")); self.assertEqual(sent, [])
        self.assertEqual(self.NT._load_digest().get("items") or [], [])

    def test_purge_marks_without_deleting_and_skips_digest(self):
        items = [
            {"status": self.NT.OK, "title": "업로드", "bot": "Hidden Systems", "result": "hs_016"},
            {"status": self.NT.WARN, "title": "토큰", "bot": "Influencer Manager", "result": "seori", "todo": "재인증"},
            {"status": self.NT.OK, "title": "포스팅", "bot": "6대 거장", "result": "card"},
        ]
        d = {"items": [dict(it) for it in items]}
        self.NT._save_digest(d)
        n = self.NT.purge_blocked_digest()
        self.assertEqual(n, 2)
        saved = self.NT._load_digest()["items"]
        self.assertEqual(len(saved), 3)
        self.assertTrue(saved[1].get("blocked") and saved[1]["bot"] == "Influencer Manager")
        self.assertTrue(saved[2].get("blocked") and saved[2]["bot"] == "6대 거장")
        self.assertFalse(saved[0].get("blocked"))
        text = self.NT.format_digest(saved, when=self.now.replace(hour=21))
        self.assertIn("Hidden Systems:", text)
        self.assertNotIn("Influencer Manager", text)
        self.assertNotIn("6대 거장", text)
        self.assertNotIn("seori", text)
        self.assertNotIn("재인증", text)
        flush = self.NT.flush_digest(dry_run=True, now=self.now.replace(hour=21))
        self.assertEqual(flush.get("count"), 1)
        self.assertEqual(flush.get("bots"), ["Hidden Systems"])
        self.assertEqual(flush.get("blocked_kept"), 2)
        after = self.NT._load_digest()["items"]
        self.assertEqual(len(after), 3)  # dry-run does not rewrite

    def test_flush_keeps_blocked_items(self):
        self.NT._save_digest({"items": [
            {"status": self.NT.OK, "title": "포스팅", "bot": "Legends", "result": "x"},
            {"status": self.NT.OK, "title": "업로드", "bot": "GlobeFlip", "result": "ok"},
        ]})
        sent = []
        self.NT.send_text = lambda text, dry_run=False, creds=None, disable_preview=False: (
            sent.append(text) or {"sent": True})
        r = self.NT.flush_digest(dry_run=False, now=self.now.replace(hour=21))
        self.assertTrue(r.get("sent"))
        self.assertEqual(r.get("count"), 1)
        self.assertEqual(r.get("blocked_kept"), 1)
        self.assertEqual(len(sent), 1)
        self.assertIn("GlobeFlip:", sent[0])
        self.assertNotIn("Legends", sent[0])
        kept = self.NT._load_digest()["items"]
        self.assertEqual(len(kept), 1)
        self.assertTrue(kept[0].get("blocked"))
        self.assertEqual(kept[0]["bot"], "Legends")

    def test_cli_prints_blocked(self):
        import subprocess
        exe = os.path.join(HERE, "notify_telegram.py")
        env = dict(os.environ)
        env["ROUTINIZER_HOME"] = self.d
        def run(*args):
            return subprocess.run([sys.executable, exe, *args], capture_output=True, text=True, env=env, cwd=self.d)
        for bot in ("Influencer Manager", "Posture", "Posture (daily25311)", "Would the Legends Buy It?", "6대 거장"):
            r = run("--status", "❌", "--title", "x", "--bot", bot, "--task", "t", "--result", "r", "--dry-run")
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(r.stdout.strip(), "blocked", bot)
            r = run("--status", "✅", "--title", "x", "--bot", bot, "--task", "t", "--result", "r",
                    "--immediate", "--dry-run")
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(r.stdout.strip(), "blocked", bot)



    def test_sanitize_strips_tech_and_keeps_deliverable_links(self):
        NT = self.NT
        messy = (
            "렌더 실패 /home/box/routinizer/state/hs_016.mp4 commit 20f5d1a "
            "ran `python3 rz_render.py --once` pid 501759\n"
            "Traceback (most recent call last):\n"
            '  File "/home/box/routinizer/repos/hidden-shorts-routinizer/routinizer/hidden_render_watch.py", line 12, in tick\n'
            "    raise RuntimeError('boom')\n"
            "RuntimeError: boom\n"
            '{"elapsed_s": 12} https://github.com/been2531/hidden-shorts/commit/20f5d1a'
        )
        cleaned = NT.sanitize_result(messy)
        self.assertNotIn("/home/box", cleaned)
        self.assertNotIn("20f5d1a", cleaned)
        self.assertNotIn("`python3", cleaned)
        self.assertNotIn("rz_render.py", cleaned)
        self.assertNotIn("pid 501759", cleaned)
        self.assertNotIn("Traceback", cleaned)
        self.assertNotIn("hidden_render_watch.py", cleaned)
        self.assertNotIn("elapsed_s", cleaned)
        self.assertNotIn("github.com", cleaned)
        self.assertIn("렌더 실패", cleaned)
        self.assertLessEqual(len([ln for ln in cleaned.splitlines() if ln.strip()]), 3)

        t = NT.format_message(NT.FAIL, "업로드 실패", "Hidden Systems", "업로드",
                              when=self.now,
                              result="hs_016 failed /workspace/next6/out.mp4 sha 20f5d1aabb\nline2\nline3\nline4\nline5",
                              link="https://github.com/been2531/hidden-shorts/commit/20f5d1a",
                              todo="로그 확인 `tail -f logs/x.log`")
        self.assertIn("❌ 실패 업로드 실패", t)
        self.assertNotIn("/workspace", t)
        self.assertNotIn("20f5d1aabb", t)
        self.assertNotIn("github.com", t)
        self.assertNotIn("링크:", t)
        self.assertNotIn("`tail", t)
        self.assertNotIn("logs/x.log", t)
        result_block = t.split("결과:", 1)[1].split("할 일:", 1)[0]
        self.assertLessEqual(len([ln for ln in result_block.splitlines() if ln.strip()]), 3)
        self.assertIn("외 2건", result_block)

        keep = NT.format_message(NT.OK, "업로드", "Hidden Systems", "업로드",
                                 when=self.now, result="hs_016 영상을 올렸어요",
                                 link="https://youtu.be/abcdefghijk")
        self.assertIn("링크: https://youtu.be/abcdefghijk", keep)
        for url in (
            "https://youtube.com/watch?v=abcdefghijk",
            "https://youtube.com/shorts/abcdefghijk",
            "https://www.instagram.com/p/AbCdef12345/",
            "https://x.com/foo/status/1234567890",
            "https://twitter.com/foo/status/1234567890",
            "https://www.tiktok.com/@u/video/123",
            "https://x.com/intent/tweet?text=hello",
        ):
            self.assertEqual(NT.sanitize_link(url), url, url)
        self.assertEqual(NT.sanitize_link("https://studio.youtube.com/video/abc/edit"), "")
        self.assertEqual(NT.sanitize_link("https://finance.yahoo.com/quote/ONDS"), "")
        self.assertEqual(NT.sanitize_link("file:///home/box/routinizer/state/x.json"), "")

        again = NT.sanitize_outgoing(keep)
        self.assertEqual(again, keep)

    def test_item_from_alert_and_weekly_are_plain(self):
        NT = self.NT
        item = NT.item_from_alert({
            "kind": "render_fail", "severity": "error",
            "key": "hs_016:20f5d1aabbcc",
            "message": "failed /home/box/routinizer/logs/hidden_render.log pid 12",
            "watcher": "hidden_render_watch",
        })
        self.assertEqual(item["title"], "렌더 실패")
        self.assertIn("hs_016", item["result"])
        self.assertNotIn("/home/box", item["result"])
        self.assertNotIn("pid", item["result"])
        self.assertNotIn("20f5d1aabbcc", item["result"])

        weekly = NT.compose_weekly(now=self.now)
        self.assertIn("주간 성과", weekly)
        self.assertNotIn("/workspace", weekly)
        self.assertNotIn("weekly_summary", weekly)
        self.assertNotIn("파일 없음", weekly)
        self.assertNotIn("json", weekly.lower())

    def test_short_video_title(self):
        NT = self.NT
        self.assertEqual(NT.short_video_title("Power Bank Recall: Why Can It Ignite? 🤔"),
                         "Power Bank Recall")
        self.assertEqual(NT.short_video_title("MacBook Logo: Why Is It Glowing Again? 🤔"),
                         "MacBook Logo")
        self.assertEqual(NT.short_video_title("Why 95% of Egyptians Live on Just 4% of the Land 🇪🇬"),
                         "Why 95% of Egyptians Live on Just 4% of the Land")

    def test_thumb_needed_hidden_goes_to_digest_with_short_title(self):
        NT = self.NT
        item = NT.item_from_alert({
            "kind": "thumb_needed", "key": "7uzhI9UGwmY", "watcher": "flipcut_publish_gate",
            "channel": "hidden", "title": "Power Bank Recall: Why Can It Ignite? 🤔",
            "videoId": "7uzhI9UGwmY",
            "studio_edit": "https://studio.youtube.com/video/7uzhI9UGwmY/edit",
            "message": "PRIVATE and its custom thumbnail is not live yet",
        })
        self.assertIsNotNone(item)
        self.assertEqual(item["bot"], "Hidden Systems")
        self.assertEqual(item["status"], NT.ASK)
        self.assertEqual(item["result"], "Power Bank Recall 커버가 필요해요")
        self.assertFalse(item["immediate"])
        self.assertFalse(NT.should_send_now(item))
        sent = []
        NT.send_text = lambda text, dry_run=False, creds=None, disable_preview=False: (
            sent.append(text) or {"sent": False, "dry_run": dry_run})
        r = NT.notify(item, dry_run=True)
        self.assertTrue(r.get("queued"))
        self.assertFalse(r.get("immediate"))
        self.assertEqual(sent, [])
        queued = NT._load_digest()["items"]
        self.assertEqual(len(queued), 1)
        self.assertEqual(queued[0]["bot"], "Hidden Systems")
        self.assertEqual(queued[0]["result"], "Power Bank Recall 커버가 필요해요")

    def test_cover_wait_dedupe_per_video_per_day(self):
        NT = self.NT
        item = {
            "status": NT.ASK, "title": "썸네일 필요", "bot": "Hidden Systems",
            "action": "썸네일 필요", "result": "MacBook Logo 커버가 필요해요",
            "kind": "thumb_needed", "key": "AUZ35AL-430", "videoId": "AUZ35AL-430",
            "at": "2026-11-10T16:57:48+09:00",
        }
        first = NT.queue_digest(dict(item))
        second = NT.queue_digest(dict(item, result="again"))
        self.assertEqual(first["result"], "MacBook Logo 커버가 필요해요")
        self.assertEqual(len(NT._load_digest()["items"]), 1)
        self.assertEqual(second["result"], "MacBook Logo 커버가 필요해요")

    def test_held_video_skips_thumb_needed(self):
        NT = self.NT
        hold = os.path.join(self.d, "state", "publish_hold.json")
        with open(hold, "w", encoding="utf-8") as f:
            f.write('{"topics":{},"video_ids":{"kcUrilC8tdo":{"channel":"hidden","permanent":true}}}')
        rec = {
            "kind": "thumb_needed", "key": "kcUrilC8tdo", "watcher": "flipcut_publish_gate",
            "channel": "hidden", "title": "Power Bank Recall: Why Can It Ignite? 🤔",
            "videoId": "kcUrilC8tdo",
        }
        self.assertTrue(NT.held_cover_video(rec))
        self.assertIsNone(NT.item_from_alert(rec))
        self.assertIsNone(NT.queue_digest({
            "status": NT.ASK, "kind": "thumb_needed", "bot": "Hidden Systems",
            "key": "kcUrilC8tdo", "videoId": "kcUrilC8tdo", "result": "x",
        }))
        self.assertEqual(NT._load_digest().get("items") or [], [])

    def test_enrich_from_queue_and_repair_digest(self):
        NT = self.NT
        qdir = os.path.join(self.d, "flipcut")
        os.makedirs(qdir, exist_ok=True)
        with open(os.path.join(qdir, "publish_queue.json"), "w", encoding="utf-8") as f:
            f.write('{"items":{"7uzhI9UGwmY":{"channel":"hidden","title":"Power Bank Recall: Why Can It Ignite? 🤔"}}}')
        item = NT.item_from_alert({
            "kind": "thumb_needed", "key": "7uzhI9UGwmY", "watcher": "flipcut_publish_gate",
        })
        self.assertEqual(item["bot"], "Hidden Systems")
        self.assertEqual(item["result"], "Power Bank Recall 커버가 필요해요")
        NT._save_digest({"items": [{
            "status": NT.ASK, "title": "썸네일 필요", "bot": "GlobeFlip",
            "action": "썸네일 필요", "result": "썸네일이 필요해요",
            "kind": "thumb_needed", "key": "7uzhI9UGwmY",
        }]})
        n = NT.repair_cover_digest()
        self.assertEqual(n, 1)
        fixed = NT._load_digest()["items"][0]
        self.assertEqual(fixed["bot"], "Hidden Systems")
        self.assertEqual(fixed["result"], "Power Bank Recall 커버가 필요해요")
        # held item is marked skipped, not deleted
        with open(os.path.join(self.d, "state", "publish_hold.json"), "w", encoding="utf-8") as f:
            f.write('{"topics":{},"video_ids":{"7uzhI9UGwmY":{"permanent":true}}}')
        n = NT.repair_cover_digest()
        self.assertEqual(n, 1)
        kept = NT._load_digest()["items"]
        self.assertEqual(len(kept), 1)
        self.assertTrue(kept[0].get("skipped_hold"))
        self.assertEqual(NT.active_digest_items(), [])

if __name__ == "__main__":
    unittest.main()
