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
