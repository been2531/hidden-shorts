# episodes — 롱폼 에피소드 스펙

에피소드 하나 = JSON 파일 하나. 엔진(`engine/`)은 국가도 수치도 모르고, 이 스펙만 읽는다.

```
episodes/libya_vs_philippines.json              v3 기준편 (90 s · 9컷 · 7종 템플릿)
episodes/hidden_systems_france_germany_90s.json   주 1일차 — 우라늄 vs 날씨
episodes/hidden_systems_ireland_greece_90s.json   주 2일차 — 같은 위기, 다른 장부
episodes/hidden_systems_japan_korea_90s.json      주 3일차 — 추월한 해에 사라지기 시작
episodes/hidden_systems_netherlands_nigeria_90s.json  주 4일차 — 22배 작은 나라의 농업
episodes/hidden_systems_norway_venezuela_90s.json 주 5일차 — 같은 기름, 다른 규칙
episodes/hidden_systems_panama_egypt_90s.json     주 6일차 — 두 운하, 한쪽만 비를 기다린다
episodes/hidden_systems_singapore_malaysia_90s.json  주 7일차 — 쫓겨난 섬
```

## 실행

```bash
cd work/geo_data_card/v3/split/longform
python -m engine.episode_builder --spec episodes/libya_vs_philippines.json --stage all \
    --deliver /workspace/downloads/hidden_systems_polymatter_v3_90s.mp4 \
    --strip   /workspace/downloads/hidden_systems_polymatter_v3_90s_strip.jpg \
    --proof   /workspace/downloads/polymatter_v3_modules_proof.png
```

| stage | 하는 일 |
|---|---|
| `plan` | 스펙 검증 → 측정된 테이크에 컷을 얹어 `build/v3/plan.json` |
| `audio` | `reuse`(기존 90 s 믹스 복사) / `synth`(edge-tts 합성 → 오디오 엔진) / `silent`(테스트) |
| `frames` | 컷별 대표 스틸 1장 + 콘택트 시트 `build/v3/frames_sheet.jpg` |
| `render` | 12 s 세그먼트로 렌더 후 스트림 복사 결합, 믹스와 mux (`+faststart`) |
| `qc` | 게이트 전수 + 0.5 s 스트립 + 대표 컷 + 개선 전/후 시트 |

## 스펙 계약

| 키 | 필수 | 내용 |
|---|---|---|
| `id`, `title` | ○ | 산출물 이름, 문서용 제목 |
| `duration` | ○ | 목표 길이(초). 내레이션이 이보다 길면 `plan` 단계에서 거부된다 |
| `fps` | ○ | 30 |
| `timing` | ○ | `pre` 1.2 · `lead` 0.10 · `breath` 0.55 · `chapter` 0.78 · `takes` (측정된 테이크 JSON) |
| `audio` | | `{mode: reuse, path: build/v2_mix.wav}` 또는 `{mode: synth, voice: …}` |
| `encoder` | | `crf` 19 · `maxrate` 8M · `bufsize` 16M · `preset` medium · `keyint` 60 · `audio_bitrate` 192k |
| `style` | | `grain: {sigma: 1.9, tiles: 8}`, `fades: {in: 1.0, out: 0.9}` |
| `data` | | 수치 출처·연도(문서용, 렌더에는 params가 이미 숫자를 들고 있다) + `thumbnail_hook`: 썸네일 훅(**`thumbnail_style`이 없을 때만** 쓰는 폴백) + `thumbnail_style`: 썸네일 도안(아래) |
| `notes` | | 이 에피소드에서 지킨 개선 항목 |
| `scenes` | ○ | 컷 목록(아래) |

### thumbnail_style (선택, `engine/thumbnail.py`)

썸네일은 영상 프레임이 아니라 **스펙만으로 그리는 1280×720 도안**이다. 주피사체는 국기
(`data/flags`, 잠금)와 나라 실루엣(Natural Earth 50m, `data/geo`, 잠금), 숫자는 영상이 이미 그리는
시계열에서 가져오므로 새 에피소드는 이 블록만 쓰면 100% 무인으로 생성된다.

```json
"thumbnail_style": {
  "layout": "hero_icon",          // split_vs | cliff_chart | hero_icon | map_spotlight
  "ground": "night",              // paper | night (안 쓰면 구성별 기본값)
  "accent": "#FFC53D",            // 한 장에 하나
  "lines": ["URANIUM", {"t": "VS WEATHER.", "c": "accent2"}],  // 최대 2줄, 한 덩어리로 조판
  "accent_line": 1                // (문자열만 쓸 때) 강조할 줄 — 4.5:1 미달이면 잉크색으로
}
```

| layout | 키 | 그림 |
|---|---|---|
| `split_vs` | `sides: [{code, flag, keep_min?, hard_min?, flag_fit?}]`, `boxes`, `true_scale`, `main_box`, `small_box` | 국기로 채운 두 나라 실루엣. `true_scale`이면 한 축척·한 바닥에 세워 크기 차이가 곧 주장 |
| `cliff_chart` | `series: [name]`, `series_scene?`, `series_match?`, `years`, `vmax`, `end_value`, `value_size`, `width` | 영상이 그리는 시계열 그대로의 굵은 하강선 + 마지막 값 (축·눈금 없음) |
| `hero_icon` | `hero: reactor_vs_turbine\|oil_split`, `stat_left`, `stat_right`, `baseline` | 한쪽에 하나씩 주피사체(냉각탑 대 풍력 터빈, 꽉 찬 오일 대 빈 오일) + 값 하나 |
| `map_spotlight` | `panels: [{window, codes, route?, markers?, label?}]`, `sea`, `land`, `other_land`, `stat` | 해안 창과 운하·국경만 형광으로 그은 지도. 2패널이면 나란히 |

한 장에 들어가는 것은 **① 주피사체 + ② 제목 한 덩어리**뿐이다. 워드마크·값 꼬리표·단위 캡션·
축 라벨·축 범례·`VS` 배지·`TO SCALE` 판은 넣지 않는다. 제목은 88 px(피드 22 px) 아래로 내려가지
않고, 글자 대비는 실제 배경에서 측정해 결과(`text_contrast`)로 돌려준다.

### scene

```json
{"scene": "rain", "template": "satellite_metric_card",
 "lines": ["v5", "v6"],
 "cues": {"planet": "v6"},
 "params": { ... }}
```

* `scene` — 컷 ID(플랜·트레이스에서 쓰는 이름). 에피소드 안에서 유일.
* `template` — 아래 7종 중 하나.
* `lines` — 이 컷이 들고 있는 내레이션. 순서대로 `breath`/`chapter` 간격으로 배치된다.
* `cues` — `{큐이름: line_id}`: 그 문장이 시작하는 절대 시각이 `story.cues[scene][큐이름]`에 들어간다. 템플릿은 `cue()`/`ct()`로 그 시점에 맞춰 요소를 켠다.
* `params` — 템플릿이 읽는 값. 템플릿별 키는 `engine/scene_templates.py`의 각 클래스 docstring/코드 참조.

### 7종 템플릿과 params 요지

| template | 배경 | 핵심 params |
|---|---|---|
| `opening_footage` | 실사 클립(`mode: clip`, Wikimedia) **또는** 사진(`mode: photo`, `file`) | `camera`, `eyebrow`, `display`, `sub`, `credit`, `scrim` |
| `globe_ranking` | 지구본(`mode: globe`, `file`) | `title`, `rows[{name,value}]`, `highlight`, `note`, `bracket{a,b,t0,dur,label}`, `source` |
| `satellite_city` | Esri 위성(`mode: satellite`, `name/center/z/angle/tone`) | `variant`, `roads{bbox,classes,t0,dur}`, `pins[{lon,lat,role}]`, `pin_t0`, `pin_stagger`, `callout`, `labels`, `heads`, `display`, `count` |
| `satellite_metric_card` | 위성/지형 (**단색 금지**) | `rows[{label,value,frac,color,y}]`, `badge{value,count,note}`, `veil{n,len,speed,alpha}` |
| `globe_dual_chart` | 지구본 | `panels[{cue,box,ticks,vmax,fmt,title,series,labels,notes,markers,walker}]` |
| `fullbleed_timeseries` | 잉크 필드 + 지구 텍스처(`ground.file`, `ground_blend`) | `box`, `ticks`, `series`, `legend`, `unit`, `footer`, `source` |
| `closing_statement` | 흐린 지구본 | `beats[{cue,lines,rule}]`, `footer` |

### 좌표·색

* 색: 이름(`"gold"`, `"orange"`, `"white"`, `"sub"`) 또는 `[r,g,b]`.
* 위치: 화면 px(1920×1080), 좌상단 기준. 텍스트 여백 96 px을 넘으면 QC가 반려한다.

## 새 에피소드 추가 절차

1. 테이크를 먼저 측정한다(`engine.audio`의 `synth` 경로, 또는 기존 `lf_audio.py measure`).
2. `duration = engine.episode_builder.estimate_duration(spec)`로 길이를 확정한다(내레이션 + 호흡).
3. `--stage plan` → `--stage frames`로 7종 조립이 되는지 눈으로 확인.
4. `--stage all`로 렌더 → `build/v3/qc.json`이 `ALL GATES PASS`인지 확인.

## 이번 기준편의 소스 메모

* 1인당 GDP·석유지대: World Bank WDI (`NY.GDP.PCAP.CD`, `NY.GDP.PETR.RT.ZS`), 2024년 랭킹.
* 위성: Esri `World_Imagery` (OpenStreetMap 간선도로), 지구본: Esri z6 모자이크 오소그래픽.
* 오프닝 사진: Wikimedia Commons `Moomkenb3` CC BY-SA 4.0.
* **무료 스톡 동영상 경로는 구현·검증됨** (`engine.stock_media.Clip` — Wikimedia `.webm/.ogv`를 한 번 디코드해 프레임으로 읽는다). 다만 Commons에서 트리폴리 상공 항공 영상을 찾지 못해(검색 결과는 레바논 트리폴리 시위, 미 해군 함정 등) 이 에피소드는 사진 + 카메라 무브로 열고, 그 사실을 `notes`에 남겼다. 스펙에 `background.mode="clip"`을 주면 같은 템플릿이 영상을 먼저 쓴다.
