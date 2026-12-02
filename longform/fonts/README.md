# fonts — the long-form engine's type

Five static weights of **Inter**, the only family the v3 engine bakes its type with
(`lf_pro.FONT`: 400/500/600/700/800; `editorial/tokens.py` points `FONT_DIR` here).

| File | Weight | Used for |
|---|---|---|
| `Inter-400.ttf` | Regular | fallback weight |
| `Inter-500.ttf` | Medium | small labels |
| `Inter-600.ttf` | SemiBold | labels, names, captions (`F_TEXT`) |
| `Inter-700.ttf` | Bold | emphasis |
| `Inter-800.ttf` | ExtraBold | figures (`F_DISPLAY`) |

## Licence

**Inter** — Copyright 2016 The Inter Project Authors (https://github.com/rsms/inter),
released under the **SIL Open Font License 1.1** (https://openfontlicense.org).
The font files' own `name` table carries the copyright line (nameID 0) and the OFL
URL (nameID 14); embedding in rendered video is permitted by the OFL.

Korean text is not set in Inter: `lf_pro._font_for` routes Hangul to
`/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.otf` on the render box and falls
back to Inter where that file is absent (no Hangul in the reference episode).
