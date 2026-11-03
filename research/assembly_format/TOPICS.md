# Assembly format — topic shortlist (2026-11-03 20:31 KST)
Difficulty = build effort with procedural primitives (lathe/cylinder/box/spring) in the shotlib assembly template. Sources marked ✅ were opened/read this session; ⚠️ = known source, verify before scripting.

## Trending (5)
1. **Tesla 4680 battery cell** — hook: "Tesla made this battery bigger — and it got *more* powerful."
   Parts (7): can, jelly-roll (anode/separator/cathode spiral), shingled tab-less foil edge, top cap, bottom cap, insulator, vent.
   Aha: "tabless" laser-patterned foil edges make dozens of connections -> 50 mm instead of 250 mm electrical path, so a 46x80 mm cell gets 5x energy / 6x power vs 2170.
   Sources: ✅ Tesla Battery Day 2020 transcript (Drew Baglino); ✅ TechCrunch/Electrek 2020-09-22 coverage. Difficulty: medium (spiral jelly-roll = lathe + spiral tube).
2. **Tesla flush electronic door handle** (and why China bans hidden handles from 2027) — hook: "This door handle has no handle."
   Parts (6): flush paddle, pivot, micro-switch, door ECU/latch actuator, 12 V battery, manual release cable.
   Aha: pushing the paddle only presses a switch; a motor opens the latch — no 12 V, no door (mechanical backup is inside).
   Sources: ✅ NHTSA ODI PE25010 (Model Y MY2021 door handles, 2025); ✅ AP/BBC/NPR on China MIIT rule (mechanical releases required from 2027-01-01). Difficulty: medium. Note: safety/news topic -> careful wording, no brand bashing.
3. **Tesla key card (NFC)** — hook: "This card has no battery. So how does it unlock a car?"
   Parts (5): card shell, copper antenna coil, NFC chip, B-pillar reader coil, car.
   Aha: the reader's field powers the card's chip through its coil (passive NFC) — tap on the B-pillar.
   Sources: ✅ Tesla Model 3 Owner's Manual "Keys" (B-pillar reader); ⚠️ NFC Forum / ISO 14443 for passive powering. Difficulty: easy (flat layers!).
4. **Starlink dish** — hook: "This dish tracks satellites without moving."
   Parts (7): radome, antenna tile array, RF board, motor (Gen1), mast, router, cable.
   Aha: phased array — thousands of small antennas steer the beam electronically.
   Sources: ⚠️ starlink.com/specifications; ⚠️ SpaceX FCC filings. Difficulty: medium-high (many tiles = instanced boxes OK).
5. **Apple MagSafe / Qi2 magnetic charger** — hook: "Why does your charger snap onto the phone?"
   Parts (6): ring magnet array, alignment magnet, charging coil, shield, NFC/sensor, case.
   Aha: a ring of magnets aligns the coils, so less energy is wasted.
   Sources: ⚠️ Apple Support "MagSafe charger" doc; ⚠️ WPC Qi2 spec announcement. Difficulty: easy.

## Everyday (5)
6. **Retractable ballpoint (click) pen** — hook: "This click is a tiny machine."
   Parts (7): lower barrel+tip, refill (ball tip), spring, cam, upper barrel w/ guides, push button/plunger, clip.
   Aha: one press = two clicks; slanted cam teeth turn the cam every press and the barrel ridges hold it "out" or let it drop "in" — and the refill turns a little each time.
   Sources: ✅ Parker Pen Co. patent **US2971283A** (filed 1958, granted 1961-02-14: cam body with 45° helical cam surfaces, plunger fingers, fixed stop members; cartridge "rotated ninety degrees each time moved from one position to the other"); ✅ engineerguy "How a Retractable Ballpoint Pen Works" (Parker Jotter 1954, four clicks per out-and-in cycle, 45° per click event); ✅ Jared Owen "How Does a Clicky Pen Work?" (generic cam/guide design, two clicks per push). Difficulty: **easy**.
7. **Tape measure** — hook: "Why doesn't a tape measure flop over?"
   Parts (6): case, coil spring, spool, curved blade, hook (sliding rivets), lock.
   Aha: the blade is curved (concave) so it stays stiff; the hook slides by its own thickness (true zero for push and pull).
   Sources: ⚠️ US patent (Farrand concave-blade rule, 1920s — look up number); ⚠️ Stanley product docs. Difficulty: easy-medium (spiral spring). Note: biggest benchmark views (46.8 M).
8. **Pin-tumbler padlock** — hook: "The right key is just the right heights."
   Parts (8): body, shackle, cylinder plug, 4-5 key pins, driver pins, springs, key.
   Aha: the right key lifts every pin split to the shear line, so the plug can turn.
   Sources: ⚠️ Linus Yale Jr. patents (US 31,278 1861; US 48,475 1865 — verify). Difficulty: medium (many small pins = repeated cylinders).
9. **Zipper** — hook: "Two rows of teeth, one slider, zero hooks."
   Parts (5): left tape+teeth, right tape+teeth, slider (Y channel), pull tab, stops.
   Aha: the slider's Y-shaped channel forces cup-shaped teeth to nest into each other.
   Sources: ✅ Gideon Sundback US1219881 "Separable Fastener" (1917); ✅ Smithsonian NMAH patent model. Difficulty: medium (needs a continuous slider motion, not only an assembly).
10. **Zippo lighter** — hook: "That 'clink' is a design feature."
    Parts (7): case bottom, lid + hinge, chimney, flint wheel, flint + spring, wick, cotton/rayon.
    Aha: the chimney holes shield the flame from wind; the hinge cam gives the clink.
    Sources: ⚠️ Zippo patent US2032695 (1936, verify) + zippo.com history. Difficulty: easy-medium. Note: fire/smoking-adjacent — check YouTube ad suitability.

## Pick for ep 1
**Retractable ballpoint pen**: owner's own example, easiest geometry (lathe + spring), the strongest built-in SFX payoff (the real click), a primary source read this session (Parker patent), and two proven references (engineerguy 1.6 M, Jared Owen 0.9 M) whose content we do not copy. Next: Tesla key card (easy, trending) then tape measure (highest benchmark views).
