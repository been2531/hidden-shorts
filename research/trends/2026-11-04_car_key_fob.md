# hs_011 — Car smart key / key fob: what's inside? (2026-11-04)
Owner approval: pt125u "제작해보자" (series_plan next-6 #2). Slot Thu 2026-11-19 22:00 KST, playlist `everyday` (PLUFb3V9Rlh9w).

## Angle
"Your car key changes its password every time you press it." Take a generic modern fob apart: coin battery, hidden mechanical blade,
board/chip/antenna -> SLOW rolling-code mechanism (counter +1, encrypted, old code rejected) -> SLOW passive entry (car LF call, key
UHF answer) -> relay-attack weak spot -> dead-battery trick (touch to start button, car powers the transponder) -> reassemble.

## Facts (sources in .sources.json)
- Rolling/hopping code: 16-bit counter increments on each press; encrypted with a secret key into a 32-bit hop code; over half the bits change each press [MCHP_HCS370].
- Receiver decrypts, accepts a small forward window (16 presses), rejects codes at/below the stored counter -> replay of a recorded code fails [MCHP_HCS515, MCHP_AN663].
- Passive keyless entry: car sends LF (~120-135 kHz, ~1-2 m range); key replies by UHF (315/433 MHz) [FRANCILLON].
- Relay attack: relaying the car's LF call to a distant key opened and started 10 models from 8 makers (2011) [FRANCILLON]; ADAC still finds many keyless cars open/start via relay; UWB keys resisted [ADAC].
- Dead key battery: mechanical key opens the door; touch the emblem side of the key to the start button [TOYOTA_DEAD]; key battery CR2032 [TOYOTA_BATT].
- Transponder: passive chip powered inductively by the car [FRANCILLON background]. Estimate/generalisation: implementation differs by maker.

## Doubts
- Generic description; newer cars (UWB/BLE phone keys) differ. Bit rows on screen are illustrative.
