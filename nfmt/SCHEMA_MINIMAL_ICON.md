# `minimal_icon` story schema (v2)

The 3호 engine (`nfmt/formats/minimal_icon.py`) renders a whole episode from **one JSON file**.
Nothing in the code has to change: you write the narration, pick a preset per beat, and the
renderer lays it out, times it to the voice, and runs the QA gates.

```bash
python3 -m nfmt.build minimal_icon --story episodes/<your_story>.json --out /workspace/downloads
```

Without `--story` the built-in episode (`The Bystander Effect`) renders exactly as before.

---

## 1. Art direction (not negotiable)

| | |
|---|---|
| Paper | `#FBFBF8` |
| Ink | `#141414` |
| Grey (labels) | `#9A9A93` |
| Red (the only accent) | `#E63946` |
| Type | Poppins ExtraBold (numbers / questions), Poppins Bold (tracked labels) |
| Frame | 1080×1920, 30 fps, caption block bottom at y=1560 |

No photos, no neon, no glow, no dark boxes, no gradients, no more than one red element
per moment. If a beat needs a new shape, use the figure sprite (`_fig`), thin rules
(2–4 px), circles (54 px) or dashed lines — nothing else.

---

## 2. Top-level fields

```jsonc
{
  "version": 2,
  "id": "csat_electronics",            // short slug; used for the run folder
  "out_name": "hs_v3_csat_pilot.mp4",  // deliverable file name
  "voice": "en-US-AndrewMultilingualNeural",   // optional (default: that voice)
  "rate": "+8%",                       // optional (default +8%)
  "dur_range": [18.0, 25.0],           // QA duration window, seconds
  "pads": {"lead": 0.25, "gap": 0.36, "tail": 0.62},   // silence around each line
  "encode": {"crf": 18, "preset": "medium", "noise": 0.9},
  "source_note": "where every number comes from (not rendered)",
  "beats": [ ... ]                     // 1-14 beats, in narration order
}
```

`beats[].text` is the **spoken line**. It is also what the caption chunker reads, so write it
the way it should be read aloud: short, plain, one idea per line.

---

## 3. Beats

```jsonc
{"scene": "grid_100", "text": "In South Korea's entrance exam, 28 of every 100 cheating cases were electronic devices.", ...}
```

`scene` is one of the five presets. All five can appear in one episode; a hard cut between
them is the intended transition.

Timing: every beat's words come from edge-tts `WordBoundary`, so a cue written as
`{"at": "28"}` lands **on that word**. `{"offset": 0.4}` (inside a beat) is relative to the
beat start; at the top level `{"beat": 2, "offset": 0.2}` is relative to beat 2's start.

### 3.1 `figure_row` — one row of people (whole episode)

A continuous choreography across the whole video: the row ticks in, the crowd leaves, one
steps forward, four join, the crowd returns. It is **one preset for the entire episode** —
do not mix it with other presets.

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
  "push":   {"beat": 1, "offset": -0.05},
  "pulse":  {"at": "moves", "offset": -0.10},
  "out":    {"beat": 2, "offset": -0.30},
  "one":    {"beat": 2, "offset": -0.10},
  "n1":     {"at": "eighty", "offset": 0.02},
  "n2":     {"at": "four", "offset": 0.02},
  "swap":   {"at": "thirty", "offset": 0.02},
  "back":   {"beat": 4, "offset": 0.22},
  "cite":   {"beat": 4, "offset": 0.95},
  "last":   {"at": "quieter", "offset": -0.05}
}
```
`numbers` is 1–2 entries: the first shows at `n1`, the second replaces it at `swap`.

### 3.2 `grid_100` — N of 100

A 10×10 field of the same figure, all present at frame 0. At `reveal` the marked cells fill
red one after another (35 ms apart) while the big number lands on the same word.

```jsonc
{"scene": "grid_100",
 "text": "... 28 of every 100 ...",
 "kicker": "KOREA'S COLLEGE ENTRANCE EXAM · 5 YEARS",
 "number": "28",
 "sub": "OF EVERY 100 CHEATING CASES",
 "count": 100, "cols": 10, "marked": 28,
 "cues": {"reveal": {"at": "28", "offset": -0.04},
          "sub": {"at": "100", "offset": 0.12}}}
```
- `marked` may be an integer or a list of cell indices (0 = top-left).
- `cells` (optional) replaces the default scatter pattern (absolute indices, repeating).
- Use this preset when the number is a *share of a population*: 1 in 100, 28 in 100, 3 in 50.

### 3.3 `quiz_minimal` — question, three choices, 3 s ring, red answer

The question **replaces the caption** for this beat (the words highlight in red as they are
spoken). Choices appear 0.12 s apart; the ring counts down 3 s; the correct choice fills red
with an underline and a tick.

```jsonc
{"scene": "quiz_minimal",
 "text": "Your phone is in your bag at the exam. What happens?",
 "kicker": "QUIZ · KOREA'S EXAM",
 "countdown": 3.0,
 "choices": [{"letter": "A", "text": "A warning"},
             {"letter": "B", "text": "That paper is void"},
             {"letter": "C", "text": "The whole exam is void"}],
 "answer": 2}
```
- 2–3 choices, `answer` is a 0-based index.
- The engine adds the silence the countdown needs (`hold`) automatically — do not add it.
- Keep choice text under ~24 characters; it shrinks to fit but 40+ characters looks weak.
- Keep the question under ~55 characters so it stays at 3 lines or fewer.

### 3.4 `bar_compare` — thin proportional bars

```jsonc
{"scene": "bar_compare",
 "text": "Five years, 1,229 cheating cases. Every one was voided.",
 "kicker": "KOREA'S CSAT · 5 EXAMS",
 "emphasis": "1,229", "emphasis_sub": "5 YEARS · ALL VOID",
 "rows": [{"label": "479", "value": 479, "note": "AFTER THE BELL"},
          {"label": "348", "value": 348, "note": "DEVICE NOT HANDED IN", "color": "red"},
          {"label": "286", "value": 286, "note": "SECTION 4 PAPER RULE"}],
 "cues": {"emphasis": {"at": "1,229", "offset": -0.05}}}
```
- 1–6 rows; bar width is `value / max(value)`, so put the biggest number first.
- `note` ≤ 22 characters (it is a 23 px tracked label, right-aligned at x=320).
- `emphasis` is the one number the eye should take away (a total, a multiple, a year count).

### 3.5 `split_vs` — top half vs bottom half

```jsonc
{"scene": "split_vs",
 "text": "Smart glasses were caught twice at a TOEIC. Never at the CSAT.",
 "top":    {"kicker": "MAY 2026 · TOEIC TEST", "number": "2",
            "label": "SMART GLASSES CAUGHT", "figures": 2, "red": 2},
 "bottom": {"kicker": "2022-2026 · KOREA'S CSAT", "number": "0",
            "label": "SMART GLASSES CAUGHT", "color": "red", "figures": 10, "red": 0},
 "divider_label": "VS",
 "cues": {"bottom": {"at": "never", "offset": -0.08}}}
```
- `figures` draws that many little people (`pitch` default 96, `fig_height` 190).
- `red` is how many of them are filled red (the first `red` from the left).
- The bottom half lands on its cue; before that the frame is the top half alone.
- `top_number` / `bottom_number` (optional cues) delay just the big number while its frame
  (kicker, label, little people, the VS rule) is already on screen — use it when the frame
  should be full but the zero has to land on the word ("Zero at the CSAT").

---

## 4. Writing rules that keep the render clean

1. **One idea per beat.** 8–15 words. The whole episode is 18–26 s (≈ 45–60 words).
2. **Say the number the grid or bar shows.** `{"at": "28"}` only works if the beat's text
   contains the token `28` (write digits; edge-tts reads them aloud).
3. **No punctuation tricks.** `—`, `·`, emoji and brackets are not read and break the
   caption clock. Use commas and full stops.
4. **Facts first.** Every number in the JSON must come from a source you can cite in
   `source_note`. Do not round a source into a different claim.
5. **Preset order that reads well:** `grid_100` (hook) → `quiz_minimal` (participation) →
   `bar_compare` (proof) → `split_vs` (turn). Two to four presets per episode; never two
   of the same preset in a row.
6. **The first frame is the poster.** Every preset draws a complete composition at t=0, so
   the hook is visible before the first word. Do not start the episode with a countdown.

---

## 5. Validation

`nfmt.build` refuses a malformed story before spending a TTS call, with a message that names
the field:

```
minimal_icon story: beats[1].choices must list 2 or 3 options
minimal_icon story: beats[2].rows[0].value must be a number
minimal_icon story: beats[0].scene 'grid' is not one of ['figure_row', 'grid_100', ...]
```

Checks performed: JSON shape, 1–14 beats, non-empty `text`, known `scene`, grid `marked ≤
count`, 2–3 quiz choices with an in-range `answer`, 1–6 bars with numeric `value`,
`top`/`bottom` numbers on `split_vs`.

---

## 6. Worked example

`episodes/hs_v3_csat.json` is the reference episode (23.3 s, four presets, five sourced
facts). Copy it, replace the beats, and keep the structure.
