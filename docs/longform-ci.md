# longform CI — 하나의 스펙에서 mp4·QA 사이드카·16:9 시트까지

`@HiddenSystemsX` 16:9 엔진은 이제 CI 명령 하나로 끝난다.

```
cd longform
python -m engine.plates --spec episodes/libya_vs_philippines.json --warm   # 판(plate) 생성/캐시
python -m engine.ci_run --spec episodes/libya_vs_philippines.json --out ../ci_out
```

`engine.ci_run`이 만드는 것 (모두 `ci_out/`):

| 파일 | 내용 |
|---|---|
| `<id>.mp4` | 납품 영상 (1920×1080 · 30 fps · h264/aac) |
| `<id>.qa.json` | `longform.qa/1.0` — `checks{게이트: bool}`, `duration_s`, `size_mb`, `lufs`, `failed[]`, `credits[]` |
| `<id>.en.srt` | 영어 자막 트랙 — 나레이션 음성 클럭에서 잘라낸 큐 (아래 「자막」) |
| `<id>.sheet.jpg` | 9컷 스틸 시트 (눈으로 보는 검수) |
| `<id>.thumbnail.png` | 유튜브 썸네일 1280×720 — 오프닝 컷의 한 프레임 + 스펙의 훅 (아래 「썸네일」) |
| `<id>.plates.json` | 판 전수: 해시 키, 캐시 히트 여부, 실패 목록 |

종료 코드가 곧 판정이다. 게이트 하나라도 false면 1. 임계값은 `engine/qc_longform.py`에만 있고
워크플로·CI 코드는 그 값을 **읽기만** 한다 (`SIZE_BAND 70–95MB`, `MARGIN 96`, 대비 4.5/3.0,
`STATIC_MAX_S 3.0`, `MOVED_MIN`, `BG_DETAIL_MIN` — 값 diff 0).

## 자막 (`.srt`)

`engine/captions.py`가 `<id>.en.srt`를 쓴다. 새로 전사하지 않고, 이미 있는 나레이션 클럭을
한 단계 더 잘게 읽는 것뿐이다 — `audio_engine`의 edge-tts WordBoundary(단어 시각) +
`audio_engine.run`이 게이트를 통과시킨 자막 윈도(`sub: [a, b]`) + `episode_builder`의 라인 배치.
API 호출 0회, 비용 0원, 렌더 시간 증가 거의 없음(순수 JSON 계산).

* **큐 나누기**: 문장부호(마침표·콜론·물음표) → 쉼표 → 균형 분할 순. 큐 하나는 안전영역
  2줄(줄당 42자, 합 84자) 이내, 두 줄은 길이 균형을 맞춘다.
* **시각**: 큐 시작 = 그 큐 첫 단어의 onset − 60 ms(첫 큐는 게이트된 윈도의 lead), 큐 끝 =
  마지막 단어 끝 + 100 ms(마지막 큐는 게이트된 tail). **샷을 넘지 않는다** — 모든 큐는
  자기 컷 안에 클램프되고, 서로 겹치지 않는다(최소 40 ms 간격, 최소 0.9 s 길이).
* **텍스트**: 대본 라인 그대로. 숫자는 나레이터가 읽는 표기를 유지한다(`two hundred and
  sixty-nine dollars`) — 음성과 다른 표기를 넣지 않는다.
* **단어 클럭이 없거나 텍스트와 어긋나면**: 윈도 안에서 글자 가중치로 나누고 `source=estimated`로
  표시한다(측정값으로 위장하지 않는다). 실측 납품편은 22큐 전부 `measured`.
* **자동 업로드**: `tools/ci_yt_private_upload.py`가 `ci_out/<id>.<lang>.srt`를 찾아
  `captions.insert`로 붙인다 — 오늘 올린 영상, 또는 같은 제목으로 이미 있는 영상(재실행으로
  영상은 건너뛰었을 때). 이미 그 언어 트랙이 있으면 다시 붙이지 않는다.
* **권한**: `captions.insert`는 `youtube.force-ssl` 스코프가 필요하다. 현재 `YT_REFRESH_TOKEN`이
  `youtube.upload`+`youtube.readonly`만 가지면 403이 오고, 그 실패는 `upload_results.json`의
  `captions[]`와 `caption_errors[]`에 그대로 남는다(영상은 정상).
* **게이트 아님**: 자막은 QC 16/16 게이트에도 `longform.qa/1.0` 필드에도 들어가지 않는다.
  요약은 사이드카의 `notes[]`와 런 로그에 한 줄로 남는다.

```
cd longform && python -m engine.captions --plan build/<id>/plan.json --out ../ci_out/<id>.en.srt --print
```

## 썸네일 (`.thumbnail.png`)

스펙이 `data.thumbnail_style`을 들고 있으면 **그 도안을 그린다**: 영상 프레임이 아니라 주피사체 하나와
제목 한 덩어리로 된 1280×720 짜리 포스트다.

* **네 가지 구성**: `split_vs`(국기로 채운 두 나라 실루엣, `true_scale`이면 한 축척·한 바닥),
  `cliff_chart`(영상이 그리는 시계열 그대로의 굵은 하강선 + 마지막 값), `hero_icon`(냉각탑 대 풍력
  터빈, 꽉 찬 오일 대 빈 오일), `map_spotlight`(운하·국경만 형광으로 그은 해안 창).
* **한 장의 구성**: 주피사체 + 제목 한 덩어리. 워드마크·값 꼬리표(`85 FT`)·단위 캡션·축 라벨·`VS`
  배지·`TO SCALE` 판은 넣지 않는다 — 320×180 피드에서 24 px 라벨은 6 px 회색 얼룩이다.
* **제목**: 88 px(피드 22 px) 아래로 내려가지 않고, 한 크기로 조판하며, 배경에서 잰 대비가 4.5:1에
  못 미치는 줄은 잉크색으로 떨어진다. 잰 값(`text_contrast`)을 결과에 돌려준다.
* **입력은 잠긴 자산만**: 국기는 `data/flags/*.png`, 나라는 Natural Earth 50m(`data/geo`), 둘 다
  `assets.lock.json`의 sha256으로 고정 — 바뀐 파일은 조용히 대체되지 않고 오류다.

`thumbnail_style`이 없는 스펙은 예전 그대로다. 오프닝 컷의 한 프레임을 16:9로 잘라 1280×720으로
올리고 스펙의 `data.thumbnail_hook`(2~4단어)을 하단 밴드에 얹는다. 시점은 첫 컷의
`t0 + max(1.35 s, 컷 길이 × 0.55)` — 오프닝 템플릿이 eyebrow(0.30 s)·display(0.62 s)·sub(1.10 s)를
모두 올린 뒤고, 카메라는 이미 움직이는 중이다(페이드인 검은 화면 없음).

* **형식**: 기본 `.png`(무손실 — 유튜브 재압축 전에 한 번 덜 손상된다). 2 MB를 넘으면 같은 그림을
  `.jpg`로 저장해 그 경로를 돌려준다(유튜브 커스텀 썸네일 상한이 2 MB).
* **업로드**: `tools/ci_yt_private_upload.py`가 `ci_out/<id>.thumbnail.png|jpg`를 찾아, **이번 런이
  올린 영상에만** `thumbnails.set`으로 붙인다. 이미 채널에 있는 영상(같은 제목으로 건너뛴 재실행)의
  썸네일은 건드리지 않는다 — 오너가 스튜디오에서 고른 스틸일 수 있고, API로는 현재 썸네일이
  커스텀인지 자동 생성인지 알 수 없다.
* **권한**: 채널이 커스텀 썸네일을 못 쓰면 `thumbnails.set`이 403("doesn't have permissions to upload
  and set custom video thumbnails")을 돌려준다. 이때는 영상은 정상 업로드된 상태이므로
  `upload_results.json`의 `thumbnail_warnings[]`에 경고로만 남고 런은 초록(exit 0)이다. 스코프·기타
  오류로 403이 아닌 진짜 오류(500 등)는 `thumbnail_errors[]`로 남고 exit 1이다.
* **게이트 아님**: 썸네일은 QC 16/16 게이트에도 `longform.qa/1.0`의 `checks`에도 들어가지 않는다.
  사이드카의 `thumbnail` 필드와 런 로그에 한 줄로 남는다.

```
cd longform && python -m engine.thumbnail --mp4 ../ci_out/<id>.mp4 --plan build/<id>/plan.json --out ../ci_out/<id>.thumbnail.png
cd longform && python -m engine.thumbnail --plans episodes --out-dir ../ci_out/thumbs --sheet ../downloads/week.png --size 320
```

## 판(plate)은 이제 스펙에 선언한다

예전 스펙은 렌더 박스에만 있던 파일 5개(`cache/v2f/open_plate.jpg`, `cache/v3/globe_rank_me.png`,
`globe_chart_naf.png`, `globe_close.png`, `cache/v2f/globe_rank.png`)를 `file:`로 가리켰다.
클린 체크아웃에서는 그 장면이 아예 렌더되지 않았다. 이제:

```json
"background": {"mode": "globe", "lon": 45, "lat": 29, "r": 2520, "blur": 5,
               "grade": {"gain": 0.76, "gamma": 1.18, "sat": 0.68}}
"background": {"mode": "satellite", "center": [17.4, 30.6], "z": 8, "tone": {...}, "margin": 1.45}
"background": {"mode": "photo", "asset": "tripoli_aerial", "cx": 0.5, "cy": 0.6, "grade": "night"}
```

* **해시 키**: 판 캐시 이름은 `(kind, 정규화 파라미터, PLATE_ENGINE, 엔진 버전, 락 자산 다이제스트)`의
  SHA-256이다. 파라미터를 바꾸면 다른 파일이 된다 (`load_globe(key)`식 키 전용 캐시는 제거).
* **락**: 다운로드는 `longform/assets.lock.json`에 URL·SHA-256·라이선스·크레딧이 고정된 자산만.
  바이트가 락과 다르면 그 자리에서 실패한다. 검색이 사진을 고르는 경로는 판 파이프라인에서 없앴다.
* **조용한 폴백 없음**: `--warm`은 실패한 판 목록을 찍고 exit 2. `ci_run`은 렌더를 시작하지 않는다.
* **네트워크**: 모든 다운로드는 `engine/net.py` 하나를 지난다 — 4회 재시도·지수 백오프·타임아웃,
  404/4xx는 즉시 실패. 타일이 작다고(해상도 밖 빈 타일) 오류로 보지 않고, 이미지가 아니면 오류다.

## 오디오

`audio.mode` 기본은 `synth`다. edge-tts 같은 음성·속도면 문장별 실측 길이가 v3 납품과 같게 나온다
(90.00s · 컷 오차 0.0 ms로 확인). 음성 캐시는 `longform/build/cache/voices/`에 있고 Actions 캐시로
넘긴다. `reuse`는 명시 경로가 있을 때만, `silent`는 테스트·픽처 패스용.

## 빌드 디렉터리

`build/<spec id>/` — 한 에피소드가 다른 에피소드의 plan/mix/traces를 덮어쓰지 않는다.
세그먼트는 `.partial.mp4`로 쓰고 성공했을 때만 이름을 바꾼다. 중간에 죽은 런이 잘린 mp4를
"완료된 세그먼트"로 남기지 않는다.

## 워크플로

`docs/longform-rerender.yml.draft` (설치는 소유자 1클릭, 아래 참고):

* `workflow_dispatch`: `spec`, `upload`(기본 false), `version`, `force_plates`, `publish_at`(기본 `''`, 예약 게시)
* `pull_request`: `longform/**`, `tools/ci_*.py`, `ytupload/**`, `publish/**` 변경 시 1편 렌더+QC+시트+텔레그램
* 포크 PR은 plan 단계에서 제외, 업로드는 dispatch에서만, 시크릿은 publish 잡에만
* 판 캐시(`longform/cache/{plates,sat,roads,locked,stock}`)를 해시 키로 복원 — 같은 스펙 2회차는
  타일 호출 0건 (로컬 실측: 3.6s, 네트워크 호출 0)

### 설치 (소유자)

이 저장소에 쓰는 GitHub App 토큰에는 `workflows` 권한이 없어 `.github/workflows/`로의 푸시가
거부된다(PR #16과 같은 이유). 아래 한 줄이면 된다:

```
cp docs/longform-rerender.yml.draft .github/workflows/longform-rerender.yml
git add .github/workflows/longform-rerender.yml && git commit -m "ci: install longform-rerender workflow" && git push
```

설치 후 `tests/test_longform_rerender_workflow.py::test_installed_copy_matches_the_draft`가 두 사본의
일치를 계속 지킨다.

## 예약 게시 (`publish_at`)

업로드는 지금까지 **항상 private**였고, 공개는 오너가 스튜디오에서 손으로 했다. 롱폼은 이제 디스패치
입력 하나로 공개 시각을 예약할 수 있다 — 영상은 private 상태로 올라가고 유튜브가 그 시각에 스스로
공개한다(`status.publishAt`).

* **입력**: `workflow_dispatch`의 `publish_at` (기본 `''`). KST `"2026-12-06 10:00"` 또는 오프셋이
  있는 ISO-8601(`2026-12-06T10:00:00+09:00`, `2026-12-06T01:00:00Z`). 비어 있으면 예전과 **똑같다**:
  `privacyStatus="private"`, `publishAt` 없음(요청 본문 필드 하나도 달라지지 않는다).
* **전달**: 워크플로가 입력을 `env: PUBLISH_AT`로 넘기고 `tools/ci_yt_private_upload.py`가 환경변수로
  읽는다. 셸 명령줄에 문자열을 붙이지 않는다(따옴표·공백·`$(...)`가 셸에 닿지 않게).
* **KST → UTC**: `publishAt`은 항상 `YYYY-MM-DDTHH:MM:SSZ`(UTC). 변환은 `ytupload.core.parse_publish_at`
  하나만 쓴다(오프셋 없는 값은 KST로 읽는다).
* **차단(업로드 0건)**: 아래 경우는 네트워크에 닿기 전에 오류로 끝난다 — 영상은 올라가지 않는다.
  * 과거 시각, 또는 **지금 + 15분 이내** (`MIN_PUBLISH_LEAD_MINUTES`). 15분은 경계값으로 허용.
  * ISO로 읽히지 않는 문자열.
  * **롱폼이 아닌 런**: 9:16 쇼츠는 하드 규칙대로 예약하지 않는다(`meta.format == longform` 또는
    `RUN_FORMAT=longform`일 때만 허용).
* **이미 채널에 있는 영상**(같은 제목으로 재실행): 업로드도, `videos.update`도 하지 않는다 — 그 영상의
  예약 시각은 **바뀌지 않는다**. 결과에 `its release schedule was NOT changed`로 남는다.
* **기록**: `upload_results.json`에 `publish_at: {utc, kst}`, 영상 state는
  `uploaded PRIVATE, scheduled 2026-12-06 10:00 KST`. 텔레그램은 그 시각을 그대로 한 줄로 보여준다
  (`next: it publishes itself at ...`).

```
gh workflow run longform-rerender -f spec=episodes/libya_vs_philippines.json \
  -F upload=true -f publish_at="2026-12-06 10:00"
python3 tools/ci_yt_private_upload.py --dir ci_out --publish-at "2026-12-06 10:00" --dry-run
```

> `publish_at`을 실제로 쓰려면 워크플로에 입력이 있어야 한다 — 위 「설치」대로
> `docs/longform-rerender.yml.draft`를 한 번 복사해야 반영된다(툴·테스트는 이미 들어가 있으므로,
> 워크플로를 아직 안 복사했다면 dispatch 화면에 이 입력이 보이지 않는다).

## 아직 확인하지 못한 것

* **실제 Actions 런**: 워크플로 파일을 이 PR에서 설치할 수 없어(권한) GitHub 러너에서의 첫 런은
  설치 후에 나온다. 로컬에서는 같은 순서(plates → audio → render → QC → sheet)로 90.00s ·
  73.8MB · 16/16 게이트 통과까지 확인했다.
* **판 파라미터의 픽셀 동일성**: 옛 판은 파라미터가 기록되지 않은 채 만들어졌다. 새 판은 같은
  지역·같은 톤(p50/p90 휘도 차 ≤ 2)으로 맞췄지만 픽셀 단위 동일은 아니다(비교 시트:
  `plate_before_after.jpg`, PR 본문 첨부). 사진 판은 옛 파일과 동일(MAD 0.2).
* **텔레그램 실발송**: 로컬에는 시크릿이 없어 메시지 문구만 검증했다(nfmt/롱폼 라벨 분기 테스트).
