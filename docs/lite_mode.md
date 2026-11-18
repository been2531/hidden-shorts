# Lite mode — `hs_lite_stock` (one JSON → hook image + real stock + TTS)

Owner direction (2026-11-18): a **low-token template**. One high-quality 3D/cutaway
hook image for the first ~3 s (it doubles as the thumbnail), then real stock photos
or clips with FlipCut-grade camera moves, one narration line per beat, word-synced
1–3 word captions, a synthesized SFX layer, and at most 1–2 emphasis overlays.

    stories/lite/<id>.json          the whole episode (format hs_lite_stock_v1)
    assets/lite/<id>/*              hook image + stock media for that episode
    assets/lite/<id>/LICENSES.csv   one row per media file (licence + source + use)

Run:

    python3 tools/lite_episode.py stories/lite/hs_104_lite_stock.json --width 540   # preview
    python3 tools/lite_episode.py stories/lite/hs_104_lite_stock.json               # 1080x1920
    python3 tools/lite_episode.py stories/lite/hs_104_lite_stock.json --sheet /workspace/downloads/x.png

Exit 0 = every gate green, 2 = a gate failed (file still written), 3 = bad spec.
Outputs land in `out/<id>/`: `<id>.mp4`, `<id>.ass`, `mix.wav`, `plan.json`,
`words.json` (word timings), `captions.json`, `report.json`.

## What the module does with the JSON

| step | module | result |
|---|---|---|
| TTS | `amp/tts.py` (Supertonic, cached per line) | one wav per beat line |
| word alignment | `align()` → faster-whisper `word_timestamps`, then `amp/align.snap_to_script` (difflib) so the captions show the *script* timed by the words whisper actually heard; cache `cache/align/<sha1>.json` | per-word times (s) for every line |
| fallback alignment | `_energy_align()`: syllable weights place each word, every boundary snaps to the nearest low-energy point (±80 ms) | word times without any ASR installed |
| beat plan | `plan()` | line at `start+lead_in`, next cut after the line + `pad`, floor `min_beat` |
| captions | `karaoke_chunks()` + `build_ass()` | 1–3 word cards, active word in accent colour, soft shadow + hard outline, short pop-in |
| overlays | `build_ass()` | box/arrow vector shapes, ≤2 per episode, never in the bottom 15 % |
| SFX | `_sfx_bank()` + `sfx_events()` | synthesized whoosh on every cut, pop/tick on overlays, impact on the hook and the payoff |
| audio | `build_audio()` | lines → voice chain → **-14 LUFS**, then SFX (−18 to −11 dB under the voice) and a −47 dBFS room tone, summed mix re-normalised to -14 LUFS |
| camera | `camera_at()` + `frames()` | FlipCut grammar: 0.58 s smootherstep burst that lands on the composition, a 5 % zoom breath during the hold, 2.8 % zoom punch and a 2-frame flash on each cut |
| encode | `amp/render.py` | libx264 + AAC, film grain, ASS burn, grade/vignette |
| loudness trim | `fix_loudness()` | audio-only re-mux until the encoded file reads −14 LUFS (video stream copied) |
| gates | `qc()` | spec, duration, LUFS, motion, burst, loop, caption band, chunks, word sync, SFX, dead air |

### Captions (word-synced, 2026-11-18)

Every line's own TTS wav is transcribed once (faster-whisper `base.en`, CPU int8;
`asr_model` in the JSON overrides it) and diff-aligned to the script, so a
misheard word changes the *timing*, never the text. `amp/captions.chunk` groups the
words into 1–3 word cards (punctuation always breaks a card, the font width caps
it), and each card is written as one ASS event per *active word* state: white base,
the word being spoken in `caption_accent` (amber by default), Montserrat ExtraBold
92–104 px, 7 px outline + drop shadow, plus a blurred black shadow layer under it.
Cards are contiguous (no gap, no overlap), sit at y≈71 % and never enter the
bottom 15 %.

`caption_mode: "authored"` on a beat (or on the episode) uses the beat's `caption`
text instead, spread over the beat's speech window; that path keeps the old
`caption_quality_errors` gate (2–5 words, no dangling function word).

### Camera (FlipCut grammar)

`work/ggt_v2/camera_burst.py` was measured on the reference channel: a move is one
0.38–1.25 s excursion that lands on the composition, holds drift instead of
freezing. The lite module keeps that shape in one function:

    k = smootherstep((t - lead) / burst)      # 0 at the cut, 1 on the composition
    z = z0 + (z1 - z0) * k                    # authored kb.zoom / kb.pan
    after the burst: z *= 1 + drift_zoom * sin(pi * u)   # u = tail / tail_length

The burst carries the whole travel with zero velocity at both ends (no jolt), the
hold breathes by `drift_zoom` (5 %) and returns exactly to the authored
composition at the beat end, and the cut gets `punch` (2.8 %, 0.16 s decay) and a
2–3 frame white flash. Because the breath ends at zero, the last frame of the loop
beat matches the first frame of the hook (gate `loop_closes`).

### SFX layer

`_sfx_bank()` synthesizes every sound (no files, no licence): `whoosh` (0.38 s
band-swept noise) on each cut, `pop`/`tick` on overlay entrances, `impact` on the
hook and `boom` on the payoff. Gains are relative to the voice RMS (−18 dB cut,
−15 overlay, −11 hook, −12.5 payoff), the summed layer is capped 3 dB above the
voice, and a −47 dBFS room-tone bed guarantees no digital silence (gate
`no_dead_air` ≤ 0.30 s, measured in 10 ms frames). `"sfx": false` (or
`--no-sfx`) switches it off.

## Beat schema

```json
{"id": "thermal", "kind": "image|video", "src": "assets/lite/hs_104/stock_x.jpg",
 "line": "A thermal camera reads the warm patch on the cloth.",
 "caption": "Thermal camera sees the heat",      // used when caption_mode: authored
 "caption_mode": "line|authored",
 "kb": {"zoom": [1.06, 1.14], "pan": [[0.5, 0.5], [0.52, 0.48]]},
 "motion": {"mode": "burst|linear", "burst": 0.58, "creep": 0.014,
            "drift_zoom": 0.05, "drift_pan": 0.01, "punch": 0.028, "flash": 0.085},
 "overlays": [{"type": "arrow", "from": [0.34, 0.33], "to": [0.545, 0.505],
               "at": 0.9, "dur": 2.4, "color": "amber"}]}
```

- `zoom` / `pan` are the start and end of the move (pan in 0..1 of the cover-fit
  image). The camera rides them with the burst above; `motion.mode: "linear"`
  restores a plain Ken Burns ramp.
- `motion.drift_pan: 0` on a beat whose overlay must stay glued to a detail (the
  zoom breath is centred, so the subject stays put).
- `overlays`: `box` takes `rect:[x,y,w,h]`; `arrow` takes `from`/`to`. Both are in
  0..1 frame coordinates, `at` (s) is relative to the beat start, `dur` in s.
  Colours: `amber` (default), `cyan`, `white`. At most **2** per episode.
- `hold_s` optionally extends a beat past the line.
- Reusing one `src` across beats is normal: a hook image can come back for a
  detail push-in and for the loop close.

## Episode keys

`voice` (M1), `lang` (en), `speed`, `lead_in`, `pad`, `min_beat`, `scrim`,
`target_lufs`, `duration_range`, `asr_model` (`base.en`), `caption_accent`
(`amber`/`cyan`), `caption_mode`, `sfx` (false to mute the layer), `motion_mode`,
`grade` (ffmpeg filter string, default
`eq=contrast=1.04:saturation=1.03,vignette=angle=PI/8`), `safety{honesty[]}`
(the factual limits the script must not break).

## Gates (`.qc`)

`duration_in_range` (19–26 s default, set per episode), `size`, `fps`,
`codec_h264_aac`, `pix_fmt=yuv420p`, `lufs_-14` (±1), `no_static_hold` (the
encoded frame difference at ¼ scale stays above 0.15 for all but 0.35 s at a time
— a burst lands, then a breath, never a freeze), `every_beat_moves`,
`snap_burst_signature` (≥60 % of beats move more in their first 0.9 s than in the
rest), `loop_closes` (first/last frame mean delta ≤14), `captions_clear_of_bottom_band`,
`caption_rules`, `chunks_1_3_words`, `word_sync` (100 % of spoken words on screen,
≤0.15 s from their aligned start), `overlays_within_2`, `sfx_layer` (≥4 events),
`no_dead_air` (≤0.30 s below −52 dBFS), `beats_2_5_plus`.

## Media rules

- Licence in `LICENSES.csv` for **every** file: CC0 / public domain / CC BY
  (no SA, no NC) or own-generated. Wikimedia Commons and the repo's own
  `assets/real/` are the first stop; a CC-BY author is credited in the
  description even when the licence does not require it.
- Source width ≥ 1900 px for a landscape still (a 9:16 crop uses ~38 % of the
  width, so a 1920 px source is already a ~1.5x upscale at 1080 wide). Prefer
  2400 px+.
- `hook.image` is the one generated asset per episode: 3D/cutaway, vertical, no
  text; any person in it is AI-generated (not a real individual). It is also the
  thumbnail.
