# Storyboard and publish defaults (2026-11-10 benchmark)

These rules apply to every new Hidden Systems episode. Routinizer renders
READY boards with `amp.make_episode` from this repo (Three.js `assembly`
timeline + captions + audio mix). `amp/shots.py` (`apply_house_look`),
`shotlib/templates/assembly.js`, `amp/captions.py`, `amp/sfx.py` and
`amp/run.py` ship the defaults below. The explode engine
(`tools/explode_engine.py`) uses the same rules for Blender previews.
Check a board with `python3 tools/storyboard_check.py storyboards/<id>.json`.
Copy `storyboards/_template.json` when starting a new one.

Existing house rules stay: no camera shake, no boxed labels or underlines,
captions in the lower third, clean crisp 3D on cream, slow mechanism holds,
beats 1.5–4.0 s, sourced facts with estimates marked.

## 0. Story spine

Every episode opens on a real issue or story — a sourced event, controversy,
or rule — and then unpacks the hidden mechanism behind it. Do not lead with
a generic product tour or a feature list. The first beats should name the
issue and cite a source; later beats show how the object works and why that
issue exists. The hook picture should stage the issue within 1.5 s when
feasible (an exam desk, a news peg, a banned object on the set), then the
explode reveals the parts.

This spine applies to news and everyday episodes alike, including hs_018
(Korea's CSAT smart-glasses rule, then the camera and speakers), hs_021
(a sourced e-bike fire story, with any unproven cause left under
investigation, then the battery mechanism), hs_019 (a sourced USB-C rule,
recall, or mandate, then how GaN / USB Power Delivery works), and hs_020
(the FAA floppy-disk retirement announcement, then what the old system
was doing).

## 1. Hook

The first scene must carry an `action` tag:
`click`, `key_insert`, `key_turn`, `crack`, `fold`, `cutaway`, `xray`,
`explode`, `in_use`, `press`, `peel`, `cut_face`.

The picture has to pay off the claim within 1.5 s (the click, the key going
in, the fold/crack, a cut face). Explode or x-ray starts by 1.0–1.5 s
(`explode_starts_s`). `tools/storyboard_check.py` **fails** if the first beat
has no action tag.

## 2. Ghost explode and framing

Default engine explode is `explode_mode=ghost`: the outer shell goes
semi-transparent, parts stay near their assembled place, and the subject
fills 60–80% of the frame height. `tools/frame_check.py` warns (does not
fail the render) when a still’s subject bbox is under 60% tall, or sits
off to the left.

Burst fly-away (`explode_mode=burst`) is opt-in only.

## 3. Thumbnails

`tools/make_thumbs_v2.py --style secret` (the new default) crops a secret
part so it fills the 9:16 frame. Text is optional and at most 3 words:
Anton ink on line 1, teal subline on line 2. `--style classic` keeps the
old big-type card.

Do **not** write `out/thumbs/*_final.jpg` without `--allow-final`. Changing
a published `_final.jpg` needs the owner’s approval.

## 4. Opening

Beat 0 is a ~1 s in-use moment on the cream set that stages the episode's
sourced issue (pen click, key turning, glasses on an exam sheet, a news peg),
then a slow push-in. No shake, no living-room set, no mascots.
The engine’s `in_use` beat (1.5 s) plays the working hook and eases the
camera in. After that opening issue, later beats unpack the hidden mechanism
(see §0 Story spine).

## 5. Quality gate / likeness

A named material library lives in the engine: brushed steel, chrome,
anodized aluminum, ABS plastic, glass, rubber, brass. Shotlib parts may
set `"material": "brass"`.

Before a storyboard status can start with `READY`, `likeness.checked` must
be true and at least one reference image must exist in
`storyboards/<id>/` (or `likeness.references`). Compare the engine stills
with those references (no logos). `storyboard_check.py` **fails READY** if
either piece is missing. Do not flip existing queued boards to HOLD from
here; new episodes must pass the gate.

## 6. Titles

Everyday (`title_kind: everyday` or playlist `everyday`):
`How [Thing] Works 🤔` or `What's Inside A [Thing]? 🤔`, about 40 characters.

News (`title_kind: news` or playlist `news`): keyword first, one question,
then 🤔.

`tools/titles.py` is the shared checker. `tools/storyboard_check.py` treats
everyday mismatches as errors. `tools/youtube_upload.py` reports them as
warnings so already-scheduled titles still publish.

## 7. Captions and sound

- Storyboard `caption_style` should be `keyword_chunks`.
- Each scene may set `caption` or `captions` to a 2–5 word chunk. TTS /
  `narration` stays the full sourced ~38–40 s script.
- Burned-in captions sit in the *upper* lower third (`margin_v` 520–560,
  text bottom near y 1360–1400 on 1080×1920) with `MarginR` ≈ 200 so they
  clear the Shorts title/Subscribe overlay and the right button rail. No
  box, no underline. QA/`frame_check.caption_safe` fails if a caption bbox
  enters that unsafe zone. Do not move the caption down to dodge the
  subject: frame the subject so its focus / main mass sits in roughly
  y 300–1250 (a long object may extend *behind* the caption band). QA /
  `frame_check.focus_clear_of_caption` fails if that focus bbox intersects
  the caption bbox.
- The first scene’s hook SFX (click, key, crack, fold) must be louder than
  later whooshes (`gain_db` less negative — template uses −6 vs −18).
- The last narration line stays unfinished so it loops into line 1
  (the pen’s “So now you know why”), and the last 2–3 s also carry a
  leftover fact plus a question.
- Every storyboard and publish JSON needs `firstComment`: a specific
  question that invites a reply (not “like / subscribe / comment below”).
  `tools/youtube_upload.py` logs the field but does **not** post or pin
  it. Routinizer's Hidden upload also does not: the Hidden channel has
  no `pending_comments` queue (that path is GlobeFlip-only), and pinning
  is Studio-only (not in the YouTube Data API).
- Optional `scale_cue`: `coin`, `hand`, or `in_use` — a silent scale
  reference on the same cream void, not a boxed label.


Routinizer only runs `amp.make_episode` from this repo — it does not
re-implement the timeline. The production path already honors the list
below (`caption_style` defaults to `keyword_chunks` if omitted; hook SFX
is lifted at least 6 dB above any whoosh; house look is applied when the
object JSON is merged in `amp.shots.resolve`).

## What `amp.make_episode` implements

Do not edit the Routinizer repo from this pipeline. When Routinizer picks
up a READY commit and runs `python3 -m amp.make_episode`, this repo:

1. **Captions.** Reads `caption_style: "keyword_chunks"` (the default) and
   each scene’s `caption` / `captions` (2–5 words) via `amp/captions.py`.
   Burns those in the lower third with no box and no underline. Does not
   burn the full narration sentence. TTS stays on the full `narration`
   field (~38–40 s).
2. **Hook SFX.** Plays the first scene’s action SFX at least 6 dB hotter
   than later whooshes (`amp/sfx.py`), even if a board wrote them equal.
3. **First 1.5 s.** Honors `action` and `explode_starts_s` (≤ 1.5 s): the
   hook shot windows the start of the master timeline 1:1 and the
   assembly intro bursts after ~1 s of in-use.
4. **Ghost explode.** `timeline.ghost` fades the outer shell and scales
   explode travel (`ghost_scale` 0.35) so parts stay near home and the
   subject keeps 60–80% of frame height.
5. **Opening camera.** After the ~1 s in-use action, a slow push-in
   (`push_in_start_s` / `push_in_end_s`). `timeline.shake` is forced off.
6. **Loop.** Last video frame equals the first (assembled / in-use rest;
   push-in does not apply at u=0 or u=1). Last spoken line stays
   unfinished so it reads into line 1.
7. **Thumbnails.** Never upload or replace `out/thumbs/*_final.jpg`
   without owner approval.
7b. **Safe-zone captions.** `margin_v` 540 and `MarginR` 200; QA fails
    a caption bbox that hits the title bar or right rail. Do not move
    captions to dodge the subject. House look frames it instead:
    `hero_view` (3/4 yaw, slight tilt, modest dolly) on the first/last
    assembled shots, and `scale_view` on a `scale_cue` beat (the brass tip plus ball fills
    about 40-60% of the frame height in y 350-1200; a true-scale silver
    coin shows only its reeded edge entering from the bottom-right) so
    the focus sits above the caption. A long object may
    extend behind the caption or be cropped at the bottom; a partial
    scale cue may exit the bottom-right edge. QA fails a focus/caption overlap
    (`focus_clear_of_caption`) and a composition miss (`composition_check`:
    focus inset from the top and left edges, occupied centre in
    y 450–1100, empty-area ratio under the threshold).
7c. **Contrast.** Stronger cooler rim; silver albedo capped below cream.
7d. **Scale / ending / pin.** Honors `scale_cue`, leftover-fact + question
    + loop line, and requires `firstComment`.
7e. **Bevels and motion blur.** Default small bevels and mild roughness
    variation (no scratches, no shallow DoF). Short-shutter motion blur
    on explode/reassemble only.
8. **READY gate.** If `tools/storyboard_check.py` fails a board marked
   READY (missing action tag or likeness), do not treat it as renderable.
9. **Titles.** Use the publish JSON title as written; do not rewrite it
   into a longer compound line.

## Checks

```bash
python3 tools/storyboard_check.py storyboards/_template.json
python3 tools/titles.py   # imported by the checker and the uploader
python3 tools/frame_check.py out/engine_test_pen
python3 tools/explode_engine.py -- builtin=pen out=out/engine_test_pen preview=1 stills_only=1
python3 tools/make_thumbs_v2.py --style secret --src out/engine_test_pen/still_working.jpg --out out/thumbs/hs_003_newstyle_sample.jpg --line1 CAM --line2 TEETH
```
