# hs_010 — Starship Raptor engine ("take apart, then reassemble"): research · 2026-11-04 KST

Owner: pt125u "제작해보자" (series_plan next-6 #1). Slot: **Tue 2026-11-17 22:00 KST**. Playlist: Rockets & Space Tech (`spacex`).
Labels: **CONFIRMED** = two or more independent sources or an official SpaceX figure. **SPACEX SAYS / MUSK SAYS** = the company's or CEO's own claim, narrate attributed. **ESTIMATE** = single source / teardown-style inference. **AVOID** = not verifiable.

## News peg
- Starship Flight 15 (Booster 22 + Ship 42, both V3 with Raptor 3) is NET **Nov 12, 2026**; first attempt to catch both stages. B22 did a full-duration 33-engine static fire on Oct 25; S42 a six-engine static fire Oct 26–27 (SpaceX X posts via Space.com, Spaceflight News). If Flight 15 slips, the episode still works (evergreen engine explainer); narration does not mention the flight.
- NASA (Oct 23 Artemis briefing): SpaceX found the root cause of Raptor relight failures; "an improved version of the Raptor" starts flying from Flight 15 (Spaceflight News). Not narrated.

## Facts used (narration)
1. **Raptor 1 → 3 lost most external plumbing.** CONFIRMED visually by SpaceX's Aug 2024 side-by-side photo (Raptor 1 185 tf / Raptor 2 230 tf / Raptor 3 280 tf). MUSK SAYS (X, Aug 2024): "simplify the Raptor engine, internalize secondary flow paths and add regenerative cooling for exposed components… Raptor 3 doesn't require any heat shield". Sources: TeslaOracle (SpaceX image + table), Metal AM, TCT Magazine, superchargeddaily.
2. **Methane + liquid oxygen, one turbopump each, full-flow staged combustion, two preburners (fuel-rich and oxygen-rich).** CONFIRMED (Wikipedia Raptor infobox "Pumps: 2 turbopumps", cycle FFSC; Becker explainer; spacelaunchlive). Narrated as "each pump is spun by its own small burner: one methane-rich, one oxygen-rich".
3. **All of the hot gas goes into the main chamber ("almost nothing is wasted").** CONFIRMED as the definition of full-flow staged combustion (all propellant passes the preburners, then the main chamber; spacelaunchlive, Becker). "Almost" because a little propellant is tapped for tank pressurisation (Becker: autogenous pressurisation).
4. **Regenerative cooling: cold methane through channels in the chamber/nozzle walls before it burns.** CONFIRMED (Becker; superchargeddaily). Channel counts / routing are not public → on-screen channels are illustrative.
5. **Mass 1,525 kg ("one and a half tons") and ~250 tf sea-level thrust.** SPACEX SAYS: the Aug 2024 card gave 1,525 kg and a 280 tf target; SpaceX's May 2026 V3 update gives 250 tf sea level / 275 tf vacuum for the flight engines and 1,525 kg (Wikipedia citing SpaceX; Spaceflight News repeats 250 tf + 1,525 kg). Narrated as "SpaceX says … about two hundred fifty tons of thrust". Musk said on Oct 26, 2026 that Raptor 3 "reliably" gets ~230 tf today (superchargeddaily) → that is why the line is attributed and says "about".
6. **33 engines on every Super Heavy booster.** CONFIRMED (SpaceX "33-engine static fire" post via Space.com / Spaceflight News). On-screen layout 3 / 10 / 20 = the published Super Heavy pattern (illustrative spacing).

## Visual-only (not narrated)
- Raptor 3 look: dark charcoal nozzle + chamber, gimbal block on top, a single large J-shaped duct on one side, hanging pump/preburner pod on the other, flared skirt + clamp band at the nozzle top (SpaceX photos, refs saved in /workspace/refs/raptor). No serial numbers, no SpaceX text.
- Which duct feeds what (the J duct drawn as the methane line to the cooling manifold) is ESTIMATE/illustrative; labelled as illustrative in ip_notes.
- Static-fire plume drawn translucent blue-violet with shock diamonds (methalox look); stylised.

## Avoid
- Chamber pressure numbers (330–350 bar vary by source and version) — not narrated.
- Thrust-to-weight ratios (derived, not SpaceX-stated).
- Raptor 4 figures (Musk target only), relight-failure details, exact turbopump rpm, channel counts, flow rates.
- "Most powerful engine ever" — false framing (F-1, RD-170 have more thrust per engine).

## Sources (accessed 2026-11-04)
see 2026-11-04_raptor_engine.sources.json
