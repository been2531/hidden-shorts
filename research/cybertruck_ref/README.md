# Cybertruck — reference notes (asset: tools/obj_cybertruck.py)

REFERENCE ONLY (git-excluded images). Never place these photos in a video/thumbnail. Our truck is own procedural geometry, no logo/wordmark.

Files: `ct_01..ct_14.jpg` = Car and Driver test gallery (2025 Cybertruck Long Range RWD, Michael Simari):
3/4 front (01, 03, 07), side (02, 04, 05, 06), front close-up with light bar + bumper (08), frunk (09), arch + aero cover (10, 11),
rear light bar (12, 13), bed (14). `tr_01..04, tr_13.jpg` = Tesla press images via Car and Driver reveal gallery (front-on light bar 04,
top view 13). URLs in urls.txt (git-excluded).
- https://www.caranddriver.com/photos/g68852759/2025-tesla-cybertruck-long-range-rwd-test-exterior-gallery/
- https://www.caranddriver.com/photos/g46001317/2024-tesla-cybertruck-revealed-gallery/
- Dimensions: Car and Driver / Tesla (231.7 x 79.9 x 70.5 in production ≈ 5.68 x 2.03 x 1.79 m, wheelbase 3.81 m).

## Key features (what the model must keep)
- **Single-peak triangular roofline**: one straight line from the nose up the hood and the steep windshield to an apex
  roughly above the B-pillar, then one straight line down over the rear glass and the bed ("sail") to the tailgate.
- **Flat stainless panels**, brushed, hard creases: vertical side panel, lower panel chamfered inward, upper glass sides lean
  in (roof narrower than body); chamfered front corners; no curves.
- **Front**: full-width light bar along the top edge of the short vertical front face (dark gap around it), stainless face,
  wide black lower bumper with intake slot.
- **Rear**: full-width red light bar across the top of the tailgate, end lamps, black rear bumper.
- **Wheel arches**: angular hexagonal/trapezoid arches with thick black plastic cladding flares.
- **Bed**: ~1.8 m bed under a black slatted motorised vault/tonneau cover between the sails.
- **Wheels**: 18-20" with flat hexagon-pattern aero covers (dark grey), chunky 35" all-terrain tyres.
- **Glass**: dark tinted windshield, glass roof, small rear window, two side windows per side (B-pillar between).
- **Mirrors**: small angular stainless mirrors at the A-pillar base. No door handles.

## Model (tools/obj_cybertruck.py)
Faceted `poly` hull from 8-point sections (flat normals -> visible panel facets), glass/tonneau as offset patches on the hull
planes, seams as thin dark strips. Separate parts for a future teardown: body, glass, bed_cover, light_front, light_rear,
bumper_front, bumper_rear, arches_r/l, mirror_r/l, wells, wheel0-3. `ct_subs()` flattens them for use as a parked truck.
