# Hidden Systems — playlist / series plan (SUPERSEDED 2026-11-10)

> **Superseded.** Question-first playlists are live. See `research/playlist_strategy.md` and `research/topics/backlog_by_product.md`.
> Remap: Everyday→Inside Everything (`inside`/`PLUFb3V9Rlh9w`), Hidden Infrastructure→Mechanical Secrets (`mechanical`/`PLNEtcvF2rYRY`),
> Gadgets→Tech Uncovered (`tech`/`PLasXrCn57L4Y`), EV & Robots→Future Machines (`future`/`PLXgoYAc2YwAk`),
> Rockets & Space→Why It Breaks (`breaks`/`PLRwo7bvTbNNI`). Playlist IDs unchanged.

Written 2026-11-04 11:30 KST for owner request pt122u ("재생목록을 정하고 시리즈 구축해서 샘물이 마를일없도록").
Status: plan. The 5 playlists were created on 2026-11-04 with the owner's approval (ids in `publish/playlists.json`). S1 and S2 were renamed the same day.

Format reminder: one object, take it apart and put it back together, ~40 s, clean premium cream-background 3D, real products recognisable without logos, every fact sourced (claims attributed: "Tesla says…", "estimate", "not established"). Titles are keyword-first and end with 🤔. Posts go out Tue/Thu/Sat at 22:00 KST.

## 1. Evidence used (short)
- **Mechanism + question hook beats eye-candy.** Saved yt-dlp search metadata in `research/assembly/*.jsonl` (2026-11-03):
  - Tape measure hidden feature 46.8M; pump shotgun "how it works" 42.4M; Kar98k 34.9M; combination lock 7.6M; mechanical watch (Animagraffs) 6.2M; Rubik's cube inside 4.1M / 1.5M; retractable pen 1.57M; motorcycle transmission 1.55M; Starlink "how it works" 9.9M.
  - Pure exploded-view or brand eye-candy Shorts stay small: iPhone exploded under 18K, Cybertruck 3D under 31K, AirPods 3D ad 90K.
  - So every episode needs a **surprising-fact hook**, not the brand alone.
- **Everyday objects are evergreen.** Veritasium's giant zipper (2026-03-19) has about 9.9M views. Jared Owen (4.45M subs, vidIQ 2026-11-02) is still growing on spiral escalators, boat lifts, and the space shuttle. Large-scale infrastructure works too.
- **Hype subjects bring search volume and news pegs** (`research/trends/2026-11-03_trend_scan.md`): Roadster "how it works" 323K–2.7M, iPhone Duo hinge 270K, X posts at 150K per 7 days. Their windows are short (about 2–3 weeks), so trend episodes have to ship close to the news.
- **News pegs in the next 4 weeks (web, 2026-11-04):**
  - Starship Flight 15, NET Thu 11/12, with a two-stage catch planned (Panke catalysts / NSF).
  - Apple ships its OLED touchscreen MacBook Pro, OLED iPad mini, and M6 iMac on 11/6; HomeView and Apple TV 4K on 11/13 (MacRumors 11/02).
  - Black Friday is 11/27, peak "gift gadget" search.
  - Tesla's Fort Worth robotaxi started 11/02. Nvidia Vera Rubin is in the news.
  - iFixit's latest teardowns are iPhone Duo (10/25), Apple Watch S12, AirPods 3, Steam Frame, and iPhone 18 Pro. These are source material for the Gadgets series.
- **The playlists need to match what people search for.** Series titles should start with the keyword ("Tesla…", "SpaceX…", "Everyday Objects…"), because YouTube lists playlists in search, and a playlist sends viewers from one Short straight into the next.

## 2. Reusable models (shotlib/objects, 2026-11-04)
| file | parts | reuse ideas |
|---|---|---|
| ballpoint_pen.json | 8 | springs, cams, ink tube → click mechanisms, mechanical pencil |
| battery_4680.json | 46 | cell → Model Y pack, Semi, Powerwall, any EV pack, power bank |
| cybertruck.json | 16 | exterior shell → Cybercab-style body studies, garage scenes |
| cybertruck_teardown.json | 49 | inner frame, front/rear castings, pack (1,344-cell layout), drive units, steer-by-wire, air springs, wiring, seats → Model Y, Semi, Cybercab |
| foldable_hinge.json | 29 | gears, cams, links, slabs → laptop hinges, phones, MacBook, Switch |
| optimus_hand.json | 117 | tendons, pulleys, phalanges → Optimus arm/leg, robot grippers |
| roadster_thrusters.json | 40 | COPV tanks, valves, nozzles, fan → Raptor plumbing, Dragon Draco, cold-gas RCS |
| undersea_cable.json | 8 | layered cable → power cables, fibre, HV lines |
| undersea_repeater.json | 11 | pressure housing + amplifier → any sealed electronics |
| undersea_seabed.json | 20 | environment → offshore wind, pipelines, ocean scenes |

## 3. Series (5 playlists)

### S1. "EV & Robots Teardowns: Inside Every Machine 🤔" (playlist PLXgoYAc2YwAk, key `tesla`)
- **Description:** Electric cars, batteries and robots from any maker, taken apart and rebuilt in 3D, one hidden system per Short. Renamed from "Tesla Teardowns" on 2026-11-04 with owner approval. Tesla stays the core, with room for other EV and robot makers.
- **Why it scales:** It gets the most search interest and steady news (earnings, robotaxi, Optimus, Semi). Parts carry over: once the pack, drive unit, and castings are built, each new car costs about 30% of a new build. It also has a deep supply of public sources (Munro, Battery Day, patents, owner's manuals, NHTSA recalls).
- **Existing episodes:** hs_004 4680 cell, hs_006 Roadster thrusters, hs_007 Optimus hand, hs_009 Cybertruck teardown.

### S2. "Rockets & Space Tech: How It Really Works 🤔" (playlist PLRwo7bvTbNNI, key `spacex`)
- **Description:** Rockets, engines and satellites from any company, taken apart into the few parts that matter. Renamed from "SpaceX Hardware" on 2026-11-04 with owner approval. SpaceX stays the core, with room for other launch and space companies.
- **Why it scales:** There's a launch-calendar news peg almost every month (Starship flights, Starlink). "How it works" Starlink content proved to be in demand (9.9M). Parts carry over: COPVs, valves, and nozzles from the Roadster, and the seabed and ocean scene for droneship shots.
- **Existing episodes:** none yet. hs_006 Roadster fits as a crossover ("SpaceX package" thrusters), so add it to both playlists.

### S3. "Gadgets Inside: Phones, AirPods & AI Chips 🤔"
- **Description:** The tech in your pocket and the AI hardware behind it, opened up without a screwdriver.
- **Why it scales:** Apple, Samsung, and Nvidia ship something every month, and an iFixit or JerryRigEverything teardown follows within days, giving us sources ready to go. The gift season (Black Friday, Christmas) also fits this series.
- **Existing episodes:** hs_005 iPhone Duo hinge "crackgate".

### S4. "Everyday Objects: What's Inside? 🤔"
- **Description:** Things you touch every day, from pens to locks to zippers, and the clever mechanism hiding inside.
- **Why it scales:** It never runs out and never goes out of date. These topics have the highest proven Shorts views (tape measure 46.8M, locks 7.6M+, pen 1.57M). Builds are small (5–12 parts), which makes this the fast, cheap slot. Patents make the facts easy to source.
- **Existing episodes:** hs_003 ballpoint pen.

### S5. "Hidden Infrastructure: Systems That Run The World 🤔"
- **Description:** The cables, grids, and machines that keep modern life running, which you never see.
- **Why it scales:** It's the channel's core promise ("hidden systems that run the world"). News comes regularly (cable cuts, blackouts, AI data-centre power), and the Jared Owen style of large-scale subjects has proven demand. Parts carry over: seabed, cable, and repeater models.
- **Existing episodes:** hs_008 undersea cables.

## 4. Backlogs (12+ per series)
Tags: **[T]** = trend/news-pegged (ship within about 3 weeks of the peg), **[E]** = evergreen, **[T→E]** = trend now, still searchable later. Parts = rough visible part count after grouping (target 8–50; small arrays count as 1). "★ owner pick" = topics the owner asked to prioritise.

### S1 EV & Robots Teardowns
1. **★ Model Y teardown** [T→E]
   - Hook: "Tesla replaced 70 metal parts with ONE casting."
   - Parts: ~30. Reuses: cybertruck_teardown castings, pack, drive units, wiring; battery_4680 cells (Model Y uses 2170/4680 per trim; verify).
   - Sources: Electrek 2021-01-11, SAE/MET, Battery Day. Notes: `research/trends/2026-11-03_model_y_gigacast.md`.
2. **Tesla key card (NFC, no battery)** [E]
   - Hook: "This card has no battery. So how does it unlock a car?"
   - Parts: ~6. Reuses: none (fast build). Sources: owner's manual, ISO 14443.
3. **Model 3/Y heat pump "octovalve"** [E]
   - Hook: "One valve with 8 ports heats AND cools this car."
   - Parts: ~12. Reuses: drive-unit piping. Sources: Tesla patents, Munro.
4. **Tesla drive unit (motor + gearbox)** [E]
   - Hook: "This motor spins up to about 18,000 rpm, with one gear." (verify the figure)
   - Parts: ~14. Reuses: cybertruck_teardown drive unit. Sources: Munro, Tesla patents.
5. **Optimus V3 full arm** [T]
   - Hook: "Your forearm moves your fingers. So does Optimus's."
   - Parts: ~40. Reuses: optimus_hand. Sources: Tesla patents, events. Peg: V3 reveal.
6. **Cybercab / robotaxi** [T]
   - Hook: "No steering wheel, no pedals: so what's left inside?"
   - Parts: ~25. Reuses: cybertruck_teardown pack, drive, castings. Peg: Fort Worth robotaxi 11/02. Attribute all specs.
7. **Tesla Semi** [T→E]
   - Hook: "Three motors, one truck, and a megawatt charger."
   - Parts: ~25. Reuses: battery_4680, drive units. Sources: Tesla Semi page, PepsiCo data.
8. **Powerwall** [E]
   - Hook: "A house-sized battery that hangs on a wall."
   - Parts: ~10. Reuses: battery cells. Sources: Powerwall datasheet.
9. **Supercharger V4 cabinet + cable** [E]
   - Hook: "Why is the charging cable liquid-cooled?"
   - Parts: ~10. Reuses: undersea_cable layer logic. Sources: Tesla, SAE J3400.
10. **Cybertruck 48V + Etherloop wiring** [E]
    - Hook: "Tesla says it cut the wiring by about 70%." (attribute)
    - Parts: ~12. Reuses: cybertruck_teardown wiring.
11. **Steer-by-wire (Cybertruck)** [E]
    - Hook: "The steering wheel isn't connected to the wheels."
    - Parts: ~10. Reuses: cybertruck_teardown steer cams. Sources: Tesla, NHTSA filings.
12. **Structural pack (seats bolted on the battery)** [E]
    - Hook: "The floor of this car IS the battery."
    - Parts: ~20. Reuses: pack, battery_4680. Sources: Battery Day.
13. **Model S Plaid carbon-sleeved rotor** [E]
    - Hook: "Why is this motor wrapped in carbon fibre?"
    - Parts: ~10. Reuses: drive unit. Sources: Tesla 2021 Plaid event.
14. **Tesla Roadster suction fan (ground effect)** [T]
    - Hook: "A fan that sucks a car onto the road." (Tesla claim)
    - Parts: ~12. Reuses: roadster_thrusters fan.

### S2 Rockets & Space Tech
1. **★ Starship Raptor engine** [T→E]
   - Hook: "SpaceX's newest Raptor deletes most of the plumbing you'd expect." (Raptor 3 vs Raptor 1 photos are public; attribute thrust claims to SpaceX.)
   - Parts: ~14 grouped modules (2 turbopumps, 2 preburners, main chamber, nozzle, manifolds, gimbal). Reuses: roadster_thrusters valves and nozzle.
   - Peg: Flight 15, NET 11/12. Sources: SpaceX posts, Musk on X, NSF. Keep the full-flow staged-combustion explanation simple: 2 turbopumps, methane + LOX.
2. **Starlink dish (phased array)** [E]
   - Hook: "This dish tracks satellites without moving."
   - Parts: ~10. Reuses: none. Sources: FCC filings, teardowns (Ken Keiter).
3. **Mechazilla chopsticks catch** [T]
   - Hook: "SpaceX catches a 70-metre rocket with chopsticks." (verify height)
   - Parts: ~15. Peg: Flight 15 two-stage catch.
4. **Starship heat shield tiles** [E]
   - Hook: "18,000 hexagon tiles, each one pinned on." (verify count)
   - Parts: ~8 plus array.
5. **Grid fins** [E]
   - Hook: "Why a rocket steers with waffle irons."
   - Parts: ~6.
6. **Falcon 9 landing legs + droneship** [E]
   - Hook: "The legs fold out seconds before touchdown."
   - Parts: ~15. Reuses: undersea_seabed ocean, roadster thrusters (cold-gas RCS).
7. **Dragon SuperDraco abort** [E]
   - Hook: "Dragon can rocket away from its own rocket."
   - Parts: ~12. Reuses: COPV, nozzles.
8. **Starlink satellite (flat-pack + krypton/argon thruster)** [E]
   - Hook: "These satellites stack like pizza boxes."
   - Parts: ~10.
9. **Spacesuit (Dragon IVA / EVA suit)** [E]
   - Hook: "A suit is a spacecraft shaped like you."
   - Parts: ~12.
10. **COPV pressure tank** [E]
    - Hook: "Why rocket tanks are wrapped like thread."
    - Parts: ~6. Reuses: roadster_thrusters COPV (very cheap build).
11. **Ship-to-ship propellant transfer** [T]
    - Hook: "Refuelling in orbit, without gravity to pour."
    - Parts: ~12. Attribute: it's a plan, not done yet.
12. **Starlink direct-to-cell** [T]
    - Hook: "A satellite that talks to your normal phone."
    - Parts: ~10. Sources: T-Mobile / SpaceX, FCC.
13. **Raptor vs Merlin side-by-side** [E]
    - Hook: "Same company, opposite engine philosophy."
    - Parts: ~20. Reuses: Raptor model.

### S3 Gadgets Inside
1. **★ AirPods Pro** [T→E]
   - Hook: "There's a whole speaker in here the size of a pea."
   - Parts: ~12 (driver, H-series chip board, battery, mics, force-sensor stem, vent). Generic earbud shape; avoid AirPods trade dress.
   - Sources: iFixit teardowns, Apple specs. Peg: Black Friday 11/27.
2. **iPhone 18 Pro camera module** [T→E]
   - Hook: "Why the camera bump keeps growing."
   - Parts: ~10. Sources: iFixit teardown (2026-09-20).
3. **OLED touchscreen MacBook Pro** [T]
   - Hook: "Apple's first touchscreen Mac: what changed inside?"
   - Parts: ~15. Reuses: foldable_hinge hinge parts. Peg: ships 11/6; wait for iFixit.
4. **MagSafe-style magnetic charger** [E]
   - Hook: "Why your charger snaps on perfectly every time."
   - Parts: ~6. Say "magnetic phone charger" (trademark).
5. **Apple Watch (Series 12) sensors** [T→E]
   - Hook: "Green lights that read your pulse through skin."
   - Parts: ~10. Sources: iFixit 2026-10-06.
6. **Nvidia GPU (Rubin/Blackwell) with HBM** [T]
   - Hook: "The AI chip is mostly memory stacks."
   - Parts: ~10. Sources: Nvidia spec pages (Rubin 19.2/22 TB/s; resolve which figure before using it).
7. **Smartphone vibration motor (Taptic engine)** [E]
   - Hook: "Your phone 'clicks' without a button."
   - Parts: ~6.
8. **Game controller Hall-effect stick** [E]
   - Hook: "Why stick drift is a magnet problem."
   - Parts: ~8.
9. **Noise-cancelling headphones** [E]
   - Hook: "They play sound to delete sound."
   - Parts: ~10. Reuses: AirPods driver.
10. **Steam Frame / VR headset lenses** [T]
    - Hook: "Why VR lenses are folded (pancake lenses)."
    - Parts: ~10. Sources: iFixit 2026-09-23.
11. **Smartphone battery pull tabs** [E]
    - Hook: "Pull this tab and the battery comes out." (repair angle)
    - Parts: ~6.
12. **Folding phone vs iPhone Duo (Galaxy Z Fold8)** [T→E]
    - Hook: "Two hinges, two philosophies."
    - Parts: ~29. Reuses: foldable_hinge (almost free).
13. **SSD / flash memory cell** [E]
    - Hook: "Your photos are stored as trapped electrons."
    - Parts: ~8.

### S4 Everyday Objects
1. **★ Car smart key / key fob** [E]
   - Hook: "Your car key changes its password every time you press it." (rolling code)
   - Parts: ~9 (shell, PCB, coin cell, buttons, LF coil, UHF antenna, emergency blade).
   - Sources: KeeLoq/rolling-code docs, FCC ID filings, relay-attack reports. Avoid any brand shape.
2. **Pin-tumbler padlock** [E]
   - Hook: "The right key is just the right heights."
   - Parts: ~9. Sources: Yale patents. Evidence: combination lock 7.6M.
3. **Tape measure** [E]
   - Hook: "Why does the hook on a tape measure wiggle?"
   - Parts: ~6. Evidence: 46.8M.
4. **Stapler** [E]
   - Hook: "A stapler doesn't bend staples. This dent does."
   - Parts: ~7.
5. **Zipper** [E]
   - Hook: "Two rows of teeth, one slider, zero hooks."
   - Parts: ~5. Sources: Sundback US1219881. Evidence: Veritasium 9.9M.
6. **Mechanical watch escapement** [E]
   - Hook: "28,800 ticks an hour, no battery." (4 Hz; Outlook Luxe 2026-10-29)
   - Parts: ~12. Reuses: foldable_hinge gears. Evidence: 6.2M.
7. **Toilet flush** [E]
   - Hook: "Your toilet knows exactly when to stop filling."
   - Parts: ~7.
8. **Puzzle cube core** [E]
   - Hook: "Why doesn't this cube fall apart?"
   - Parts: ~6. Say "puzzle cube" (trademark). Evidence: 4.1M.
9. **Windproof lighter** [E]
   - Hook: "That clink is a design feature."
   - Parts: ~7. Use a generic design (trade dress).
10. **Mechanical pencil** [E]
    - Hook: "How a click feeds exactly 0.5 mm of lead."
    - Parts: ~8. Reuses: ballpoint_pen springs and cam.
11. **Combination lock** [E]
    - Hook: "Three wheels, one gate, no key."
    - Parts: ~8. Evidence: 7.6M.
12. **Umbrella (auto-open)** [E]
    - Hook: "One spring opens 8 ribs at once."
    - Parts: ~10.
13. **Bike derailleur** [E]
    - Hook: "How a bike changes gear while moving." Evidence: bicycle gears 1.07M.
    - Parts: ~10.
14. **Door latch & lock** [E]
    - Hook: "The slanted bolt that lets doors close themselves."
    - Parts: ~8.
15. **Aerosol spray can** [E]
    - Hook: "Why the can feels cold when you spray."
    - Parts: ~6.

### S5 Hidden Infrastructure
1. **AI data-centre rack (liquid-cooled GPU rack, e.g. GB200 NVL72-class)** [T]
   - Hook: "One rack of AI chips uses as much power as ~100 homes." (estimate; source rack kW from Nvidia, home average from EIA)
   - Parts: ~15. Reuses: undersea_cable for the cooling hoses.
2. **Power transformer (substation)** [E]
   - Hook: "Why this box hums at 120 Hz." (60 Hz grid; magnetostriction)
   - Parts: ~10.
3. **Traffic light + loop detector** [E]
   - Hook: "The road knows your car is waiting."
   - Parts: ~8.
4. **Elevator safety brake** [E]
   - Hook: "Why elevators almost never fall." (Otis 1853 safety)
   - Parts: ~10.
5. **Wind turbine nacelle** [E]
   - Hook: "A gearbox the size of a bus." Parts: ~12. Reuses: undersea_seabed for an offshore version.
6. **Airport baggage system** [E]
   - Hook: "Your bag takes a roller-coaster ride." (already in the covered list; check `research/topics`)
   - Parts: ~12.
7. **Escalator** [E]
   - Hook: "The steps flatten at the top. Here's how." Parts: ~10. Evidence: Jared Owen spiral escalator.
8. **Cell tower** [E]
   - Hook: "Why towers have three faces." Parts: ~8.
9. **Water meter / municipal water tower** [E]
   - Hook: "A water tower is a battery of pressure." Parts: ~6.
10. **Subsea power interconnector (HVDC)** [T→E]
    - Hook: "Countries swap electricity under the sea."
    - Parts: ~8. Reuses: undersea_cable, repeater, seabed (nearly free).
11. **Shipping container ship lashing / twistlock** [E]
    - Hook: "One twist locks 20-tonne boxes together."
    - Parts: ~6.
12. **ATM cash dispenser** [E]
    - Hook: "How an ATM counts notes it can't see." Parts: ~10.
13. **Railway switch (points)** [E]
    - Hook: "How a train changes tracks with no steering." Parts: ~8.
14. **GPS satellite atomic clock** [E]
    - Hook: "Your map works because of clocks in space." Parts: ~8. Crossover with S2.

## 5. Rotation rule (Tue/Thu/Sat, 22:00 KST)
- **Tue = trend slot.** A news-pegged pick from S1, S2, or S3, whichever has the freshest peg, ideally 3–14 days after the event.
- **Thu = evergreen slot.** S4 Everyday, or S5 Infrastructure every other week. These are the cheapest builds (5–12 parts) and act as the safety net when no trend fits.
- **Sat = flagship slot.** A bigger build that reuses models (Tesla, SpaceX, Infrastructure).
- **Guards:**
  - Never the same series twice in a row, and every series at least once in any 2-week window.
  - At most 2 Tesla episodes in any 7 days.
  - If a hot peg appears, it bumps the next Tue or Sat, and the bumped episode moves down a slot (evergreens never expire).
  - Keep 2 episodes READY ahead at all times. Each series backlog stays at 12+: add 1 topic whenever 1 is used.
- **Playlists:** each episode joins its main series playlist, plus at most 1 crossover (e.g. hs_006 → Tesla + SpaceX).

## 6. Next 6 episodes (after hs_009 on Sat 11/14)
1. **Tue 11/17 — Starship Raptor engine** (S2, trend; ~5 days after Flight 15, NET 11/12). Title: "Starship Raptor Engine: How It Works Inside 🤔". If Flight 15 slips past 11/17, swap with #2.
2. **Thu 11/19 — Car smart key / key fob** (S4, evergreen; small new build). Title: "Car Key Fob: Why It Changes Its Code Every Click 🤔".
3. **Sat 11/21 — Tesla Model Y teardown** (S1, flagship; reuses cybertruck_teardown castings, pack, drive units, and battery_4680). Title: "Tesla Model Y: What's Inside The Best-Selling EV? 🤔". "Best-selling" must be sourced, or use a "70 parts → 1" title instead.
4. **Tue 11/24 — AirPods Pro** (S3, trend; Black Friday 11/27 gift searches). Title: "AirPods Pro: What's Inside A Tiny Earbud? 🤔".
5. **Thu 11/26 — Pin-tumbler padlock** (S4, evergreen; locks proven at 7.6M+ views). Title: "Padlock: How The Right Key Actually Works 🤔".
6. **Sat 11/28 — AI data-centre GPU rack** (S5, flagship + AI trend). Title: "AI Data Center Rack: Why It Needs Liquid Cooling 🤔".

Then continue with: Starlink dish (S2), tape measure (S4), Tesla key card (S1), Galaxy Fold vs Duo (S3, nearly free reuse), HVDC interconnector (S5, nearly free reuse).

## 7. Playlist set-up (done 2026-11-04)
- Create the 5 public playlists on the Hidden Systems channel only (daily25311, never GlobeFlip). Use the titles and descriptions above, with 20 localized titles matching the episode localizations.
- Backfill: hs_003 → S4; hs_005 → S3; hs_004/006/007/009 → S1 (hs_006 also S2); hs_008 → S5.
- Put each playlist link in episode descriptions and the pinned comment (pinning waits on face verification).