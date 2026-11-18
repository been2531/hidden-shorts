# Six ultra-light formats, one command (@HiddenSystemsX)

Six visual formats for the Hidden Systems Shorts channel, all rendered by code — no stock
footage, no 3D, no image generation, no editor. One narration path (`edge-tts` + the
service's own `WordBoundary` events), one audio chain (`amp`, −14.5 LUFS), one QA gate
(`amp.qa`, 14 checks), one entry point:

```bash
python3 -m nfmt.build --list                 # the six formats, their voices and duration windows
python3 -m nfmt.build --smoke                # one frame per format, no TTS, no encode (seconds)
python3 -m nfmt.build paper_diagram          # full build -> out/nfmt/hs_style1_paper_diagram.mp4
python3 -m nfmt.build doodle_story --tag v2  # -> out/nfmt/hs_style4_doodle_story_v2.mp4
python3 tools/sheets.py paper_diagram        # 3x5 verification sheet + measured style numbers
```

A clean checkout needs `python3`, `ffmpeg` on `PATH` (or `HS_FFMPEG=/path/to/ffmpeg`),
`pillow`, `numpy` and `edge-tts` (`pip install edge-tts`). Nothing else: fonts, the land
mask and the one photograph ship in the repo.

## The six

| # | format id | look | pilot episode | dur | voice | render | deliverable |
|---|---|---|---|---|---|---|---|
| 1 | `paper_diagram` | cream paper + pen-and-ink diagram, dot grid, hand lettering | "Why is there a tiny hole in the airplane window?" | 19.02 s | Andrew +8 % | 24 s | `hs_style1_paper_diagram_v2.mp4` |
| 2 | `spot_ink` | cream paper, one ink character (marshmallow bean, concept A), one job | the doorway effect | 19.72 s | Andrew +8 % | 31 s | `hs_style2_spot_ink_v2.mp4` |
| 3 | `minimal_icon` | pure white, heavy ink icon + one red accent | the bystander effect | 17.31 s | Andrew +8 % | 13 s | `hs_style3_minimal_icon_v2.mp4` |
| 4 | `doodle_story` | white page, thick-pen dog, hard cut + new pose per beat, 10 fps boil | "why 5 minutes is forever for your dog" | 17.03 s | Andrew +8 % | 94 s | `hs_style4_doodle_story_v2.mp4` |
| 5 | `quiz_pe` | matte sheet, one real photograph, 3 choices, 3 s countdown, answer stamp | "why do bridges have metal teeth?" | 24.38 s | Andrew +3 % | 32 s | `hs_style5_quiz.mp4` |
| 6 | `kurzgesagt` | pastel field, deep-indigo arcs, two-tone flat shapes, pill labels | "how big would Earth be as a neutron star?" | 19.06 s | Brian +0 % | 70 s | `hs_style6_kurzgesagt.mp4` |

All six: 1080×1920, 30 fps, H.264 + AAC 192 kbps, −14.5 LUFS, true peak ≤ −1 dB,
`amp.qa` 14/14, style gate PASS, caption clock = measured `WordBoundary` (pilot runs:
51/51, 46/46, 41/41, 45/45, 63/63, 35/35 words matched 1:1 to the script).

## The chain (identical for all six)

```
edge-tts (one mp3 per line, cached by text+voice+rate)
  -> WordBoundary word clock                    nfmt/engine.py
  -> padded track (lead/gap/tail/hold)          nfmt.engine.build_track
  -> 1-3 word in-frame captions                 <format>.captions_cls
  -> voice chain to -14 LUFS                    amp.audio.voice_process
  -> procedural SFX from the cue map            nfmt.snd + <format>.sfx
  -> master to -14.5 LUFS + limiter             amp.sfx.master
  -> frames -> ffmpeg (H.264/AAC)               <format>.renderer + nfmt.build.encode
  -> mp4 QA (14 checks)                         amp.qa
  -> style gate on 15 real frames               nfmt.style_qc / style_vec_qc / spot.qc
```

Why `edge-tts` and not the local ONNX voice: the service reports where each word actually is
inside the audio it returns, so captions are measured, not ASR-guessed and snapped to the
script. That removed the whisper pass (and its ~80 ms drift) from every build.

## Writing a new episode

A format is a Python class with a **plain-data episode spec**. Only `scenes`, the cue map and
(optionally) colors change from episode to episode — the engine, captions, SFX kit, loudness
and QA are shared.

```python
class MyEpisode(PaperDiagram):          # reuse a style's renderer
    key = "my_episode"
    out_name = "hs_style1_my_episode.mp4"
    scenes = [
        {"text": "Hook line, one breath."},
        {"text": "Second beat.", "hold": 0.10},      # hold = extra silence after the line
        {"text": "Payoff.",      "hold": 0.35},
    ]
    pads = {"lead": 0.30, "gap": 0.30, "tail": 0.70}
    dur_range = (15.0, 22.0)
    # cue map: the format's own renderer reads self.timeline(words, windows, total)
```

Registration is one line in `nfmt/formats/__init__.py`. Then:

```bash
python3 -m nfmt.build my_episode --tag v1
python3 tools/sheets.py my_episode --run runs/nfmt/my_episode
```

Episode spec rules of thumb:

* 6–9 lines, 15–22 s (style 5 up to 26 s). `nfmt.build` refuses nothing, but `amp.qa` fails
  a duration outside `dur_range`.
* Write for the voice: no acronyms, no brackets, no digits where a word is shorter
  ("eight psi", not "8 psi" — the caption chunker reads the script, the sound reads the text).
* Cues (`fmt._cue("hole", 0.02)`) are looked up in the measured word list, so a re-voiced
  episode re-times its own animation for free. If a word is missing, the cue falls back to
  the beat start.

## Style gates

| gate | checks | where |
|---|---|---|
| paper (1, 3, 4) | n90 ≤ 4 · sat_hi ≤ 0.03 · soft ≤ 0.05 · bg ≥ 0.35 | `nfmt/style_qc.py` |
| spot (2) | bg ≥ 0.35 · sat_hi ≤ 0.03 · n90 ≤ 4 · red ≤ 0.04 · ink ≤ 0.20 | `nfmt/spot/qc.py` |
| vector (6) | n90 ≤ 14 · edge ≤ 0.10 · soft ≤ 0.13 · sat 0.15–0.52 · bg 0.10–0.80 · neon ≤ 0.02 · luma 45–220 | `nfmt/style_vec_qc.py` |
| quiz (5) | photo + type only; no gate (the photograph is measured by eye, not by the paper gate) | — |

The gates exist to catch the "AI HUD" failure mode the channel's research identified: thin
bright linework, bloom, a near-black field. Reference frames from the real channels measure
in the same range (Domics live frame: n90 4, sat_hi 0.003, soft 0.028; Kurzgesagt live
frame: n90 8, sat 0.39, sat_hi 0.18).

## Third-party assets

* **Style 5 photograph** — `q5/refs/p00.jpg`: bridge expansion joint at the Donaubrücke in
  Krems an der Donau, Austria, by **GT1976**, Wikimedia Commons, **CC BY-SA 4.0**. Cropped and
  colour-graded; no other change. Because the video contains that photograph it is itself
  shared under CC BY-SA 4.0, and the description carries the attribution + licence line
  (`publish/hs_f5_quiz.json`). Replacing the photo with an own/CC0 shot removes both
  obligations. See `q5/refs/ATTRIBUTION.md`.
* **Fonts** — `nfmt/assets/fonts/`: Montserrat, Archivo Black, Poppins, Figtree, Kalam,
  Caveat, Patrick Hand, Architects Daughter, Gloria Hallelujah, Permanent Marker. All SIL
  Open Font License 1.1 (see `nfmt/assets/fonts/LICENSE.md`).
* **Land mask** — `nfmt/assets/land_grid_01.png`, rasterised from Natural Earth 10m
  (public domain).

## Known gaps

* Style 1: the fog doodle sits in the right margin, so the last ~3 s change mainly captions.
* Style 4: 8 poses/faces only; inside a cut the body is static (boil, tail, hop are the
  motion), and 185 ms/frame is the slowest of the six because every cut rebuilds its cast.
* Style 5: one photograph, one question — the format needs a new rights-cleared photo per
  episode.
* Style 6: the globe does not rotate (the orthographic mask is cached per radius), and
  7.6–13.3 s is a quiet stretch with one planet + one pill.
* All: no music bed (deliberate — the reference channel has none), one voice per format
  (re-voice with `--voice/--rate`; nothing else changes but the timings).
