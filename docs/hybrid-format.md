# Hybrid format — free stock + 2D cutaway + TTS narration (2026-11-18)

`hs_103_hybrid_pilot` is the first episode of a second Hidden Systems format:
real footage carries the hook and the payoff, the existing 2D cross-section
carries the mechanism, and a narrated voice with synced captions replaces the
wordless style. One `story.json` (mode `"hybrid"`) is the whole episode.

```
python3 -m hs_pipeline.run hs_103_hybrid_pilot                 # preview (540) -> final (1080)
python3 -m hs_pipeline.run hs_103_hybrid_pilot --module hybrid --force   # one stage only
```

## Modules (`hs_pipeline/hybrid/`)

| Module | Interface | What it does |
|---|---|---|
| `timeline.py` | `build(story, chunk_durs) -> {chunks, segments, duration_s, wpm}` | AUDIO FIRST: measured chunk durations set the segment windows; words inside a chunk are spread by syllable weight (`word_source` records this). `chunk_line()` cuts a line into caption cards. |
| `voice.py` | `synth(chunks, voice, lang, speed, workdir)`, `assemble(timeline, wavs, out)`, `level_report()` | Supertonic 3 (local, ONNX) through the repo's `amp.tts` cache: one chunk = one synthesis unit, so every phrase boundary is measured. 48 kHz narration track; peak/RMS/voiced-share/dead-air report. |
| `stock.py` | `resolve(still, root, used_in, allow)`, `search(query)`, `Still(path, W, H, crop).frame(u, move)` | Pinned or searched free stock (Openverse CC0/PDM, Wikimedia Commons PD/CC0/CC BY), license gate (CC BY-SA refused by default), download, `assets/stock/LICENSES.csv` row, Ken Burns (zoom+pan, brand trapezoid creep). |
| `cutaway.py` | `build(src_story, window, duration, drop, labels)`, `render(story, parts_json, out, W, H, caption_band)` | Takes ONE window of an existing 2D episode story, retimes it (uniform scale) to the narration's measured segment, renders it in the locked HS Signal look with label plates burnt in and the caption band reserved so no plate can sit under the captions. |
| `captions.py` | `Captions(W, H, ...).draw(img, chunk, t)`, `.records(timeline)` | 84 px Montserrat ExtraBold, ivory with a cyan active word, raised-cosine scrim (no visible edge on a photo), max 3 lines, band 0.650-0.822 H so the bottom 15 % stays clear. Per-card layers are cached (per-frame cost). |
| `overlays.py` | `scan_wipe(a, b, u)`, `signal_burst(img, u, ...)`, `note(img, text)`, `vignette(img)` | Cyan scan-line transition between stock and 2D; scope trace panel (baseline, ticks, burst envelope, wave fronts) drawn over the real analyzer; top source/honesty line; photo vignette. |
| `compose.py` | `render(story, timeline, layers, W, H, fps, out_mp4, wav, caps)` | Frame loop -> ffmpeg H.264 (`libx264`, crf 17/21) + AAC 192 k, `+faststart`; frame stats (`luma`, `band_luma`, `delta`) collected for QC. |
| `qc.py` | `encode_gates`, `audio_gates`, `caption_gates`, `picture_gates`, `license_gates`, `sheet()` | 1080x1920/30 fps/H.264+AAC, 20-25 s, -14 LUFS +/-1, TP <= -1, captions inside the band and above 0.85 H, no card overlap/holes, cutaway >= 4 s, stock >= 5 s, no frozen run >= 1.5 s, jumps only at intended edits, every stock file licensed. `sheet()` writes the review contact sheet with the caption band and the UI-safe line drawn on every cell. |
| `pipeline.py` | `run_hybrid(story_path, out_dir, W, H, tag, final)` | Orchestrates 1-7 and writes `_work/hybrid_log.json`, `timeline.json`, `qc.json`. |
| `hs_pipeline/modules/hybrid.py` | pipeline `Module` | Stage `preview` (540x960) must pass before `final` (1080x1920) for the same story hash; writes `runs/<ep>/render_hybrid_<stage>.json`, `out/<ep>/<tag>.mp4`, `out/<ep>/<tag>_sheet.png`. |

`overlay_qc/audio.py` gained one backwards-compatible argument: `mix(..., narration=<wav>)`
puts the voice on a centred bus and ducks the beds/SFX under it (10 ms attack /
180 ms release) before the same two-pass -14 LUFS normalization.

## story.json (mode "hybrid")

```json
{
 "mode": "hybrid", "fps": 30, "size": [1080, 1920], "style": "brand/hs2d_signature.json",
 "hybrid":  {"duration_s": [20, 25], "final_size": [1080, 1920]},
 "cutaway": {"story": "stories/hs_103_exam_ai_cheat.json", "parts": "assets/2d/.../parts.json",
             "window": [3.0, 8.7], "drop": ["hook"], "labels": {}},
 "narration": {"voice": "M1", "lang": "en", "speed": 1.0,
               "lines": [{"id": "hook_a", "text": "Smart glasses, inside an exam hall."}]},
 "captions": {"band": [0.650, 0.822], "font_px_at_1080": 84, "max_lines": 3,
              "max_words": 12, "max_chars": 52, "max_width": 0.88},
 "segments": [
   {"id": "s1", "kind": "stock", "narr": ["hook_a", "hook_b"], "cut_at": [0.58],
    "stills": [{"file": "assets/stock/x.jpg", "url": "...", "page": "...", "author": "...",
                "license": "CC BY 3.0", "move": {"zoom": [1.04, 1.12], "pan": [[0.3, 0.6], [0.55, 0.56]]}}]},
   {"id": "s2", "kind": "cutaway", "narr": ["cam", "uplink", "answer"], "window": [3.0, 8.7]},
   {"id": "s3", "kind": "stock", "narr": ["air", "burst"],
    "stills": [{"file": "assets/stock/rf.jpg", "...": "..."}],
    "overlay": [{"kind": "signal_burst", "label": "SIGNAL BURST", "cy": 0.395, "from": "burst", "lead": 0.45}],
    "note": [{"text": "Detection principle - ...", "from": "burst", "lead": 0.6, "y": 0.085}],
    "sfx": [{"at": 0.02, "kind": "whoosh", "gain_db": -24}]}
 ]
}
```

`from` names a narration line (or chunk id); the window starts `lead` seconds
before it and runs to the end of the segment. Segment timing rules live under
`story["timing"]` (`lead_in`, `comma_gap`, `line_gap`, `seg_gap`, `tail`,
`min_seg`), defaults in `timeline.DEFAULTS`.

## What this pilot established

- 71 words, 206.6 WPM, 21.62 s; segments 4.16 s stock / 7.39 s cutaway / 10.08 s stock.
- Narration 18.8 s of speech; -14.0 LUFS, true peak -1.76 dBTP, 61.8 % of the
  timeline voiced (the rest is the hook hold and the tail).
- All hybrid QC gates pass at 540 and 1080.
- Known limits: word-level timing inside a card is syllable-weighted, not ASR
  (faster-whisper is not installed in this box); the 2D insert keeps the 2D
  episode's framing, so its subject sits smaller than a purpose-shot insert
  would; the stock pool is photos + Ken Burns (no video clips yet).
