# Candidate: "Tesla Model Y — whole car apart and back together" (owner idea pt64u, 2026-11-03)

Status: **RESEARCH ONLY — parked** (owner priority 2026-11-03 22:01 KST: build the 3 trend candidates first; Model Y after). Nothing built.

## Verified numbers (open sources, accessed 2026-11-03)
| claim | value | source |
|---|---|---|
| Model 3 rear underbody parts replaced by one Model Y rear casting | **70 metal parts → 1** | Electrek 2021-01-11 https://electrek.co/2021/01/11/tesla-starts-production-model-y-massive-single-piece-rear-casting/ ; SAE/MET "around 70 stampings, extrusions and castings" https://www.mobilityengineeringtech.com/component/content/article/44545-sae-ma-03865 |
| Single-piece rear casting in production | Dec 2020 (Fremont) | Electrek 2021-01-11 |
| Giga Press (IDRA) clamping force | 55,000–61,000 kN (≈5,600–6,200 tf) | Electrek 2021-02-04 https://electrek.co/2021/02/04/tesla-video-giga-press-in-action-producing-giant-single-piece-rear-body/ |
| Giga Press size | ~19.5 m long, 410+ t | SAE/MET |
| Robots removed from body line | ~300 (Musk claim — attribute) | Electrek 2021-02-04 |
| Battery Day projection (Model Y rear underbody) | cost −40 %, 79 fewer parts; full front+rear casting + structural pack: 370 fewer parts, −10 % mass, +14 % range (projection, attribute) | Tesla Battery Day deck https://digitalassets.tesla.com/tesla-contents/image/upload/IR/2020-battery-day-presentation-deck ; video https://www.youtube.com/watch?v=CQfKZ5lo9dc |
| Structural pack | cells glued between top/bottom sheets (honeycomb), pack = floor; aircraft wing fuel-tank analogy; own casting alloy, no heat treatment | Battery Day video (Musk) |

## Trend / format evidence
- X: "Model Y" 17,841 posts / 7 d (get_posts_counts_recent, 2026-11-03).
- YouTube Shorts (TubeAlfred, last month): gigacasting Shorts weak — best 2,600 views (Zs8aNMSujWk); "Giga Press Casts a Whole Car in Minutes" (FAGfzpEAJqs) 279 views.
- Car exploded-view Shorts (past year): best 39K (x03Z6wZvljk, a tutorial); manual gearbox exploded 4.7K; "Sports car come apart … rebuild itself" 1.1K.

## Score (same 25-pt rubric as 2026-11-03_trend_scan.md)
trend 3 · Shorts proof 2 · buildable 3 · risk 4 · sources 5 = **~17 / 25** (below hinge 22, Roadster 18; ≈ Optimus 17).

## Build plan if picked later (not started)
- ~8 modules: rear casting, front casting, structural pack with cell grid (needs a small `grid` array geo in assembly.js), front + rear drive units, 4 wheels, seats, glass roof, body panels. Generic EV silhouette; Tesla named only in title/description; numbers attributed.
- Hook: "This car's whole back end is ONE piece of metal." Keyword card: "~70 PARTS → 1".
- Effort ~3–4 h object authoring + 1 template feature + 2–3 previews; render ≈0.2–0.25 s/frame → ~5–6 min cold for ~36 s at ≤3 cores.
