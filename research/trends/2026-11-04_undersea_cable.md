# hs_008 — Undersea Cables remake (research + plan) · 2026-11-04 KST

Owner: t111u "그래 리메이크하자. 구성잘해서" (remake hs_001). Target slot **Tue 2026-11-10 22:00 KST** (upload only with separate owner approval).
Machine-readable sources: `2026-11-04_undersea_cable.sources.json` (copied into the storyboard).

## Topical hook (verified, as of 2026-11-04)
- **TPE** (Trans-Pacific Express) — break ~1.6 km off Tamsui (Shalun), Taiwan, **3 Oct 2026**; Taiwan Ministry of Digital Affairs (MODA); Chunghwa Telecom: traffic rerouted to other cables; cause **not established**; ETR 30 Nov. <https://submarinecablestatus.com/incidents/2026-10-trans-pacific-express-tpe-cable-system-12>
- **SJC2** — cut ~109 km from Chung Hom Kok, **Hong Kong**, **16 Oct 2026** (MODA); rerouted over APG / APCN-2; cause **not established**; ETR 30 Dec. <https://submarinecablestatus.com/incidents/2026-10-southeast-asia-japan-cable-2-sjc2-13>
- Background, not narrated: Philippines–Singapore cut 2 Oct (PLDT advisory; location not disclosed; DICT: sabotage one scenario, "too early to say") <https://main.pldt.com/article/pldt-cable-cut-advisory-oct-2-2026>, <https://www.gmanetwork.com/news/scitech/technology/1004568/slow-intermittent-internet-in-ph-on-friday-oct-10-2026-linked-to-submarine-cable-outage/story/>; INDIGO-West repaired off Singapore, traffic returning 3 Nov (cause not established; AFP assessing a report) <https://submarinecablestatus.com/incidents/2026-08-indigo-west-perth>.
- Rule: narration names only regulator-located breaks and says "The causes? Not established." No sabotage claim.

## Cable anatomy (deep-water lightweight cable)
- Inside → out: hair-like fibres in a **gel (thixotropic)-filled steel tube** → **steel wire strands** (strength) → **copper conductor** (power) → **polyethylene** sheath; 17–22 mm ≈ garden hose. ISCPC-hosted Routledge Handbook chapter <https://www.iscpc.org/documents/?id=2115>; KIS-ORCA <https://kis-orca.org/subsea-cables/design/>; Alcatel OALC4 datasheet (2.3 mm steel tube with jelly, welded copper tube, HDPE, 17 mm) <https://www.ic72.com/pdf_file/o/611053.pdf>; Tyco LW (TPE) <https://atlantic-cable.com/Cables/2008TPE/index.htm>.
- Shallow water adds outer steel ARMOUR (+ polypropylene yarn) — not modelled; the episode shows the deep cable (owner's example order had steel before copper; real LW order used).
- Fibres ≈ human-hair diameter; deep-sea cables lie on the ocean floor, buried near shore; ~200 faults/yr (ICPC data), two-thirds fishing vessels + dragging anchors; sabotage "exceedingly rare". TeleGeography FAQ <https://www2.telegeography.com/submarine-cable-faqs-frequently-asked-questions>.

## Repeaters
- Spacing typically **50–100 km** (Photonica <https://www.photonica.io/glossary/submarine-cable>; KIS-ORCA 50–80 km; ISCPC "approaching 100 km").
- EDFA: pump lasers energise a short **erbium-doped fibre**, the light signal is amplified (ISCPC, KIS-ORCA, Hackaday <https://hackaday.com/2023/08/08/under-the-sea-optical-repeaters-for-submarine-cables/>).
- Power: DC fed from the landing stations over the copper conductor, repeaters in series, sea return; ~1 A, **up to ~15 kV** on the longest systems (Photonica; Hackaday 10–15 kV, 1–2 A).

## Narration (measured, Supertonic M1 @1.15, house pads; mechanism beats 0.88× speed) — TOTAL 39.23 s, 120 words
| # | window (s) | line | sources |
|---|---|---|---|
| 0 | 0.00–4.92 | In October, undersea cables broke off Taiwan and Hong Kong. Traffic had to be rerouted. | SCS_TPE, SCS_SJC2 |
| 1 | 4.92–7.68 | The causes? Not established. So what's inside one? | SCS_TPE, SCS_SJC2 |
| 2 | 7.68–9.82 | First, polyethylene insulates it from the sea. | ISCPC_HB, KISORCA |
| 3 | 9.82–13.07 | Then copper, carrying power. Up to fifteen thousand volts. | ISCPC_HB, PHOTONICA, HACKADAY |
| 4 | 13.07–17.73 | Steel wires for strength. At the core, a gel-filled tube holds fibers thin as a hair. | ISCPC_HB, OALC4, TG_FAQ |
| 5 | 17.73–23.80 | (mech) Now slowly. Light fades. So every fifty to a hundred kilometers, a repeater boosts it. | KISORCA, PHOTONICA, ISCPC_HB |
| 6 | 23.80–28.76 | (mech, +1.0 s hold) Lasers energize erbium-doped fiber, and the light leaves stronger. | ISCPC_HB, KISORCA, HACKADAY |
| 7 | 28.76–30.92 | That copper powers it, all the way from shore. | ISCPC_HB, PHOTONICA |
| 8 | 30.92–33.42 | Put it back together: as wide as a garden hose. | TG_FAQ, ISCPC_HB |
| 9 | 33.42–35.48 | In the deep, it lies right on the sea floor. | TG_FAQ |
| 10 | 35.48–39.23 | About two hundred faults a year, mostly from fishing gear and anchors. | TG_FAQ |

## Beats / shots (storyboards/hs_008_undersea_cable.json; QA beat range 1.5–4.0 s)
hook_snap 0–2.4 (cable with a hairline gap → top piece snaps off, fibre light cuts out at "broke") · cut_face_dark 2.4–4.92 (push into the cut face) · cut_face 4.92–7.68 · peel_pe 7.68–9.82 · peel_copper 9.82–13.07 (copper glows on "power", key **15,000 V**) · peel_steel 13.07–14.97 · core_fibers 14.97–17.73 (gel tube slides down, fibres glow; full stepped exploded state) · light_fades 17.73–20.73 (wide, 3 repeaters receding, pulse dims; key **50–100 KM**) · to_repeater 20.73–23.80 (push in, housing → x-ray) · laser_pump 23.80–26.20 (SLOW: pump laser on, erbium coil glows) · light_out 26.20–28.76 (SLOW: pulse leaves bigger/brighter + 1.0 s hold) · copper_power 28.76–30.92 (copper line glows, pull back) · reassemble_hose 30.92–33.42 (tube → steel → copper → PE slide back with a click each; garden hose slides in for scale) · seabed_pulses 33.42–35.48 · anchor_drag + anchor_catch 35.48–39.23 (own `undersea_seabed` object: same cable on clean sand, light bands, dragging anchor catches it, red fault flash, light stops; key **~200 / YEAR** plain). Shot cuts inside a scene are word-cued (fit=True).

## Pre-render checklist vs past owner complaints (2026-11-04 07:5x KST)
- [x] 분해 후 조립: snap → peel 4 layers → hold exploded → reassemble with clicks → cable on the sea floor (ending on the seabed as asked).
- [x] Mechanism held slowly: repeater beats at 0.88× speech speed + 0.45 s / 1.0 s holds; pulse dims → laser → coil → stronger pulse ≈ 9 s total.
- [x] Clean crisp 3D (`pen_style: clean`, no watercolor/ink), cream background; the only underwater shots are the clean hs_001 seabed/anchor shots.
- [x] Captions lower third only (`caption_style: premium`, `scrim: 0`); keys = plain big text at the top (`style: plain`), **no white/black box** (hs_001 "150–200 A YEAR" box removed), no underline.
- [x] No camera shake (`timeline.shake 0`, no per-part pulse); near-fixed cameras (slow push/pull only, no orbit).
- [x] Full narration 39.23 s measured (target 38–40).
- [x] Hook = recent, regulator-verified event; cause stated as "not established"; no sabotage claim; every narrated number has ≥1 source.
- [x] Title keyword-first, ends with 🤔 (3 options in storyboard).
- [x] No official photos/footage; generic models, no logos/brands.
- [x] Few parts (cable 8 parts, repeater 11), stills look-locked (out/hs_008_undersea_cable/stills_contact_sheet.jpg, local).
- [ ] Watch at full render: laser glow is subtle on cream; repeater x-ray housing reads light; fibre colours are pastel; reused hs_001 seabed/anchor shots are lower-detail "toy" look than the new cream shots (alternative: own seabed shot of the new cable model — not built yet); no seamless loop (seabed ending; loop QA threshold relaxed).
- [ ] Full render (~1,240 new frames ≈ 4–6 min at 3 cores) — NOT run (Wed-morning box rule). Command: `cd /workspace/autonomous-media-pipeline && nice -n 19 python3 -m amp.make_episode storyboards/hs_008_undersea_cable.json`

## v1 render 2026-11-04 08:12 KST
- Replaced the hs_001 toy seabed/dive/anchor shots with `shotlib/objects/undersea_seabed.json` (tools/obj_undersea_seabed.py).
- Watch items fixed: pump laser moved in front of the coil + red glow sphere/beam (housing thins to 0.28 only during the pump beat), housing darker/0.46 x-ray otherwise, erbium coil deeper magenta, richer fibre colours.
- Render 1: shots 1,179 frames @0.325 s/frame (7.9 min) -> QA fail beats (hook second shot 1.23 s); cut cue moved "Traffic" -> "Hong"; render 2 warm 0.8 min -> **QA 16/16 PASS, 39.23 s**. Template note: base part alpha caps action alpha (min) -> parts that fade in need base alpha = max.
- publish/hs_008.json (20 loc, cat 28, altered content, 2026-11-10 22:00 KST) dry-run OK; thumbnail draft out/thumbs/hs_008_v5.jpg (tools/thumb_hs008.py), not set. NOT uploaded.
