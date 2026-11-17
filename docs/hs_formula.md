# HS shorts formula

Source of truth: `brand/hs_formula.json` (thresholds + sources per rule).
Enforced for **every 2D episode** before any render by `flat2d/formula.py`
(called from `tools/story_2d.run_story_2d`), plus title/hook checks at story
time (`hs_pipeline/modules/topic_story.validate_story`). Distilled read-only
from existing studies; no new channel research.

| Rule | What the gate checks | Sources |
|---|---|---|
| Hook (question-first, default) | first SFX <= 0.5 s, first visible event <= 0.5 s, hook text by 0.15 s and ends with `?`, principle part visible (photo peeled, >= 50 % of its outline in the lens) by 1.2 s | hookbench (결과 먼저, 첫 프레임 훅 자막), pro_style (headline at frame 0), owner 2026-11-17 |
| Re-hook | no gap > 3 s without an SFX, label, cut, ping, state change or scan | hookbench (0.5–3 s 시각 변화), pro_style (2–3 s per visual) |
| Camera | <= 4 shots, each >= 2.5 s, hard cuts only at shot starts, one single-direction push per shot, zoom rate <= 0.12/s, push <= 1.25x | pro_style (hard cuts, slow 3–5 % Ken Burns, no punches), GlobeFlip QC (CAM_LOCKED_OR_SINGLE, monotone hold push) |
| Payoff | chain links in order, >= 0.4 s apart; payoff by 75 % of runtime and held >= 1.5 s | naro (step-by-step cross-section), pro_style (hold verdict 1.5 s), 2d study (one moving idea) |
| Length | 12–18 s | 2d study (11–21 s band), global study (loop hits 5–18 s) |
| Loop | last frame pose = frame 0, photo fully back (reverse wipe) and the hook question back on screen (`hook_reprise` label); pixel seam (first vs last frame) <= 0.5 after render | next6 loopEnd, hookbench (루프), pro_style (no CTA), GlobeFlip loop-rhyme |
| Text | <= 1 label per beat, labels <= 3 words (hook <= 5), >= 28 px @1080 (hook >= 64), inside top 192 / bottom 1500 px @1920 | naro (28 px floor, 2–4 words), 2d study (light labels), GGT README safe area |
| SFX | SFX on the hook event and within 0.15 s of every chain link; -14 LUFS | owner (click-off CLACK), pro_style (faint bed) |
| Title | `<Object>: Why/How <literal question>` + emoji, <= 60 chars | backlog (keyword first, 🤔), global study ("How Gas Pumps Know When To Stop") |

## Engine support

- `camera.mode: "shots"` (flat2d/camera2d.py): one slow push per beat, hard
  cut at each beat start (`cut` frames; jolt / part-snap gates exempt them),
  last shot pushes exactly onto frame 0's pose. `beat.shot_pose:
  "opening_real"` starts a shot on the registered photo pose.
- `opening_real.scan_s` / `scan_ease: "sine"`: peel timing (hs_102: 0.30→0.95 s,
  the line visibly travels), reverse peel in the last `scan_s` (loop).
- Resets of state happen only on hard cuts or under the full photo (the
  part-snap gate allows exactly those).
- Orphan fragments (`flat2d/visibility.py`): a part clipped by the lens to
  < 25 % of its outline and touching nothing well-visible is hidden for the
  whole shot; gate `orphan line fragment` fails any that is still drawn.
- SFX kinds `clack` (click-off) and `hiss` (air into the hole) in overlay_qc/audio.py.
