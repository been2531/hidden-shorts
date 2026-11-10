# Storyboard and publish defaults (2026-11-10 benchmark)

These rules apply to every new Hidden Systems episode. The explode engine
(`tools/explode_engine.py`) ships them as defaults. Check a board with
`python3 tools/storyboard_check.py storyboards/<id>.json`. Copy
`storyboards/_template.json` when starting a new one.

Existing house rules stay: no camera shake, no boxed labels or underlines,
captions in the lower third, clean crisp 3D on cream, slow mechanism holds,
beats 1.5–4.0 s, sourced facts with estimates marked.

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

Beat 0 is a ~1 s in-use moment on the cream set (pen click, key turning,
phone fold), then a slow push-in. No shake, no living-room set, no mascots.
The engine’s `in_use` beat (1.5 s) plays the working hook and eases the
camera in.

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
- Burned-in captions sit in the lower third, no box, no underline.
- The first scene’s hook SFX (click, key, crack, fold) must be louder than
  later whooshes (`gain_db` less negative — template uses −6 vs −18).
- The last narration line stays unfinished so it loops into line 1
  (the pen’s “So now you know why”).

If Routinizer burns captions and TTS itself from the Three.js timeline,
honor this spec (see the list below). This repo’s `amp/captions.py` already
understands `keyword_chunks` when our own `amp.run` path is used.

## What Routinizer must change

Do not edit the Routinizer repo from this pipeline. When Routinizer next
picks up a READY commit it should:

1. **Captions.** Read `caption_style: "keyword_chunks"` and each scene’s
   `caption` / `captions` (2–5 words). Burn those in the lower third with
   no box and no underline. Do not burn the full narration sentence.
   Keep TTS on the full `narration` field (~38–40 s).
2. **Hook SFX.** Play the first scene’s action SFX at the written
   `gain_db` (hotter than later whooshes). Do not normalize hook and
   whoosh to the same level.
3. **First 1.5 s.** Honor `action` and the in-use visual so frame 0–1.5 s
   is not a static hero. Start explode / x-ray by `explode_starts_s`
   (≤ 1.5 s).
4. **Ghost explode.** Prefer a ghosted shell and local part motion over a
   fly-away burst. Keep the subject at 60–80% of frame height; do not
   fit the camera to a huge exploded bounding box.
5. **Opening camera.** After the ~1 s in-use action, slow push-in. Never
   enable `timeline.shake`.
6. **Loop.** Last video frame equals the first (assembled / in-use rest).
   Last spoken line stays unfinished so it reads into line 1.
7. **Thumbnails.** Never upload or replace `out/thumbs/*_final.jpg`
   without owner approval.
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
