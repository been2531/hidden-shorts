# hs_009 — Cybertruck teardown ("take apart, then reassemble"): research only · 2026-11-04 KST

Owner: pt116u "사이버트럭 분해로 가보자. 얼마나 분해가 될지도 가늠해봐여하고, 그게 팩트인지도".
Slot: **Sat 2026-11-14 22:00 KST**. Research note only: nothing has been rendered, uploaded or put into production.
Labels: **CONFIRMED** means two or more independent sources, or an official Tesla document for a spec. **TESLA SAYS** means Tesla's own claim (marketing, exec interview), so narrate it as "Tesla says". **ESTIMATE** means a teardown estimate or a single source. **AVOID** means it can't be verified.

## 1. Recommended depth
- **8 beats, about 9 distinct parts/layers** in 38–40 s (about 4.5 s per beat). That keeps the slow mechanism holds. With 10 or more beats, each hold drops under 4 s and the captions can't keep up.
- The order goes outside in: skin, then glass, inner cage, castings, pack, motors, steer-by-wire, wiring, then reassembly.

## 2. Part-by-part list (show separately, source, on-screen idea)
1. **Stainless steel skin panels.** CONFIRMED that the body is unpainted stainless steel. "Ultra-Hard 30X Cold-Rolled" is the **2019 unveil wording**. The current site says "ultra-hard stainless steel exoskeleton" (TESLA SAYS).
   - Sources: <https://www.tesla.com/cybertruck>, 2019 vs 2023 specs at <https://insideevs.com/news/698764/tesla-cybertruck-delivery-specs-power-range-price/>.
   - On screen: flat panels lift off one by one. The flat facets fit the claim that hard stainless resists stamping (Munro on stamping limits: <https://www.youtube.com/watch?v=YQSQYQ44Qco>).
2. **Cant rail strip (stainless panel glued to a steel stamping).** CONFIRMED by a NHTSA recall filing and a Tesla service bulletin.
   - Recall 25V170: 46,096 MY2024–25 trucks built 13 Nov 2023 – 27 Feb 2025. The adhesive was "susceptible to environmental embrittlement". The fix uses a new adhesive plus a welded stud and nut.
   - Sources: <https://static.nhtsa.gov/odi/rcl/2025/RCLRPT-25V170-9407.PDF>, <https://service.tesla.com/docs/ServiceBulletins/External/SB/SB-25-10-001_Replace_Cant_Rail_Assemblies.pdf>, <https://www.tesla.com/support/recall-cybertruck-cantrail-replacement>, <https://apnews.com/article/cybertruck-recall-tesla-elon-musk-nhtsa-8c517e21aa1119d74b9db39f6aca01b7>.
   - On screen: the hook. The thin roof-edge strip peels away, and a glue layer shows in between.
3. **Inner body-in-white (the "exoskeleton" is not the main structure).** CONFIRMED by teardown and press. Munro found a conventional inner skeleton with boron-steel A/B pillars.
   - Sources: <https://leandesign.com/cybertruck-structural-design-analysis/> (the page now redirects to the Munro newsroom; quote via search snippet), <https://www.teslaoracle.com/2023/07/18/leaked-cybertruck-production-line-pics-suggest-tesla-dropped-the-idea-of-an-exoskeleton-says-sandy-munro/>, <https://www.autoevolution.com/news/tesla-cybertruck-exoskeleton-claims-could-be-caused-by-a-misunderstanding-218246.html>.
   - Tesla's 2021 "Vehicle with exoskeleton" patent covers panels that replace door reinforcements, so both framings can be true.
   - On screen: the skin is off, and a teal-lit cage remains. Line: "Tesla calls it an exoskeleton. Underneath, there's still a skeleton."
4. **Armor glass.** TESLA SAYS: resists a baseball at 70 mph / Class 4 hail (tesla.com/cybertruck). There's no independent test, so attribute it.
   - On screen: the glass lifts as one slab.
5. **Front and rear large castings.** CONFIRMED that front and rear gigacastings exist (Munro teardown and the "From 120 to 1" video: <https://www.youtube.com/watch?v=JS2-h83O7zM>; MarkLines/Munro: <https://www.marklines.com/en/report/Munro017_202410>).
   - The **piece count for the rear is disputed.** One Munro article says "dual casting… on either side". The Munro video implies single front and rear castings. Narrate only "giant one-shot castings front and rear". Don't say how many pieces.
   - On screen: the two ribbed castings slide out along the length of the truck.
6. **Structural battery pack, 4680 cells.** CONFIRMED.
   - Tesla's 2023 Impact Report battery passport gives **1,344 cells, 123 kWh, about 721 kg, 800 V class, NCM** (<https://insideevs.com/news/724981/tesla-cybertruck-battery-passport-4680cell/>). Munro's count independently matches: 4 blocks × 7 wide × 48 long (<https://www.theautopian.com/experts-teardown-a-cybertruck-and-show-how-tesla-made-it-fire-and-water-resistant/>).
   - The pack is cell-to-pack, not replaceable modules, and the seats mount straight onto the pack (<https://www.batterydesign.net/cybertruck-battery-pack-structural-analysis/>).
   - FEV benchmark: 120 kWh usable (<https://benchmarking.fev.com/img/cms/TechNuggets/2024-06-25_TechNugget_Tesla_Cyber_Truck_Grey.pdf>).
   - On screen: the floor drops as one slab, with 4 blocks of cells glowing. The cells can reuse the hs_004 cell asset.
7. **Drive units.** CONFIRMED.
   - 2026 lineup: Dual Motor AWD, Premium AWD, and Cyberbeast with three motors (1 front, 2 rear). The RWD was dropped in Sept 2025. Sources: <https://www.caranddriver.com/tesla/cybertruck>, <https://www.cars.com/articles/how-much-is-the-2026-tesla-cybertruck-526071/>.
   - Front unit has an e-locker (InsideEVs delivery specs). FEV: front induction motor, rear permanent-magnet motor.
   - On screen: a front unit and two rear units drop out (Cyberbeast).
8. **Steer-by-wire plus rear-wheel steer.** CONFIRMED by the owner's manual: "4-wheel directional steer-by-wire", 0.94 turns lock-to-lock (340°), 43.5 ft turning circle.
   - Sources: <https://www.tesla.com/ownersmanual/cybertruck/en_us/GUID-32CD64C8-5661-45A8-BFB6-35603858F7FB.html> (403 to the fetcher; values from search snippet) and the FEV benchmark. The service electrical reference also lists a "Steering Feedback Actuator" and "Rear Steer" harnesses (<https://service.tesla.com/docs/Cybertruck/ElectricalReference/prog-242/diagram/cybertruck_SOP1_.pdf>).
   - On screen: the steering wheel floats with **no shaft**. A signal pulse runs to the front rack actuator and the rear actuator, and all 4 wheels turn.
9. **48 V low-voltage system plus Etherloop.**
   - 48 V is CONFIRMED (owner's manual: 48 V, 4 Ah LV battery; FEV).
   - The Etherloop figure is TESLA SAYS (Pete Bannon interview): 155 cross-car wires vs 490 on the Model 3, and 368 vs 273 endpoints. Sources: <https://www.assemblymag.com/articles/98504-teslas-new-cybertruck-features-modular-wiring>, <https://www.teslarati.com/tesla-executives-cybertruck-etherloop-wiring/>. FEV independently confirms gigabit Ethernet plus 48 V on one cable.
   - On screen: a single glowing loop around the cabin.
10. **Adaptive air suspension.** TESLA SAYS: 12 in travel, 17.4 in clearance in Extract Mode (InsideEVs delivery specs).
    - On screen: the reassembly finale. The truck "stands up" on its air springs.
11. **Extras (show, don't narrate):**
    - **Vault bed.** 6 ft × 4 ft, SMC composite, with a powered tonneau.
    - **Powered frunk.** More than 7 cu ft, the first powered frunk (InsideEVs).
    - **Light bar.** Front LED strip; Tesla says it's one of the longest on any car.
    - **Single wiper.** About 4 ft (press estimate). Its wiper-motor recall 24V456 covered 11,688 trucks (<https://static.nhtsa.gov/odi/rcl/2024/RCLRPT-24V456-3775.PDF>).
    - These are good silhouette details, but there's no time to narrate them.

## 3. NOT verifiable: avoid or label
- **The rear casting piece count** (1 vs 2): say "castings", no number.
- **"30X cold-rolled"**: this is 2019 marketing. It's fine as "Tesla called it 30X" but it's not a current spec. Panel thickness ("3 mm") isn't sourced, so avoid it.
- **"Bulletproof"**: this comes from Musk demos, not an independent rating. Avoid, or say "Tesla demoed".
- **"Exoskeleton carries the load"**: contradicted by the teardown. Use the framing "Tesla says exoskeleton / teardown shows inner frame".
- **Pack series/parallel layout** (192S7P vs 224S6P): this is speculation, so avoid.
- **Stiffer than a McLaren P1** and **"won't roll over"**: Musk claims, so avoid.
- **Cell chemistry details beyond NCM** (dry electrode etc.): unconfirmed.
- **Casting press tonnage** (Munro video: 6,000 t): single source, so avoid.
- **Rear-wheel steer angle in degrees**: no official figure found, so avoid.
- **Range Extender** and **sales numbers** (Electrek's 7–8k per quarter is an estimate): off-topic, so skip.
- **The "AutoFreak" article dated Oct 2026 on a 27k rear-camera recall** looks recycled/unverified, so don't use it.

## 4. Draft beat order (about 39 s)
1. **0–4 s, hook.** The intact truck turns; the roof-edge cant rail strip peels off. Narration: "Tesla recalled 46,096 Cybertrucks because this steel strip could fly off. It was glued on."
2. **4–9 s, skin.** The stainless panels lift off. "The body is bare stainless steel, no paint. Tesla calls it an exoskeleton…"
3. **9–13 s, glass plus inner cage.** "…but a teardown found a normal steel skeleton underneath." (Munro)
4. **13–18 s, castings.** Front and rear castings slide out. "Front and rear are giant single-shot aluminum castings."
5. **18–24 s, pack.** The floor drops and 4 blocks glow. "The floor IS the battery: 1,344 big 4680 cells, 123 kWh, and the seats bolt straight onto it."
6. **24–28 s, motors.** "Up to three motors: one front, two rear."
7. **28–33 s, steer-by-wire.** "No steering shaft. The wheel is just a sensor, and wires steer all four wheels."
8. **33–37 s, 48 V/Etherloop.** "A 48-volt loop; Tesla says it cut cross-car wires from 490 to 155."
9. **37–40 s, reassemble.** Everything snaps back and the air suspension lifts. "Hidden Systems."

The aluminum casting material needs one more check before narration (cast aluminum is widely reported for Tesla gigacastings, but it isn't in the sources above). Otherwise say "giant castings".

## 5. Gap check vs `shotlib/objects/cybertruck.json` (16 parts)
**Current parts:**
- One-piece body hull (ct_body, a single poly from `section()`)
- Glass, bed cover, front and rear lights, bumpers, arch flares (L/R), mirrors (L/R), wheel wells (black boxes), 4 wheels

**Missing (difficulty):**
- **Skin split into separate panels plus a cant rail strip:** MEDIUM. The hull is one poly, so it has to be cut into about 6 facet panels (hood, roof, sail/bed sides, doors) using the existing `patch()` / `on_top()` helpers. The cant rail is easy: a thin strip along the roof edge.
- **Inner body-in-white cage** (pillars, rails, floor rails): MEDIUM. Box/tube primitives following `ztop`/`zbelt`/`hw`.
- **Front and rear castings:** MEDIUM–HARD. They need a convincing ribbed look; use extrude plus a rib array. Stylised is fine (no official geometry).
- **Battery pack:** EASY. Reuse the `battery_4680.json` cell in 4 arrays, plus a lid and green foam slab.
- **Drive units ×3:** EASY–MEDIUM (cylinder plus box housings and half-shafts).
- **Steering wheel plus steer actuators (front rack, rear):** EASY.
- **Etherloop/48 V harness:** EASY (thin emissive tube loop).
- **Air springs ×4:** EASY (bellows cylinders).
- **Seats ×2 rows:** EASY.
- **Wiper:** EASY.
- **Frunk lid as its own part:** EASY once the hood is split.

Rough effort: about 25–30 new parts; the skin split plus castings is most of the work. The current model is a 16-part shell, so a teardown needs about 40–45 parts in total.

## 6. Hook angles
1. **"Glued-on armor" (best).** Recall 25V170: 46,096 trucks. The stainless cant rail panel could separate because its adhesive embrittled (NHTSA, Tesla SB-25-10-001, AP). It's concrete and visual, and it leads straight into the teardown. Caveat: it's from March 2025, so say "In 2025…".
2. **"Exoskeleton vs skeleton."** Tesla's "exoskeleton" claim against the Munro teardown showing a conventional inner frame with boron-steel pillars. Evergreen, and it frames the whole video.
3. **"The truck Tesla won't sell abroad" (newest).** 23 Oct 2026: Tesla cancelled Cybertruck for Australia/NZ (left-hand drive only), and deliveries started in South Korea in late 2025 (<https://electrek.co/2026/10/23/tesla-cancels-cybertruck-australia-new-zealand/>). Timely, but it's weaker for a teardown.
