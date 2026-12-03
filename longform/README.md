# longform — `@HiddenSystemsX` 16:9 롱폼 엔진 (벤치마크 그램마 · 90초 프로 파일럿)

`Money on the Map` · `Vox Atlas` · `PolyMatter` 프레임을 픽셀 단위로 해부한 스펙
(`downloads/longform_reference_spec.md`)
이 파일은 **`hidden-shorts` 저장소로 옮긴 판**이다. 아래 원 설계 기록은 그대로 두고, 옮길 때
달라진 것만 여기 적는다.

## CI에서 한 번에 (2026-12-03)

```
cd longform
python -m engine.plates --spec episodes/libya_vs_philippines.json --warm
python -m engine.ci_run   --spec episodes/libya_vs_philippines.json --out ../ci_out
```

판(plate) 생성/캐시 → 오디오(edge-tts) → 렌더 → 게이트 → 16:9 컷 시트까지, 종료 코드가 판정이다.
판은 스펙에 선언하고(해시 키·`assets.lock.json`), 박스 경로는 코드에서 사라졌다. 자세한 것은
[`docs/longform-ci.md`](../docs/longform-ci.md), 워크플로 초안은
[`docs/longform-rerender.yml.draft`](../docs/longform-rerender.yml.draft).

실측 (2026-12-03, 이 저장소 클린 트리 + 타일 캐시):
`90.00 s · 73.8 MB · -14.0 LUFS · 16/16 게이트 통과 · 판 9/9 캐시 히트(2회차 네트워크 0건)`.

## 이 저장소로의 이식 (2026-12-02)

`work/geo_data_card/v3/split/longform/`에서 **v3 공용 엔진과 그 직접 의존 모듈만** 옮겼다.
그린 결과물(MP4·WAV·캐시 이미지)과 v2 하드코딩 모듈(`v2_scenes.py`·`lf_scenes.py`·`lf_art.py` 등)은
가져오지 않았다.

```
engine/                        9모듈: 씬 7종 템플릿 · 모션 레이어 · 활자 · 스톡 미디어 · 렌더 · 오디오 ·
                               QC 게이트 · 프루프 · 범용 episode_builder
episodes/libya_vs_philippines.json   기준편 스펙 (90 s · 9컷 · 7종 템플릿)
episodes/README.md             스펙 계약 (필드·씬·params)
data/takes.json                그 편이 잘린 실측 나레이션 테이크 (스펙 `timing.takes`)
lf_tokens.py lf_globe.py lf_sat.py lf_pro.py stock_media.py   엔진이 직접 import 하는 모듈
editorial/tokens.py            스타일 레이어 (`lf_tokens`가 import)
fonts/                         Inter 400–800 (OFL, `fonts/README.md`) — 활자 굽기에 필요
audio_engine.py                `audio.mode=synth` 경로 (edge-tts · bed/sfx 믹스)
tests/test_engine.py           16 테스트
build/                         산출물 자리 (내용은 git 미추적, `build/.gitignore`)
```

### 고친 경로는 다섯 곳뿐

| 파일 | 원본 | 이 저장소 |
|---|---|---|
| `lf_tokens.py` | `ED = HERE.parent / "editorial"` | `ED = HERE / "editorial"` |
| `editorial/tokens.py` | `GEO = HERE.parents[2]` → `work/geo_data_card/v2/fonts` | `GEO = HERE.parent` → `longform/fonts` |
| `episodes/libya_vs_philippines.json` | `"takes": "build/takes.json"` | `"takes": "data/takes.json"` |
| `engine/proof.py` | `/workspace/work/geo_data_card/.../longform/build/v3/...` 세 곳 하드코딩 | `HERE/build/v3/...`; 내려받기 폴더는 `LONGFORM_DOWNLOADS` env (기본 `/workspace/downloads`) |
| `engine/qc_longform.py` | `cut_stills`가 `/workspace/downloads`로 고정 | `LONGFORM_DOWNLOADS` env, 없으면 `build/v3/cuts` |

위 표에 없는 소스는 바이트 그대로다. `audio.mode=synth`는 이 박스의 `venv-supertonic`을 쓰므로
다른 곳에서는 `SUPERTONIC_PY`로 인터피터를 지정한다(`audio_engine.py`).

이식하며 고친 결함 하나: `engine/proof.py`의 `baseline()`이 없어진 `QC.STATIC_DIFF`를 참조해
크래시했다(이전 proof 시트는 캐시로만 돌았다). 이제 두 영화를 `bg_gate`·`motion_delta`로
**같은 정의**로 재고, 캐시에 `method`를 적어 옛 정의의 값이 재사용되지 않게 했다.

### assets — git에 없다

레퍼런스 편의 판(plate)과 위성 타일은 소스가 아니라 **빌드 캐시**다. 이 저장소는 `cache/`와
`*.png`·`*.jpg`를 추적하지 않는다(`.gitignore`). 렌더 박스에서 다시 만든다.

| 캐시 | 무엇 | 어떻게 채우나 |
|---|---|---|
| `cache/sat/` | Esri World Imagery 타일 (`lf_sat._tile`) | 첫 빌드 때 자동으로 받는다 (네트워크 필요) |
| `cache/stock/bluemarble_equirect.jpg` | NASA Blue Marble 등장 텍스처 (`lf_globe.TEX`) | 직접 넣는다 — 자동 다운로드 없음 |
| `cache/v3/` `cache/v2f/` | 스펙이 `file`로 지목하는 판(오프닝 사진·지구본 판) | 그 판을 만들었던 렌더 박스에서 가져온다 |

판이 없으면 두 갈래로 갈린다. `file`을 지목한 배경은 그 프레임에서 실패하고,
`fullbleed_timeseries`처럼 대체 필드를 가진 씬은 `ground plate unavailable`을 찍고 잉크 필드로
내려간다. 테스트는 이 구분을 지킨다 — **필름 전체를 조립하는 테스트 1개만** 판이 없으면 skip하고
나머지 15개는 자산 없이 돈다(아래 `pytest`).

### 실행 (여기서는 `longform/` 안에서)

```
cd longform
python -m pip install -r requirements.txt
python -m engine.episode_builder --spec episodes/libya_vs_philippines.json --stage plan
python -m pytest -q tests
```

`--stage plan`은 자산 없이 돈다 — 90.00 s · 9컷 · 큐(rent/gdp/war/line/end/sum/state/turn)가
나오면 타임라인은 맞다. 자산 없이 그림까지 확인하려면 필드 배경 씬 하나를 직접 부르면 된다.

```
python -c "import json,sys; sys.path.insert(0,'.'); from engine import scene_templates as ST; \
plan=json.load(open('build/v3/plan.json')); sc=[s for s in ST.build_scenes(plan) \
if s.template=='fullbleed_timeseries'][0]; sc.prepare(); sc.frame(2.0, sc.t1-sc.t0, []).save('build/v3/still.png')"
```

---

## 원 설계 기록

1차 파일럿(B안, 종이 그라운드)은 `lf_scenes_b.py`로 보존했고, 기본 엔진은 이제 프로 그램마다.

## v3 — 공용 엔진 (`engine/`) · 기준편 `hidden_systems_polymatter_v3_90s`

v2의 `v2_scenes.py`(43 KB, 리비아/필리핀 1편 하드코딩)를 **스펙 1개로 조립되는 공용
엔진**으로 옮기고, PolyMatter 레퍼런스 대조에서 나온 5대 개선점을 반영한 판.

```
episodes/libya_vs_philippines.json     에피소드 스펙 (90 s · 9컷 · 7종 템플릿)
engine/scene_templates.py              7종 재사용 씬 (opening_footage · globe_ranking · satellite_city ·
                                       satellite_metric_card · globe_dual_chart · fullbleed_timeseries ·
                                       closing_statement)
engine/motion_layers.py                카메라 크롭·투영 / RoadLayer(진행 드로잉) / 핀 순차 팝인 / 카운트업 /
                                       스크림·백플레이트
engine/typography.py                   v2_type 승격(활자 1회 굽기·지면 실측) + track id 기록
engine/stock_media.py                  기존 사진 모듈 확장: Wikimedia 무료 동영상(.webm/.ogv) Clip 디코드
engine/render.py                       ffmpeg 파이프·세그먼트 결합·CRF/맥스레이트·faststart
engine/audio.py                        reuse / synth(edge-tts) / silent
engine/qc_longform.py                  v2 게이트 + bg_detail(단색 배경 차단) + motion_delta(정지 구간) + size 밴드
engine/proof.py                        개선 전/후 실측 시트
engine/episode_builder.py              python -m engine.episode_builder --spec … --stage all
v2_type.py                             호환 심(shim) — v2 렌더·v2_proof는 그대로 동작
```

| 산출물 | 내용 |
|---|---|
| `downloads/hidden_systems_polymatter_v3_90s.mp4` | 1920×1080 · 30 fps · h264 High + AAC 192k · **90.00 s** · **75.0 MB** (6.7 Mbps) |
| `downloads/hidden_systems_polymatter_v3_90s_strip.jpg` | 0.5 초 밀집 스트립 180 프레임 (12×15) |
| `downloads/polymatter_v3_modules_proof.png` | 개선 전(v2 납품 MP4) / 후(v3) 실측 시트 |
| `downloads/hidden_systems_v3_cut_01…09_*.png` | v3 MP4에서 직접 뽑은 9컷 |
| `build/v3/qc.json` | 게이트 전수 결과 (ALL GATES PASS) |
| `build/v3/plan.json` | 9컷 타임라인 + 큐(rent/gdp/war/line/end/sum/state/turn) |

### 5대 개선점 → 구현 → 실측

| # | 개선점 | 구현 | 실측 (v2 → v3) |
|---|---|---|---|
| 1 | 단색 빈 배경 컷 제거 | 잉크 필드를 쓰던 `rain`·`close`를 위성/지구본 배경으로 교체, 시계열은 지구 텍스처 블렌드 | `bg_detail` p20 최악 컷 **0.44 → 2.74**, 단색 프레임 **214 → 0** |
| 2 | 정적 컷 → 동적 모션 | `RoadLayer`(539개 OSM way를 완료시각 맵으로 1회 굽고 프레임마다 마스크) · 핀 순차 팝인(링 포함) · 숫자 카운트업(배수·랭킹·7,641) · 차트 walker/연도 커서 · 오프닝 카메라 무브 | 최장 정지 **15.40 s → 2.00 s**, 텍스트 스냅 0 |
| 3 | 클로징 호흡 | 성우 3비트(v13/v14/v15)에 맞춘 3개 비트, 각 3.4–3.7 s, 지구 배경 위 상승·페이드 | 한 카드 6.5 s → 비트 3개 (2.6–3.7 s) |
| 4 | 43 KB 하드코딩 해체 | `engine/` 7모듈 + `episodes/*.json`; 더미 스펙으로 7종 조립 pytest 검증 | `pytest 16 passed` (원 트리, 자산 포함) · 이 저장소 클린 체크아웃 `14 passed · 2 skipped` |
| 5 | 인코딩 | CRF 19 + maxrate 8M + bufsize 16M + `+faststart`, grain σ1.9 | **164 MB → 75.0 MB** |

> **2026-12-02 재측정 (이 저장소 이식 후).** 두 영화를 같은 게이트(`engine.qc_longform`)로 다시 재면
> v2 단색 배경 **174프레임(전체 구간) / 158프레임(같은 컷 목록)** · 최장 정지 **9.50 s @54.6s**,
> v3 **0프레임 · 2.00 s @39.9s** · 164.1 MB → 75.0 MB. 위 표의 214프레임·15.40 s는 이전 v2 렌더를
> proof 시트의 blur-diff 정의로 잰 값이라 현재 v2 파일로는 재현되지 않는다(용량은 164.1 MB로 일치).
> 납품 v3 파일의 게이트 전수는 재실행에서 그대로 통과했다(`engine.proof` 재측정 시트, `build/v3/qc.json`).

### 게이트 (납품 파일 기준, ALL GATES PASS)

| 검사 | 기준 | v3 |
|---|---|---|
| file | 1920×1080 · 30 fps · 90.00 s · h264+aac | 90.00 s · 48 kHz stereo |
| size | 70–95 MB | **75.0 MB · 6.7 Mbps** |
| loudness / peak / LRA | −14 LUFS ±1 · ≤ −1.0 dBTP · ≤ 10 | −14.00 · −2.20 · 2.9 |
| safe / slots | 96 px 여백 · 겹침 0 | 32,830 박스 · 0 |
| contrast | 활자 ≥ 4.5 / 수치 ≥ 3.0 (글리프 아래 실측) | 0 low · 최소 4.66 |
| bright | p90 ≥ 120 지면에서도 ≥ 4.5 | 0 low |
| text motion | 한 프레임 스냅 > 32 px 없음 | 529 트랙 · 0 · 최대 2.0 px |
| bg_detail | 컷별 p20 ≥ 2.0 | 최악 2.74 · 중앙 4.72 · 단색 0 |
| motion_delta | 3.0 s 넘는 정지 구간 없음 (픽셀 0.25 %/0.1 s 미만) | 최장 2.00 s |
| void | 가장자리 균일 검은 여백 없음 | 0 % |

### 재현

```
python -m engine.episode_builder --spec episodes/libya_vs_philippines.json --stage plan
python -m engine.episode_builder --spec episodes/libya_vs_philippines.json --stage render \
    --deliver /workspace/downloads/hidden_systems_polymatter_v3_90s.mp4
python -m engine.qc_longform --mp4 /workspace/downloads/hidden_systems_polymatter_v3_90s.mp4 \
    --plan build/v3/plan.json --traces build/v3/film_seg/traces_all.json \
    --strip /workspace/downloads/hidden_systems_polymatter_v3_90s_strip.jpg \
    --proof /workspace/downloads/polymatter_v3_modules_proof.png --report build/v3/qc.json
python -m pytest -q tests/
```

2코어에서 90 s ≈ 15 분(145–400 ms/frame; 차트·클로징이 무겁다).

| 산출물 | 내용 |
|---|---|
| `downloads/hidden_systems_longform_pro_90s.mp4` | 1920×1080 · 30 fps · h264 High + AAC 256k · **87.50 s** · 94 MB |
| `downloads/hidden_systems_longform_pro_90s_strip.jpg` | 0.5 초 밀집 검수 스트립 (175 프레임) |
| `downloads/hidden_systems_pro_cut_01…13_*.png` | 납품 MP4에서 직접 뽑은 대표 컷 13장 |
| `build/lf_qc.json` | 게이트 전수 결과 (아래 §5) |
| `build/lf_audio_report.json` | 오디오 엔진 12종 · **-14.04 LUFS / -2.39 dBTP / LRA 3.1** |

## 1. 이식한 스펙 (스펙 문서 §3 → 모듈)

| 스펙 | 구현 | 값 |
|---|---|---|
| **4겹 바탕 필드** | `lf_art.field()` | `#080F17` + 384 px 그리드(+7.5 휘도) + 중심 방사 라이트(반경 950, +26) + 비네트(−22 %) + 그레인 σ1.8 (8장 순환) |
| **강조 1색 · 블룸** | `lf_tokens.PRO`, `lf_art.bloom_sprite()` | 골드 `#F8C000` 1색. 골드 형상 뒤 `GaussianBlur(64) × 0.38`. 비교국은 무채색 `#9DA1AC`/`#687080` |
| **3단+ 타입** | `lf_tokens.TYPE3`, `lf_type.sprite(family=)` | 148 세리프(장소) · 84/132 수치 · 27 라벨(자간 0.14) · 15 출처(자간 0.16) — 한 화면에 3단 이상 동시 |
| **지도 기준 레이어** | `lf_maps.MapPlate` | Esri `World_Shaded_Relief` 실제 힐셰이드(하이패스 σ9) + 국가 폴리곤 마스크 + 이웃국. 크림 = 주제국, 적색 bath = 주변 권역, 바다 `#0F0F11` |
| **오프닝 다이브** | `lf_city.CityPlate` | 2x 판(3840×2160) 3D 도시 + 골드 랜드마크 + 리더 카드 + 148 세리프 도시명 + OSM 크레딧 |
| **데이터 리빌** | `lf_scenes.S1/S4c` | 골드 바 리빌 + 국기 + 값 + 42×/15.6×/1.6× |
| **메커니즘** | `lf_scenes.S4a` | 픽토그램(사람·원유 드럼) + 왕복 화살표 + `RENT` + 골드 캡션 |
| **시계열** | `lf_scenes.S5` | PolyMatter 풀블리드 적색 + 글로우 라인 실시간 드로잉 + 연도 카운터 |

## 2. 10개 씬 (87.50 s)

| # | 씬 | 시간 | 화면 | 그램마 |
|---|---|---|---|---|
| S1a | DIVE | 0.0–2.72 | 트리폴리 3D 시티, 골드 랜드마크, `CENTRAL BANK OF LIBYA` 카드, 148 세리프 `Tripoli`, 84 `$6,569` | MOTM 오프닝 |
| S1b | 1960 | 2.72–6.15 | 두 국가 같은 높이 바 + 골드 브래킷 `SAME MONEY` | MOTM 리빌 |
| S1c | 2024 | 6.15–12.4 | `$6,569` 골드 vs `$3,985` 회색 + 차이 화살표 `1.6×` | MOTM 리빌 |
| S2a | SAHARA | 12.4–22.8 | 힐셰이드 위 사하라 적색 bath + 리비아 크림, 걸프 오브 시드라로 3.6 s 이징 줌, 3 도시 핀 | Vox Atlas |
| S2b | ISLANDS | 22.8–29.5 | 군도 7,641, 크림 섬 + 붉은 열선, z 1.28→1.0 풀백 | Vox Atlas |
| S3 | RAIN | 29.5–40.1 | 56 mm 골드 스텁 vs 2,348 mm 회색 게이지 + **42개 골드 도트**(배수 1개당 1점) + `42×` | MOTM 데이터 |
| S4a | RENT | 40.1–44.7 | THE STATE ⇄ THE OIL, `RENT` 왕복 화살표, 골드 캡션 | MOTM 다이어그램 |
| S4b | PIPELINE | 44.7–48.9 | 어두운 힐셰이드 위 골드 파이프라인(젤텐→마르사 엘 브레가), 흐르는 도트, 카드 2장, 세리프 `Sirte` | Vox + MOTM |
| S4c | BARS | 48.9–57.0 | `$269 → $11,960 → $6,569` 골드 리빌 + `15.6×` | MOTM 리빌 |
| S4d | BOARD | 57.0–62.3 | 3년 3카드 + 국기 + 체크 + 스탬프(`NO OIL`/`AT WAR`) + 골드 리본(`THE PEAK`) | MOTM 스코어보드 |
| S5 | SERIES | 62.3–77.9 | 적색 풀블리드, 두 선 실시간 드로잉, 1980 링·2011 괘선, 132 연도 카운터 | PolyMatter |
| S6a | SPLIT | 77.9–84.6 | 좌 리비아 / 우 필리핀 지도 분할, `$6,569` vs `$3,985`, `1.6×` | Vox 이중 |
| S6b | QUOTE | 84.6–87.5 | 148 세리프 `Same start.` (크림) / `Different ground.` (골드) | MOTM 엔드카드 |

## 3. 모듈

```
lf_tokens.py   PRO(잉크 14색)·FIELD(4겹)·TYPE3(5단)·SLOT·CAM·BLOOM — 모든 색·크기·슬롯의 단일 출처
lf_type.py     스프라이트 타입(sans/serif 2패밀리) · Pen(1x 화면 / 2x 판 / 화면투영) · wipe
lf_art.py      field()/field_rgb() 4겹 바탕 · bloom · Ink(카드·리더·오픈링·픽토그램·체크·스탬프·리본) · flag · glow_line · scrim
lf_city.py     CityPlate — 2x 3D 도시 판(그림자·헤이즈·골드 랜드마크·카드), 디스크 캐시
lf_maps.py     MapPlate — 힐셰이드 모자이크 → 판 크롭 → 크림/적색 채색 → lon/lat→page 투영. 프리셋 lby/phl/gulfdark
vox_relief.py  Esri 타일 수집·모자이크·메르카토르 투영 (캐시 build/maps, cache/relief)
lf_scenes.py   10개 씬. pic(t)=그림 / type(t)=활자 분리, draw=화면공간 절차 드로잉
lf_scenes_b.py 1차 파일럿(B안 종이) — 비교·회귀용 보존
lf_render.py   판 warp(cv2) + 2x 오버레이 + 필드 후처리 + 씬 draw + 활자 → ffmpeg 파이프 (+traces)
lf_audio.py    edge-tts 2패스 측정 → 컷 타임 → audio_engine.run() (B안과 동일, 변경 없음)
lf_qc.py       게이트: page 4 + base_layers + 프레임 3 + 팔레트 2 + 모션 + 스트립
lf_measure.py  contrast_p99_median / bg_texture_std / edge_density (레퍼런스 해부와 같은 코드)
bin/ffprobe    ffprobe 없는 박스용 shim(ffmpeg -i 파싱) — 공용 스트립 게이트가 쓰는 3개 필드만 응답
```

**설계 원칙** — 바탕 3겹(그리드·글로우·비네트)과 그레인은 **화면 고정**, 그림(판)만 카메라로 움직인다.
지도가 줌해도 대기는 끌려가지 않고, 판은 평평한 바탕을 스스로 갖는다(`field="atmos"`).
활자는 최종 해상도에서 그리므로 이름이 절대 리샘플되지 않는다.

## 4. 재현

```
python3 lf_maps.py                  # 지도 판 3종 빌드/캐시 (lby · phl · gulfdark)
python3 lf_city.py                  # 도시 판 빌드/캐시
python3 lf_audio.py measure|plan|build   # 목소리·컷 타임·믹스 (B안 그대로, 이미 빌드됨)
python3 lf_render.py --out build/seg1.mp4 --mix none --from 0  --to 22 --traces build/tr1.json
python3 lf_render.py --out build/seg2.mp4 --mix none --from 22 --to 45 --traces build/tr2.json
python3 lf_render.py --out build/seg3.mp4 --mix none --from 45 --to 67 --traces build/tr3.json
python3 lf_render.py --out build/seg4.mp4 --mix none --from 67 --to 88 --traces build/tr4.json
# concat(-c copy) → build/pro_silent.mp4 → +build/lf_mix.wav (-c:v copy -c:a aac 256k)
python3 lf_qc.py                    # 게이트 + 스트립(FLIPCUT_FFMPEG/FFPROBE 자동 주입)
```

2코어에서 87.5 초 = **약 11분**(159–336 ms/frame, 씬별 편차: 지도 159 · 적색 차트 336).
세그먼트로 나눠 렌더하는 이유는 셸 실행 제한이며 concat은 같은 인코딩 파라미터라 무손실.

## 5. 게이트 (`python3 lf_qc.py`, 납품 파일 기준 · ALL GATES PASS)

| 검사 | 기준 | 결과 |
|---|---|---|
| safe | 모든 글자 박스가 여백 96 안 | 0 outside |
| slots | 글자 박스 겹침 | 0 px² |
| contrast | 활자 ≥ 4.5:1, 수치 ≥ 3.0:1 (박스가 자기 배경을 선언하면 그 배경 기준) | 0 low |
| figures | 화면의 모든 문자열이 `lf_data`에 존재 | 0 unknown |
| base_layers | 프레임마다 기준 레이어 ≥ 2 | min 2 |
| **contrast_p99_median** | **≥ 3.0** (스펙 §1의 실측 지표) | **min 4.15 / 24 frames** |
| **bg_texture_std** | **≥ 0.5** (32 px 블록 표준편차) | **min 1.13** |
| edge_density | 참고값 | 3.0 (1920) · 3.2 (1280) — 레퍼런스 9.1–26.0보다 낮음, §7 |
| palette | 순검정/순백 flood 0 · 초록은 국기 안에서만 | 0.00–0.14 % / 0.56 % |
| motion | `qc_text_jerk` 한 프레임 스냅(>32 px) 0 | 67 트랙 · 0 스냅 |
| strip | 0.5 s 밀집 시트 | 175 frames |

오디오는 1차 파일럿의 검증된 믹스를 그대로 쓴다: 12/12 PASS, 컷마다 whoosh+sub thump,
문장 끝 0.55 s / 챕터 끝 0.78 s 호흡, 베드 −21 dB.

## 6. 1차 파일럿(B안) 대비

| | B안 (종이) | 프로 (벤치마크) |
|---|---|---|
| 바탕 | `#F4F1EA` 단색 | `#080F17` 4겹 (그리드·방사광·비네트·그레인) |
| 대비 p99/중앙값 | 1.0 | **4.15–20.96** |
| 바탕 질감 | 0.0–0.1 | **1.13–6.6** |
| 화면당 타입 단 | 27–46 px 한 단 | 148 · 84/132 · 27 · 15 네 단 |
| 지도 | 실루엣 1개 | 힐셰이드 + 이웃국 + bath + 도시 핀 |
| 강조 | 코랄 1.5 px 선 | 골드 1색 + 64 px 블룸 |

## 7. 남은 한계 (정직하게)

- **3D 도시는 절차 생성** — MOTM은 실제 OSM/Overture footprint를 굽는다. 확대하면 블록이 규칙적이다.
- **실사·아카이브 컷 없음** — PolyMatter·Vox는 실제 푸티지를 섞는다(측정 4컷 중 2컷). 무인 자동화에는
  라이선스 있는 스톡 소스가 추가로 필요하다.
- **`edge_density`가 레퍼런스보다 낮다** (3.2 vs 9.1–26.0 at 1280). 레퍼런스 프레임은 JPEG 노이즈와
  실사 텍스처가 밀도를 만들고, 우리 데이터 프레임은 MOTM식으로 비어 있는 화면이다. 게이트로 걸지 않고
  참고값으로만 기록한다 — 필요하면 그레인·그리드 대비를 올려 수치를 맞출 수 있지만, 그러면 MOTM보다
  지저분해진다.
- **S6 분할 클로즈는 두 반쪽의 축척이 다르다** — 각 국가에 맞춰 크롭했고 축척 비교의 주장은 하지 않는다
  (양쪽 이름이 붙어 있다). 같은 축척이 필요하면 두 지도를 같은 px/deg로 다시 크롭해야 한다.
- **파이프라인 경로는 도식** — 젤텐 필드 → 마르사 엘 브레가 단자의 실제 방향을 2점 직선으로 그렸고,
  출처 라인에 `SCHEMATIC`을 명시했다.
- **업로드·썸네일·제목**: 이 파일럿 범위 밖. GitHub 푸시는 사용자 컨펌 후.


---

# v2 — 최신 PolyMatter(2026) 대비 그라운드·타이포·데이터 장치 업그레이드

`browser/polymatter_now_01·18s·105s·240s.png`(+ `poly_372.png`)를 1:1로 대조해
**바탕(실제 위성) · 실사 스톡 · 묵직한 타입/데이터 장치** 세 축을 새 모듈로 옮겼다.
v1의 단색 필드(`#080F17` + 그리드)와 절차 생성 3D 도시는 v2 프레임에서 쓰지 않는다.

| 산출물 | 내용 |
|---|---|
| `downloads/polymatter_v2_compare_sheet.png` | 참조 5컷 ↔ 우리 5컷 1:1 비교 시트 (2480×3908) |
| `downloads/hidden_systems_v2_cut_a_open.png` | 실사 오프닝 (트리폴리 항공, 라이선스 표기 포함) |
| `downloads/hidden_systems_v2_cut_b_city.png` | 위성 도시 + OSM 도로 + 핀 + 워드마크 |
| `downloads/hidden_systems_v2_cut_c_rank.png` | 위성 지구본 + 랭킹 테이블 (실데이터 7개국) |
| `downloads/hidden_systems_v2_cut_d_chart.png` | 위성 지구본 + 듀얼 차트 2단 (실데이터 2종) |
| `downloads/hidden_systems_v2_cut_e_flat.png` | 풀블리드 차트 (적색 차트 그램마의 잉크 버전) |

## v2 모듈

```
lf_sat.py      Esri World_Imagery 타일 → 모자이크 → 회전 → 톤(디새추/크러시/CLAHE/물색/비네트/샤픈)
               + Overpass(OSM) 도로 실측 → 그림자·골드 글로우·코어 3패스 드로잉, 타일·도로 JSON 캐시
lf_globe.py    직교 투영 지구본. 소스 2종: esri(z5~6 위성 모자이크, 1080p에서 선명) / nasa(Blue Marble 등장방형)
               해수면 #0d2839 고정, 구면 음영, 림 대기광
stock_media.py Wikimedia Commons API 검색(라이선스 필터: PD/CC0/CC BY/CC BY-SA, NC·ND 제외) → 캐시
               plate(16:9 크롭·야간 그레이딩·스플릿톤) · kenburns(줌/팬) · atmo · credit(저작자 표기 문자열)
               실패 시 try_pick()→None, 프레임은 위성 줌 폴백
lf_pro.py      방송급 타입: Inter 800 + 헤어라인 스트로크, 2겹 드롭섀도(접촉 2px / 소프트 7px 55%),
               rank_table / panel / year_axis / series_label / thick_line / callout_arrow / scrim
v2_data.py     World Bank API 실측 캐시(build/v2_data.json): 2024 1인당 GDP 7개국, 석유지대 1990–2021
v2_frames.py   5개 컴포지션(a_open/b_city/c_rank/d_chart/e_flat) · CLI로 낱장 렌더
v2_sheet.py    참조↔우리 1:1 비교 시트 생성
```

## 실측 대조 (참조 프레임 ↔ v2 스틸, 640×360 루마)

| 행 | 장치 | 평균 루마 (참조/우리) | p95 | 32px 질감 std |
|---|---|---|---|---|
| 01 | 실사 오프닝 | 144.9 / 78.0 | 255 / 165 | 31.3 / 25.1 |
| 18s | 위성 도시 | 88.1 / 85.6 | 156 / 172 | 26.9 / 35.2 |
| 105s | 지구본 랭킹 | 75.8 / 39.6 | 184 / 121 | 23.7 / 19.3 |
| 240s | 지구본 차트 | 54.7 / 49.3 | 140 / 156 | 30.4 / 26.4 |
| 372s | 풀블리드 | 79.1 / 27.1 | 116 / 41 | 16.4 / 16.2 |

의도적으로 어두운 쪽(브리프의 "절제된 다크 틴트")으로 맞췄고, 질감 밀도는 참조와 같은 대역이다.

## 재현

```
python3 v2_data.py                 # World Bank 수치 캐시
python3 v2_frames.py               # 5컷 (타일·지구본·도로는 캐시)
python3 v2_sheet.py                # downloads/polymatter_v2_compare_sheet.png
```

## 아직 안 한 것

- **풀 MP4 렌더** — 사용자 지시로 시트 컨펌 후 진행. 컷 간 크로스/이징, 켄번스 모션, 오디오는 v1 엔진(lf_render/lf_audio)에
  새 씬으로 얹으면 된다. 현재 산출물은 정지 시트·낱장뿐이다.
- **GitHub 푸시** — 컨펌 후.
- 참조의 지구본은 구름이 있는 하루짜리 위성 사진이고, 우리 지구본은 월평균 영상 모자이크다(구름 없음).
  구름을 넣으려면 별도 텍스처가 필요하다.

---

# v2 영화판 — 90초 16:9 MP4 (시트 컨펌 후)

시트가 확정한 5개 장치를 9개 컷·90.0초 영화로 확장한 단계. **새로 쓴 모듈은 4개**이고,
바탕·지구본·위성·도로·데이터·오디오는 v2 시트와 v1 오디오 엔진을 그대로 쓴다(백지 재작성 없음).

| 산출물 | 내용 |
|---|---|
| `downloads/hidden_systems_polymatter_v2_90s.mp4` | 1920×1080 · 30 fps · h264 High + AAC 256k · **90.00 s** · 164 MB |
| `downloads/hidden_systems_polymatter_v2_90s_strip.jpg` | 0.5 초 밀집 스트립 180 프레임 (12×15, 타임코드 인쇄) |
| `downloads/hidden_systems_v2f_cut_01…09_*.png` | 납품 MP4에서 직접 뽑은 9컷 대표 스틸 |
| `downloads/polymatter_v2_refine_proof.png` | 시트 대비 보완 2건의 BEFORE/AFTER 실측 시트 |
| `build/v2_qc.json` | 게이트 전수 결과 |
| `build/v2_audio_report.json` | 오디오 엔진 11/11 PASS · **-14.00 LUFS / -2.20 dBTP / LRA 2.9** |
| `build/v2_plan.json` | 9컷 타임라인 + 큐(rent/gdp/war/line/end/sum/turn) |

## 9개 컷 (90.00 s)

| # | 컷 | 시간 | 배경 | 화면 |
|---|---|---|---|---|
| C0 | open | 0.00–7.54 | Wikimedia 실사 항공(트리폴리 해안) | 켄번스 푸시 · `LIBYA · PHILIPPINES · 1960` · 132 `Tripoli` · `$269 a person` |
| C1 | rank | 7.54–13.81 | Esri 위성 지구본 r=2600 + 블러 5 | 7개국 2024 1인당 GDP 랭킹, 리비아 골드 · `1.6× THE PHILIPPINES` |
| C2 | coast | 13.81–19.59 | Esri z8 사하라 해안 | 풀백 1.28→1.08 · `MEDITERRANEAN`/`SAHARA` 지명 · 132 `Libya` |
| C3 | city | 19.59–24.75 | Esri z14 트리폴리 + OSM 간선도로 | 핀 7개 · `81% LIVE IN CITIES` · 워드마크 `Tripoli` |
| C4 | islands | 24.75–31.40 | Esri z9 필리핀 군도 | 풀백 1.22→1.04 · 핀 7 · `7,641` + `ISLANDS` |
| C5 | rain | 31.40–42.00 | 잉크 필드 | 56 mm 스텁 vs 2,348 mm 바 · `42×` |
| C6 | chart | 42.00–64.30 | 지구본 r=2700 + 블러 9 | 석유지대(먼저)→1인당 소득(15.6×·11,960)→2011 WAR 괘선 |
| C7 | series | 64.20–79.80 | 잉크 필드 | 두 선 실시간 드로잉 + 연도 커서 1960→2024 + 끝값 범례 |
| C8 | close | 79.80–90.00 | 잉크 필드 | `Geography set the starting line. / Oil set the gap.` → `Same start. / Different ground.` |

## 새 모듈

```
v2_plan.py      takes.json(측정된 17문장) → 9컷 타임라인. PRE 1.20 / BREATH 0.55 / CHAPTER 0.78,
                마지막 TAIL 은 90.00 초에 맞춰 역산(1.16 s). 큐는 문장 시작에서 파생.
v2_type.py      활자 스프라이트를 1회 굽고(그림자 3단 포함) 프레임마다 마스크 1회 paste.
                paste 직전에 **글리프 아래 실제 픽셀**을 재서 p50/p90·대비를 기록(게이트 근거).
                plate/plate_tile/band/scrim_map = 백플레이트·스크림(정적 배율 맵으로 1회 합성).
v2_scenes.py    9개 씬. prepare()가 판·지구본·스크림 스택을 디스크 캐시로 만들고,
                frame(t)가 카메라 크롭 → 정적 스크림 1패스(cv2.multiply) → 리빌 → 활자 순.
                fast_line/grid_rows = lf_pro의 전신 thick_line을 바운딩박스 타일로 다시 그려
                8분할 속도(프레임당 500 ms → 190–250 ms).
v2_render.py    ffmpeg 파이프 + 컷당 1프레임 블렌드(더블익스포저 없음) + 8타일 그레인
                + 1.0 s 페이드인/0.9 s 페이드아웃. 프레임마다 그린 모든 글자 박스를 traces로.
v2_qc.py        파일·오디오·페이지·밝은 지형·모션·여백(void) 게이트 + 스트립 + 대표 컷.
v2_proof.py     시트 대비 보완 2건의 BEFORE/AFTER 실측 시트.
```

## 게이트 (납품 파일 기준, ALL GATES PASS)

| 검사 | 기준 | 결과 |
|---|---|---|
| file | 1920×1080 · 30 fps · 90.00 s · h264+aac | 90.00 s · 48 kHz stereo |
| loudness | -14 LUFS ±1 | **-14.00 LUFS** |
| true peak | ≤ -1.0 dBTP | **-2.20 dBTP** |
| LRA | ≤ 10 LU | 2.9 |
| safe | 글자 박스 96 px 여백 안 | 30,085 박스 · **0 outside** |
| slots | 같은 프레임 글자 겹침 | **0 px²** |
| contrast | 활자 ≥ 4.5 / 수치 ≥ 3.0 (글리프 아래 실측 지면) | **0 low** · 최소 4.57 |
| bright | 지면 p90 ≥ 120(햇빛 받는 지형) 위에서도 ≥ 4.5 | **0 low** |
| motion | 한 프레임 글자 스냅(>32 px) | 153 트랙 · **0 스냅** · 최대 2.0 px |
| void | 지구본 프레임 좌/우 가장자리 검은 여백 | 최악 2.0 % (시트 단계 100 %) |

## 시트 대비 보완 2건 (실측)

| 항목 | 시트 | 영화판 |
|---|---|---|
| 좌/우 가장자리 검은 여백 (rank) | 100.0 % | **2.3 %** |
| 좌/우 가장자리 검은 여백 (chart) | 98.3 % | **0.0 %** |
| 우측 숫자열($10k·$15k) 흰 숫자 대비 (p90 지면) | 2.46 : 1 | **8.88 : 1** |

- 지구본 반경 1780 → **2600/2700 plate px**, 디스크가 프레임 밖으로 나가고 남는 면은 5–9 px 블러.
- 우측 축 숫자열 아래 **백플레이트 열**(밴드 스크림 0.48) + 모든 수치에 **3단 그림자**(접촉 2 px / 중간 7 px / 광역 22 px).

## 재현

```
python3 v2_plan.py                                   # 90.0 s 타임라인
python3 -c "import sys;sys.path.insert(0,'..');import audio_engine as AE;AE.run('build/v2_plan.json','build/v2_mix.wav','build/v2_audio_report.json')"
python3 v2_render.py --from 0 --to 24 --out build/v2f/seg/fa.mp4 --traces build/v2f/tr/a.json
#  … 12초 단위 8세그먼트 → concat(-c copy) → +build/v2_mix.wav
python3 v2_qc.py --mp4 /workspace/downloads/hidden_systems_polymatter_v2_90s.mp4 \
                 --traces build/v2f/tr_all.json \
                 --strip /workspace/downloads/hidden_systems_polymatter_v2_90s_strip.jpg
python3 v2_proof.py
```

2코어에서 90 s = **약 11분**(145–295 ms/frame, 씬별 편차: 잉크 필드 132 · 지구본 차트 250).
