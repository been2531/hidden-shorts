# hs_016 Power bank recall (CPSC HAIARA W5 PRO)

Accessed 2026-11-10. Official source only for numbered claims.

## Source
- U.S. CPSC recall 27-056, published October 29, 2026
- URL: https://www.cpsc.gov/Recalls/2027/HAIARA-Power-Banks-Recalled-Due-to-Risk-of-Serious-Injury-or-Death-from-Fire-and-Burn-Hazards-Sold-on-Amazon-com-by-Mitrytech
- Product photo: https://www.cpsc.gov/s3fs-public/HAIARA1.jpg (saved as storyboards/hs_016_power_bank/ref_cpsc_haiara.jpg)
- Fiscal-year path `/Recalls/2027/` is FY2027 (recall numbered 27-056).

## Facts used on screen
- About 11,000 HAIARA power banks, model W5 PRO.
- Sold on Amazon.com by Mitrytech from May 2025 through September 2026 for about $18–$22.
- Black unit; “20W” on the front and “Model: W5 PRO” on the side (we do not print any of this on the mesh).
- Warning applies to units with no date code (YYYYMMDD) on the side.
- Hazard: the lithium-ion battery can explode and ignite (fire and burn).
- 600 reports of fire and other thermal incidents, including 3 burn injuries and 9 property-damage reports.
- Remedy: stop using immediately; contact Mitrytech for a full refund; write “recalled” on the unit in permanent marker and photograph it; confirm proper disposal.
- Retailer: Huizhou Yancheng Trading Co., Ltd. d/b/a Mitrytech, of China; manufactured in China.

## What the recall does NOT say
- CPSC does not name an internal fault (no claim that these packs lacked a BMS/PCM, used the wrong cells, etc.).
- Narration treats thermal runaway and the role of a protection board as general lithium-ion mechanism, then states the recall does not name the exact fault.

## Visual
- Own parametric generic 20W-class brick (shotlib/objects/power_bank.json via tools/obj_power_bank.py).
- Shape reference only: rounded matte-black brick like the CPSC photo. No logo, no “20W”, no “HAIARA”, no “W5 PRO”.
- Two pouch cells + nickel strips + green PCM + USB-C/A + four LED pips + thermistor: illustrative layout, not a teardown of the recalled unit.
- In-use hook: USB-C plug slides in, LEDs light, then ghost explode after 1.2 s.

## Playlist / slot
- Why It Breaks (`breaks`, PLRwo7bvTbNNI)
- publish_at_kst 2026-11-13T22:00 (owner t163u/t164u daily batch; topic pick t159s693 = upload approval)
