# Trend scan for the assembly format — 2026-11-03 22:00 KST (owner pt63u: "다음 작업은 인기, 트랜드 있는 주제로")
Format: clean-3D disassemble -> reassemble -> mechanism explained (one object, 5-9 simple parts, mechanism aha, fact hook).
Evidence: TubeAlfred YouTube search (Shorts, uploaded last month; view counts as returned 2026-11-03), X public post counts (last 7 days), X news, web news.
X trending (US) today = US midterm election day + sports; no tech object in the trend list, so trend evidence below comes from post counts + Shorts views.

## Scores (1-5, higher = better; risk: 5 = lowest risk)
| Candidate | Trend now (numbers) | Similar mechanism Shorts (last 30 d) | Buildable in template | Trademark/likeness risk | Sources | Total |
|---|---|---|---|---|---|---|
| **Foldable iPhone hinge** (iPhone Duo, out 2026-10-23) | **5** — X "iPhone Duo" 150,069 posts / 7 d (peak 39,952 on 10-28; still 12,886 on 11-02); X News: sold out + hinge-crack stories this week | **4** — "iPhone Duo hinge is NOT for folding" 270K [EboIlsbgpZc]; "I compared Apple's hinge to Samsung's" 93K [AuVDlufp4s8]; "Why iPhone Duo screens are cracking" 52K [gXDLRvR_0aw]; no clean-3D mechanism explainer in the top 10 | **4** — two slabs, link chain, gears (have `gear`), springs (`helix`), cams, magnets, pleated cable; screen = ~14 segment chain (only new work: teardrop curve in authoring script) | **4** — generic slab, no logo/camera replica; name used descriptively | **5** — Apple PR (100+ parts, magnets), iFixit teardown (watchband links, virtual pivot, gears, springs, pleated cable), HTX CT (15-145°, 3.85 mm teardrop), AppleInsider | **22** |
| **Tesla Roadster cold-gas thrusters + suction fan** (event 2026-10-15) | **4** — X "Roadster Tesla" 21,794 posts / 7 d; event 19 days old | **5** — "Tesla 'Flying' Roadster with SpaceX Thrusters" 2.7M [wr_kIL-4BYQ]; "Tesla unveils new Roadster that can fly" 751K [-9azAULZjYI]; "How Tesla's flying car actually works" 323K [fdm5URRPCAQ]; "Inside the Tesla Roadster: cold gas thrusters…" 178K [thiK5VM-WHs] — already explained a lot (saturating) | **3** — tank (COPV), valve, nozzle, fan, skirt are easy; car body must be a generic wedge (no Roadster replica) | **3** — car shape likeness; Musk claims only | **3** — Tesla event video [qt5p-_tE8d0] (2 COPV, ~600 L air, 10 nozzles, self-refilling tank), AP, Road & Track (0-60 0.81 s claim); no engineering doc | **18** |
| **Tesla Optimus V3 tendon hand** (V3 reveal pending) | **2** — X "Optimus Tesla" 5,593 posts / 7 d | **3** — "Elon Musk $20K Optimus Robot" 296K [5YElyNaq31Y]; "Optimus hands are 'shockingly difficult'" 33K [Og8cLu38pPo]; "Xiaomi's robot hand…" 30K | **4** — 3 phalanges + pulleys + 3 cables + forearm actuators | **4** — generic robot finger | **4** — Tesla patents (3 cables/finger, actuators in forearm, wrist cable transition) via Teslarati / NotATeslaApp; Musk: "this one didn't actually work" (design changed) | **17** |
| Tesla 4680 cell (draft hs_004) | 1 — no news this week | 1 — best related Short 6.1K | 5 | 4 | 4 | 15 |
| Switch 2 Joy-Con magnets | 1 | 2 — accessories 47K, no mechanism Shorts | 4 | 3 | 3 | 13 |
| SpaceX Raptor | 2 (Starship flight 15 static fire) | 2 — "How SpaceX's Raptor engine works" 14K | 2 (turbopumps too complex for 5-9 parts) | 4 | 4 | 14 |
| Controller Hall-effect sticks | 1 | 1 — ≤3.6K | 5 | 5 | 4 | 16 (no trend) |
| Butter squishies / NeeDoh (viral toy) | 5 — Shorts 16.8M [75IU-ZYDgWI], 8.3M, 8.2M | — | 1 — no mechanism | 3 | 2 | n/a |
| Starlink phone (SpaceX–Boost talks) / Cybercab | 3 / 2 | 1 / 1 (Cybercab ≤9.2K) | 1 (no single object) / 2 | 4 | 3 | low |

## Top 3 + hooks
1. **Foldable iPhone hinge** — "This phone folds flat, but its screen never does." (aha: the screen curls into a <4 mm teardrop; watch-band links pivot around a point inside the screen; gears keep both halves in lockstep; cam+spring friction holds 15-145°.)
2. **Tesla Roadster thrusters** — "Tesla's new Roadster does flips using nothing but air." (aha: two tanks of compressed air, 10 nozzles = Newton's 3rd law; a fan sucks the car to the ramp so it can hang upside down — per Tesla's claims.)
3. **Optimus V3 hand** — "Tesla's robot hand has no motors in it." (aha: actuators live in the forearm and pull three cable tendons per finger, like your own forearm muscles; wrist cable transition stops fingers twitching when the wrist bends.)

## Recommendation: #1 foldable iPhone hinge -> storyboards/hs_005_foldable_hinge.json (DRAFT)
- Freshest and biggest conversation right now (150K X posts in 7 days vs 22K Roadster), mechanism IS the story (hinge cracks are in the news), and the top Shorts are talking-head/hands-on — no clean exploded-3D explainer yet (our gap).
- Roadster has bigger Shorts views but is 19 days old and already has 300K-view "how it works" explainers; keep it as the next hype pick (needs a generic car-body object).
- Facts locked to sources; do NOT state the crack cause (iFixit: theories only). Generic phone, no Apple marks; "Apple says … over a hundred parts" is attributed.
- Build cost: new object `foldable_hinge` (~9 parts + 14 screen segments, primitives only) -> expect ~4-5 min cold render like hs_003. Not rendered yet (owner approves first).
