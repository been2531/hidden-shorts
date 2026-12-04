# H2 — 숫자 랭킹 리빌 (Number Ranking Reveal)

`@HiddenSystemsX`의 데이터 랭킹 라인. `@histriphy`의 구조(「Worlds Biggest Economies in 2075」 521만 회 ·
댓글 12,641 / 「Evolution of Russia」 1,790만 회)를 지도 없이, 이 채널의 제지 도면 언어로 옮긴 포맷이다.
한 화면에 순위 하나 — 10위부터 1위까지 세고, 마지막 화면에서 전체 표를 다시 보여준다.

```
python3 -m nfmt.build hs_h2_gdp2075          # 2075 GDP TOP 10   (32.8 s)
python3 -m nfmt.build hs_h2_pop2050          # 2050 인구 TOP 10  (34.1 s)
python3 -m nfmt.build hs_h2_milex2024        # 2024 군사비 TOP 10 (33.1 s)
python3 -m nfmt.build rank_reveal            # 기본 편(2075 GDP)으로 빌드
```

## 한 화면

```
마스트헤드   THE TEN BIGGEST / ECONOMIES · 2075   (30 px 트래킹 대문자, 좌상단 고정)
인용         GOLDMAN SACHS, 2022                  (19 px, 우상단 고정)
#순위        #10 … #1, Poppins ExtraBold 152 px — ‘#’은 62 %, 1위만 빨강
국가명       96 → 64 px로 자동 맞춤 (열 폭 888 px)
숫자         250 px, tabular figures(자릿수 고정폭 셀), 값까지 카운트업
단위         TRILLION USD · 2021 PRICES (26 px 트래킹, 회색)
바           y=1380, 96→984: TRACK 위에 value ÷ 1위 비율만큼 INK
자막         시트 하단 1560 기준선, 아직 안 읽은 단어는 회색·지금 읽는 단어는 잉크
```

첫 화면은 포스터다: `TOP 10` / `WORLD GDP` / `2075` — 같은 밴드에 놓여 있어서 카운트다운이
"컷"이 아니라 "이어지는 화면"으로 시작한다.

## 움직임

- **컷 + 정착**: 각 순위는 그 줄이 시작되는 순간 화면에 오고, 26 px 아래에서 0.16초 만에 제자리로
  올라온다. 화면을 겹쳐 페이드하면 국가명 두 개가 0.25초 겹쳐 보이기 때문에 일부러 컷으로 갔다
  (레퍼런스도 국가 전환은 컷이다).
- **카운트업**: 값이 0 → 최종값으로 0.55초, ease-out. 자릿수가 고정폭이라 흔들리지 않고,
  바가 같은 시계로 함께 자란다.
- **회수 화면**: 마지막 대사 구간에서 1위 화면이 표로 바뀐다. 10행이 0.05초 간격으로 캐스케이드.
- 모든 시간은 `edge-tts`의 WordBoundary에서 나온다. 큐 시간을 손으로 적지 않는다.

## 데이터 / 편집 규칙

편당 `publish/<id>.json` 하나. 그림에 대해 파이썬에 적힌 것은 없다.

```json
{"id": "hs_h2_gdp2075", "format": "rank_reveal", "title": "(유튜브 제목)", "cite": "GOLDMAN SACHS, 2022",
 "spec": {
   "masthead": ["THE TEN BIGGEST", "ECONOMIES · 2075"],
   "kicker": "TOP 10", "poster_name": "WORLD GDP", "poster_value": "2075",
   "unit": "TRILLION USD · 2021 PRICES", "suffix": "T",
   "intro": "The ten biggest economies of 2075.",
   "outro": "China stays first. India passes the United States.",
   "rows": [{"rank": 1, "name": "CHINA", "value": 57.0, "display": "57.0", "say": "One, China, 57.0."}]}}
```

`validate_spec`가 거부하는 것: 순위와 함께 내려가지 않는 값, 64 px로도 열에 들어가지 않는 이름,
말하는 줄이 없는 행, 인용문과 같은 줄에서 640 px를 넘는 마스트헤드, 열을 넘는 단위.
`display`는 화면에 인쇄되는 수이고 `value`는 그 수의 정확한 값이다 — 카운트업의 끝값이
`display`와 반드시 같아야 한다(예: 217.4893 → "217"). 테스트가 이걸 확인한다.

내레이션은 **순위, 국가, 값**만 말한다: `"Ten, United Kingdom, 7.6."` 단위는 화면이 들고 있다.
속도는 +15 %(하우스 기본 +8 %보다 빠르다). 10편을 33초에 넣기 위한 실측값이고, 한 줄 2.9초.

## 검수

```
python3 tools/rank_stills.py out/nfmt/hs_h2_gdp2075.mp4 --times 0.5,6.1,27.6,31
python3 tools/rank_stills.py out/nfmt/hs_h2_gdp2075.mp4 --from 5.8 --to 6.6 --step 0.2
```

- `nfmt.build`가 남기는 `<id>.qa.json`: amp.qa 14검사 + paper 스타일 게이트(색 n90 ≤ 4, 글로우 ≤ 0.03,
  번짐 ≤ 0.05, 종이 바탕 ≥ 0.35).
- `Renderer.layout_report()`: 10개 화면의 순위·이름·숫자 박스가 서로 겹치지 않고 60~1000 px 열과
  안전영역 안에 있는지 계산한다(테스트에서 3편 모두 확인).
- `tools/rank_stills.py`: 정확한 시간으로 프레임을 뽑아 시트로 붙인다. `-ss`를 입력 뒤에 두는 이유는
  키프레임으로 점프해 다른 프레임이 나오면 "전환 고스팅"처럼 잘못 보이기 때문이다.

## 이번 3편의 출처

| 편 | 1차 출처 | 확인한 표 |
|---|---|---|
| 2075 GDP | Goldman Sachs GIR, *The Path to 2075* (2022-12-06), Daly & Gedminas | Exhibit 17 (실질 GDP, 2021 USD) + Exhibit 4 랭킹 |
| 2050 인구 | UN DESA, *World Population Prospects 2024*, 중위변동 | 2050년 총인구(백만) |
| 2024 군사비 | SIPRI, *Trends in World Military Expenditure, 2024* (2025-04) | Table 1 (US$ bn, [ ] = 추정) |

숫자는 반올림해서 화면에 인쇄하고, 반올림으로 순위가 흔들리는 경우(2075년 영국 7.6 / 멕시코 7.6)는
출처의 랭킹표 순서를 따르고 그 사실을 유튜브 설명에 적는다.
