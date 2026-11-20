# `morph_rail` story schema (v1) — the 3호 drafting board

One JSON file becomes one 35-45 s Short. The Grok bot writes the JSON and nothing else: no Python
edit, no cue times, no frame numbers. `nfmt/morph_rail.py` lays out every frame, times it to the
voice, mixes the audio and runs the gates.

Twelve devices now: the five of the pilot, `arc_gauge` (a half-circle scale) and `trend_line` (a
time axis), and five drawing devices (`xray_slice`, `loupe_zoom`, `block_stack`, `branch_ripple`,
`tilt_balance`) whose parameter contract is the beat's `dev` block. Any `country_silhouette` can
carry a red dashed flow to a second country (`link_to`). The first beat is a poster from 0.00 s
(`opening: {"hook": true}`).

```bash
python3 -m nfmt.morph_rail episodes/hs_mr_default.json --out /workspace/downloads
python3 -m nfmt.morph_rail --check episodes/hs_mr_default.json     # validate only, no TTS
```

---

## 0. The world and the twelve devices

Every episode is **one continuous left-to-right world** on cream drafting paper. A micro grid
(25 px minor, 100 px major cell) is drawn in world coordinates, so it flows with the camera; one
thin rail runs across the sheet at y=1430 with a node under every station. The camera pans between
stations and there is never a cut.

A beat says what it means and names the device that shows it:

| device | what the frame is | belongs to |
|---|---|---|
| `grid_100` | a hundred bodies; `highlight` of them fill in as the number counts | shares, rates, "how many of a hundred" |
| `country_silhouette` | the country's own one-line outline (Natural Earth, 1:10m) drawn by the pen, a red pin at the capital; with `link_to` a second silhouette and a thin red dashed flow | one country's number, and where it goes |
| `hbar_compare` | 2-3 full-width horizontal bars on a 100 % rule; this beat's bar is ink, the comparisons are matte | two or three counts of the same thing |
| `scale_balance` | a thin ink beam that tips toward the heavier side, a pan under each end | A against B when the weight is the argument |
| `bubble_pack` | area-proportional circles (radius = R·√share) | a small number against a large one |
| `arc_gauge` | a half circle of ticks on a range, the previous reading kept as a matte arc, a needle that rides the count and stops on one red point | a value with a range: temperature, litres per kilo, efficiency |
| `trend_line` | a time axis with year ticks and a polyline drawn along it to one red end point | how a number moved over the years |
| `xray_slice` | a disc drawn by the pen, a red dashed kerf on the chord, the `part` cap lifted out | a share of a whole that is visibly cut out of it |
| `loupe_zoom` | a field of `field_n` items, a compass ring that finds one, a lens that clears the paper and draws the magnified detail | one in a hundred, the single case, the defect in a batch |
| `block_stack` | a reference block beside a tower that lands floor by floor | a multiple: this many times that |
| `branch_ripple` | one red point, dotted branches to `branch^levels` nodes, ripple rings at the leaves | something that spreads: a referral chain, a network, a flow that fans out |
| `tilt_balance` | a beam on a stand, a pan under each end, tilting to the heavier side | this weighs more than that |

`device` is the only new field a beat needs; `mode: "morph"` / `"rail"` from older stories still
builds (`grid_100` / `hbar_compare`) so nothing already written breaks.

---

## 1. Art direction (not negotiable)

| | |
|---|---|
| Paper | `#F6F3EB` — cream drafting sheet |
| Grid | 25 px / 100 px, ink at 4.5 % / 7 % of the paper |
| Matte | `#DEDED6` — anything that is only the comparison, or the flat silhouette |
| Mid | `#8A8A86` — a comparison's line and its label |
| Ink | `#141414` — the element the sentence is about |
| Red | `#E63946` — **one point per screen**, never a field of it |
| Type | Poppins ExtraBold (numbers), Poppins Bold (tracked labels) |
| Frame | 1080×1920, 30 fps, caption band bottom at y=1560, rail at y=1430 |

The colour law is the channel's identity (owner, 2026-11-19): everything that is not the point of
the sentence is a matte grey silhouette, the point is an ink line, and one red mark — a pin, the
number, or a hairline ring — carries the emphasis. That is what keeps the paper gate
(`n90 ≤ 3`, `sat_hi ≤ 0.03`).

A field never uses a hairline outline for "not counted": at the 40-58 px a 100-person field needs,
an outline collapses into mush. Not counted = matte body, counted = solid.

### The country badge

Any beat may carry a `flag` (ISO 3166 alpha-2). A name row is then **[badge] COUNTRY**, one line:
a 56 px disc on the left, the name at 34 px Poppins Bold tracking 7 in `#8A8A86`.

The badge is drawn from vectors — never an image, never an emoji — in the sheet's own tones
(black/navy/blue → ink, green/gold/orange → the mid grey, red → the one red, white → paper). The
disc is clipped to a circle with a hair of paper and a 1.2 px ink rim. `FLAG_BANDS` holds the band
flags, `FLAG_NORDIC` the crosses, and these have a recipe: `DE IN NL PL ES RU HU BG ID FR IT BE NG
PE DK SE FI NO IS CH JP KR CN TR GB US CA IE`. (`IN` is the band recipe saffron/white/green in the
sheet's tones, plus one ink chakra ring — the mark the tones cannot carry.) A code with no recipe
draws a neutral globe and the build log notes it — **a canvas never shows a country's wrong flag.**

### The country silhouette

`flag` on a `country_silhouette` beat draws that country from `nfmt/assets/country_shapes.json`
(215 countries, Natural Earth 1:10m, public domain, simplified to under two pixels at the drawn
scale and smoothed once). The largest landmass sets the fit, so Denmark keeps its islands and the
United States does not shrink to fit Alaska; island rings are drawn as separate strokes (the pen lifts
between them — joining them drew a line across the page), and a ring more than half a landmass away
from the main one is dropped, so a US outline is the lower 48 and a Japanese one keeps Hokkaido. The
outline is drawn by the pen in 0.55 s, filled
matte, and the capital carries a red pin (`pin: [lon, lat]` in the asset's own hundredths — `[-11207, 3345]` is Phoenix — overrides it). Rebuild the asset with
`tools/build_country_shapes.py <ne_10m_countries.geojson> nfmt/assets/country_shapes.json`.

### The dashed flow (`link_to`)

A `country_silhouette` beat may say where its number goes. `link_to` (or its alias `geo_flow`) adds
a second, smaller silhouette on the right and one thin red dashed flow from the first country's
right edge to the whitespace just in front of the second:

```jsonc
{"say": "Mexico ships forty eight in a hundred of all the avocados that cross a border...",
 "device": "country_silhouette", "flag": "MX", "n": 48, "num_label": "48%",
 "sub_label": "OF WORLD EXPORTS",
 "link_to": {"flag": "US", "label": "UNITED STATES", "curve": 0.32, "gap": 44}}
```

| field | meaning |
|---|---|
| `flag` | REQUIRED. The destination country; it needs a silhouette in the asset and must differ from the beat's own |
| `label` | optional name under the destination, drawn as a small name row with its badge (≤ 3 words / 30 chars) |
| `pin` | optional `[lon, lat]` × 100 inside the destination; no pin is drawn by default |
| `curve` | 0.0-0.8: how far the quadratric bulges away from the straight chord (default 0.34) |
| `gap` | 18-90 px: where the head stops, before the destination's own box (default 42) |

Nothing about the curve is authored: the engine fits the source into the left of the art band and
the destination into the right, leaves a real gap between them, starts the stroke outside the
source outline, lands the head `gap` px before the destination, and clamps the bulge so the whole
stroke stays inside the band. One flow per beat (give a second destination its own beat).

### The arc gauge

```jsonc
{"say": "Every kilogram of them costs about two thousand litres of water...",
 "device": "arc_gauge", "num_label": "2,000 L", "sub_label": "WATER PER KILO",
 "gauge": {"min": 0, "max": 2500, "prev": 0, "major": 500, "minor": 100, "value": 2000}}
```

A half circle over the art band: the scale arc, a major tick every `major` (2-13 of them) and a
minor tick every `minor`, the `min` and `max` printed at the two ends, and the previous reading
kept as a matte arc between `prev` and `value`. The needle rides the count from `prev` and stops on
one red point on the scale. `value` defaults to the number the label shows, so the needle can never
point at a number the canvas does not name; `prev` is the value the beat before left behind, and it
is drawn rather than assumed.

### The trend line

```jsonc
{"say": "America now eats almost four kilograms of them a person, up from one in 2001.",
 "device": "trend_line", "num_label": "3.6 KG", "sub_label": "PER PERSON",
 "trend": {"start_year": 2001, "end_year": 2018, "start": 1.2, "end": 3.6,
           "min": 0, "max": 4.2, "knots": 5, "ease": 1.7}}
```

A time axis with a tick and a year label under it, and a polyline drawn from the first year to the
last along the value scale. The chart arrives as a matte guide with the station, the ink line draws
over it in one move, and the end carries one red point; the big number is the same end value, and
it counts from `start`. `points: [[year, value], ...]` (2-6, years strictly rising) draws the real
series; without it the line runs from `start` to `end` on `ease` (1 = straight, >1 = the later
years carry the rise) with `knots` knots (2-6). `min` / `max` set the vertical scale (default 0 to
1.08 × the top value). The label's number must be the end value — the point and the number are one
value, and the build refuses a story where they disagree.

### The five drawing devices (`dev`)

These five come from the demo the owner approved on 2026-11-19 (`work/hs_mr_5ideas/`). Each one is
a pure function of `u` = 0 -> 1 across **its own spoken sentence** (first word to last word plus a
breath), so every stage is a fraction of that sentence and any wording length works. The camera
does not have to move for them: the drawing is the motion. All five keep one red mark (the kerf,
the compass ring, the measure, the root, the settled end), so the number is drawn in ink.

| device | `dev` block | rule |
|---|---|---|
| `xray_slice` | `{part, of, shape:"disc"}` | `0.5 <= part <= of/2`; the cap's area is solved from the chord (`(theta-sin theta)/2pi = part/of`) and its slide is its own depth. If `num_label` is a percent it must equal `100*part/of` |
| `loupe_zoom` | `{field_n, cols, pitch, field_shape, highlight_idx, lens_r, zoom_shape}` | `field_n` 4-400, `cols` 2-20, `pitch` 34-62 px (auto-squeezed to the band), `lens_r` 96-170; the lens is re-seated inside the band so its ring never touches the name row or the rail |
| `block_stack` | `{floors, ref_floors, block_w, gap}` | `floors` 2-12 and **equal to `n`**: the stack counts its own landed floors, so the tower, `n` and the number are one count |
| `branch_ripple` | `{branch, levels}` | `branch` 2-4, `levels` 1-3, `branch^levels <= 100` and equal to the label's number: the number is the node count |
| `tilt_balance` | `{left_val, right_val, left_label?, right_label?}` | `left_val >= 0.1`, `right_val >= 1.2 x left_val`; the beam tilts up to 11.5 degrees, further for a bigger ratio |

```jsonc
{"say": "Twenty two in a hundred. The pen draws all of it, then a red cut lifts out the part the world actually recycles.",
 "device": "xray_slice", "n": 100, "num_label": "22%", "sub_label": "FORMALLY RECYCLED",
 "dev": {"part": 22, "of": 100}}

{"say": "Every motor and magnet needs rare earths, and old electronics meet just one in a hundred of that demand.",
 "device": "loupe_zoom", "n": 100, "num_label": "1%", "sub_label": "OF RARE EARTHS",
 "dev": {"field_n": 100, "cols": 10, "pitch": 50, "highlight_idx": 37, "lens_r": 150}}

{"say": "The waste grows faster than the recycling built to take it, and the gap keeps opening, five times faster now.",
 "device": "block_stack", "n": 5, "num_label": "5x", "sub_label": "FASTER THAN RECYCLING",
 "dev": {"floors": 5, "ref_floors": 1}}

{"say": "Eight in a hundred of that waste is shipped across a border, and most of it moves from rich countries to poor ones.",
 "device": "branch_ripple", "n": 8, "num_label": "8%", "sub_label": "CROSSED A BORDER",
 "dev": {"branch": 2, "levels": 3}}

{"say": "One tonne of old electronics holds about a hundred times the gold of a tonne of gold ore.",
 "device": "tilt_balance", "n": 100, "num_label": "100x", "sub_label": "GOLD IN WASTE",
 "dev": {"left_val": 1, "right_val": 100, "left_label": "ORE", "right_label": "OLD PHONES"}}
```

Stage times, as fractions of the sentence (nothing is authored in the JSON):

| device | 0.0 - 0.5 | 0.5 - 1.0 |
|---|---|---|
| `xray_slice` | contour drawn 0.02-0.44, matte wash in at 0.38, cap drawn 0.40-0.52 | red kerf 0.60-0.70, the cap clears and slides out 0.72-0.86 |
| `loupe_zoom` | field in a diagonal wave 0.02-0.24, the found item turns ink at 0.24, compass arc 0.26-0.46 | lens clears 0.50-0.62, the magnified detail draws 0.56-0.80, a hairline ripple closes 0.86-1.0 |
| `block_stack` | ground line 0.02-0.12, the reference block 0.02-0.14 | floors land 0.18-0.62 one at a time, the red measure 0.84-0.94 |
| `branch_ripple` | the red root blooms 0.02-0.12, level 1 strokes 0.16+, level 2 0.36+ | every leaf pushes ripple rings 0.68-1.0 |
| `tilt_balance` | stand 0.02-0.13, beam 0.08-0.20, pans 0.14-0.22, the light weight drops 0.16 | the heavy weight drops 0.36-0.46 and the beam settles 0.44-0.66, the level line 0.72-0.86, the red dot 0.64-0.76 |

`block_stack` is the one device whose number is not word-clocked: it counts the floors it has
landed, so the tower and the number can never disagree. Say its number late in the line (60 % or
later) so the count and the voice arrive together.

---

## 2. Top-level fields

```jsonc
{
  "version": 1,
  "id": "default_effect",                     // run folder: runs/nfmt/morph_rail_<id>
  "out_name": "hs_morph_rail_v2_pilot.mp4",
  "voice": "en-US-AndrewMultilingualNeural",  // optional (default)
  "rate": "+8%",                              // optional (default)
  "dur_range": [35.0, 45.0],                  // QA window; refuses anything opening under 35
  "pads": {"lead": 0.34, "gap": 0.44, "tail": 1.00},   // silence around each line
  "encode": {"crf": 18, "preset": "medium", "noise": 0.85},
  "opening": {"hook": true, "by": 0.20},     // optional: the first frame is the poster
  "title": ["The Default", "Effect"],          // 1-2 lines, top left, optional
  "cite": "JOHNSON & GOLDSTEIN, 2003",         // small grey line, top right, optional
  "research_checked": "2026-11-19",
  "research_sources": [ ... ],                 // REQUIRED (2+): Stage 1
  "angles": ["consent rate by country", "the controlled experiment", "approval versus action"],
  "source_note": "where every number comes from (not rendered)",
  "beats": [ ... ]                             // 5-7
}
```

### The opening hook

`opening: {"hook": true, "by": 0.20}` (the default) makes the first beat a **poster**: at 0.00 s its
art is already drawn and its number is already the value the line names, so no frame opens on an
outline waiting for a number or a number waiting for an outline. The `by` window is 0.05-0.35 s and
`hook_gate` measures the delivered file inside it (number and art both present at 0.02, 0.10 and
0.20 s). `{"hook": false}` restores the old arrival, where the count lands on the first line's word.

`opening: {"hook": "sketch", "by": 0.20}` (owner, 2026-11-19) is for a first beat long enough — five
seconds or more — that a finished poster would sit still: the **number** is still the poster (the
line's value, complete at 0.00 s, with the name row, the rail and the grid), but the **art is drawn
across the opening line** instead of arriving finished. A `country_silhouette` lays its outline at
one pen speed, the matte wash comes in behind the pen and the pin blooms as the ring closes; a
`link_to` beat stages source outline → destination → dashed flow; a drawing device runs its own `u`
on the same line. Nothing is authored: the drawing's span is `beat.b - 0.60`, i.e. the line minus a
breath. `sketch_gate` measures the delivered file: the number carries ink at 0.02 / 0.10 / `by`, and
the ink inside the art box keeps growing from the first stroke to the middle of the line and is at
least 3 % before the line ends (a finished poster fails that growth test).

`research_sources[]`: `{id, publisher, date, url, fact}` with an `http` url and a `fact` that is the
sentence the beat is built from. A story without two of them is refused before the first TTS call.

---

## 3. A beat

```jsonc
{"say": "In Denmark, four in a hundred say yes, because the form asks them first.",
 "device": "hbar_compare", "shape": "person", "n": 4,
 "num_label": "4%", "sub_label": "DENMARK", "flag": "DK", "zoom": 1.0,
 "rows": [{"label": "AUSTRIA", "val": 99, "flag": "AT"}]}
```

| field | meaning |
|---|---|
| `say` | the spoken line. It becomes the voice **and** the caption; write it the way it should be read |
| `device` | `grid_100` · `country_silhouette` · `hbar_compare` · `scale_balance` · `bubble_pack` · `arc_gauge` · `trend_line` |
| `shape` | `"person"` (default) or `"dot"` (grid_100 only) |
| `n` | how many the beat is about, 1-100. On the grid it is the field size; everywhere else it is this beat's own share |
| `highlight` | grid_100 only: how many of the field the beat counts (0..`n`) |
| `num_label` | the big number on the canvas: `"12%"`, `"86%"`, `"4%"` (max 9 characters). Decimals and a sign are kept: `"+1.5°C"`, `"3.6 KG"`, `"2,000 L"` |
| `sub_label` | the tracked label: ≤ 3 words / 30 characters (`"SIGNED A CARD"`) |
| `flag` | optional ISO 3166 alpha-2. Draws the round badge in front of `sub_label`; **required** for `country_silhouette` |
| `pin` | optional `[lon, lat]` × 100 — the units of `nfmt/assets/country_shapes.json` (`[-11207, 3345]` = Phoenix, `[13969, 3569]` = Tokyo); default: the capital |
| `zoom` | camera zoom for this beat, 0.90-1.35 (1.00-1.06 is the working range) |
| `rows` | `hbar_compare`: 1-2 comparisons `[{label, val, flag}]` — this beat's own row is added last, in ink |
| `versus` | `scale_balance`: the other side of the beam `{label, val, flag}` (own side = this beat) |
| `rows` | `bubble_pack`: the other bubbles `[{label, val, flag}]` (own bubble = this beat, the key) |
| `gauge` | `arc_gauge`: `{min, max, prev, value?, major?, minor?}` — the scale, the previous reading, and where the needle lands (`value` defaults to the label's number) |
| `trend` | `trend_line`: `{start_year, end_year, start, end, points?, knots?, ease?, min?, max?, years?}` — the series, its vertical scale and the years that get a tick |
| `link_to` | `country_silhouette` only: `{flag, label?, pin?, curve?, gap?}` — a second silhouette and the dashed flow to it (alias: `geo_flow`) |

If a comparison device carries no `rows` / `versus`, the engine uses the **station before it** —
so "Denmark 4" after "Austria 99" needs nothing but the two beats.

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
4. **`highlight` = the number** (grid_100). 12 of a hundred for 12 %, 99 of a hundred for 99 %. Do
   not draw 12 icons for "12 million".
5. **Pick the device by the argument, not by variety**: a rate of a hundred → `grid_100`; one
   country's rate → `country_silhouette`; two or three countries side by side → `hbar_compare`;
   "this weighs more than that" → `scale_balance`; a small number against a huge one →
   `bubble_pack`. Five devices across seven beats is the working rhythm of the pilot.
6. **Length: 5-7 beats, 35-45 s.** Measured: Andrew at `+8%` reads ≈ 3.3 words/s, so 110-125
   words of script lands at 35-40 s including the pads.
7. **No `—`, `·`, emoji or brackets in `say`** (not read, and they break the caption clock).
   `·` inside a `sub_label` is fine — labels are never spoken.
8. **`sub_label` never repeats the caption.** If the line says "Denmark asks...", the label is
   `DENMARK`, not `DENMARK ASKS`.
9. **Facts first.** Every number on the canvas comes from `research_sources`; do not round a
   source into a different claim (the pilot says 99 % for 99.98 % and notes it in `source_note`).
10. **A gauge or a trend names one value.** The label's number is the needle's `value` / the
    trend's `end`; the build refuses a story where the two disagree. Say it as the words come out
    — `"3.6 KG"` is spoken as "almost four kilograms" and the landing is the nearest spoken
    number, never the year in "since 2001".
11. **The `link_to` label is not the caption.** It is the destination's name (`UNITED STATES`),
    never a repeat of the line — same rule as `sub_label`.

---

## 5. What the engine derives, beat by beat

| what | how |
|---|---|
| line start/end, every word | `edge-tts` `WordBoundary` on the padded track (`nfmt.engine`) |
| the count's landing | the word whose value equals `num_label`; landing time = that word's end |
| the count's start value | the "from" number in the same clause, else the previous beat's value when the same `n` grows, else 0. It never counts backwards unless the line says both numbers |
| when the number appears | not at arrival: a count that starts from nothing draws no zero, so the number arrives with the count's first unit and lands on its word. A carried value (the beat before's number) is on screen from arrival. This is what removed the pilot's "0 % waiting" (owner, 2026-11-19) |
| camera | one pan per beat boundary, 0.32-0.55 s, arriving as the line starts; holds and creeps 3.5 % inside a beat; 1.00 → 1.05 over the episode with a micro drift, so the frame is never dead |
| the grid | 25 px / 100 px cells in world coordinates, drawn under the camera — the pan itself reads as travel |
| the rail | one 2.4 px ink line across the sheet at y=1430, a node at every station; the current one grows a ring |
| station fade | a station is lit by camera distance: full when the camera is on it, gone by 780 px. During a pan the incoming station is already laid out, so no frame between two stations is ever empty |
| the settle wave | 0.22 s after the count lands, a grid field takes one 7 px wave, left to right |
| grid_100 | the counted faces fill in the seeded order; over 14 of them fill solid ink so the red stays under the paper gate |
| country_silhouette | the outline is drawn by the pen in 0.55 s from arrival, the matte fill comes with it, the red pin blooms as the pen closes |
| hbar_compare | the chart (labels, axis, 100 % rule) arrives during the pan, like the crowd, so no transition is an empty sheet; the value labels wait for arrival; the comparisons grow in 0.5 s and this beat's bar grows with the count; the value at each bar's end follows its bar |
| scale_balance | the beam arrives level and tips over 0.5 s to `±8° × (own − other) / max`, the heavier pan riding lower; the pans stay level |
| bubble_pack | the rings arrive with the station; the key circle grows with the count, radius = `182·√(share/max)` so the AREA is the share |
| country_silhouette + link | source outline drawn by the pen, destination outline in the mid grey one stagger later, the dashed stroke laid down by the pen to the landing point, the head at completion; the source pin blooms as the pen closes |
| arc_gauge | the scale and its ticks arrive with the station, the matte arc holds the previous reading, the needle rides the count (spring) onto the value, the red point blooms as it lands |
| trend_line | the axis and year ticks arrive with the station, the chart arrives as a matte guide, the ink polyline draws along it in one move ending on the word, then the red end point |
| SFX | pan whoosh, node tick, icon taps, count ping, closing bell (`nfmt.snd`) |

**Motion rules** (owner, 2026-11-19): nothing on screen is ever stretched, squashed or morphed into
another shape. Pictograms are drawn at a fixed size ladder (`SIZES`) and only fade, slide or fill;
a bar is a rectangle that grows; a bubble is a circle that grows; a beam tips; an outline is drawn
by the pen. Every move is 0.35-0.55 s (`MOTION`) and lands on a phrase boundary, with a short
breath between moves.

---

## 6. Gates (`build_log.json`)

| gate | what it looks at |
|---|---|
| `qa` 14 checks | duration window, −14.5 LUFS, true peak, silence, fps/size, captions in the safe zone |
| `style_gate` | **n90 ≤ 3** · **sat_hi ≤ 0.03** · **bg ≥ 0.35** on 15 real frames (drafting paper, one accent) |
| `text_qc` | every drawn string: ≤ 12 items per frame, ≤ 4 words, ≤ 30 chars, **no two labels overlap**, nothing outside the safe box, and **no string on a drawn object** (badge disc, bar, bubble, silhouette, crowd, pan — 2500+ obstacles per film; a number inside its own bubble or bar is declared and allowed) |
| `layout_qc` | pure geometry on the beat plan, before a frame is drawn: number and name row inside the safe box, the device's art inside its band, bars inside the sheet, bubbles inside the frame, the balance clear of the rail |
| `opening_gate` | the first frame is a poster: ≥ 1.2 % of it is drawn at 0.00 s |
| `hook_gate` | the 0.2 s hook on the delivered file: the opening beat's number and its art both carry ink at 0.02, 0.10 and 0.20 s (skipped when `opening.hook` is off, and when it is `"sketch"` — that opening is measured by `sketch_gate`) |
| `sketch_gate` | `opening.hook: "sketch"` only: the number carries ink at 0.02 / 0.10 / `by`, the art ink grows at least 1.6× between `by` and the middle of the line and is ≥ 1 % there, and reaches ≥ 3 % before the line ends — the poster number, with the drawing alive |
| `motion_qc` | frame-diff every 0.2 s: no still stretch longer than 2.2 s, the whole diff series logged |
| strips | `tools/morph_rail_sheet.py` → 12 cuts + 2 s full strip + opening strip, opened by eye |
| `geometry` + `tools/morph_rail_verify.py` | the build log declares the screen box of every element at two times per station; the tool decodes the delivered mp4 and measures those exact places: badge is a round disc of the right size whose coloured pixels are all on the one red hue, the name's glyph height is 0.72 × its font size and spans its box, the number is where it says, the art carries ink, a bar's drawn length is its declared share, a bubble's ring is at its declared radius, the pin is red, the beam runs between its declared ends, the gauge's needle runs from its hub to its tip and its red point is red, the trend line is drawn along its declared polyline with a red end point, the dashed flow is red along its declared curve, and `n90 / sat_hi / bg` hold on a 0.5 s grid |

`log["pass"]` is true only when all of them pass.

---

## 7. Worked example

`episodes/hs_mr_default.json` — **The Default Effect**, 35.77 s, 7 beats, Johnson & Goldstein
(Science, 2003) as the only source, all five devices.

| # | device | say (start) | canvas | what moves |
|---|---|---|---|---|
| 1 | country_silhouette | In Germany, twelve in a hundred sign up... | `12%` [DE] GERMANY | the outline is drawn, the matte fill comes with it, the Berlin pin blooms, the count lands on "twelve" |
| 2 | bubble_pack | In Austria, ninety nine in a hundred are donors... | `99%` [AT] AUSTRIA, 12% [DE] | the rings arrive, the 99 % circle grows to √99 against Germany's 12 % |
| 3 | hbar_compare | In Denmark, four in a hundred say yes... | `4%` [DK] DENMARK, [AT] AUSTRIA 99% | the chart arrives, Austria's 99 % bar stands matte, Denmark's 4 % ink bar grows to its share |
| 4 | scale_balance | In Sweden, eighty six in a hundred stay in... | `86%` [SE] SWEDEN, 4% [DK] | the beam arrives level and tips to Sweden as the number lands |
| 5 | grid_100 | In one lab, forty two in a hundred said yes... | `42%` OPT IN | 42 of the hundred fill |
| 6 | grid_100 | Asked the other way around... eighty two... | `82%` OPT OUT | the same hundred carry 42 and fill to 82 |
| 7 | hbar_compare | In America, twenty eight in a hundred sign a card... | `28%` [US] SIGNED A CARD, [APPROVE] 85% | the 85 % approval bar stands matte above the 28 % ink bar |

Measured on the delivered pilot: 1080×1920 · 30 fps · 35.77 s · −14.5 LUFS · QA 14/14 · style
n90 2 / sat_hi 0.020 / bg 0.847 over 72 frames · text_qc 0 overlaps / 0 strings on graphics ·
motion_qc longest still 0.0 s · render 33-61 s on the box (target: under 90 s).

`tools/morph_rail_verify.py` on the delivered file (16 station samples): the six badges measured as
discs of 29-57 px with 0.98-1.00 of coloured pixels on the red hue, the labels at 19-26 px glyph
height for 27-36 px fonts, the numbers 129-152 px for 176-203 px, the art boxes 0.02-0.49 ink, the
bars drawn within 2 px of their declared share (99 % → 900/898 px, 4 % → 36/36 px, 85 % → 816/814
px, 28 % → 269/268 px), both bubble rings 0.99-1.00, the pin red at 312-318 px, the beam 5/5.

### The v3 demo — the opening hook, the dashed flow, the gauge and the trend

`episodes/hs_mr_v3_demo.json` — **The Hidden Side of Avocados**, 37.57 s, 5 beats, and the one story
where all four v3 features are on screen:

| # | device | say (start) | canvas | what moves |
|---|---|---|---|---|
| 0 | country_silhouette + `link_to: US` | Mexico ships forty eight in a hundred of all the avocados that cross a border... | `48%` [MX] OF WORLD EXPORTS, [US] UNITED STATES | the **hook**: at 0.00 s the outline, the destination, the red dashed flow and `48%` are all already there (the poster, complete by 0.20 s) |
| 1 | hbar_compare | In America, ninety in a hundred of the avocados on the shelf come from Mexico... | `90%` [US] FROM MEXICO, ELSEWHERE 10% | the chart arrives, Mexico's bar grows with the count |
| 2 | arc_gauge | Every kilogram of them costs about two thousand litres of water... | `2,000 L` WATER PER KILO, 0 L … 2,500 L | the needle rides the count from 0 and stops on the red point at 2,000 |
| 3 | trend_line | America now eats almost four kilograms of them a person, up from one in 2001. | `3.6 KG` PER PERSON, 2001 … 2018 | the axis and the matte guide arrive, the ink line draws to the end, the red point and the count land |
| 4 | grid_100 | Seventy three in a hundred of Mexico's avocados come from one state... | `73%` [MX] ONE STATE | 73 of the hundred fill |

Measured on the delivered file: 1080×1920 · 30 fps · 37.57 s · −14.5 LUFS · QA 14/14 · style
n90 2 / sat_hi 0.017 / bg 0.857 · text_qc 0 overlaps / 0 strings on graphics / 11 items in the
busiest frame · layout_qc pass · motion_qc longest still 0.0 s · `hook_gate` number ink 0.51 and art
ink 0.11 at 0.02, 0.10 and 0.20 s · render 50-58 s on the box. `tools/morph_rail_verify.py`: every
station's number, art, pin/needle/red point and declared stroke measured where the log says, bar
lengths within 2 px, and the dashed flow red at 26/26 samples along its curve.

### The 5-device episode — the ported drawing devices in one film

`episodes/hs_mr_5devices.json` — **What We Throw Away** (UNITAR/ITU *Global E-waste Monitor 2024*
and the UNEP e-waste gold comparison), 40.09 s, 6 beats: the five drawing devices ported from the
approved demo plus one `grid_100` to prove the older devices still build beside them.

| # | device | `dev` | canvas | what moves |
|---|---|---|---|---|
| 0 | `xray_slice` | `{part: 22, of: 100}` | `22%` FORMALLY RECYCLED | the 2022 e-waste mass is one disc, and the 22 % that is formally recycled is the cap lifted out; the hook makes that the 0.00 s poster |
| 1 | `loupe_zoom` | `{field_n: 100, cols: 10, highlight_idx: 37, lens_r: 150}` | `1%` OF RARE EARTHS | a hundred items draw in a diagonal wave, the compass ring finds one, the lens clears the paper and the magnified item is drawn inside it |
| 2 | `block_stack` | `{floors: 5, ref_floors: 1}` | `5x` FASTER THAN RECYCLING | the reference block stands, then five floors land one at a time; the red measure marks one block; the number counts the landed floors |
| 3 | `branch_ripple` | `{branch: 2, levels: 3}` | `8%` CROSSED A BORDER | one red root, dotted strokes to 2 then 4 then 8 nodes, every leaf pushing a ripple ring |
| 4 | `tilt_balance` | `{left_val: 1, right_val: 100}` | `100x` GOLD IN WASTE | both weights drop, the beam answers to 11 degrees, a dashed level line shows where it started, one red dot pins the heavy end |
| 5 | `grid_100` | — | `42%` EUROPE | 42 of the hundred fill, the older device unchanged |

Measured on the delivered file: 1080×1920 · 30 fps · 40.09 s · −14.5 LUFS · QA 14/14 · style n90 3
/ sat_hi 0.017 / bg 0.831 · text_qc 0 overlaps / 0 strings outside / 0 strings on graphics / 7
items in the busiest frame · layout_qc pass · motion_qc longest still 0.0 s · `hook_gate` number ink
0.52, art ink 0.58 at 0.02-0.20 s · render 34 s. `tools/morph_rail_verify.py` on all 12 declared
station samples: every number and art box where the log says, the lens ring inside the band, the
beam along its declared (tilting) line 5/5, and `n90 / sat_hi / bg` held on an 80-frame grid.

Note for whoever writes the next story: `block_stack`'s number is the floors it has landed, so say
its number late (60 % of the line or later) and the voice and the count arrive together. A
`branch_ripple` number is its node count, and a `xray_slice` percent is the cap's share.

### The second production episode — the sketch opening, three devices

`episodes/hs_mr_ep02_ai_power.json` — **The Grid Behind the Answer** (AI's electricity bill: CSO,
IEA, LBNL, PJM, NYSERDA), 37.4 s, 6 beats, the three devices the episode needs and nothing else:
`country_silhouette` (three times, once with `link_to`), `tilt_balance`, `block_stack`.

| # | device | canvas | what moves |
|---|---|---|---|
| 0 | `country_silhouette` IE | `23%` DATA CENTRES | the **sketch opening**: `23%`, the name row, the rail and the grid at 0.00 s, then the pen draws Ireland across the line, the wash follows it and the pin blooms as the ring closes |
| 1 | `country_silhouette` US | `12%` BY 2028 | 4 % is on screen at arrival (today's share), counts to 12 on "twelve", the outline drawn with it |
| 2 | `tilt_balance` | `65x` BY 2027, ONE HOME / ONE RACK | stand, beam and pans arrive with the station, the home weight drops, the rack drops, the beam answers to ~11°, one red dot on the heavy end |
| 3 | `block_stack` | `11x` RACK POWER | ground and reference block arrive with the station, eleven floors land one at a time, the number counts them |
| 4 | `country_silhouette` CA + `link_to: US` | `20%` NEW YORK POWER, NEW YORK CITY | Canada's outline, the pin, the US outline and the red dashed flow from Quebec to the city |
| 5 | `block_stack` | `9x` GRID PRICE | the same tower, nine floors: the PJM capacity price from $28.92 to $269.92 |

Measured on the delivered file: 1080×1920 · 30 fps · 37.38 s · −14.5 LUFS · QA 14/14 · style
n90 2 / sat_hi 0.003 / bg 0.812 (build gate, 15 frames; the verifier's 75-frame grid: sat_hi 0.004,
bg 0.808) · text_qc 0 overlaps / 0 on graphics / 0 outside · layout_qc pass ·
motion_qc longest still 0.0 s · `sketch_gate` number ink 0.51 at 0.02 s, art ink 0.4 % → 4 % →
56 % across the line · `tools/morph_rail_verify.py` PASS on all 12 declared samples (the dashed
flow red 26/26 along its curve).
