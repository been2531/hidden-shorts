"""Hidden Systems 2D cross-section mode (owner decision 2026-11-17).

One story.json (mode "2d") + one vector part file = one episode:
  scene.py    vector parts, animated vars (tracks), flows, fluids, pings
  camera2d.py Snap-Burst + Creep on a flat world, same plan schema as explainer.camera
  render.py   supersampled PIL renderer in the locked "HS Signal" look (brand/hs2d_signature.json)
  gates.py    2D gates: principle visible at frame 0, flow motion, line weight, aliasing, hook event, loop state
"""
