# `minimal_icon` story schema (v2)

The 3호 engine (`nfmt/formats/minimal_icon.py`) renders a whole episode from **one JSON file**.
Nothing in the code has to change: you write the narration, pick a preset per beat, and the
renderer lays it out, times it to the voice, and runs the QA gates.

```bash
python3 -m nfmt.build minimal_icon --story episodes/<your_story>.json --out /workspace/downloads
```

Without `--story` the built-in episode (`The Bystander Effect`) renders exactly as before.

---

## 0. How a 3호 episode is made (the order matters)

Three stages, and the JSON is the seam between the first two — `nfmt/PIPELINE_MINIMAL_ICON.md`
is the full brief. `nfmt.build` refuses a story that skips Stage 1.

| stage | what is produced | in the file |
|---|---|---|
| 1. Topic & fact research | primary sources, what changed and when, more than one method/angle, a comparison or trend, what it costs the person | `research_sources[]`, `angles[]`, `source_note` |
| 2. Storyboard & beat plan | 35-50 s in 5-7 beats, one preset per beat, 기승전결 | `beats[]`, `dur_range` |
| 3. Build & strip QC | `nfmt.build` → `amp.qa` · style gate · `text_qc` → sheet + strips | `build_log.json` |

**Length standard.** 35-50 s in 5-7 beats. The basis is measured, not taste: the 20 reference
channels this format was built against have a measured median of 30-56 s, and the 3호 line
lands inside it. 30 s is the floor — a shorter cut is a test, not an episode — and the build
logs `short_duration_warn` for anything under 25 s.

**Planning order inside a beat:**

1. **Facts.** Every number comes from a source and goes into `research_sources` + `source_note`.
   No fact, no beat.
2. **Visual motion.** Decide what *moves* on screen before writing a line: who counts, what
   snaps red, what closes in. Motion is the preset's job, and it must be readable in ~0.2 s —
   whatever stands for a number is drawn as that many things (`figures: 2` = two people), and
   one canvas element means one thing.
3. **Minimal text.** Only then write the words: a number, a 1–3 word label, and the spoken
   sentence in `text` (which becomes the bottom caption). The canvas is never a paragraph.

A beat that violates the order reads as a slide; a beat that follows it reads as a film.

---

## 1. Art direction (not negotiable)

| | |
|---|---|
| Paper | `#FBFBF8` |
| Ink | `#141414` |
| Grey (labels) | `#9A9A93` |
| Red (the only accent) | `#E63946` |
| Type | Poppins ExtraBold (numbers), Poppins Bold (tracked labels) |
| Frame | 1080×1920, 30 fps, caption block bottom at y=1560 |

No photos, no neon, no glow, no dark boxes, no gradients, no more than one red element
per moment — and the white space is part of the design: a frame that is crowded is wrong even
when every check passes. If a beat needs a new shape, use the figure sprite (`_fig`), thin
rules (2–4 px), circles, dashed lines or a flat red oval — nothing else.

**Text on the canvas is a number and a 1–3 word label.** No sentences, no explanation blocks:
the explanation is the `edge-tts` voice plus the 1–3 word caption at the bottom. Labels are
capped at 4 words / 30 characters and validated before a single TTS call; the drawn text is
counted on every frame and reported as `text_qc` in `build_log.json`.

---

## 2. Top-level fields

```jsonc
{
  "version": 2,
  "id": "csat_ai_glasses",             // short slug; used for the run folder
  "out_name": "hs_v3_csat_pilot.mp4",  // deliverable file name
  "voice": "en-US-AndrewMultilingualNeural",   // optional (default: that voice)
  "rate": "+8%",                       // optional (default +8%)
  "dur_range": [35.0, 45.0],           // QA duration window, seconds (3호 standard 35-50)
  "pads": {"lead": 0.25, "gap": 0.36, "tail": 0.70},   // silence around each line
  "encode": {"crf": 18, "preset": "medium", "noise": 0.9},
  "report_checked": "2026-11-19",      // when Stage 1 was last checked
  "research_sources": [                // REQUIRED (2+): Stage 1, before a beat is written
    {"id": "pm-1117", "publisher": "…", "date": "2026-11-17", "url": "https://…",
     "fact": "the verified sentence this beat is built from"}
  ],
  "angles": ["device types", "the new checks", "5-year record"],   // the methods/angles covered
  "source_note": "where every number comes from (not rendered)",
  "legacy_demo": false,                // true only for the built-in 17 s regression
  "beats": [ ... ]                     // 5-7 beats, in narration order
}
```

`beats[].text` is the **spoken line**. It is also what the caption chunker reads, so write it
the way it should be read aloud: short, plain, one idea per line.

`research_sources` is enforced: a story with beats and no source list is refused before a
single TTS call (`legacy_demo: true` is the one exemption). One entry is the primary release,
not the article that reported it; `fact` is the sentence the beat uses.

---

## 3. Beats

```jsonc
{"scene": "grid_100", "text": "Up to twenty-eight students sit down in one Korean exam room.", ...}
```

`scene` is one of the four presets. Several can appear in one episode; a hard cut between
them is the intended transition, and a caption never straddles a cut.

Timing: every beat's words come from edge-tts `WordBoundary`, so a cue written as
`{"at": "28"}` lands **on that word**. `{"offset": 0.4}` (inside a beat) is relative to the
beat start; at the top level `{"beat": 2, "offset": 0.2}` is relative to beat 2's start.

### 3.1 `figure_row` — one row of people (whole episode)

A continuous choreography across the whole video: the row ticks in, the crowd leaves, one
steps forward, four join, the crowd returns. It is **one preset for the entire episode** — do
not mix it with other presets.

```jsonc
"title": ["The Bystander", "Effect"],     // 1-2 lines top-left, optional
"cite": "DARLEY & LATANÉ, 1968",          // small grey line, optional
"row": {"count": 10, "pitch": 76, "height": 222, "feet": 1130,
        "emphasis": 4, "join": [2,3,5,6], "rest": [0,1,7,8,9]},
"victim": {"x": 540, "y": 1282, "length": 300},   // the red body on the floor
"numbers": [{"text": "85%", "label": "ALONE", "color": "ink"},
            {"text": "31%", "label": "4 OTHERS PRESENT", "color": "red"}],
"cues": {
  "in":     {"beat": 0, "offset": -0.85},
  "victim": {"beat": 0, "offset": -0.50},
  "impact": {"at": "collapses", "offset": -0.02},
  …
}
```
`numbers` is 1–2 entries: the first shows at `n1`, the second replaces it at `swap`.

### 3.2 `grid_100` — a field of figures (10×10 for a rate, 4×7 for one room)

Any `count` × `cols` grid. Motions and endings, all data:

| field | what it does |
|---|---|
| `marked` | fills N of them red, one after another (35 ms apart); the big number lands on its word |
| `flicker` | **one** red figure hops seat to seat — at any moment the frame holds exactly one red figure, and the seat he leaves is left as clean ink (no afterimage, no faded red) |
| `flicker` + `lock` cue + `cull` + `isolate_zoom` | the hop stops, the other 27 are thrown out one by one, the one slides to the middle of the empty frame, and the camera pushes in on him |
| `flicker` + `lock` cue + `lock_ring` | the hop stops and a red ring starts wide and closes onto that one while the room recedes |

```jsonc
// the hook: one exam room
{"scene": "grid_100",
 "text": "Up to twenty-eight students sit down in one Korean exam room.",
 "kicker": "KOREA'S CSAT · TODAY",
 "number": "28", "sub": "ONE CLASSROOM",
 "count": 28, "cols": 4, "pitch": 212, "row_pitch": 112, "cell": 100, "y0": 770,
 "number_size": 210, "marked": 0,
 "cues": {"reveal": {"at": "twenty-eight", "offset": 0.05},
          "sub": {"at": "room", "offset": 0.05}}}

// the doubt: one of them is hiding something
{"scene": "grid_100", "kicker": "ONE OF 28",
 "text": "One of them may be cheating with AI hidden in ordinary glasses.",
 "count": 28, "cols": 4, "pitch": 212, "row_pitch": 112, "cell": 100, "y0": 770,
 "flicker": {"steps": 8, "every": 0.26, "seed": 11},
 "cues": {"flicker": {"at": "One", "offset": 0.20}}}

// the catch — the room empties, and the camera comes in on the one
{"scene": "grid_100", "kicker": "ONE OF 28",
 "text": "One caught pair voids everything. Eventually, caught.",
 "count": 28, "cols": 4, "pitch": 212, "row_pitch": 112, "cell": 100, "y0": 770,
 "hold": 0.8,
 "flicker": {"steps": 7, "every": 0.24, "seed": 23},
 "cull": {"dur": 0.17, "stagger": 0.011, "seed": 5, "shrink": 0.30, "slide": 0.32,
          "center": {"x": 540, "y": 1240, "scale": 3.8}},
 "isolate_zoom": {"to": 1.8, "dur": 0.9, "delay": -0.1, "top": 380},
 "cues": {"flicker": {"at": "One", "offset": 0.18},
          "lock": {"at": "Eventually", "offset": -0.55}}}
```

- `pitch` = column spacing, `row_pitch` = row spacing, `cell` = figure height, `y0` = feet of the
  first row, `x0` = centre (default 540).
- `marked` may be an integer or a list of cell indices (0 = top-left); `cells` replaces the
  default scatter pattern. `flicker` and `marked` are exclusive (a hopping figure is not a count).
- `flicker`: `steps` hops, `every` seconds each, `seed` makes the order reproducible. Nothing is
drawn on the seats he leaves, so the trail is a single red body moving, not a smear of pink.
- `lock` is a cue: the figure stops on the word you name (`Eventually` above). Everything below
  hangs off that moment.
- **`cull` — the room empties.** The other figures are thrown out one by one (`stagger` seconds
  apart, each shrinking by `shrink` and fading over `dur`), in a seeded order, so the classroom
  pops away instead of fading. With `center`, the one then slides to `{x, y}` (a feet point) and
  grows to `scale` × his seat size over `slide` seconds: paper, and one red figure in the middle
  of it. Leave `center` out and he stays in his seat.
- **`isolate_zoom` — the push-in.** After `cull` has emptied the room and `center` has settled
  him in the middle, the camera comes in on him: `to` × his size at the start of the move, over
  `dur` seconds on a smooth ease, `delay` seconds after the slide ends (negative overlaps the
  slide). The figure is *redrawn* at the final height (3× oversampled), so the pen line stays
  crisp rather than stretched. `top` (y px, default 360) is the highest his head may reach:
  `to` is clamped against it, so the push-in can never run into the kicker or the caption.
  **1.8 is the practical ceiling** for a full-body figure — the paper gate caps strongly
  saturated pixels at 3 % of the frame, and 1.9 measures 0.031. A `zoom` cue
  (e.g. `{"at": "caught", "offset": -0.2}`) moves the start onto a word — without it the push
  begins as soon as he is alone. This is the ending to prefer: it adds no new shape, so it reads
  the same on any topic (a stock, a crowd, a market).
- **`lock_ring` — the other ending.** No culling: the ring appears at `from` (px radius) and
  squeezes to `to` over `dur`, and `dim` (0–1) fades the others (`0.72` leaves them at 28 %). Use
  it when the point is *the net closing*, not *the room emptying*.
- Either ending leaves a last frame of paper and one solid red figure, so the cut back to beat 1
  reads as a loop: *a caught man* → *a full classroom*.
- Use 10×10 when the number is a *share of a population* (1 in 100, 28 in 100); use 4×7 for one
  Korean exam room (28 seats).

### 3.3 `bar_compare` — thin proportional bars

```jsonc
{"scene": "bar_compare",
 "text": "Devices get caught: 348 in five years. AI glasses: two at a TOEIC.",
 "kicker": "CAUGHT · 5 YEARS",
 "emphasis": "348", "emphasis_sub": "IN 5 YEARS",
 "rows": [{"label": "348", "value": 348, "note": "DEVICES · 5 YEARS"},
          {"label": "2", "value": 2, "note": "AI GLASSES · TOEIC"},
          {"label": "0", "value": 0, "note": "AI GLASSES · CSAT", "color": "red"}],
 "cues": {"emphasis": {"at": "348", "offset": -0.05}}}
```
- 1–6 rows; bar width is `value / max(value)`, so put the biggest number first. 3 rows use the
  fixed slots (700/890/1080); 1–2 sit centred, 4–6 spread evenly over the same span.
- `note` ≤ 22 characters (it is a 23 px tracked label, right-aligned at x=320).
- `emphasis` is the one number the eye should take away (a total, a multiple, a year count).
- **The poster rule holds here:** the axis and every row's value + label are on screen from the
  beat's first frame, and only the bars grow on their cues — a cut into this preset is never a
  blank frame. Red numbers enter at full opacity; only their scale pops.

### 3.4 `split_vs` — top half against bottom half

Two halves, a dashed divider, a `VS` on it. **`relation` decides how the halves meet**, so the
same preset covers a neutral comparison and a confrontation — no per-episode code:

| `relation` | what it draws |
|---|---|
| `"compare"` (default) | small VS (26 px) on the divider, nothing moves between the halves |
| `"oppose"` | big VS (72 px) in the divider gap, and thin dashed arrows climbing from the lower figures onto the one above |

```jsonc
{"scene": "split_vs",
 "text": "One hidden pair, two proctors. Eight thousand four hundred more nationwide.",
 "relation": "oppose",
 "top":    {"number": "1", "label": "HIDDEN AI PAIR", "color": "red",
            "figures": 1, "red": 1, "fig_height": 230},
 "bottom": {"number": "2", "label": "PROCTORS", "color": "ink",
            "figures": 2, "red": 0, "pitch": 300, "x0": 540, "fig_height": 230},
 "chase": {"color": "ink", "spread": 118, "gap": 26, "draw": 0.42},
 "divider_label": "VS",
 "cues": {"bottom": {"at": "two", "offset": -0.12},
          "bottom_number": {"at": "two", "offset": -0.04},
          "chase": {"at": "two", "offset": 0.16}}}
```

- **`figures` must equal the number the half is about** — one hidden pair is one figure, two
  proctors are two figures. A number and an icon count that disagree is the fastest way to lose
  the viewer; put a second-order number (a national total, a year count) in the spoken line, not
  as more icons.
- `kicker` (optional) is the tracked label above the number; `label` is the tracked label under it.
- `red` = how many of that half's figures are filled red (the first `red` from the left).
- `chase` is the arrow layer. On by default for `relation: "oppose"` when both halves have
  figures; `"chase": false` turns it off; an object overrides any field — `color`
  (`"ink"` keeps the single-red rule, `"red"` for urgency), `spread` (distance between the two
  arrowheads on the target), `gap` (px below the target's feet), `draw` (seconds to draw on),
  `width`, `head`.
- `vs_size` overrides the VS type size, `divider_label` its word (default `VS`), `divider` is the
  cue for the divider + VS.
- `top_number` / `bottom_number` (optional cues) delay just the big number while its frame
  (kicker, label, little people, the VS rule) is already on screen.

---

## 4. Writing rules that keep the render clean

1. **One idea per beat.** 10–19 words. The whole episode is 35–50 s in 5–7 beats
   (≈ 85–110 words at `+8%`, measured ≈ 2.5 words/s). Under 25 s the build logs
   `short_duration_warn`.
2. **Say the number the canvas shows.** `{"at": "28"}` only works if the beat's text contains
   the token `28` (write digits; edge-tts reads them aloud).
3. **No punctuation tricks.** `—`, `·`, emoji and brackets are not read and break the caption
   clock. Use commas and full stops. (`·` is fine inside a label, which is never spoken.)
4. **Facts first.** Every number in the JSON must come from a source you can cite in
   `source_note`. Do not round a source into a different claim.
5. **Preset order that reads well:** `grid_100` (hook) → `grid_100` with `flicker` (the doubt) →
   `bar_compare` (the record) → `split_vs` with `relation: "oppose"` (the confrontation) →
   `bar_compare` (the stake) → `grid_100` with `lock` + `cull` + `isolate_zoom` (the catch,
   looping back to beat 1). Two to four presets per episode; never two of the same preset in a
   row unless the second one adds a motion like `flicker` or `lock`.
6. **The first frame is the poster.** Every preset draws a complete composition at t=0, so
   the hook is visible before the first word.
7. **Ending that loops.** If the last beat returns to the opening composition (same grid, same
   geometry) the short replays as a cycle. `cull` + `isolate_zoom` — the room empties, one red
   figure is left on paper and the camera comes in — is the ending to reach for; `lock_ring`
   gives the same cut its meaning when the point is the net closing rather than the room emptying.

---

## 5. Validation

`nfmt.build` refuses a malformed story before spending a TTS call, with a message that names
the field:

```
minimal_icon story: beats[1].emphasis_sub 'AT THE CSAT · YET' is longer than a canvas label (4 words / 30 chars) — the sentence belongs in `text` (the voice), not on the canvas
minimal_icon story: beats[2].rows[0].value must be a number
minimal_icon story: beats[0].scene 'quiz_minimal' is not one of ['figure_row', 'grid_100', 'bar_compare', 'split_vs']
```

Checks performed: JSON shape, non-empty `text`, known `scene`, grid `marked ≤
count`, `flicker`/`marked` exclusivity and `isolate_zoom.to ≥ 1.0`, 1–6 bars with numeric
`value`, `top`/`bottom` numbers on `split_vs`, and every canvas label within 4 words / 30
characters. A story without `research_sources` (2+ entries, each with an `http` `url` and a
`fact`) is refused outright.

Warnings (logged in `build_log.json → warnings`, never a refusal): beats outside 5–7, an empty
`angles`, a `dur_range` that opens under 35 s, and — after the render — `short_duration_warn`
when the measured duration is under 25 s. The built-in `bystander` episode carries
`legacy_demo: true` and is exempt from all of these.

---

## 6. Gates

| gate | what it looks at |
|---|---|
| `amp.qa` 14 checks | duration window, loudness, loudness range, silence, caption safe zone, fps/size |
| paper style gate | n90 ≤ 4 · sat_hi ≤ 0.03 · soft ≤ 0.05 · bg ≥ 0.35, on 15 frames — **every frame**, no per-beat exception |
| **text budget** | every drawn string per frame: ≤ 12 items, ≤ 4 words, ≤ 30 chars — `build_log.json → text_qc` |
| **duration standard** | 35–50 s / 5–7 beats; `short_duration_warn` under 25 s (`build_log.json`) |
| strips | `tools/nfmt_sheet.py` sheet + opening strip + ending strip, opened and looked at |

---

## 7. Worked example

`episodes/hs_v3_csat.json` is the reference episode: **36.3 s, six beats**, one 4×7 exam room
and two charts. Its `research_sources` list is the shape Stage 1 should produce (7 entries,
Korean primary releases and the Ministry data submitted to the National Assembly).

| # | preset | spoken line | what moves |
|---|---|---|---|
| 1 | `grid_100` | Up to twenty-eight students sit down in one Korean exam room today. | the field appears, `28` lands on the word |
| 2 | `grid_100` + `flicker` | One of them may be hiding AI in plain glasses, a tiny earbud, or a camera in a button. | one red figure hops, nothing left behind |
| 3 | `bar_compare` | In the last five years, 348 students were caught carrying devices: phones, watches, earbuds. | values up at the cut, bars grow |
| 4 | `split_vs` (`oppose`) | One hidden device against two proctors. 8,400 more are checking every single pair of glasses. | the proctors land, arrows climb |
| 5 | `bar_compare` | 1,229 cheating cases in five years, every one voided. Wear smart gear and next year is barred too. | long bar vs short bar, `1,229` pops |
| 6 | `grid_100` + `lock` + `cull` + `isolate_zoom` | Every button gets a sticker. Metal detectors. Eventually, caught. | the room empties, the camera pushes in |

Copy the structure, replace the beats, and keep the file's `research_sources` honest.
