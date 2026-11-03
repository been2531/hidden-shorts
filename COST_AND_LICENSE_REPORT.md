# COST_AND_LICENSE_REPORT

_Last updated: 2026-11-03 15:21 KST_. **Spend to date: $0.** No paid API, credits or subscriptions used. No network calls during render (TTS and ASR run locally).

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

## Music / SFX
**None used.** Existing tracks in `/workspace/bgm` and `/workspace/next6/lib*` have unverified licences → not used. Next: source CC0 tracks (licence page URL + download date recorded per file) before adding a BGM bed.

## Content / facts
- Facts and figures cited from ICPC (iscpc.org) and TeleGeography FAQ; text re-written in our own words, no copied visuals. TeleGeography map images are CC BY-SA 4.0 — **not used** (would force share-alike + attribution).
- All graphics in renders are procedurally drawn by `amp/visuals.py` (our own).

## Platform-policy notes (to check before publishing)
- Synthetic (TTS) narration: check YouTube/TikTok/Meta AI-content disclosure rules at publish time (Phase 10). Status: UNVERIFIED.

## Pending checks
- Remotion company licence terms (needed only if we adopt Remotion; may require a paid company licence above a team-size threshold) — UNVERIFIED.
