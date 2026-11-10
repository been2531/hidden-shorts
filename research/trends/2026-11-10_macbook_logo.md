# hs_017 MacBook glowing lid mark (sources, 2026-11-10)

Not yet built. Facts verified at official pages this session. Do not copy the Apple silhouette.

## Apple Support HT149248 (primary for the glowing mark)
- URL: https://support.apple.com/en-us/149248
- Title: About the illuminated Apple logo on MacBook Pro with PROLED XDR Display
- Published Date: November 05, 2026
- Facts:
  - MacBook Pro with PROLED XDR Display includes an illuminated Apple logo on the back of its display.
  - Illuminated whenever the Mac is awake.
  - Automatically dims or brightens based on the brightness of the built-in screen AND ambient light from the computer’s ambient light sensor.
  - For all screen-brightness levels, the logo is dimmer in a dim room and brighter in a bright room.
  - Turn off (Terminal): `sudo defaults write com.apple.CoreBrightness LEBacklightMode -int 0`
  - Turn back on: `sudo defaults delete com.apple.CoreBrightness LEBacklightMode`
  - Change affects all macOS user accounts, including macOS Recovery; transfers when migrating to a new Mac.
  - Reinstalling macOS turns illumination back on.

## Apple Newsroom (product announcement; does NOT mention the glowing logo)
- URL: https://www.apple.com/newsroom/2026/10/apple-unveils-groundbreaking-macbook-pro-with-proled-xdr-display/
- Press release date: October 28, 2026
- New MacBook Pro with PROLED XDR Display, 14- and 16-inch.
- Tandem OLED: two self-illuminating pixel layers (no traditional LCD backlight implied by the tech).
- Pre-order Oct 28; availability beginning Friday, November 6.
- Do not narrate the glowing logo as a Newsroom claim — it is not in this press release.

## Mechanism notes (attribution)
- Older illuminated-lid designs typically borrowed light from an LCD backlight; OLED pixels make their own light, so a separate lamp behind the cutout is the usual explanation. Apple Support does not describe the internal lamp. 9to5Mac (2026-11-05) reports Chance Miller’s review: “unlike older MacBooks, which used light from the display’s backlight… the new OLED MacBook Pro has no backlight to draw from, requiring a different approach.” Mark as reported if used; do not present as an Apple Support finding.
- Visual: own generic aluminum clamshell; glowing mark must NOT be the Apple silhouette (rounded-rect / stadium / circle). Logo-free but recognizable as a thin aluminum laptop.

## Slot
- publish_at_kst 2026-11-14T10:00 (owner t163u/t164u)
- playlist tech (PLasXrCn57L4Y)
- topic approval t159s693
