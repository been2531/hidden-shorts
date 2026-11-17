# Routinizer watchers for Hidden Systems

Lightweight Python loops that replace polling-style AI routines. They never upload or publish, never message anyone,
and never print or store secrets. Each loop only writes local files and structured alerts that a short AI routine reads.

Runtime root: `/home/box/routinizer` (`alerts.jsonl`, `handled.jsonl`, `state/`, `locks/`, `logs/`).
Repo they act on: `HS_REPO` (default `/workspace/autonomous-media-pipeline`).

## hidden_render_watch.py: render approved storyboards

- **Approval sidecar**: put `storyboards/<id>.approved.json` next to `storyboards/<id>.json`:
  ```json
  {"approved_by": "Hidden Systems", "approved_at": "2026-11-03T20:00:00+09:00",
   "storyboard": "<id>.json", "sha256": "<output of: sha256sum storyboards/<id>.json>"}
  ```
  If the storyboard changes after approval, the hash stops matching. The watcher then raises `approval_stale` and does not render.
- **Idempotent**: every run is recorded in `state/hidden_render.json` under its storyboard hash. The run is saved *before* the render starts.
  - A hash is rendered at most once.
  - To re-render the same hash, `touch storyboards/<id>.retry`. The marker is removed when the retry starts.
  - A render killed mid-run is marked `other_fail: interrupted` and is never retried silently.
- **One render at a time**, oldest `approved_at` first. Each render runs as `nice -n 19 python3 -m amp.make_episode storyboards/<id>.json` (timeout `HS_RENDER_TIMEOUT`, default 3600 s).
- **Yields to Shorts/FlipCut** (`rz_common.box_busy()`): the cycle is skipped when loadavg is above the core count, or a heavy process is running (flipcut.py, geo_template, blender, ffmpeg, amp.make_episode, ...).
- **Blackout windows** are set in `hidden_render_config.json`. The default is Mon/Wed/Fri 09:00-11:30 KST, the FlipCut publish window. Edit the JSON to add or change windows (days: 1 = Mon ... 7 = Sun). If the config can't be read, the watcher treats it as a blackout.
  - A render that starts just before a window can run into it. Renders take about 4 min.
- **Alerts** (`watcher: "hidden_render"`):
  - `episode_ready` (exit 0)
  - `qa_fail` (2)
  - `bad_storyboard` (10)
  - `render_fail` (11)
  - `other_fail` (12, timeout or interrupted)
  - `bad_approval`, `approval_stale`, `watcher_error`
- Each render alert carries a compact `report`:
  - Exit 0/2: `qa_pass`, `qa_failed[]`, `qa_checks` ("x/y pass"), `duration_s`, `wall_min`, `mp4`, `contact_sheet`, `summary_md`, `shots`, and `qa_notes` (LUFS, true peak, VO onset, black segments, silences).
  - Other failures: `log_tail` (last 20 lines, with secrets redacted).
  - The full render log is at `/home/box/routinizer/logs/hidden_render/<id>_<hash12>_<YYYYmmdd_HHMM>.log`.


## rz_hidden_autoframe_gate.py: fixed-bar QC of a pinned Hidden batch

Renders from a detached git worktree at `/workspace/amp-f549bb3` (pinned `origin/main`, currently `0608c40`), not by checking out Hidden's AMP tree. Order: hs_021 → hs_018 → hs_019 → hs_020 → hs_016 → hs_017. One episode at a time, nice 19, behind `rz_loadgate`. QC constants live in the script: long axis ≥ 60% of the x 8–92% / y 8–64% safe box, zero clipped frames, zero empty frames, zero caption overlap (caption band y 1282–1376).

Default `render_only=True` (`HS_AUTOF_RENDER_ONLY`): record the preview mp4 path and the check result only. Do not mark READY, do not clear publish-hold pauses, do not copy a passing `summary.json` into the main AMP `out/` tree, and do not send Telegram. Storyboard captions, facts, and status are not edited.

QC prefers the engine's pre-caption `autoframe` rows when `render_log.json` has them. mp4 frame samples are a fallback only; sampled product masks ignore the caption strip (y 1282–1376) so burned-in glyphs cannot inflate the bbox. Caption overlap fails only if the product mask *outside* that strip actually touches it.

If `state/hidden_render_hold` is present, this watcher and `hidden_render_watch` skip starting a new render.

## hidden_topics_weekly.py: weekly topic scout (Mondays from 09:00 KST, once per ISO week)

- **Free sources only**:
  - Wikipedia pageviews per seed article: 30-day average, plus a last-7-days trend.
  - Wikipedia "most read" for the last 7 days, filtered by `failure_keywords`. This surfaces fresh Failure Autopsy incidents.
  - YouTube Data API search, read-only, with `~/.hiddensystems` tokens. Up to `youtube_max_searches` (24) searches at 100 units each, about 2.4k of the 10k daily quota. The score uses median Shorts views.
    - If the token refresh fails (the app is in Testing mode, so tokens expire after 7 days), YouTube is skipped and the alert says so.
  - pytrends, used only if it is installed.
  - `benchmark.json`, matched by keyword overlap, for format fit.
- **Dedup**: a seed is excluded when any of its `dedup` phrases appears in `storyboards/*.json` (id, title, sources, narration) or `research/fa_*/*.md`.
- **Output**: `research/topics/candidates_YYYYMMDD.json`, with about 20 ranked candidates (at least 6 Failure Autopsy).
  - Each candidate has `score`, `score_parts`, `wiki` stats, `youtube` (median views and the top 3 Shorts), `benchmark_matches` and `evidence` links. Fresh events also carry a `caution`.
  - Alert: `topics_ready` (`watcher: "hidden_topics"`).
- Seeds, keywords and limits are set in `hidden_topics_config.json`.

## Alert and handled conventions
- Alerts: one JSON line each in `/home/box/routinizer/alerts.jsonl`, with fields `{at, watcher, kind, key, severity, message, ...extra}`. Alerts are deduped per (kind, key).
- After the AI routine acts on an alert, it appends `{"at": ..., "watcher": ..., "kind": ..., "key": ..., "by": "Hidden Systems", "action": "..."}` to `/home/box/routinizer/handled.jsonl`.
- Heartbeats are in `state/<watcher>.heartbeat.json`.

## Start (LIVE), run from /home/box/routinizer
```bash
cd /home/box/routinizer && nohup nice -n 10 python3 -u repos/hidden-shorts-routinizer/routinizer/hidden_render_watch.py --interval 600 >> logs/hidden_render.log 2>&1 &
cd /home/box/routinizer && nohup nice -n 10 python3 -u repos/hidden-shorts-routinizer/routinizer/hidden_topics_weekly.py --interval 3600 >> logs/hidden_topics.log 2>&1 &
```
To test without side effects, use `--once --dry-run`. Dry-run writes nothing to `alerts.jsonl` or the repo; the topics file goes to `/home/box/routinizer/dryrun/`.
Stop with `pkill -f hidden_render_watch.py` / `pkill -f hidden_topics_weekly.py`. A running render is a child process: let it finish.

## Suggested Hidden Systems routine prompt (e.g. daily 20:00 KST, plus Monday 10:00 KST)
> Read /home/box/routinizer/alerts.jsonl for lines with watcher starting "hidden_" that are not yet in
> /home/box/routinizer/handled.jsonl (match on watcher+kind+key). Do not render, upload, or start scripts yourself.
> - episode_ready: review report.contact_sheet and report.qa_notes, then open the mp4. If it is good, queue it for the next Tue/Thu/Sat 22:00 KST post using the normal publish flow.
> - qa_fail: read report.qa_failed and qa_notes, fix the storyboard, re-approve it with a new sha256 sidecar (the new hash renders automatically).
> - bad_storyboard / render_fail / other_fail: read report.log_tail (full log path in the alert), fix it, then touch storyboards/<id>.retry, or re-approve if the file changed.
> - approval_stale / bad_approval: regenerate the sidecar with `sha256sum storyboards/<id>.json`.
> - topics_ready: open the candidates file and pick 1 Hidden Systems and 1 Failure Autopsy topic. Verify the evidence links, and check fresh events for an official report. Write research notes before writing the storyboard.
> - watcher_error, or a heartbeat older than 2 hours: tell the owner in one line.
> After handling each alert, append a line to handled.jsonl. If there is nothing new, end silently.

# Routinizer supervisor (box-wide)

`supervisor.py` + `supervisor_config.json` (symlinked as `/home/box/routinizer/supervisor.py`) keep all 6 nohup watchers
alive: flipcut_comments, flipcut_weekly_stats, flipcut_status, flipcut_publish_gate (flipcut-archive worktree) and
hidden_render, hidden_topics (this worktree).
- Every 60 s, nice 10, single instance (`locks/supervisor.lock`), heartbeat `state/supervisor.heartbeat.json`, log `logs/supervisor.log`.
- Adopts live processes by unique cmdline (`match`); dry-run/once copies are ignored. Missing -> restart detached + `watcher_restarted` alert.
- Hung = heartbeat unchanged for `max_awake_hb_age_s` of supervisor-awake time (box freeze/suspend gaps count as <= 2 min)
  AND no child process (a running render is never killed) -> SIGTERM/SIGKILL + restart.
- Missing/hung loop -> restart + `watcher_restarted` (⚠️, 21:00 digest). Restart failure -> `watcher_restart_failed` (❌ immediate). > 3 restarts/hour -> stop restarting that watcher, one `watcher_crashloop` (❌ immediate).
- CLI: `supervisor.py --ensure` (start if not running; silent, idempotent), `--status`, `--once`.
- Boot survival: no cron or systemd on this box. `~/.bashrc` (before the interactive guard) runs `rz_guardian.py --ensure` and `supervisor.py --ensure`. The first agent shell after a reboot starts both. `rz_guardian.py` then restarts supervisor if it dies (⚠️ digest on success, ❌ immediately on failure or a crash loop).

# Telegram notify for other bots

Other bots should not send their own mail or chat reports. Call the shared CLI (stdlib, loads `/home/box/.telegram/env` at runtime — never print the token):

```bash
python3 /home/box/routinizer/notify_telegram.py --status ✅|⚠️|❌|🙋 --title <제목> --bot <봇 이름> --task <무엇> --result <한 줄> [--link <URL>] [--todo <할 일>] [--immediate]
```

- Prints `sent`, `queued`, or `blocked` and exits 0.
- Sends immediately for ❌, 🙋, `--immediate`, or any `--link` (something to view or tap).
- Otherwise queues a line in the 21:00 KST digest.
- `--bot` should be `GlobeFlip`, `Hidden Systems`, `GymForm/Fitness Studio`, `Influencer Manager`, or `Routinizer`.
- Bots listed in `state/telegram_blocked_bots.json` (defaults: Influencer Manager; Posture / Posture (daily25311) / Posture Manager; Would the Legends Buy It? / 6대 거장 / Legends) are never sent, queued, or shown in the 21:00 digest or weekly summary. The CLI prints `blocked`. Already-queued items from those bots are marked `blocked` (not deleted).
- `--dry-run` is allowed (still prints `sent`/`queued`/`blocked`, does not call Telegram).

# Shared load gate

`rz_loadgate.py` (symlinked as `/home/box/routinizer/rz_loadgate.py`). OK when 1-min load < 0.6*cores (4.8 on 8 cores),
MemAvailable > 2048 MB, and no ffmpeg/blender/flipcut.py/geo_template/amp.make_episode/shotlib process runs that was launched
outside the gate (gated jobs carry `RZ_GATED=1`, inherited by children). Env overrides: RZ_GATE_MAX_LOAD, RZ_GATE_MIN_MEM_MB.
- `rz_loadgate.py check` (exit 0/1), `wait --max-load X --min-mem MB --timeout S` (0 ok / 2 timeout),
  `run --timeout S -- <cmd>` (wait, then exec under nice 19 with RZ_GATED=1).
- Any bot's background render: `python3 /home/box/routinizer/rz_loadgate.py run --timeout 7200 -- <render command>`.
  Renders a bot runs while 중현 님 is chatting with it should NOT be prefixed (they are the foreground job the gate yields to).
- hidden_render_watch.py: blackout windows first, then rz.box_busy(), then `gate.check()`; renders run with `gate.gated_env()`.

# Unified YouTube uploader: `rz_youtube_upload.py` + `channels.json`

Symlinked as `/home/box/routinizer/rz_youtube_upload.py` / `channels.json`. Profiles: `globeflip` (UCnHLNv3MZ3WuPRThbD5q8gA,
~/.config/shorts-labs), `hidden` (UCVmFq5azypW651i7pZJdcUg, ~/.hiddensystems). Contract and exit codes: see the module docstring.

```bash
# when 중현 님 picks a topic (one-line reply) - the owning bot runs once:
rz_youtube_upload.py approve-topic --channel hidden --topic-id hs_008_x --topic "..." --by "중현 님" --msg "<msg id>"
# after the render's automatic QC passed:
rz_youtube_upload.py upload --channel hidden --meta publish/hs_008.json --video out/hs_008/hs_008.mp4 --dry-run
rz_youtube_upload.py upload --channel hidden --meta publish/hs_008.json --video out/hs_008/hs_008.mp4
rz_youtube_upload.py status --channel hidden
```
- Approval: `/home/box/routinizer/approvals/<channel>/<topic_id>.approved.json`; meta.json carries `topic_id`.
- QC: `qa_pass`/`pass` true and bound to the file (`video_sha256`, or amp `summary.json` whose `mp4` is the file and is newer).
  GlobeFlip QC scripts should write `<video>.qc.json` = {"pass": true, "video_sha256": "...", "tool": "...", "checks": {...}}.
- Records: `/home/box/routinizer/uploads/<channel>/<sha256>.json` (claimed -> uploading -> uploaded; failed before the
  session = retryable, failed mid-upload = `uncertain`, never auto-retried). One upload per video file and per topic.
- After upload: publish gate queue entry with `channel`; `flipcut_publish_gate.py` authenticates per channel (channels.json),
  re-checks the token's channel id, and needs youtube/force-ssl scope to schedule/publish (else `scope_missing` alert).

Switching (later step, not done):
- Hidden: re-auth `~/.hiddensystems` token WITH youtube.force-ssl (current = upload+readonly: upload works, gate can't publish,
  so the uploader refuses); add `topic_id` + `thumbnail_file` to publish/<id>.json; write the topic approval; then
  `tools/youtube_upload.py ... --confirm-upload` -> `rz_youtube_upload.py upload --channel hidden --meta publish/<id>.json --video <mp4>`
  (QC = amp summary.json automatically). hidden_render_watch can call it on `episode_ready`.
- GlobeFlip: per-episode scripts -> one call per episode (`--channel globeflip --meta <ep>/meta.json --video <ep>/<ep>.mp4`),
  with `topic_id`, `thumbnail_file` and `publishAt` in meta.json and a `<mp4>.qc.json` from the QC step. Still manual
  afterwards: captions.insert, playlist add (not in the module yet - add as optional post-steps when switching).

## Settings parity (rz_youtube_upload.py, 2026-11-04)
The unified uploader reproduces what the old uploaders sent. Defaults are per channel in `channels.json`; the same key in meta.json overrides them, and `null` disables an optional step.
- insert: snippet (title, description, tags, categoryId, defaultLanguage, defaultAudioLanguage), localizations from meta, status (license youtube, embeddable, publicStatsViewable, selfDeclaredMadeForKids false, containsSyntheticMedia true). Private-first, so no publishAt is sent. notifySubscribers is left at the API default (true), as before.
- post-steps, in the same order as upload_one_v14: EN captions (`captions_srt` or the channel `captions_srt_pattern`, named "English"), playlist (`playlistId`; GlobeFlip uses PLPieavUuLBEo "World Map Stories 🌍"; Hidden has none), a status re-apply that resends containsSyntheticMedia, and the first comment (GlobeFlip pending_comments queue).
- `diff --channel C --meta M --video-id LIVE` (read-only) compares the new request, the old script's request and the live video. Expected differences: privacyStatus / publishAt (private-first, then the gate sets them). YouTube's own auto-dub localizations, he→iw and tag reordering are normalized.
- Not available in the API (Studio only): channel-wide auto-dubbing, the custom thumbnail (publish gate waits for it), pinning the first comment, Shorts remix, and reading back containsSyntheticMedia (videos.list omits it, so it is always sent).
- `live_settings_probe.py` runs a read-only probe of the last uploads. `test_upload_parity.py` is a fake-API test of upload plus post-steps.

## Unified upload wiring (2026-11-04, owner pt19u)
- Hidden: `tools/youtube_upload.py <meta> [--variant] --dry-run|--confirm-upload` (same CLI as before) merges the variant into `publish/<id>.<variant>.unified.json` and runs `rz_youtube_upload.py upload --channel hidden`. The legacy uploader runs only with `RZ_LEGACY_UPLOAD=1`.
- GlobeFlip: every episode `upload_scheduled.py` (template `globeflip_upload_scheduled.py`, copied into midterm-2022-map, brasilia-capital, almost-touch-countdown and greenland-real-size) builds the EN .srt if it is missing (`gen_srt_fc.py` for flipcut ggt renders, otherwise `rz_srt_from_render.py`). It then runs `rz_youtube_upload.py upload --channel globeflip`, and with `--go` it refuses if `upload.json` already has an id. The 13 legacy batch uploaders exit unless `RZ_LEGACY_UPLOAD=1`.
- The uploader refuses with one `upload_refused` alert when: the topic approval file is missing (the message includes the `approve-topic` command and the meta's approval claim); `doNotUpload` is set; there are fewer than 24 (GlobeFlip) or 20 (Hidden) localizations, or they are English copies; the GlobeFlip EN .srt is missing; the thumbnail is missing; or there is no QC pass.
- `test_pending_unified.py` is a fake-API harness for brasilia-capital and an hs_008-style meta.

## AI queue / auto-upload / backup (2026-11-04, owner pt21u)
See OPERATIONS.md (Korean). `rz_ai_queue.py` (scan/pending/status/loop, 30 min), `rz_auto_upload.py` (10 min), `rz_backup.py` (hourly mirror of code, config, state/, upload records, root symlink map to the store; rollback guard keeps newer store copies; secrets only in store-only dirs), `restore.sh`. hidden_render_watch also renders topic-approved storyboards once rz_ai_queue reports script+assets ready. Tests: `test_ai_queue.py`, `test_pending_unified.py`.

## rz_stock_screen.py: weekly first-pass US stock screen (Saturday ~22:00 KST)

Numeric pre-filter for Stock Manager. Does not place orders or wake Stock Manager.

- **Schedule**: supervisor loop (`--interval 3600`), runs once per ISO week on Saturday at 22:00 KST, with a Sunday-before-10:00 catch-up so the file exists before the Sunday 10:00 routine. `--once` runs immediately and does **not** mark the week done.
- **Sources**: SEC EDGAR frames (User-Agent required, ~5 req/s) for revenue (`RevenueFromContractWithCustomerExcludingAssessedTax`, `Revenues`, `RevenueFromContractWithCustomerIncludingAssessedTax`), RPO, shares outstanding, and annual OCF/capex/NI. Companyfacts only for (A)-passers with no frame RPO. 8-K Item 2.02 / EX-99.1 text only when (A) passed and RPO did not rise. Yahoo chart v8 (same endpoint as `rz_stock_watch.py`) for prices.
- **Two kinds** in the same file, each item tagged `kind`: `growth` or `preboom`. Ranked and capped at about 15 each.
- **growth pass** = (A) latest-quarter revenue YoY ≥ +20% and (accelerated vs the prior quarter or two consecutive quarters ≥ +25% YoY), latest quarter ≥ $20M; AND (B) RPO/backlog up QoQ or guidance-raise language in a trailing-90-day 8-K. (C) is a score bonus: annual OCF or FCF positive, or NI/FCF turned profitable within a year. Market cap below $1B is dropped when the estimate exists.
- **preboom pass** = mcap $300M–$10B; close / 52-week high ≤ 0.70 (strong ≤ 0.50, from Yahoo chart v8 `range=1y`); latest-quarter YoY ≥ +30% on 75–110 day `RevenueFromContractWithCustomerExcludingAssessedTax` or `Revenues` facts (same $20M floor); RPO / trailing-4Q revenue ≥ 0.5 or RPO up ≥ 15% QoQ; cash+STI ≥ 4× quarterly OCF burn or ≥ 15% of mcap, or quarterly OCF ≥ 0. Acceleration vs the YoY from two quarters earlier by ≥ 10pp is a score bonus. 8-K Item 1.01/8.01 (180 days) and share-count +25% YoY are flags only.
- **Exclusions**: `state/stock_screen_exclude.json` (hard + rejected, including NET/KTOS/KRMN; Stock Manager may append) union `state/stock_watchlist.json` (holdings/watch/rules) union NVDA. Shared by both kinds.
- **Output**: `state/stock_screen_YYYY-MM-DD.json` (run date KST, atomic write), top 10–15 per kind plus run metadata. Stock Manager reads this file directly. This watcher does not append `state/notify_stock_manager.jsonl`.
- **Notify**: success is a ✅ digest item; failure is ❌ immediate. Both go through `notify_telegram.py`.
- **Load**: `nice -n 19`, behind `rz_loadgate`. Tests: `test_stock_screen.py`.

## rz_gymform_queue.py: GymForm 3D render queue

Background runner for Fitness Studio's `tools/rig3d/pipeline.py`. It does not edit `/workspace/daily_info_reels`, does not start a slug until it is queued, and does not send Telegram (the pipeline notifies on its own). No xAI API, grok.com, paid assets, or `/workspace/bgm`.

- **Queue**: `/home/box/routinizer/state/gymform_queue.json`, an ordered list of `{slug, status, ...}`. Statuses: `queued`, `held`, `running`, `passed`, `failed`, `needs_spec`. The file starts empty; `db_row` is not queued until Fitness Studio hands over a passing spec.
- **Add slugs** (does not start a render by itself):
  ```bash
  python3 /home/box/routinizer/repos/hidden-shorts-routinizer/routinizer/rz_gymform_queue.py enqueue <slug> [<slug>...]
  python3 .../rz_gymform_queue.py enqueue --held <slug>   # park; change status back to queued to run
  python3 .../rz_gymform_queue.py status
  ```
- **Run**: one queued slug at a time, `nice -n19 python3 tools/rig3d/pipeline.py --exercise <slug>`, cwd `/workspace/daily_info_reels`, behind `rz_loadgate`, yielding when the box is busy. A slug with no `exercises/<slug>.spec.yaml` is not run; it is marked `needs_spec` and one line is appended to `ai_queue/fitness_studio.jsonl`. A pipeline failure after the pipeline's own retries is marked `failed`. If the pipeline already wrote a QC-review line, this watcher does not add a second one. Passes stay passed; re-queue with `enqueue` to run again.
- **Cleanup** after each run: intermediate frames (`f_`/`m_`/`id_`/`g_` png/exr) under `output/_rig3d/<slug>/{render,grade,render_pre}` whose mtime is at or after the run start. Keeps every `.mp4`, sheet/qc/run sidecars, and anything git-tracked. Other slugs and shared caches are left alone.
- **Relay** (routine-ready, no routine is created here): `rz_fitness_studio_relay.py` prints new lines in `ai_queue/fitness_studio.jsonl` and advances `ai_queue/fitness_studio.relayed`. The first run only records the current line count, so older items are not replayed.
  ```bash
  python3 /home/box/routinizer/repos/hidden-shorts-routinizer/routinizer/rz_fitness_studio_relay.py
  python3 .../rz_fitness_studio_relay.py --dry-run
  ```
- **Load**: supervisor loop (`--interval 180`), `nice -n 19`. `--once --dry-run` and `test_gymform_queue.py` use a fake slug / stub runner only; they never start Blender.
