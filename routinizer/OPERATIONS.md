# Routinizer 운영 문서

목표: 반복 작업은 스크립트로 처리하고, 봇은 AI만 할 수 있는 단계가 있을 때만 묶어서 한 번 깨운다(토큰 최소화).

## 1. 채널별 전체 흐름
- 공통: 주제 선택 → AI 배치 단계 → 스크립트(렌더, QC, 업로드, 게이트) → 공개
- **주제 승인** (중현 님이 한 줄로 답하면 기록)
  - `python3 /home/box/routinizer/rz_youtube_upload.py approve-topic --channel hidden|globeflip --topic-id ID --topic "..." --by "중현 님" --msg "<메시지 id/인용>"`
  - 승인 파일: `/home/box/routinizer/approvals/<channel>/<topic_id>.approved.json`. 에이전트의 말은 승인이 아니다.
  - topic_id는 Hidden은 `hs_NNN`(publish 메타의 id), GlobeFlip은 에피소드 폴더명(`country/<slug>`)을 쓴다.
- **AI 배치 단계** (봇이 직접 하는 일)
  - `rz_ai_queue.py`가 30분마다 승인된 주제를 점검하고, 빠진 AI 산출물을 `/home/box/routinizer/ai_queue/<bot>.jsonl`에 넣는다.
  - AI 단계:
    - script: 내레이션/스토리보드
    - assets: Hidden 3D 오브젝트 JSON
    - metadata: 제목/설명/태그/일정
    - translations: GlobeFlip 24개, Hidden 20개 실제 번역. 영어 복사본은 거부된다.
    - thumbnail: 썸네일 이미지
  - 봇에게 보낼 메시지(한 번): `python3 /home/box/routinizer/rz_ai_queue.py pending --bot hidden_systems|shorts_studio`
  - 완료 판정: `rz_ai_queue.py status --channel C --topic-id T`에서 needs가 []
- **Hidden** (스크립트가 자동으로 처리)
  - 스토리보드 status가 READY이고 오브젝트가 모두 있으면 `hidden_render_watch`가 렌더한다.
    - load gate 적용, 월/수/금 09:00–11:30 KST 블랙아웃
    - 결과: `amp.make_episode`, `out/<id>/summary.json`(QC)
    - 성공 판정: 종료 코드만 믿지 않는다. 로그의 `{"exit": N}`, WebGL 오류, 이번 실행이 쓴 summary.json(qa_pass, duration_s > 0, mp4 존재)을 모두 확인한다.
    - 렌더 실패(render_fail/other_fail)는 같은 입력 해시당 최대 3회 자동 재시도(15분 간격), 마지막 실패에만 알림 1건. qa_fail/bad_storyboard는 재시도 없이 알림 1건.
    - 렌더 시작 전 WebGL 프로브(~1초). 실패하면 시도 횟수를 쓰지 않고 다음 주기로 미룬다. 3회 연속 실패 시 `webgl_unavailable` 알림.
    - 대기열 순서: 게시 예정 시각(publish_at_kst)이 빠른 것부터, 한 번에 하나.
    - supervisor는 SIGCHLD를 무시하지만 자식에게는 기본값으로 돌려준다(`rz_common` import 시에도 복구). 무시 상태가 상속되면 모든 subprocess 종료 코드가 0으로 읽힌다(11/04 hs_004 사고).
  - 메타, 번역, 썸네일이 갖춰지고 QC가 통과하면 `rz_auto_upload`가 업로드한다.
    - 실행: `tools/youtube_upload.py publish/hs_NNN.json --confirm-upload` → `rz_youtube_upload.py`
    - 비공개로 먼저 올린다.
    - **승인 썸네일 자동 설정 (Hidden 전용)**: 업로드 직후(아직 비공개, 게이트 등록 전) `thumbnails.set`을 한 번 호출한다.
      - 조건: `channels.json`의 `thumbnail_set`이 `"allowlist"`(hidden만; globeflip은 null)이고, topic_id가 `approvals/hidden/thumbnails.approved.json`에 있고, 파일의 현재 sha256이 승인 당시 값과 같을 때만.
      - sha 불일치/파일 없음: 설정하지 않고 `thumb_changed_needs_reapproval` 알림 1건 → 중현 님 재승인 후 allowlist 갱신.
      - 403/429/기타 오류: 재시도 없이 `thumb_set_failed`/`thumb_set_quota` 알림 1건. 영상은 비공개 유지.
      - 결과는 업로드 기록 `thumbnail_set`에 남는다. 이미 올라간 비공개 영상 보충: `rz_youtube_upload.py thumb-backfill --channel hidden [--dry-run]`(기록당 1회).
      - 현재 allowlist(11/04 14:26 KST, Hidden Systems 채팅 t132s543 답변): hs_004, hs_009–hs_015의 `out/thumbs/hs_0NN_final.jpg` 8개. 새 썸네일은 중현 님 승인 후에만 추가한다.
  - Studio에 썸네일이 확인되면 `flipcut_publish_gate`(채널 인식)가 publishAt을 적용해 예약/공개한다.
- **GlobeFlip** (Hidden과 같은 흐름, 11/04부터. 11/04 저녁부터 GGT 빌더만 사용: 중현 님 t836u 주제, t842u 이관, t850u "그래")
  - 승인 파일 `approvals/globeflip/<slug>.approved.json` (`planned_slot_kst` 포함, `approved_msg_ids` t836u/t842u/t850u):
    - alaska-purchase 수 11/11 10:00, spain-africa-cities 금 11/13 10:00, egypt-nile-ribbon 월 11/16 10:00 (KST).
    - 이전 5개 주제(t819s3388)는 버렸다. 승인 파일은 `approvals/_paused_globeflip_20261104/`에 보관만 하고, 큐 항목은 `status: dropped`(삭제 안 함). brasilia-capital 미승인.
  - AI 입력(Shorts Studio): `country/<slug>/ggt/{episode.json,lines.json,FACTCHECK.json,scenes.py}` + `ggt/props/` + `meta.json`(24개 번역, `thumbnail_file`·`file` 없음, publishAt 없으면 승인 슬롯 사용). `rz_ai_queue`는 GGT 스펙(`SPEC["globeflip_ggt"]`)으로 부족한 것만 큐에 넣는다. 썸네일 AI 단계는 없다(커버 = 영상의 히어로 프레임).
  - `globeflip_render_watch` → `nice 19 python3 /workspace/next6/eng_test/ggt_template/ggt_build.py build <slug>` (CPU, 약 60–70초, 0.6–1 GB; alaska는 자기 `ggt/render.py`를 scenes.py가 import). 입력 해시 = ggt 입력 + props + meta + ggt_build.py + engine.py(tts/는 빌드 산출물이라 제외).
    - 자동 QC(하나라도 어기면 qa_fail/render_fail, 알림 1건, QC 통과 파일 없음 → 업로드 없음):
      - 종료 코드 0, 이번 실행이 쓴 `ggt/build_summary.json`의 ok true + 10단계 모두 ok
      - 이번 실행이 쓴 `ggt/check.json`의 blocking 없음(Shorts UI 영역, 3초 넘는 정지 화면 등)
      - mp4(= build_summary mp4 = package.json mp4)가 새 파일, 오디오 있음, 60–80초; 커버 `thumb/cover_<slug>.jpg`가 새 파일
      - 자체 `layout.json` 검사: 프레임 밖 bbox 없음, 같은 시점 텍스트(label/subtitle) bbox가 작은 쪽 면적의 4% 넘게 겹치지 않음(빌더 checker와 같은 기준, episode.json `check_ignore` 쌍은 허용하고 qc.json에 기록), 오디오가 마지막 줄 끝나기 전에 끝나지 않음
    - 통과 시 `<mp4>.qc.json`(qa_pass, video_sha256)과 EN 자막 `country/upload/<slug>.en.srt`(`rz_srt_from_ggt.py`: lines.json + layout 줄 시간, 사이드카 `.rz.json`; 직접 만든 srt는 덮어쓰지 않음)을 쓴다.
    - 재시도: 입력 해시당 3회(render_fail/other_fail만), validate/tts/check/길이 실패는 바로 qa_fail. 렌더 하나씩(`locks/hidden_render.run.lock` 공유), load gate, 월/수/금 09:00–11:30 KST 블랙아웃.
    - 옛 flipcut.py 경로는 코드에 남겨 두되 `flipcut_enabled: false`로 꺼 두었다. lean `render_*.py`도 자동 렌더 안 함.
  - `rz_auto_upload` → `globeflip_upload_scheduled.py meta.json --go` → `rz_youtube_upload.py upload --video <package mp4> --thumb <cover> --publish-at <승인 슬롯>`(meta에 publishAt이 있으면 meta 우선). meta.json은 그대로 쓴다: 카테고리 27, en, synthetic true, 재생목록 PLPieavUuLBEo, private, 24개 번역, EN srt, 첫 댓글 `/workspace/next6/pending_comments.json`.
    - GlobeFlip은 `thumbnails.set`을 절대 안 한다(`thumbnail_set` null, 후처리 재설정도 hidden만).
    - 업로드 직후: `ai_queue/shorts_studio.jsonl`에 `globeflip:<slug>:cover:<videoId>` pending 항목(videoId, 커버 파일, Studio 링크)을 넣고, `state/notify_globeflip.jsonl`에 전달용 한 줄을 쓴다. publish gate가 커버를 확인하면 큐 항목이 done이 된다.
    - 업로드 보류: `state/upload_hold.json` `{"globeflip": {"until": <epoch>, "reason": ...}}` 동안은 그 채널을 올리지 않는다(시간이 지나면 저절로 풀림).
  - 템플릿 고정(GlobeFlip 11/04 18:35 요청: 빌드할 때마다 최신 브랜치 커밋 사용) — `rz_ggt.py`:
    - `/workspace/next6/eng_test/ggt_template`은 git 체크아웃이 아닌 복사본이고, 에피소드 scenes.py가 이 경로의 engine.py를 직접 import한다. 그래서 빌드는 그 자리에서 돌리고, 빌드 전마다 been2531/flipcut-archive `box/ggt-template-v2` 머리 커밋의 `next6/eng_test/ggt_template/` 파일과 바이트 단위(git blob sha)로 같은지 확인한다. 다르면 빌드하지 않고 알림 1건(`ggt_template_drift`). routinizer는 /workspace/next6에 아무것도 쓰지 않는다.
    - 머리 커밋 찾는 순서: `git ls-remote origin`(박스 gh 토큰에 저장소 읽기 권한이 있어야 함; 11/04 현재 403) → `/workspace/flipcut-archive`의 `origin/box/ggt-template-v2`(GlobeFlip이 박스에서 push/fetch하면 갱신) → 로컬 브랜치. 모두 읽기 전용 git 명령.
    - 커밋은 입력 해시에 들어가고(새 커밋 = 재빌드) `<mp4>.qc.json`의 `template_commit`에 기록된다. `rz_auto_upload`는 현재 머리 커밋으로 만든 QC 통과만 올린다.
  - 보류: `state/build_hold.json`(빌드), `state/upload_hold.json`(업로드), 형식 `{"globeflip": {"until": epoch, "reason": ...}}`, 시간이 지나면 저절로 풀림. `python3 /home/box/routinizer/rz_ggt.py hold --days 7`.
    - 11/04 18:35부터 7일 보류 중(사유 `awaiting GGT template upgrade`). 그 전에 이미 비공개 업로드: alaska RC-1WdNZzZU(18:33), spain oQuZ37byOgM(18:34). 두 영상의 gate 항목은 `held`라서 gate가 예약하지 않는다(`held`/`superseded`는 gate DONE 상태).
  - 해제: `python3 /home/box/routinizer/rz_ggt.py release [--slugs a,b] [--dry-run]` (GlobeFlip이 업그레이드 완료를 알려 오면 실행)
    1. 템플릿 확인(불일치면 거부) 2. 각 slug의 현재 업로드를 superseded로: gate 항목 `superseded`(예약 안 함, 영상은 비공개로 남고 삭제 안 함), 업로드 기록은 `<sha>.superseded_<videoId>.json`으로 이동, 그 커버 큐 항목 `superseded`. gate가 이미 예약/공개한 영상이면 거부.
    3. `state/ggt_release.json` force_after = 지금 → 입력이 같아도 재빌드, 그 이전 QC 통과는 업로드 안 됨 4. 두 보류 해제.
    - 이후 워처가 평소 주기로 재빌드 → QC → 새 비공개 업로드(같은 승인 슬롯 11/11, 11/13, 11/16) → 새 videoId로 `globeflip:<slug>:cover:<videoId>` 커버 항목 + `state/notify_globeflip.jsonl` 한 줄.
    - `rz_ggt.py status`: 템플릿 커밋/불일치, 보류, 에피소드별 현재 업로드.
  - publish gate 판정(`flipcut_publish_gate.py`): 비공개 업로드 후 3분마다 videos.list의 서빙 썸네일(high + maxres/standard)을 받아 로컬 커버 `thumb/cover_<slug>.jpg`와 dHash + 평균 밝기차로 비교하고, 연속 2회 일치하면 승인 슬롯(publishAt)으로 예약한다. 그래서 GlobeFlip은 Studio에서 **그 커버 jpg 파일을 그대로 업로드**해야 한다(Studio 프레임 선택은 압축/크롭 차이로 일치하지 않을 수 있음). 일치 전에는 비공개로 남고 알림 1건(`thumb_needed`).
  - 승인 파일이 없으면 렌더도 업로드도 없다. `planned_slot_kst`는 `rz_cadence`가 그 주제의 슬롯으로 배정하고 다른 주제에는 막는다(channels.json 수정 없음).
  - 경로 확인(11/04): `/workspace/next6`은 지워지지 않았다. `pending_comments.json`(11/03 23:24 갱신), `eng_test/country/upload/*.en.srt` 모두 그대로 있어서 channels.json 경로는 바꾸지 않았다.

## 2. 봇과 스크립트의 역할
- **봇** (AI 배치 단계에서만 깨운다)
  - Hidden Systems / Shorts Studio: 대본, 오브젝트, 메타, 번역, 썸네일 이미지
  - Studio 수동 작업: 썸네일 설정(GlobeFlip, 그리고 allowlist에 없는 Hidden 썸네일), 첫 댓글 고정
- **스크립트**: TTS, 자막/srt, 렌더, QC, 업로드, 예약/공개 게이트, 댓글 게시, 통계, 상태 점검, 백업
- **금지 사항**
  - `thumbnails.set`은 호출하지 않는다. **유일한 예외**: Hidden 채널, `approvals/hidden/thumbnails.approved.json`에 있고 sha256이 일치하는 파일만(`rz_youtube_upload.py`의 allowlist 경로). 다른 채널/파일/스크립트에서는 금지.
  - xAI API는 쓰지 않는다.
  - 토큰을 출력하거나 커밋하지 않는다.
  - `next6/eng_test/geo_template`은 건드리지 않는다.

## 3. 워처와 스크립트 (모두 supervisor가 관리)

| 이름 | 경로 (`/home/box/routinizer/` 기준) | 주기 | 하는 일 |
|---|---|---|---|
| supervisor | `supervisor.py` (`--ensure` / `--status` / `--once`) | 60초 | 워처가 없거나 멈추면 재시작. 1시간에 3번 넘게 재시작하면 `watcher_crashloop` 알림. 스크립트, 같은 폴더 `rz_*.py`, `<이름>_config.json`, `channels.json`이 프로세스 시작 후 바뀌면 재시작(`watcher_reloaded`, 자식 프로세스가 있으면 끝날 때까지 미룸). supervisor.py가 바뀌면 스스로 re-exec |
| flipcut_publish_gate | `repos/flipcut-archive-routinizer/routinizer/flipcut_publish_gate.py` | 180초 | 썸네일 확인 후 예약/공개. 플립 시 읽어 온 status 전체에 synthetic=true를 붙여 보냄 |
| flipcut_comments | 같은 폴더 `flipcut_comments_watch.py` | 30분 | 공개된 영상에 첫 댓글 게시 |
| flipcut_weekly_stats | 같은 폴더 `flipcut_weekly_stats.py` | 1시간 | 주간 통계 |
| flipcut_status | 같은 폴더 `flipcut_status_watch.py` | 6시간 | 채널 상태 점검 |
| hidden_render | `repos/hidden-shorts-routinizer/routinizer/hidden_render_watch.py` | 10분 | 승인된 스토리보드 렌더 (load gate 적용) |
| hidden_topics | 같은 폴더 `hidden_topics_weekly.py` | 1시간 | 주제 후보 리서치 |
| rz_ai_queue | `rz_ai_queue.py loop` | 30분 | AI 단계 큐 갱신 (AI 없음, 네트워크 없음) |
| rz_auto_upload | `rz_auto_upload.py` | 10분 | 조건이 다 갖춰지면 통합 업로더 실행 (게시 주기에 맞지 않거나 이미 예약된 슬롯이면 알림 1건 후 대기) |
| rz_backup | `rz_backup.py` | 1시간 | 코드·설정·상태·심볼릭 링크 맵을 저장소에 미러링 (시크릿은 저장소 전용 폴더만) |
| globeflip_render | 같은 폴더 `globeflip_render_watch.py` | 10분 | 승인된 GlobeFlip 주제를 기존 렌더러로 렌더하고 `<mp4>.qc.json` 작성 (업로드 없음) |
| hidden_slot_stats | `repos/hidden-shorts-routinizer/routinizer/hidden_slot_stats.py` | 1시간 | Hidden 시간대 로테이션 영상의 24h/72h 조회수 기록, 시간대 순위 요약 (AI 없음, readonly API) |

- 같이 쓰는 라이브러리:
  - `rz_loadgate.py`: `check` / `wait` / `run`. 부하가 load1 < 4.8, 여유 메모리 > 2 GB일 때만 무거운 작업을 시작한다.
  - `rz_youtube_upload.py`: upload / diff / approve-topic / status / thumb-backfill.
  - 그 밖에 `channels.json`, `rz_srt_from_render.py`, `rz_common.py`.
- 설정 파일:
  - `supervisor_config.json`
  - `channels.json`: 채널별 기본값(카테고리, 언어, 재생목록, 자막, 번역 최소 개수, 토큰 *경로*)
  - `hidden_render_config.json`, `globeflip_render_config.json`: 블랙아웃 시간대, 렌더러 경로
- 상태와 로그: `state/*.json`, `state/*.heartbeat.json`, `logs/*.log`, 업로드 기록 `uploads/<ch>/<sha>.json`, 게이트 큐 `flipcut/publish_queue.json`
- 레거시 업로더:
  - GlobeFlip 배치 스크립트 13개와 Hidden 기존 업로더는 `RZ_LEGACY_UPLOAD=1`일 때만 동작한다.
  - 백업 파일: `*.bak_20261104_unified`

## 4. 알림
- `alerts.jsonl`: `{at, watcher, kind, key, severity, message}`. 같은 (kind, key)는 반복 간격 안에서 한 번만 기록된다. 이메일이나 메시지는 보내지 않는다.
- severity가 `error`인 알림(`watcher_error`, `watcher_crashloop`, `render_fail`, `qa_fail` 등)은 `state/alerts_for_routinizer.jsonl`에도 한 줄씩 추가된다. Routinizer가 읽을 큐다.
- `handled.jsonl`: 처리한 알림을 `{kind, key, handled_at, by, note}`로 남긴다(`type`도 허용).
- 주요 kind:
  - 게이트: `thumb_needed`, `scope_missing`, `flip_uncertain`, `video_missing`
  - 업로드: `upload_refused`(승인/QC/썸네일/번역/srt/doNotUpload), `upload_failed`, `upload_poststep_failed`, `auto_uploaded`
  - 썸네일(Hidden allowlist): `thumb_changed_needs_reapproval`, `thumb_set_failed`, `thumb_set_quota`
  - 렌더: `episode_ready`, `gf_episode_ready`, `qa_fail`, `render_fail`, `bad_input`
  - 기타: `ai_step_pending`, `watcher_restarted`, `watcher_reloaded`, `watcher_crashloop`, `backup_secret_skipped`

## 5. 박스 리셋 후 재시작
- 평소에는 `~/.bashrc` 6–7번째 줄 훅이 셸을 열 때마다 `rz_guardian.py --ensure`와 `supervisor.py --ensure`를 실행하므로 따로 할 일이 없다.
- 상태 확인: `python3 /home/box/routinizer/supervisor.py --status`
- 박스가 초기화(롤백)되었다면 `RZ_RESTART=1 bash /cursor/stores/store-ca49152d-d638-4eb6-a4e0-feb399d3dc80/backups/routinizer/restore.sh`를 실행한다. 순서:
  0. 보류 파일 먼저 복원 (hidden_render_hold, publish_hold.json, upload_hold.json, build_hold.json)
  1. 시크릿: 저장소 사본이 더 새것이거나 박스에 없으면 복사 (텔레그램 env, YouTube 토큰)
  2. 코드: git worktree를 fast-forward (변경이 있으면 건드리지 않음), 없으면 미러에서 복사
  3. 루트 심볼릭 링크: MANIFEST의 symlinks 맵대로 다시 만든다 (복사본이 있으면 `.pre_restore_copy`로 옮김)
  4. 데이터: MANIFEST.files에 있는 approvals/ai_queue/state/uploads/flipcut 파일만, 박스에 없거나 저장소 쪽이 더 새것일 때 복원 (옮기거나 지운 파일은 되살리지 않는다)
  5. next6 업로드 스크립트 복원
  6. bashrc 훅(guardian + supervisor) 복원, 기동
- `rz_backup.py`는 1시간마다 코드, 설정, 상태(state/ 보류·다이제스트·커서, uploads 업로드 기록, 게이트 큐, ai_queue 커서)와 루트 심볼릭 링크 맵을 미러링한다. 저장소 사본이 박스 파일보다 새것이면 덮어쓰지 않는다(롤백된 박스가 백업을 덮는 것 방지, MANIFEST `store_newer`).
- 시크릿은 git과 미러(`box/`)에 넣지 않는다. 저장소 전용 폴더(`backups/telegram`, `backups/hiddensystems`, `backups/shorts-labs`)에만 같은 규칙으로 복사한다.
- 코드 원본은 git이다.
  - hidden-shorts(been2531/hidden-shorts) 브랜치 `routinizer/watchers`: 위치 `/home/box/routinizer/repos/hidden-shorts-routinizer`. 푸시할 때 `HIDDEN_SHORTS_GH_TOKEN`을 일회성 http.extraheader로 쓴다.
  - flipcut 브랜치 `routinizer/watchers`: 로컬 커밋만 하고, 푸시는 Shorts Studio가 한다.

## 6. 시크릿 위치 (경로만, 값은 여기에 적지 않는다)
- Hidden YouTube: `~/.hiddensystems/youtube_token.json`, `client_secret.json` → 백업 `/cursor/stores/store-ca49152d-d638-4eb6-a4e0-feb399d3dc80/backups/hiddensystems/`
- GlobeFlip YouTube: `~/.config/shorts-labs/youtube_token.json`, `client_secret.json` → 백업 `.../backups/shorts-labs/`
- 그 밖의 봇 토큰: `.../backups/tokens/`
- GitHub 푸시 토큰: 환경변수 `HIDDEN_SHORTS_GH_TOKEN`
- 코드 미러 `.../backups/routinizer/`에는 시크릿이 없다. `rz_backup.py`가 토큰처럼 보이는 파일은 건너뛰고 알림을 남긴다.

## 7. 게시 주기 (channels.json "cadence")
- Hidden: 화/목/토 KST, **시간대 로테이션** `times_kst` = 22:00 / 10:00 / 08:00 / 19:00 (미 동부 08:00 / 전날 20:00 / 전날 18:00 / 05:00·유럽 낮). 날짜당 1편(`one_per_date`), 최소 72시간 여유.
  - 근거: 중현 님 t32u "그냥 시간대 조금씩 다르게 업로드하면 되지"(편마다 시간을 돌려 조회수 비교), t33u "새벽은 하지말고"(새벽 제외).
  - 목록에 있는 시간이면 어느 것이든 통과한다(배정과 달라도 거부 폭주 없음). 목록 밖 시간, 비게시 요일, 같은 날짜 중복은 알림 1건 후 거부.
  - **폐지된 시간** `retired_times_kst` = 03:00 / 06:00: 절대 업로드하지 않는다. 게시 시각까지 24시간(`retired_alert_within_hours`)보다 많이 남았으면 rz_auto_upload는 조용히 대기(알림·AI 깨우기 없음). 24시간 이내인데도 안 고쳐졌으면 알림 1건(`upload_refused …:cadence`, 수정할 시각 포함), 업로드 없음.
  - 다음 슬롯: `rotation_assign`에 있는 주제는 그 슬롯, 아니면 다음 빈 게시일 + `rotation_start_kst`(2026-11-12 22:00) 이후 가장 적게 쓴 시간(동률이면 마지막으로 쓴 시간 다음 순서).
  - 배정(`rotation_assign`): hs_004 11/12 22:00(기준), hs_009 11/14 10:00, hs_010 11/17 08:00, hs_011 11/19 19:00, hs_012 11/21 22:00, hs_013 11/24 10:00, hs_014 11/26 08:00, hs_015 11/28 19:00. publish/hs_0NN.json은 Hidden Systems가 고친다(Routinizer는 그 저장소 메타를 수정하지 않음).
  - 성과: `hidden_slot_stats.py`가 publishAt+24h/+72h 조회수를 `state/hidden_slot_stats.json`에 기록. 현재 4개 시간대 각각 72h 기록이 2편 이상이면 중앙값 순위 한 줄(`summary`, 폐지된 시간은 순위에서 제외). 확인: `hidden_slot_stats.py --show`. 실패할 때만 알림.
- GlobeFlip: 월/수/금 10:00 KST, 최소 48시간 여유 (변경 없음, 슬롯 단위 중복 검사).
- 다음 빈 슬롯: `python3 /home/box/routinizer/rz_cadence.py next --channel C [--exclude-topic T]`, 시간대 사용 현황: `rz_cadence.py hours --channel hidden`
- 예약된 슬롯 목록: `rz_cadence.py taken --channel C`. 게이트 큐, 업로드 기록, 메타, upload.json, 마지막 라이브 조회 결과를 합쳐서 본다.
- 게시 시각이 주기에 맞지 않거나 이미 예약된 슬롯/날짜면 업로더와 rz_auto_upload가 알림 1건을 남기고 거부한다. AI 큐 브리핑은 다음 빈 슬롯을 지정한다(봇에게 따로 묻지 않는다).

## 8. Post-processing thumbnail re-set (Hidden only)
- A thumbnails.set sent right after upload (video still processing) can be accepted by the API yet stay a video frame in the app's Shorts grid.
- `rz_auto_upload` runs `rz_youtube_upload.py thumb-reset --channel hidden` each pass: once `processingDetails.processingStatus == succeeded` (or `uploadStatus == processed`) and >=10 min after the first set, it re-sends the same allowlisted file ONCE per video+sha (record field `thumbnail_reset`). Same sha256 allowlist rules; failure = one `thumb_reset_failed` alert, no retry.
- hs_004, hs_009-hs_012 were re-set by hand 2026-11-04 17:10-17:16 KST; they are recorded as `manual` and never re-sent. GlobeFlip (thumbnail_set null) never gets thumbnails.set.
