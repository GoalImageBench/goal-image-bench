# Assemble and balance a two-tier hanging mobile (`kinetic_mobile`)

Use the Dual YAM arms to assemble a real-scale desktop Calder-style kinetic mobile from eight loose pieces onto a fixed walnut-and-brass arch stand:

- **Upper main beam (`bar_top`, maple, 80 g, 280 mm):** slides horizontally onto the stand's brass knife-ridge pin (`z = 335 mm`) flanked by a symmetrical brass balance-rest yoke (`x = ±62 mm`, `13.5 mm` below the balanced beam, catching temporary `±12.5°` assembly imbalance) and carries two asymmetric lower sub-mobiles at notches `-120 mm` (left, 200 g total) and `+80 mm` (right, 300 g total).
- **Lower-left sub-mobile (`bar_left`, walnut, 40 g, 180 mm):** hooks onto `bar_top` at `-120 mm` and balances a cobalt-glazed ceramic crescent (`64 g` at `-72 mm`) against a hollow brass orb (`96 g` at `+48 mm`).
- **Lower-right sub-mobile (`bar_right`, cherry, 60 g, 156 mm):** hooks onto `bar_top` at `+80 mm` and balances a slate-grey coated metal ring (`105 g` at `-60 mm`) against an ivory-enamelled metal prism (`60 g` at `+30 mm`) and a hollow brushed copper teardrop (`75 g` at `+60 mm`). Each ornament's mass includes its brass hook.

## Why the goal images are essential

A short verbal prompt such as *"hang the beams and five ornaments on the stand so the mobile balances"* leaves the exact hierarchical tree, notch indices, left-versus-right beam orientation, and ornament-to-notch assignments vastly underspecified—dozens of swapped, mirrored, or alternative notch arrangements satisfy the same sentence. The two goal views (`mobile` at native station calibration and `mobile_close` from a low front elevation) unambiguously specify every beam's orientation (via its brass left-end band), every occupied V-notch, and every ornament's exact hanging drop, notch, and facing.

## Real-world scale and initial stability

All dimensions match a standard tabletop Calder desktop mobile (stand height `367 mm`, hung width `368 mm`, upper span `280 mm`, lower spans `180 mm` and `156 mm`, ornaments `34–46 mm`, total mobile mass `580 g`), so no `simplified_` scaling is required. Every loose piece begins laid flat back-side-down on the tabletop at its exact convex-hull resting angle (`mobile.flat_rest_pose`) with `>= 20 mm` inter-piece clearance, producing `< 0.5 mm` and `< 0.2°` drift over 4 seconds of idle simulation.

## Scoring, equivalences, and failure tests

- **Hanging pieces (31 pts):** `bar_top` on the stand pin (`3`), then `bar_left`, `bar_right` and the five ornaments in their pictured notches (`7 × 4`). Each needs sustained load-bearing contact with its own parent (`>= 0.04 N` summed per pair across `70%` of the final `0.5 s` window), no table, stand-body, prop, or gripper contact, and a settled pose (`<= 3.0 mm`, `<= 2.5°` tail drift). The one exception is `bar_top` resting on the balance-rest yoke, so an unfinished, unbalanced mobile keeps credit for the pieces it already carries.
- **Balance (69 pts):** `bar_left` (`9`) and `bar_right` (`12`) earn credit once all their ornaments hang from them. `bar_top` (`48`) earns credit only when the whole mobile is hung and floats free of the yoke. Each award is full at `<= 3.5°` of tilt, falls linearly to `0` at `12.0°`, and is multiplied by the share of its pieces that sit where the picture shows. Balance is the point of a mobile, so an unfinished one cannot pass about `0.35`, and a balanced one with pieces in the wrong places earns proportionally less.
- **Equivalences:** Visually 180°-symmetric ornaments (`orb_brass`, `ring_slate`, `prism_ivory`, `drop_copper`) accept a `180°` turn about their vertical Z axis; the asymmetric `crescent_ceramic` and brass-banded beams require their pictured facing.
- **Adversarial tests (`test_score.py`):** Verifies 18 cases including 180° symmetric equivalences (`1.0`), a reversed crescent, a 1-notch shift, tilted beams, gripper, tabletop and stand-post propping, an upper beam on the yoke (`0.52`), a broken load path, a swinging tail, and two mirrored mobiles that balance perfectly but do not match the picture (left sub-mobile mirrored `0.74`, whole mobile mirrored `0.09`). It also checks that progress never drops as the reference adds pieces (`0.03`, `0.11`, `0.25`, `0.34`, `1.0` after its five motions). Hanging one ornament without its counterweight lowers progress from `0.11` to `0.08`.

## Assets and licenses

All rigid-body geometry (`mobile.py`) and procedural wood-grain textures are generated locally in Python (`numpy`, `trimesh`, `scipy`, `Pillow`) with no third-party mesh downloads and no custom Newton physics patch (`solver_substeps = 1`).
