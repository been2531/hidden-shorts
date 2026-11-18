# Lite mode — `hs_lite_stock` (one JSON → hook image + real stock + TTS)

Owner direction (2026-11-18): a **low-token template**. One high-quality 3D/cutaway
hook image for the first ~3 s (it doubles as the thumbnail), then real stock photos
or clips with Ken Burns moves, one narration line per beat, phrase captions, a
-14 LUFS mix, and at most 1–2 emphasis overlays. No per-episode geometry, no part
coordinates, no word-level alignment step.

    stories/lite/<id>.json          the whole episode (format hs_lite_stock_v1)
    assets/lite/<id>/*              hook image + stock media for that episode
    assets/lite/<id>/LICENSES.csv   one row per media file (licence + source + use)

Run:

    python3 tools/lite_episode.py stories/lite/hs_104_lite_stock.json --width 540   # preview
    python3 tools/lite_episode.py stories/lite/hs_104_lite_stock.json               # 1080x1920
    python3 tools/lite_episode.py stories/lite/hs_104_lite_stock.json --sheet /workspace/downloads/x.png

Exit 0 = every gate green, 2 = a gate failed (file still written), 3 = bad spec.
Outputs land in `out/<id>/`: `<id>.mp4`, `<id>.ass`, `mix.wav`, `plan.json`,
`captions.json`, `report.json`.

## What the module does with the JSON

| step | module | result |
|---|---|---|
| TTS | `amp/tts.py` (Supertonic, cached per line) | one wav per beat line |
| beat plan | `hs_pipeline/templates/lite_hook_stock.plan` | line at `start+lead_in`, next cut after the line + `pad`, floor `min_beat` |
| captions + overlays | `.build_ass` | one ASS card per line (2 lines max, font-fitted), overlay shapes as vector drawing |
| audio | `amp/audio.py` | lines placed on a 48 kHz bed → compression → **-14 LUFS** with limiter |
| loudness trim | `.fix_loudness` | AAC + limiter drift a few tenths off target, so the encoded file is re-measured and the audio-only re-muxed until it reads -14.0 (video stream copied) |
| frames | `amp/visuals.py` `still`/`footage` | cover-fit + Ken Burns (linear, never a static hold) + caption scrim |
| encode | `amp/render.py` | libx264 + AAC, film grain, ASS burn, optional grade/vignette |
| gates | `.qc` | spec, duration, LUFS, motion, loop, caption band, caption rules, overlay budget |

There is **no Whisper step**: a lite episode is phrase-synced, not word-synced.
Captions appear with their sentence and stay for it, which is what the format
wants (one idea per beat).

## Beat schema

```json
{"id": "thermal", "kind": "image|video", "src": "assets/lite/hs_104/stock_x.jpg",
 "line": "A thermal camera reads the warm patch on the cloth.",
 "caption": "Thermal camera sees the heat",
 "kb": {"zoom": [1.06, 1.14], "pan": [[0.5, 0.5], [0.52, 0.48]]},
 "overlays": [{"type": "arrow", "from": [0.34, 0.33], "to": [0.545, 0.505],
               "at": 0.9, "dur": 2.4, "color": "amber"}]}
```

- `zoom` / `pan` are the Ken Burns start and end (pan in 0..1 of the cover-fit
  image). Linear by default: no eased stall at the end of a beat.
- `overlays`: `box` takes `rect:[x,y,w,h]`; `arrow` takes `from`/`to`. Both are in
  0..1 frame coordinates, `at` (s) is relative to the beat start, `dur` in s.
  Colours: `amber` (default), `cyan`, `white`. At most **2** per episode.
- `caption` overrides the spoken line on screen (keep it 2–5 words — the house
  caption rules are enforced as a gate, `amp/captions.caption_quality_errors`).
- `hold_s` optionally extends a beat past the line.
- Reusing one `src` across beats is normal: a hook image can come back for a
  detail push-in and for the loop close.

## Episode keys

`voice` (M1), `lang` (en), `speed`, `lead_in`, `pad`, `min_beat`, `scrim`,
`target_lufs`, `duration_range`, `grade` (ffmpeg filter string, default
`eq=contrast=1.04:saturation=1.03,vignette=angle=PI/8`), `safety{honesty[]}`
(the factual limits the script must not break).

## Gates (`.qc`)

`duration_in_range` (19–26 s default, set per episode), `size`, `fps`,
`codec_h264_aac`, `pix_fmt=yuv420p`, `lufs_-14` (±1), `no_static_hold`
(≤2 % of frames with a flat difference), `every_beat_moves`, `loop_closes`
(first/last frame mean delta ≤14), `captions_clear_of_bottom_band`
(caption bottom sits 24 % above the frame bottom; the bottom 15 % stays empty),
`caption_rules`, `overlays_within_2`, `beats_2_5_plus`.

## Media rules

- Licence in `LICENSES.csv` for **every** file: CC0 / public domain / CC BY
  (no SA, no NC) or own-generated. Wikimedia Commons and the repo's own
  `assets/real/` are the first stop; a CC-BY author is credited in the
  description even when the licence does not require it.
- Source width ≥ 1900 px for a landscape still (a 9:16 crop uses ~38 % of the
  width, so a 1920 px source is already a ~1.5x upscale at 1080 wide). Prefer
  2400 px+.
- `hook.image` is the one generated asset per episode: 3D/cutaway, vertical,
  no text, no faces — it is also the thumbnail.
