# Assembly format — scored topic list (Hidden Systems main format, owner decision 2026-11-03 20:22 KST)
Format: **finished object + its sound (frame 0) → bursts apart (<1 s) → parts fly back in real build order (one every 1.5-3 s, overshoot + snap SFX) → mechanism "aha" hold with push-in → it works → last frame = first frame.** Rendered with `shotlib/templates/assembly.js` (JSON-only objects in `shotlib/objects/`) + pen watercolor look.
Companion files: `research/assembly_format/BENCHMARK.md` (format benchmark, references + takeaways) and `research/assembly_format/TOPICS.md` (10-topic shortlist with sources). Raw YouTube search metadata (yt-dlp, free, no downloads): `research/assembly/*.jsonl` (2026-11-03 20:23-20:30 KST).

## What the evidence says (short)
- Narrated "how X works" with a question hook wins; pure product "exploded view" eye-candy Shorts get ~0-6 k views (`q_shorts_iphone_exploded_view`, `q_shorts_cybertruck_3d_animation`: 50-30 k). → never ship a silent assembly; always hook + VO + payoff.
- Mechanism hits on our niche: Zack D. Films "How A Car Differential Works" 12 M, "Pencil Sharpeners" 21 M, "Ladder Trap" 19 M; Insider "Stapleless Stapler" 1.1 M (54 s); engineerguy click pen 1.57 M; Jared Owen click pen 0.9 M / Rubik's cube 1.5 M; "Hidden features of tape measure" 46.8 M (long-form); Animagraffs mechanical watch 6.2 M.
- Hype subjects pull search volume but the 3D-animation Shorts on them are weak (Cybertruck 3D shorts < 1 k typical) — the hook must be a *surprising fact*, not the brand.
- Length: 25-40 s; one visual beat every 1.5-4 s (our QA enforces 1.5-4.0 s).

## Scores (1-5; parts = visible pieces, target 5-9, buildable from cyl/lathe/box/helix/extrude/gear/array)
| # | Topic | Type | Hook (one line) | Hook | Assembly clarity | Parts | Sources | IP risk | Total* |
|---|---|---|---|---|---|---|---|---|---|
| 1 | Retractable click pen | everyday | "This pen makes two clicks every time you press it." | 4 | 5 | 8 | 5 (Parker US2971283A, BIC kit) | low (generic) | **23** ✅ built (hs_003) |
| 2 | Tesla 4680 battery cell | hype | "Tesla made the battery bigger, and it got more powerful." | 5 | 4 | 7 | 5 (Battery Day deck, Verge/Electrek) | low-med (name factually, no logo) | **22** → hs_004 draft |
| 3 | Pin-tumbler padlock | everyday | "The right key is just the right heights." | 5 | 5 | 9 | 4 (Yale patents) | low | **22** |
| 4 | Tape measure | everyday | "Why does the hook on a tape measure wiggle?" | 5 | 4 | 6 | 3 (verify patent) | low | 20 |
| 5 | Tesla key card (NFC, no battery) | hype | "This card has no battery. So how does it unlock a car?" | 5 | 4 | 5 | 4 (owner's manual, ISO 14443) | low-med | 20 |
| 6 | Stapler (anvil flips the legs) | everyday | "A stapler doesn't bend staples. This dent does." | 4 | 5 | 7 | 3 | low | 20 |
| 7 | Toilet flush (fill + flapper) | everyday | "Your toilet refills itself and knows exactly when to stop." | 4 | 4 | 7 | 3 | low | 19 |
| 8 | Zippo-style windproof lighter | everyday | "That clink is a design feature." | 4 | 4 | 7 | 3 | med (trade dress; generic only; fire = ad-suitability) | 17 |
| 9 | Mechanical watch escapement | everyday/luxe | "This watch ticks 28,800 times an hour, with no battery." | 4 | 3 | 9+ | 4 | low | 18 (gears via `gear`; many parts) |
| 10 | Zipper | everyday | "Two rows of teeth, one slider, zero hooks." | 4 | 3 (needs sliding, not only assembly) | 5 | 4 (Sundback US1219881) | low | 17 |
| 11 | MagSafe-style magnetic charger | hype | "Why does your charger snap onto the phone?" | 4 | 4 | 6 | 3 | med (Apple trademark → say 'magnetic phone charger') | 17 |
| 12 | Wireless earbud | hype | "There's a whole speaker in here the size of a pea." | 4 | 4 | 8 | 2 (teardowns only) | med (AirPods shape = trade dress → generic bud) | 16 |
| 13 | Starlink-style dish (phased array) | hype | "This dish tracks satellites without moving." | 5 | 3 (array is a concept, hard to 'snap') | 7 | 3 | med | 16 |
| 14 | Rubik's-style cube core | everyday | "Why doesn't this cube fall apart?" | 4 | 5 | 6 (core, 6 centres, edges, corners as arrays) | 3 | med (Rubik's trademark → 'puzzle cube') | 16 |
| 15 | Cybertruck flush door / Model Y gigacasting | hype | "This car's back half is ONE piece of metal." | 5 | 2 (casting = less 'assembly'; flip: 70 parts → 1) | 70→1 | 4 (Tesla Q-calls, press) | med | 15 |
*Total = hook + clarity + sources + parts-fit (5 if 5-9) + IP (5 low / 3 med / 1 high), roughly; tie-break = build effort.

## Recommended order
1. hs_003 click pen (done, test render) · 2. hs_004 Tesla 4680 (draft storyboard) · 3. padlock · 4. Tesla key card · 5. tape measure · 6. stapler. Alternate hype / everyday each episode.

## IP rules for this format
Generic depiction only: no logos, no exact product shapes (AirPods/Zippo/Rubik's trade dress), brand named factually in VO/title only when it's the actual subject ("Tesla's 4680 cell"), numbers attributed ("Tesla said…") when they are company claims.
