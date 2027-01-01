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

- **Suspension hierarchy (78 pts):** `bar_top` seated on the stand pin (`8`), `bar_left` and `bar_right` seated in their pictured notches on `bar_top` (`10 + 10`), and all five ornaments seated in their pictured notches (`5 × 10`). Requires sustained positive-force load-bearing contact (`>= 0.04 N` summed per pair across `70%` of the final `0.5 s` window), zero table, stand-body, prop, or gripper contact, and settledness (`<= 3.0 mm`, `<= 2.5°` tail drift). The one exception is `bar_top` resting on the balance-rest yoke, so an unfinished, unbalanced mobile keeps credit for the pieces it already carries.
- **Level equilibrium (22 pts):** `bar_left` (`7`), `bar_right` (`8`), and `bar_top` (`7`) earn full level credit when all required descendants are validly seated and beam tilt is `<= 3.5°` (linearly ramping to `0` at `12.0°`). `bar_top` must also float free of the yoke, so a mobile still leaning on it cannot reach full credit.
- **Equivalences:** Visually 180°-symmetric ornaments (`orb_brass`, `ring_slate`, `prism_ivory`, `drop_copper`) accept a `180°` turn about their vertical Z axis; the asymmetric `crescent_ceramic` and brass-banded beams require their pictured facing.
- **Adversarial tests (`test_score.py`):** Verifies 16 cases including 180° symmetric equivalences (`1.0`), flipped crescent rejection, 1-notch shift rejection, tilted-beam penalty, gripper-holding disqualification, tabletop and stand-post propping disqualification, lost level credit for an upper beam on the yoke, broken load-bearing contact cascade, and swinging-tail rejection. It also checks that progress never drops as the reference adds pieces (`0.08`, `0.28`, `0.48`, `0.71`, `1.0` after its five motions). Hanging one ornament without its counterweight lowers progress from `0.28` to `0.20`.

## Assets and licenses

All rigid-body geometry (`mobile.py`) and procedural wood-grain textures are generated locally in Python (`numpy`, `trimesh`, `scipy`, `Pillow`) with no third-party mesh downloads and no custom Newton physics patch (`solver_substeps = 1`).
