# COST_AND_LICENSE_REPORT

_Last updated: 2026-11-03 15:35 KST_. **Spend to date: $0.** No paid API, credits or subscriptions used. No network calls during render (TTS and ASR run locally).

## Components used in renders
| Component | Version | Licence | Commercial use | Verified how |
|---|---|---|---|---|
| ffmpeg (Debian build, libx264, libass) | 7.1.5 | GPL (x264/build) / LGPL core | Yes, used as a tool; outputs not encumbered | Debian package |
| Supertonic code (`supertonic` pip) | 1.3.1 | MIT | Yes | `pip show supertonic` → `License-Expression: MIT` |
| Supertonic-3 **model weights** | supertonic-3 | **BigScience OpenRAIL-M** | Yes, with use-based restrictions (no disinformation, harassment, impersonation etc.); licensor claims no rights in Output | `~/.cache/supertonic3/LICENSE`, `README.md` ("license: openrail") |
| faster-whisper | 1.2.1 | MIT | Yes | `pip show faster-whisper` |
| Whisper small.en weights (Systran CT2 conversion) | — | MIT (OpenAI Whisper) | Yes | UNVERIFIED on box (HF model card not opened this session) |
| Pillow / numpy | 13.0 / 2.5.4 | HPND / BSD-3 | Yes | known licences |
| Pretendard font | ExtraBold | SIL OFL 1.1 | Yes (embedding in video fine) | known licence; file `/home/box/.fonts/Pretendard-ExtraBold.otf` |
| Noto Sans CJK KR | Bold | SIL OFL 1.1 | Yes | known licence |
| **Inter** (`longform/fonts/Inter-400…800.ttf`) | 400–800 static | SIL OFL 1.1 | Yes (embedding in video fine) | font `name` table: "Copyright 2016 The Inter Project Authors" (nameID 0) + openfontlicense.org (nameID 14); upstream github.com/rsms/inter |

## Music / SFX
**Downloaded, not yet applied (music work parked 15:23 KST on user priority change):**
| File | Title / author | Licence | Source URL | Downloaded | sha256 |
|---|---|---|---|---|---|
| `assets/music/insistent_yd_cc0.ogg` (gitignored) | "Insistent: background loop" by **yd** (OpenGameArt, 2012), 128.7 s, Vorbis 44.1 kHz stereo, −19.6 LUFS | **CC0 1.0** (licence field on page links to creativecommons.org/publicdomain/zero/1.0/) | https://opengameart.org/content/insistent-background-loop | 2026-11-03 15:22 KST | c5e0eccb09379301c56e95c6b6586e842be0ef363938b8d1062518280da99cfb |
Residual risk: CC0 is a waiver by the uploader; OpenGameArt does not verify authorship. Content-ID claims by third parties are possible for any library track — low for a 2012 OGA original, UNVERIFIED.
Previously: Existing tracks in `/workspace/bgm` and `/workspace/next6/lib*` have unverified licences → not used. Next: source CC0 tracks (licence page URL + download date recorded per file) before adding a BGM bed.

## Visual assets (visual-first style test, 2026-11-03)
| Asset | Origin | Licence / rights | Notes |
|---|---|---|---|
| `assets/textures/ne_110m_land.geojson` | Natural Earth 110m land via github.com/nvkelso/natural-earth-vector | Public domain (Natural Earth terms) | rasterized by `blender/make_earth_texture.py` |
| Blender shots (`blender/shot_*.py`) | own work, bpy 5.2.3 (Blender GPL applies to the software, not to renders) | ours | |
| `assets/images/ai_cable_ship_v1.jpg` (gitignored) | GenerateImage tool (shared Grok quota), 720x1280 | AI-generated; illustrative only, not a real identifiable ship | must be labelled as illustration if platform rules require AI disclosure (UNVERIFIED) |
| NASA Blue Marble texture | attempted, TLS error from box → not used | public domain | — |

## Content / facts
- Facts and figures cited from ICPC (iscpc.org) and TeleGeography FAQ; text re-written in our own words, no copied visuals. TeleGeography map images are CC BY-SA 4.0 — **not used** (would force share-alike + attribution).
- All graphics in renders are procedurally drawn by `amp/visuals.py` (our own).

## Platform-policy notes (to check before publishing)
- Synthetic (TTS) narration: check YouTube/TikTok/Meta AI-content disclosure rules at publish time (Phase 10). Status: UNVERIFIED.

## Pending checks
- Remotion company licence terms (needed only if we adopt Remotion; may require a paid company licence above a team-size threshold) — UNVERIFIED.

## 2026-11-03 — hs_001 v2 assets
- SFX: OpenGameArt "100 CC0 SFX", "50 CC0 Sci-Fi SFX", "75 CC0 breaking/falling/hit sfx" (rubberduck) — CC0, verified on page 16:13 KST; sha256 in assets/sfx/LICENSES.md. Own synth whooshes/underwater ambience (amp/sfx.py).
- All 3D shots own work (procedural Blender); Natural Earth (public domain) for globe. Spend: $0.
