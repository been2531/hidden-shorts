# `morph_rail` story schema (v1) — B(MORPHOGRAM) + C(TIMELINE RAIL)

One JSON file becomes one 35-45 s Short. The Grok bot writes the JSON and nothing else: no Python
edit, no cue times, no frame numbers. `nfmt/morph_rail.py` lays out every frame, times it to the
voice, mixes the audio and runs the gates.

```bash
python3 -m nfmt.morph_rail episodes/hs_mr_default.json --out /workspace/downloads
python3 -m nfmt.morph_rail --check episodes/hs_mr_default.json     # validate only, no TTS
```

---

## 0. The two modes, and why they alternate

The whole episode is **one continuous left-to-right world** with a single rail line as its spine.
Every beat is a station on that line, and the camera pans between stations — there is no cut in
the film.

| mode | what the frame is | belongs to |
|---|---|---|
| `morph` | a crowd of `n` pictograms; `highlight` of them are the ones the beat counts, the big number counts them up, the rest stay light grey | comparison, division, emphasis |
| `rail` | the same count as a station: a node on the spine, a bar filling a 100 % track, mini icons sprouting, the number above | steps, levels, cause, "and then" |

Both modes share the same act — counting a crowd — so a `morph` beat can hand its count to the
next `morph` beat of the same `n` (12 → 99 is one hundred people changing their minds) and a
`rail` beat states the same number as a level. Alternate them: two `morph` beats in a row only
work when the second one continues the first (same `n`, higher `highlight`).

---

## 1. Art direction (not negotiable)

| | |
|---|---|
| Paper | `#FBFBF8` |
| Ink | `#141414` |
| Grey (not counted / labels) | `#9A9A93` |
| Red — the only accent | `#E63946` |
| Type | Poppins ExtraBold (numbers), Poppins Bold (tracked labels) |
| Frame | 1080×1920, 30 fps, caption band bottom at y=1560 |

One red element per moment. The engine decides which one and says so in `build_log.json → beats[].accent`:

- `figures` — the highlighted group is 14 or fewer, so it is drawn red (red area stays under the
  paper gate) and the headline number is ink;
- `headline` — the group is larger than 14, so the figures fill **solid ink** and the number
  carries the red.

A field never uses a hairline outline for "not counted": at the 40-58 px a 100-person field needs,
an outline collapses into mush. Not counted = light grey body, counted = solid.

---

## 2. Top-level fields

```jsonc
{
  "version": 1,
  "id": "default_effect",                     // run folder: runs/nfmt/morph_rail_<id>
  "out_name": "hs_morph_rail_pilot.mp4",
  "voice": "en-US-AndrewMultilingualNeural",  // optional (default)
  "rate": "+8%",                              // optional (default)
  "dur_range": [35.0, 45.0],                  // QA window; refuses anything opening under 35
  "pads": {"lead": 0.34, "gap": 0.44, "tail": 1.00},   // silence around each line
  "encode": {"crf": 18, "preset": "medium", "noise": 0.85},
  "title": ["The Default", "Effect"],          // 1-2 lines, top left, optional
  "cite": "JOHNSON & GOLDSTEIN, 2003",         // small grey line, top right, optional
  "research_checked": "2026-11-19",
  "research_sources": [ ... ],                 // REQUIRED (2+): Stage 1
  "angles": ["consent rate by country", "the controlled experiment", "approval versus action"],
  "source_note": "where every number comes from (not rendered)",
  "beats": [ ... ]                             // 5-7
}
```

`research_sources[]`: `{id, publisher, date, url, fact}` with an `http` url and a `fact` that is the
sentence the beat is built from. A story without two of them is refused before the first TTS call.

---

## 3. A beat

```jsonc
{"say": "In Germany, twelve in a hundred sign up to donate their organs after they die.",
 "mode": "morph", "shape": "person", "n": 100, "highlight": 12,
 "num_label": "12%", "sub_label": "GERMANY", "zoom": 1.02}
```

| field | meaning |
|---|---|
| `say` | the spoken line. It becomes the voice **and** the caption; write it the way it should be read |
| `mode` | `"morph"` or `"rail"` |
| `shape` | `"person"` (default) or `"dot"` |
| `n` | how many pictograms the beat is about, 1-100. The rail's track is 100 wide, so 100 = a full share |
| `highlight` | how many of them the beat counts (0..`n`). The number counts up to this |
| `num_label` | the big number on the canvas: `"12%"`, `"86%"`, `"4%"` (max 9 characters) |
| `sub_label` | the tracked label: ≤ 3 words / 30 characters (`"SIGNED A CARD"`) |
| `zoom` | camera zoom for this beat, 0.90-1.35 (1.00-1.06 is the working range) |

There is **no cue time in the JSON**. The engine finds the number in `say`, and lands the count on
the word that says it.

---

## 4. Writing rules that keep the render honest

1. **Say the number the canvas shows** — `num_label: "12%"` needs `twelve` (or `12`) in `say`.
   The engine matches the label's value to the word; no match means the count falls back to
   mid-line and the build log says so.
2. **Put the number early.** The count lands where the number is spoken; if that is the last word
   of a 20-word line the station stands empty for four seconds. Number in the first third.
3. **One or two numbers per line.** Two numbers in one clause is the "from → to" case
   (`forty two became eighty two`) and the count runs between them. A number in a *different*
   clause (`In one lab, forty two...`) is not a "from".
4. **`highlight` = the number.** 12 of a hundred for 12 %, 99 of a hundred for 99 %. Do not draw
   12 icons for "12 million".
5. **Length: 5-7 beats, 35-45 s.** Measured: Andrew at `+8%` reads ≈ 3.3 words/s, so 110-125
   words of script lands at 35-40 s including the pads.
6. **No `—`, `·`, emoji or brackets in `say`** (not read, and they break the caption clock).
   `·` inside a `sub_label` is fine — labels are never spoken.
7. **`sub_label` never repeats the caption.** If the line says "Denmark asks...", the label is
   `DENMARK`, not `DENMARK ASKS`.
8. **Facts first.** Every number on the canvas comes from `research_sources`; do not round a
   source into a different claim (the pilot says 99 % for 99.98 % and notes it in `source_note`).

---

## 5. What the engine derives, beat by beat

| what | how |
|---|---|
| line start/end, every word | `edge-tts` `WordBoundary` on the padded track (`nfmt.engine`) |
| the count's landing | the word whose value equals `num_label`; landing time = that word's end |
| the count's start value | the "from" number in the same clause, else the previous beat's value when the same `n` grows, else 0. It never counts backwards unless the line says both numbers |
| camera | one pan per beat boundary, 0.32-0.55 s, arriving as the line starts; holds and creeps 3.5 % inside a beat; 1.00 → 1.05 over the episode with a micro drift, so the frame is never dead |
| station fade | a station is lit by camera distance: full when the camera is on it, gone by 780 px. During a pan the incoming station fades in on its own column stagger — no frame between two stations is ever empty |
| the settle wave | 0.22 s after the count lands, the field takes one 7 px wave, left to right |
| the rail ping | 0.18 s after the count lands, one arc leaves the node |
| SFX | pan whoosh, node tick, icon taps, count ping, closing bell (`nfmt.snd`) |

**Motion rules** (owner, 2026-11-19): nothing on screen is ever stretched, squashed or morphed
into another shape. Pictograms are drawn at a fixed size ladder (`SIZES`) and only fade, slide or
fill; a bar is a rectangle that grows; a ring is a ring. Every move is 0.35-0.65 s (`MOTION`) and
lands on a phrase boundary, with a short breath between moves.

---

## 6. Gates (`build_log.json`)

| gate | what it looks at |
|---|---|
| `qa` 14 checks | duration window, −14.5 LUFS, true peak, silence, fps/size, captions in the safe zone |
| `style_gate` | **n90 ≤ 2** · **sat_hi ≤ 0.03** · **bg ≥ 0.35** on 15 real frames (paper, one accent) |
| `text_qc` | every drawn string: ≤ 12 items per frame, ≤ 4 words, ≤ 30 chars, **no two labels overlap**, nothing outside the safe box |
| `opening_gate` | the first frame is a poster: ≥ 1.2 % of it is drawn at 0.00 s |
| `motion_qc` | frame-diff every 0.2 s: no still stretch longer than 2.2 s, the whole diff series logged |
| strips | `tools/morph_rail_sheet.py` → 12 cuts + 2 s full strip + opening strip, opened by eye |

`log["pass"]` is true only when all of them pass.

---

## 7. Worked example

`episodes/hs_mr_default.json` — **The Default Effect**, 35.8 s, 7 beats, Johnson & Goldstein
(Science, 2003) as the only source.

| # | mode | say (start) | canvas | what moves |
|---|---|---|---|---|
| 1 | morph | In Germany, twelve in a hundred sign up... | `12%` GERMANY | 100 grey bodies, 12 fill red as the number counts |
| 2 | morph | In Austria, ninety nine in a hundred are donors... | `99%` AUSTRIA | the same hundred carry 12 over and fill to 99 in ink; the one who opted out stays grey |
| 3 | rail | In Denmark, four in a hundred say yes... | `4%` DENMARK | the spine draws in, the node blooms, a 4 % bar sits at the bottom of a 100 % track |
| 4 | rail | In Sweden, eighty six in a hundred stay in... | `86%` SWEDEN | camera pans along the spine, the bar climbs to 86, icons sprout, the node pings |
| 5 | morph | In one lab, forty two in a hundred said yes... | `42%` OPT IN | a new field, 42 fill |
| 6 | morph | Asked the other way around... eighty two... | `82%` OPT OUT | the same field carries 42 and fills to 82 |
| 7 | morph | In America, twenty eight in a hundred sign a donor card... | `28%` SIGNED A CARD | a fresh field at zero, 28 fill, the episode ends on the number |

Measured on the delivered pilot: 1080×1920 · 30 fps · 35.77 s · −14.5 LUFS · QA 14/14 ·
style n90 2 / sat_hi 0.020 / bg 0.899 · render 26-40 s on the box (target: under 60 s).
