# Autonomous Media Pipeline (AMP)
Local, $0 shorts renderer for **Hidden Systems** and **Failure Autopsy**. Start with `PROJECT_STATE.md`.
```bash
python3 tests/test_units.py
nice -n 19 python3 -m amp.run storyboards/smoke_hidden_systems_baggage.json --min 5 --max 20
```
Outputs go to `out/<id>/` (gitignored). Never commit media or tokens.

Six ultra-light, code-only Shorts formats (paper diagram, spot ink, minimal icon, doodle
story, photo quiz, pastel vector) share one `edge-tts` narration path and one command:
`python3 -m nfmt.build --list`. See `docs/NFT_SIX_FORMATS.md`.

`nfmt/morph_rail.py` is the seventh path and the first fully unattended one: one story JSON
(B/MORPHOGRAM + C/TIMELINE RAIL in a single continuous world) in, a 35-45 s mp4 out, with every
cue derived from the voice clock —
`python3 -m nfmt.morph_rail episodes/hs_mr_default.json --out /workspace/downloads`.
A beat may name its country (`"flag": "DE"`), which draws a monochrome round flag badge in front of
the enlarged country name, and a rail beat always stands beside the station before it, two columns
on one 0-100 scale, the live one filled with a grid of bodies instead of a flat bar.
The authoring contract (what the Grok bot writes, and nothing else) is
`docs/SCHEMA_MORPH_RAIL.md`; the checks are `python3 tests/test_morph_rail.py` and, on the
delivered file, `python3 tools/morph_rail_verify.py runs/nfmt/morph_rail_<id>/build_log.json`.
