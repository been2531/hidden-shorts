# nfmt shorts CI (1단계)

`nfmt/` 9:16 쇼츠 한 편을 GitHub Actions에서 렌더 → QC → 비교 시트 → 텔레그램까지 한 번에
검증하고, 필요할 때만 **비공개** 업로드하는 1단계 배관입니다. 워크플로 파일은
`docs/hs-rerender.yml.draft`이며, 봇/오너가 `.github/workflows/hs-rerender.yml`로 복사해 켭니다
(이 PR에서는 실행되지 않도록 `.github/workflows/`에 넣지 않았습니다).

## 흐름

| 단계 | 명령 | 결과 |
|---|---|---|
| 렌더 + QA | `python -m nfmt.build <episode> --out ci_out` | `ci_out/<episode>.mp4`, `ci_out/<episode>.qa.json` |
| QC 집계 | `python tools/ci_qc_aggregate.py --dir ci_out --episode <episode>` | FAIL/누락이면 exit 1 (재시도 없음) |
| 비교 시트 | `python tools/ci_sheet.py` | `ci_out/ci_sheet.jpg` (실패해도 시트 + exit 0) |
| 비공개 업로드 | `python tools/ci_yt_private_upload.py --dir ci_out --episodes "<ids>"` | `ci_out/upload_results.json`, private 고정 |
| 알림 | `python tools/ci_notify.py` | 텔레그램 1회, 시트 `sendPhoto` 첨부 |

`<episode>`는 `publish/*.json`의 id입니다 (`hs_f1`, `hs_f1_paper_diagram` 둘 다 동작).
포맷 이름(`paper_diagram` 등)도 그대로 쓸 수 있습니다.

## QA 사이드카

`nfmt.build`는 mp4 옆에 `nfmt.qa/1.0` 스키마 JSON을 씁니다.

```json
{
  "schema": "nfmt.qa/1.0",
  "episode": "hs_f1_paper_diagram",
  "format": "paper_diagram",
  "duration_s": 20.4,
  "qa": {"pass": true, "n": 14, "passed": 14, "failed": [], "checks": {"...": true}},
  "style_gate": {"applicable": true, "pass": true, "checks": {"colors_n90_le_4": true}},
  "warnings": []
}
```

`tools/ci_common.verdict()`가 이 파일 하나만 읽으므로, 집계 exit code·시트 헤더·텔레그램
문구가 서로 다른 말을 할 수 없습니다.

- `amp.qa` 14항목 중 하나라도 false → FAIL
- 스타일 게이트가 돌았는데 실패 → FAIL
- 스타일 게이트가 아예 못 돌았음(`warnings`에 기록) → WARN (거짓 PASS를 만들지 않음)

## 업로드 보호장치 (테스트로 고정)

- `hs_f1`~`hs_f6`(버전 접미사 포함)은 **네트워크 호출 전에** 거부, `upload_results.json`의 `blocked`에 기록
- `status.privacyStatus = private` 고정, `status.publishAt`은 절대 전송하지 않음
- `videos.update` 호출 없음 (기존 영상 편집/교체 불가)
- 업로드 전 채널 `uploads` 재생목록을 훑어 **버전 태그 포함 동일 제목**이 있으면 스킵
- `EXPECTED_CHANNEL_ID` 불일치 시 아무것도 올리지 않고 중단, 텔레그램 알림은 발송

## 환경 변수

| 변수 | 쓰는 곳 | 비고 |
|---|---|---|
| `YT_CLIENT_ID`, `YT_CLIENT_SECRET`, `YT_REFRESH_TOKEN` | 업로드 | repo secrets |
| `EXPECTED_CHANNEL_ID` | 업로드 | `UCVmFq5azypW651i7pZJdcUg` (워크플로 env) |
| `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` | 알림 | `@jh_bots_alert_bot` |
| `OUT_DIR`, `EPISODES` | 시트/알림/업로드 | 워크플로가 채움 |
| `TITLE_VERSION` | 업로드 | 제목 뒤 `(v2)` |
| `YUPLOAD_NOTIFY_TELEGRAM` | ytupload | 선택: 박스 알림 스크립트 경로 (없으면 env 토큰으로 직접 전송, 그것도 없으면 경고 후 중단) |

## 로컬 드라이런

edge-tts 네트워크가 없으면 나레이션만 톤으로 바꿔 전체 체인을 검증할 수 있습니다.

```bash
HS_CI_BUILD_DRYRUN=1 pytest tests/test_nfmt_build_episode.py -q -k dry_run
```

CI 스크립트 테스트 전체:

```bash
pytest tests/test_ci_qc_aggregate.py tests/test_ci_sheet.py tests/test_ci_notify.py \
       tests/test_ci_yt_private_upload.py tests/test_nfmt_build_episode.py tests/test_ci_no_box_paths.py -q
```
