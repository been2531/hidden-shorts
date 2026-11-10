# hs_019 USB-C charger (sources, 2026-11-10)

DRAFT held (owner likeness bar). Prior preview was 19/19 at 39.505s but hook IoU 0.51/0.42 is below the new 0.70 gate; collect front/side/3-4 refs and a real gloss pass before the next preview. Slot: 2026-11-17T22:00, playlist tech / PLasXrCn57L4Y.
Routinizer hint: "USB-C charger".


## Story spine
Every episode opens on a real issue or story (a sourced event, controversy,
or rule) and then unpacks the hidden mechanism. Do not lead with a generic
GaN-charger tour.

Preferred non-fire peg (to avoid a third fire spectacle after hs_016 and
hs_021): a sourced USB-C *rule* such as the EU common-charger mandate, then
unpack how USB Power Delivery plus GaN lets one small brick feed a laptop.
Alternative issue peg: CPSC recall 26-611 (USB-C port on a tool battery can
short if charged while the battery is still in the tool) — use that as the
opening controversy, then unpack the protection / PD path, without staging
it as another fire-cause episode. Re-verify the chosen peg on an official
page before writing narration.

## Recommended angle
Generic GaN USB-C wall charger + USB Power Delivery: why a brick the size of a matchbox can feed a laptop.
This avoids a third fire/recall episode in the 11/13–11/16 stretch (hs_016 power-bank recall, hs_021 e-bike battery).

Visual: generic fold-prong USB-C PD charger (no brand marks). Parts: case, prongs, fuse, common-mode choke, bulk cap, GaN switch, small transformer, secondary rectifier, PD controller, USB-C receptacle. Ghost shell.

Do not claim GaN itself makes charging faster — watts and USB PD/PPS negotiation set the speed; GaN shrinks the transformer and cuts heat (vendor explainers, mark as such).

## Alternative recall peg (only if owner prefers another "Why It Breaks")
- CPSC 26-611 (July 9, 2026): Greenworks/Kobalt 24V and 48V yard tools whose batteries have a USB-C port. Charging through that USB-C port *while the battery is inserted in the tool* can short-circuit and catch fire. About 554,780 units. 34 reports of smoke/spark/fire; no injuries reported. Sold at Lowe’s Jan–May 2026. https://www.cpsc.gov/Recalls/2026 — search “Kobalt” / recall 26-611.
- This is a USB-C *battery port* hazard, not a wall-charger teardown. Different object.

EU-only: Wozinsky “GFast GaN charger 65W” (WWCG01, EAN 5907769307492), Safety Gate SR/00658/26 (reported Mar 6, 2026) — insufficient insulation / shock risk. Not a U.S. CPSC action; do not lead a U.S. episode on it unless we clearly label the jurisdiction.

Older: HyperJuice stackable GaN USB-C charger fire recall (CPSC, Sept 29, 2022) — too old for this news window.

## Sources to cite if we build the GaN/PD episode
- USB-IF USB Power Delivery overview (protocol, not a brand claim). Re-read before narrating voltages/watt steps.
- Vendor explainers (Infineon “What is a GaN charger”, accessed 2026-11-10): GaN switches faster than silicon MOSFETs, smaller magnetics, less heat. Mark as industry explanation, not a test we ran.

## Hard constraint
No brand logos. Do not invent internal layouts — mark controller/GaN placement as illustrative if we cannot match a public teardown.
