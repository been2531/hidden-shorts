# HS shorts formula

Source of truth: `brand/hs_formula.json` (thresholds + sources per rule).
Enforced for **every 2D episode** before any render by `flat2d/formula.py`
(called from `tools/story_2d.run_story_2d`), plus title/hook checks at story
time (`hs_pipeline/modules/topic_story.validate_story`). Distilled read-only
from existing studies; no new channel research.

| Rule | What the gate checks | Sources |
|---|---|---|
| Hook (question-first, default) | first SFX <= 0.5 s, first visible event <= 0.5 s, hook text by 0.15 s and ends with `?`, principle part visible (photo peeled, >= 50 % of its outline in the lens) by 1.2 s | hookbench (결과 먼저, 첫 프레임 훅 자막), pro_style (headline at frame 0), owner 2026-11-17 |
| Re-hook | no gap > 3 s without an SFX, label, cut, ping, state change or scan | hookbench (0.5–3 s 시각 변화), pro_style (2–3 s per visual) |
| Camera | <= 4 shots, each >= 2.5 s, hard cuts only at shot starts, one single-direction push per shot, zoom rate <= 0.12/s, push <= 1.25x | pro_style (hard cuts, slow 3–5 % Ken Burns, no punches), GlobeFlip QC (CAM_LOCKED_OR_SINGLE, monotone hold push) |
| Payoff | chain links in order, >= 0.4 s apart; payoff by 75 % of runtime and held >= 1.5 s | naro (step-by-step cross-section), pro_style (hold verdict 1.5 s), 2d study (one moving idea) |
| Length | 12–18 s | 2d study (11–21 s band), global study (loop hits 5–18 s) |
| Loop | last frame pose = frame 0, photo fully back (reverse wipe) and the hook question back on screen (`hook_reprise` label); pixel seam (first vs last frame) <= 0.5 after render | next6 loopEnd, hookbench (루프), pro_style (no CTA), GlobeFlip loop-rhyme |
| Text | <= 1 label per beat, labels <= 3 words (hook <= 5), >= 28 px @1080 (hook >= 64), inside top 192 / bottom 1500 px @1920 | naro (28 px floor, 2–4 words), 2d study (light labels), GGT README safe area |
| SFX | SFX on the hook event and within 0.15 s of every chain link; -14 LUFS | owner (click-off CLACK), pro_style (faint bed) |
| Title | `<Object>: Why/How <literal question>` + emoji, <= 60 chars | backlog (keyword first, 🤔), global study ("How Gas Pumps Know When To Stop") |

## Engine support

- `camera.mode: "shots"` (flat2d/camera2d.py): one slow push per beat, hard
  cut at each beat start (`cut` frames; jolt / part-snap gates exempt them),
  last shot pushes exactly onto frame 0's pose. `beat.shot_pose:
  "opening_real"` starts a shot on the registered photo pose.
- `opening_real.scan_s` / `scan_ease: "sine"`: peel timing (hs_102: 0.30→0.95 s,
  the line visibly travels), reverse peel in the last `scan_s` (loop).
- Resets of state happen only on hard cuts or under the full photo (the
  part-snap gate allows exactly those).
- Orphan fragments (`flat2d/visibility.py`): a part clipped by the lens to
  < 25 % of its outline and touching nothing well-visible is hidden for the
  whole shot; gate `orphan line fragment` fails any that is still drawn.
- SFX kinds `clack` (click-off) and `hiss` (air into the hole) in overlay_qc/audio.py.

## v2 (2026-11-17, after the independent review of hs_102 v4: 5/10)

| Review finding | Root cause | v2 rule / gate (brand/hs_formula.json) | Engine change |
|---|---|---|---|
| Dead air 10-14 s | the re-hook gate counted pings, tick SFX and ambient flow as "events" (v4 payoff had a ping + tick every 0.8 s, so a 4 s static stretch passed) | `rehook`: only salient changes count (state-var onsets/settles, label in, cut, chain link, scan) - max gap 2.5 s; `payoff.static_tail_max_s` 1.5 | `formula.salient_events()` |
| Sound too sparse | SFX only on a few beats, no beds | `sfx`: every state change has an SFX within 0.2 s or a bed drives it; >= 2 SFX per shot; no silence > 1.0 s (SFX or active bed); drone bed present | `flat2d/sound.py` beds from the scene itself: gurgle (fluid flows), whistle (air/signal flows), suction (progress vars, while rising); `overlay_qc/audio.py` bed synthesis + new SFX (pop, drip, slosh) |
| Hand vanishes / shape pops at the peel | the photo's hand had no 2D counterpart; nothing registered the drawing to the photo before the peel | `transition`: outline drawn on the photo >= 0.15 s before the peel; hand line fades only >= 0.4 s after the reveal | `trace_2d.hand_part` (skin mask, border-touching, moderate saturation -> open ivory line, var `hand`); auto `hand` track; `render.outline_layer` over the photo |
| Glow not visible | key glow too thin for a phone | `glow`: redness contrast >= 0.30 at the reveal / when the part acts (v4 measured 0.17-0.20) | per-part `glow_gain` (asset), checked on rendered frames (`formula.glow_gate`) |
| Linkage too small | close-up framed the whole chamber | `size`: each moving principle part >= 4.5 % W while it acts | measured as sqrt(L x max(S, L/4)) on screen |
| Cuts into floating lens masks | close-ups used a smaller ringed magnifier | `camera.lens_constant`: hard cuts stay (pro_style, GlobeFlip CAM_LOCKED_OR_SINGLE), but every shot uses the same stage lens - a cut changes content, never the mask | camera default `lens: false` in shots mode; close-ups keep the focus inside the stage lens |

**Review stage (pipeline QC).** Automatic gates no longer make an episode READY by
themselves. After a passing final render qc writes `out/<ep>/review/contact_sheet.png`
(every 0.25 s), `out/<ep>/review/audio.png` (waveform, RMS, onsets, silences > 1 s) and
`runs/<ep>/review_request.json`, then pauses with ONE wake (`needs: videoReview`).
READY is written only after `python3 -m hs_pipeline.review <ep> --score X --by videoReview`
records a score >= 7 for the exact mp4 (sha256); a lower score fails qc with the notes.

## v3 — review_1117b (hs_102 v5 = 5/10, 2026-11-17)

Why the gates passed what the reviewer rejected, and the structural fix for each:

| finding | root cause (gate blind spot) | fix |
|---|---|---|
| (a) loop 2D→photo jump, (e) peel sudden | seam gate only compared last==first (0.37); nothing measured per-frame change during peel/re-cover (v5: 7.15–8.2 mean \|dGray\|) | `frame_change_gate` (post-render, cuts exempt, + loop wrap) max 6.0; peel is feathered (≥0.12 H), trapezoid-eased (constant speed, soft ramps), ≥1.2 s each way, with an anticipation glint ≥0.12 s; idle gate counts photo re-cover as change |
| (b) audio thin/synthetic, weak final third | audio gates checked only integrated LUFS and SFX coverage | `audio_richness`: ≥6 of 8 octave bands within 30 dB in ≥90% of 1 s windows, each third within ±1.5 LU of integrated, floor drop ≤14 LU; layered real foley (Kenney CC0 transients + Wikimedia Commons PD/CC0 beds, `assets/audio/cc0/LICENSES.json`) + room tone + short stereo room reverb |
| (c) latch very thin | size gate measured only chain-link bboxes; latch pin/spring/stem never measured (pin 9.4 px) | `thickness`: every moving part (auto-detected by geometry change) ≥12 px drawn thickness at 1080 (fluids/cut/cavity excluded, hand exempt); canon pin ×1.7, spring 7, v_front 11 |
| (d) cut air-hole→diaphragm breaks causality | no rule that consecutive causal links shown across a cut share an on-screen element | `continuity`: across each cut between chain links, a shared anchor (the link parts or `principle.anchors`) must be ≥60% on screen on both sides |

Frame-change calibration: a pixel's total photo→2D change is fixed by contrast, so the per-frame floor is contrast / peel frames. With the hook principle required by 1.2 s (≥50% of the part uncovered, same 0.5 share as part_visibility), our bright photos floor at ~5.0–5.9; every rejected value (7.15+) is above the 6.0 limit.

## v3.1 — review_1117c (hs_103 = 3/10 with every gate green)

Root causes and structural fixes (no gate was loosened):

1. **Payoff never on screen.** The gates checked that a principle part was
   *visible*, never that it *changed*. The hs_103 detector screen was static and
   the "Signal burst" label pointed at a dead screen.
   → `causal_change` gate (`min_delta` 10 grey levels): every `principle.chain`
   link and the declared `principle.payoff_part` must visibly change state in its
   beat. Only the part's own state vars (plus overlay parts centred on it, e.g.
   a node's glow) move during the measurement; everything else is frozen, so a
   wave sweeping across the region is not credited. The payoff part must be a
   `readout` (detector meter / screen) or an explicit `payoff_ok` effect part, and
   for readouts the beat label at `payoff_t` must point at it.
   hs_103/hs_104 rewritten: drawn antennas, radiating wave arcs, meter spike,
   alert LED, RF receiver.
2. **Scribbles and lumpy housing passed.** The stray-line/smoothness gates
   measured edge fit to the photo, not the shape itself; auto-trace followed
   sleeves, fingers and glare.
   → `trace_shape` gate: closed traced/convex housings ≤ 2.0 px off their convex
   hull (old hs_103 detector: 19 px); open traced lines ≤ 1.0 sign-change
   inflections / 100 px. Exam templates now use canonical rounded-rect housings
   (`*.canon.json`, generated by `tools/exam_canon.py`); the photo is used only
   for registration (screen-anchored scan + edge refine), and the hand outline
   is not drawn.
3. **Audio "near-silent".** LUFS and the v3 band/thirds gate were satisfied — the
   v3 gate alone PASSED the 3/10 render — because a 55 Hz drone held ~82 % of the
   energy and masked the events (median rise 6.2 dB) with DC on the bus.
   → salience fields in `overlay_qc.richness`: `max_low_share` 0.5, `max_dc`
   0.01, `min_onset_rate` 1.0/s per third, `min_event_contrast_db` 9.0. The mix
   now splits a bed bus (high-passed at 95 Hz) from the event bus, ducks the bed
   by 10 dB under events, and ends with a 40 Hz high-pass / DC block.
4. **Loop.** Frame 0 and the last frame were pixel-identical (wrap delta 0.0);
   the mismatch was semantic: the photo shows a spiking meter and a lit LED while
   the 2D end state was dead. → loop-state gate: when any part is a readout,
   `opening_real.photo_vars` is required and every frame under the photo must
   match it within 0.05.

Tests: `tests/test_review_1117c.py`.

## v3.2 — review_1117d (hs_104: gate green, 3/10 again; labels too small; render/story drift)

What the owner saw in `renders/2026-11-17/hs_104`: an 18 s entry-check cut played
by a 14.5 s story (labels `ENTRY CHECK` on screen, `Heat patch` in the JSON), part
labels at 30-45 px that read as captions rather than callouts, and a cutaway that
was three grey boxes and a dot although every gate was green.

| finding | root cause | fix |
|---|---|---|
| story ≠ mp4 (labels/duration) | the published mp4 was a hand-kept file; nothing tied it to the story, and the story's `visual_notes` still described the old 18 s entry-check cut | story rewritten to the 14.5 s two-measure cut (heat → RF → payoff) and re-rendered; `visual_notes` now state the timing and beats that are actually on screen; the review sheet (`tools/hs_review_sheet.py`) decodes the mp4 with PyAV and prints the label crops at native size |
| part labels too small | `font_px_at_1080` 64 → measured cap height 44-46 px; the gate only had a 28 px floor | label em 76 (measured text height 57 px); QC band `label_text_px` 54-64 px at 1080; the plate may cover at most `label_ink_overlap_max` of its own area with drawing (`flat2d.ink`), and `labels.layout` scores slots by that union coverage instead of summed part bboxes (a long tube's bbox used to veto every slot) |
| grey boxes pass the gates | every check asked "is the part on screen / does something change", never "is this a mechanism" | `structure` gate (`flat2d.formula.structure_gate`, `brand/hs_formula.json rules.structure`): every close-up beat needs >= 6 parts in frame, >= 3 shape classes, <= 35 % plain rectangles, and every framed housing holds >= 2 drawn internals. hs_102/hs_103 pass it; the old hs_104 asset fails it (4 parts, 2 classes, fabric 0 internals) |
| the cutaway had no innards | asset was schematic: skin/block/cloth as three filled rects | `tools/upgrade_hs104_structure.py`: cloth layers (lining / padded fibres / outer shell), the block opened (board, two chips, antenna trace, battery cell, heat marks), the RF detector opened (PCB, cell, chips, coil, grille, screws), camera hardware + thermal viewfinder (bezel, brackets, reticle, scale) |
| the camera and the detector cluttered every beat | one global visibility for all parts | part-level `vis` var (`flat2d.scene`): `cam` / `cut` / `rfd` groups fade per beat; the framed subject is the only mechanism in frame. Independent of the part's own `opacity` animation, so a readout can fade AND belong to a group |
| a collapsed morph arc was culled as a "stray line" | `beat_hide` judged a morphing part at its base state (a bare line) | `visibility.morph_collapsed`: a morphing part is exempt from orphan culling until its shape has formed (same exemption in the orphan gate) |
| render could not fit a worker's call window | one shot of 435 frames at 1080 | `tools/story_2d.run_story_2d(..., resume=True, frame_range=(a,b))` renders in slices into the same work dir; the last call resumes (skips the render), then audio / compose / gates |

Also: the look's fonts now ship in `brand/fonts` (`GeistMono`, `Montserrat`, both
OFL) and come first in `FONT_CANDIDATES`, so a box without the absolute
`/usr/share/...` paths no longer silently falls back to PIL's bitmap default.

Tests: `tests/test_review_1117d.py`.
