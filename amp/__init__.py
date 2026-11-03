"""Autonomous Media Pipeline (AMP) - minimal end-to-end shorts renderer.

Modules (each usable alone):
  config     - paths to local tools/venvs/fonts (no secrets)
  storyboard - load + validate storyboard JSON
  tts        - narration via local Supertonic (subprocess into its venv)
  align      - word timestamps via local faster-whisper (subprocess into its venv)
  audio      - concat scene VO with pads, two-pass EBU R128 loudnorm
  captions   - word-timed ASS captions with active-word highlight
  visuals    - procedural 1080x1920 scene frames (title, flow diagram) + transitions
  render     - pipe frames + audio + ASS into ffmpeg -> H.264/AAC mp4
  qa         - ffprobe spec checks, black frames, loudness, duration
"""
