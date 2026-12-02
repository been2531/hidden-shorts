# ytupload

Shared YouTube Data API upload library for Hidden Systems and GlobeFlip.
Stdlib only. No channel tokens, client secrets, or channel IDs are hardcoded.

Install/import: add this repo root to `PYTHONPATH` (or `sys.path`):

```python
import sys
sys.path.insert(0, "/workspace/autonomous-media-pipeline")
import ytupload
```

## Isolation

- Token and OAuth client paths come from arguments or `YTUPLOAD_TOKEN` / `YTUPLOAD_CLIENT_SECRET` (env is used only when that variable is set and non-empty). There is no default token path, client-secret path, or channel id in this package.
- `expected_channel_id` is required for `Client` and for every write (`upload_video`, captions, playlist, status update, opt-in thumbnail). `Client` without it, or any write before `authenticate()`, raises (exit 4).
- `check_channel(at, expected_id)` refuses unless `channels.list(mine)` returns exactly that one id. On mismatch it stops before any upload/write and sends a Telegram ❌ alert. The alert goes out with `TELEGRAM_BOT_TOKEN` + `TELEGRAM_CHAT_ID` when they are set (CI), otherwise through an optional notifier script at `$YTUPLOAD_NOTIFY_TELEGRAM` (default `~/routinizer/notify_telegram.py` when that file exists), with the same arguments as before (`--status ❌ --title "채널 불일치로 업로드 중단" --bot <caller> --task <file/video> --result "token channel <actual> != expected <expected>" --immediate`). With neither available it warns on stderr and still aborts with exit 4, so a clean checkout or CI never depends on a box path. Secrets are never printed.
- Hidden Systems and GlobeFlip are different channels. Each caller passes its own token path **and** its own expected channel id.
  - Hidden's CLI wrapper (`tools/youtube_upload.py`) pins `HS_YT_HOME` (default `~/.hiddensystems`)/`youtube_token.json` + `client_secret.json` and `UCVmFq5azypW651i7pZJdcUg`.
  - GlobeFlip must pass its own token (for example `~/.config/shorts-labs/youtube_token.json` + `client_secret.json`) and `UCnHLNv3MZ3WuPRThbD5q8gA`. Never reuse Hidden's token or channel id.
- `upload_video()` never calls `thumbnails.set`. `set_thumbnail()` exists only as an explicit opt-in; do not call it without the owner's approval. Current production (Routinizer allowlist for Hidden, Studio-manual for GlobeFlip) is unchanged.

## Hidden Systems CLI

`tools/youtube_upload.py` stays the public CLI:

```
python3 tools/youtube_upload.py publish/hs_NNN.json [--variant X] [--publish-at-kst ...] [--no-schedule] --dry-run|--confirm-upload
```

Arguments, log lines, and exit codes are unchanged (0 ok, 2 validation, 3 auth, 4 wrong channel, 5 API).

Default (no `RZ_LEGACY_UPLOAD`): still hands off to Routinizer's `rz_youtube_upload.py` so scheduled uploads keep topic approval, QC, the thumbnail allowlist, and the private-first publish gate.

`RZ_LEGACY_UPLOAD=1`: the in-repo uploader, now a thin wrapper around this package (same `build_body` request as before).

## GlobeFlip migration

Live episode `upload_scheduled.py` copies already delegate to `rz_youtube_upload.py`. This package replaces the duplicated *API* layer in `yt_common.py`, `upload_one_v14.py`, the country `upload_*.py` batch scripts, and the `.bak_20261104_unified` inline uploaders. Do not point those scripts at Hidden's token.

### `yt_common.py`

| Old | New |
| --- | --- |
| Module-level refresh into `AT` from `~/.config/shorts-labs/youtube_token.json` + `client_secret.json` | `at, scopes, info = ytupload.refresh_access_token(token_path, client_secret_path)` — pass GlobeFlip's own paths, never Hidden's |
| `Y = "https://www.googleapis.com/youtube/v3/"` | `ytupload.API` (no trailing slash: `"https://www.googleapis.com/youtube/v3"`) |
| `api(method, url, params, body)` | `status, headers, data = ytupload.http(method, url, params=params, body=body, headers={"authorization": "Bearer " + at})` |
| No channel check in `yt_common` itself | `ytupload.check_channel(at, "UCnHLNv3MZ3WuPRThbD5q8gA")` before any write |

### `upload_scheduled.py` / `upload_one_v14.py` / batch `upload_*.py`

| Old | New |
| --- | --- |
| Inline `body = {"snippet": {...}, "status": {...privacy + publishAt...}, "localizations": ...}` | `body = ytupload.build_video_body(meta, publish_at_utc=PUB, default_category_id="27")` |
| Private-first (no `publishAt` on insert; gate schedules later) | `ytupload.build_video_body(meta, include_publish_at=False)` |
| `assert channel == "UCnHLNv3MZ3WuPRThbD5q8gA"` | `Client(token_path, client_path, "UCnHLNv3MZ3WuPRThbD5q8gA").authenticate()` |
| Read the whole mp4 and one-shot PUT | `client.upload_video(path, body)` (8 MiB resumable chunks, 5xx resume) |
| Multipart `captions.insert` | `client.upload_captions(video_id, srt_path, "en")` |
| `api("POST", Y+"playlistItems", {"part":"snippet"}, {snippet: {playlistId, resourceId}})` | `client.add_to_playlist(video_id, "PLPieavUuLBEo")` |
| `videos.update(part=status)` to re-send `containsSyntheticMedia` | `client.update_status(video_id, body["status"])` |
| `videos.list` verify | `client.get_video(video_id, parts="status,snippet,localizations")` |
| Quota / 429 left as raw `HTTPError` | `ytupload.QuotaExceeded` (a `Fail` with `.code == 5`) or `ytupload.is_quota_error(status, payload)` |
| `thumbnails.set` | Do **not** call `client.set_thumbnail(...)` / `ytupload.set_thumbnail(...)`. GlobeFlip still sets thumbs in Studio. |

Suggested GlobeFlip sketch (does not change Routinizer or the publish gate):

```python
import sys
sys.path.insert(0, "/workspace/autonomous-media-pipeline")
import ytupload

TOKEN = os.path.expanduser("~/.config/shorts-labs/youtube_token.json")
CLIENT = os.path.expanduser("~/.config/shorts-labs/client_secret.json")
CHANNEL = "UCnHLNv3MZ3WuPRThbD5q8gA"

client = ytupload.Client(TOKEN, CLIENT, CHANNEL)
client.authenticate()
body = ytupload.build_video_body(meta, publish_at_utc=publish_utc, default_category_id="27")
# or include_publish_at=False and register the intended time with the publish gate
video = client.upload_video(meta["file"], body)
if captions_srt:
    client.upload_captions(video["id"], captions_srt, "en")
client.add_to_playlist(video["id"], meta.get("playlistId") or "PLPieavUuLBEo")
client.update_status(video["id"], body["status"])
```

Exit codes match Hidden's CLI: 0 ok, 2 validation (caller-side), 3 token/refresh, 4 wrong channel, 5 API/quota.

## Tests

```
python3 tests/test_ytupload.py
```

Mocked client tests (no network) plus a Hidden-token read-only `channels.list(mine)` and a `RZ_LEGACY_UPLOAD=1 --dry-run` of `tools/youtube_upload.py` that compares the request body to the pre-extraction `build_body`. No `videos.insert` / `videos.update`.
