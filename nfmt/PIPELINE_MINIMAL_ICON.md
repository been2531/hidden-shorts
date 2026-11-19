# The 3호 production pipeline — research → storyboard → build

`minimal_icon` does not start with a JSON file. It starts with a **checked fact list**, which
becomes a **beat plan**, which becomes the JSON the engine renders. Skipping a stage is what
produces a slide deck instead of an episode: a beat with no source, a beat that shows one
example of a thing that has five, or a 17-second cut that reads as a teaser.

```
Stage 1  Topic & fact research   →  research_sources[], angles[]
Stage 2  Storyboard & beat plan  →  beats[] (5-7, 35-50 s, one preset each)
Stage 3  Build & strip QC        →  nfmt.build → amp.qa · style_qc · text_qc → sheet/strip
```

`nfmt.build` enforces the seam between Stage 1 and Stage 2: a story JSON with `beats` but no
`research_sources` is refused before the first TTS call. The rest of this file is what a
person (or the Grok bot) does to fill those fields properly.

---

## Stage 1 — Topic & fact research

**Goal:** enough checked material that the episode can say something the viewer did not know,
and cannot say anything that is not true.

Collect, in this order:

| # | What | Why it ends up in the JSON |
|---|---|---|
| 1 | **The primary source.** The ministry / agency / organiser's own release, notice or plan — not the article that summarised it. | The article link goes in `research_sources[].url` too, but the number is the organiser's. |
| 2 | **What changed, and when.** If the topic is a rule, a price, a limit: what it was, what it is now, and the date it changed. | The "turn" of the episode. Without it the beat is a definition. |
| 3 | **More than one method / example / side.** One case is an anecdote; the episode needs the class. | `angles[]` — e.g. *device types*, *the inspection rules*, *the five-year record*. |
| 4 | **A comparison or a trend.** A share, a ratio, a year-on-year line, a before/after. | The `bar_compare` beat. |
| 5 | **What it costs the person.** Penalty, price, delay, risk — with the condition attached ("worn" vs "carried"). | The last spoken beat before the ending. |
| 6 | **What is *not* true yet.** The absence of a case, the part that has not been decided, the exception. | Keeps the episode honest; usually goes in `source_note` and often in the spoken line. |

Write each item into the story JSON as it is confirmed:

```jsonc
"research_checked": "2026-11-19",
"research_sources": [
  {"id": "pm-1117", "publisher": "국무총리 담화", "date": "2026-11-17",
   "url": "https://www.korea.kr/briefing/policyBriefingView.do?newsId=156789631",
   "fact": "1교시 전 안경 전수 점검, 매 교시 재점검, 단추 스티커, 가방 복도 보관, 8,400명 추가"}
],
"angles": ["기기 종류", "강화된 점검 기준", "대립 규모", "5년 통계", "제재"]
```

Rules:

- **Two sources minimum**, at least one of them primary (`nfmt.build` refuses fewer).
- `fact` is the sentence the beat will be built from, not a topic word. `"8,400 extra staff
  on top of ~75,000 proctors"` — not `"staffing"`.
- A number that cannot be sourced does not go in the episode, not even as "about".
- If a source is a summary article, note the release it summarises; if two sources disagree,
  the primary one wins and the discrepancy goes in `source_note`.
- A single case is never the angle on its own: name the class it belongs to and, where the
  data exists, its share.

---

## Stage 2 — Storyboard & beat plan

**Goal:** the film's shape, decided before a word is written: what moves in each beat, and
which preset carries it.

The 3호 standard (`STANDARD_SEC` in `nfmt/formats/minimal_icon.py`), measured against the 20
reference channels this format was built from (their median sits at 30-56 s):

| | |
|---|---|
| Length | **35-50 s** (hard QA window usually 35-45 s); **30 s is the floor** — shorter is a test cut |
| Beats | **5-7** |
| Words | ≈ 85-110 English words at `+8%` (measured ≈ 2.5 words/s) |
| Under 25 s | renders, but the build log carries `short_duration_warn` |

Shape it as 기승전결 and give each part a preset:

| part | beat | preset | what moves |
|---|---|---|---|
| 기 | hook — the room, the count, the day | `grid_100` (+`number`) | the field appears, the number lands on its word |
| 승 | the doubt — what is hidden, and that it is not one thing | `grid_100` + `flicker` | one red figure hops seat to seat, nothing left behind |
| 전 | the record — the comparison / trend | `bar_compare` | bars grow into values that are already on screen |
| 전 | the confrontation — who is against whom | `split_vs` `relation: "oppose"` | the second half lands, arrows climb onto the red one |
| 전 | the stake — what it costs | `bar_compare` (or the same `split_vs`) | one number, one emphasis |
| 결 | caught — the room empties | `grid_100` + `lock` + `cull` + `isolate_zoom` | 27 leave, the camera pushes in |

Then, per beat: **the spoken line is written last**, after the motion. One idea, 10-19 words,
digits for numbers (`8,400`, `1,229`) so a cue can land on them. Canvas text stays a number and
a 1-3 word label; anything that needs explaining goes in the voice and the caption.

Checks before any build (all of them are cheap, all of them have caught a defect):

- [ ] every beat has a preset, and no two identical presets sit next to each other without a
      motion difference (`grid_100` → `grid_100` + `flicker` is fine)
- [ ] every canvas label is ≤ 4 words / 30 chars; a frame's items ≤ 12
- [ ] every `{"at": "word"}` cue names a word that is **in that beat's line**
- [ ] the last beat leaves room for the ending: lock → cull (≈0.5 s) → slide (0.3 s) →
      zoom (0.9 s) → ≥1 s hold, and the trailing silence stays under 1.5 s
      (`amp.qa`'s `no_long_silence` fails at 1.5 s, so a long `hold` at the end must be
      balanced against the last words)
- [ ] the sum of the lines lands in 35-45 s at ≈2.5 words/s, not after the render

---

## Stage 3 — Build & strip QC

```bash
HS_FFMPEG=/workspace/bin/ffmpeg PATH=/workspace/bin:$PATH \
python3 -m nfmt.build minimal_icon --story episodes/<id>.json --out /workspace/downloads

python3 tools/nfmt_sheet.py /workspace/downloads/<out>.mp4 /workspace/downloads/<id>_sheet.png \
        --cuts 12 --strip 3.5 --end-strip <ending start>
```

Gate order, and what a pass looks like:

| gate | where | pass |
|---|---|---|
| story validation | before TTS | no `SystemExit`; `research_sources` present |
| `amp.qa` | `build_log.json → qa` | 14/14 (duration window, LUFS, silence, captions) |
| paper style gate | `build_log.json → style_qc` | n90 ≤ 4 · sat_hi ≤ 0.03 · soft ≤ 0.05 · bg ≥ 0.35 |
| text budget | `build_log.json → text_qc` | `pass: true`, `overlong: []` |
| boundary clock | `build_log.json → word_boundary_report` | every line `match: true` |
| strips | the PNGs themselves | no overlap, no clipped label, no empty frame, no red residue |

The strips are **decoded from the encoded mp4**, so they show what ships. Look at all three:
the 12-cut sheet (the whole arc), the opening strip (0-3.5 s, the poster frame), and the
ending strip (the last ~5 s, 0.5 s apart) — open them, do not just check they exist.

A frame that is a cut into a nearly empty canvas is a defect even though every gate passes:
each preset must draw its composition at the beat's first frame (`bar_compare` keeps its axis
and values up; `grid_100` keeps the field up). If a strip shows a mostly blank frame, the
story's cue is late or the preset is missing its poster frame — fix that, not the gate.

---

## What the checks refuse, and what they only warn about

| finding | behaviour |
|---|---|
| no `research_sources` (or fewer than 2, or no `url`) | **refused** before TTS |
| unknown preset, `marked > count`, `isolate_zoom.to < 1`, label over budget | **refused** |
| beats outside 5-7, `angles` empty, `dur_range` opening under 35 s | warning in `build_log.json` |
| measured duration under 25 s | `short_duration_warn` in `build_log.json` |
| the built-in 17 s `bystander` regression (`legacy_demo: true`) | exempt from the standard, renders as before |
