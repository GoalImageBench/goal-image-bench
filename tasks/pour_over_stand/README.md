# Pour-over stand

Build a freestanding brewer from six loose parts. The front view shows the offset of the glass server on its brass register, the direction of the spout and ceramic handle, and the space under the outlet. The rear view shows the trapped foot and the two pieces that emerge from the mortise. Both goals show the same assembly.

## Mechanism

The 240 × 130 mm base can move. The post has a 74 mm wide foot and a 50 mm web. Only the rear of the blind T-slot admits the foot. The low shoulder of the upright extends to form a curved bracket. The shelf carries a 51 × 22 mm tenon with an 11 mm return lip. Pass the lip high through the 58 × 46 mm window, clear the far cheek, then lower the tenon onto the bracket. The red key slides in from the opposite end above the tenon. Its tapered blade takes up the lift at the back when the ceramic cone loads the overhang.

The reference uses three stages.

1. Grip the post across the shaft with the right hand, lift it off its side and rotate it upright in the air. Set the foot on the tabletop and let go. Regrasp the post from above to slide the foot into the T-slot.
2. Use the left hand to turn the server through 108° and set it on the brass ring while the top is accessible. Rotate the shelf a quarter turn clockwise and thread its hook through the upright. Keep the shelf steady while the right hand turns the key a quarter turn counterclockwise and inserts it.
3. Withdraw the right hand before releasing the shelf. Grasp the fluted cone by its rolled rim and lower it into the bore. Return both hands home.

Six public `move_j` calls carry 180 synchronized waypoints. Both arms hold their last target across calls. The positions include small offsets for the loaded wrists. No fixed mounts, attachment constraints or simulator changes are used.

The empty glass has separate inner and outer walls, a pulled spout, and an integral wooden collar. Convex pieces follow the open mouths, outlet, bore, T-slot and mortise. Small bevels, flutes, enamel lines and the inlaid ring are visual details. The dry assembly test does not model coffee, liquid flow or breakage. Newton resolves the contact forces and allows a small amount of compliance under load.

## Scoring

A translated or rotated assembly on the tabletop is equivalent. Poses are measured relative to each mating part, so arm choice and order are unrestricted. Each earned part must be released and stable through the last 0.4 s, with at least 0.35 s observed. Its samples must stay within 2 mm and 2° of its final pose. Contact loads above 0.025 N count as contact. A required support pair must bear load in at least 75% of those samples. The base must be upright and rest on the table.

| Points | Fit |
| ---: | --- |
| 20 | Post seated in the T-slot within 3 mm across, 5 mm along and 2 mm vertically. |
| 25 | Shelf supported by that post. Both ends of the lip must clear the far cheek and drop at least 5 mm below the sill. The shelf must be within 4° of level relative to the post. |
| 25 | Key engaged above the hooked shelf with its shoulder within 5 mm of the outer face. It must bear against both pieces. |
| 15 | Server upright on the base within 8 mm per horizontal axis of the register, spout within 20° of the pictured direction. |
| 15 | Cone seated on the hooked shelf, its outlet through the bore within 5.5 mm of centre and the loop handle within 18° of the pictured direction. |

Progress is the sum divided by 100. A supported but short insertion can look convincing from the front. In a second public motion sequence we stopped the key approach early, released both parts and added the cone. The stand remained upright and the key still touched both pieces, but its shoulder stood 21.29 mm proud. The scorer withheld the 25 key points and returned **0.75**.

To reproduce that near miss, replace the following slice in a scratch copy of the reference before calling `actions()`. The only changed commands move the right wrist during insertion and release.

```python
STAGES[4][26:33] = [
    ("right", [0.31614492, 1.71806061, 1.6645127, -1.38542121, -0.3687394, -1.23161251, 0.45793397]),
    ("right", [0.31911687, 1.70904604, 1.64895855, -1.38462637, -0.36365844, -1.2284574, 0.73482428]),
    ("right", [0.30391489, 1.73060691, 1.78436105, -1.50422602, -0.36552663, -1.24460562, 0.73482428]),
    ("right", [0.23218603, 1.73051584, 1.83527566, -1.58285356, -0.37315625, -1.32108761, 0.73482428]),
]
```

We also checked the scorer on copies of the final 40 samples. Rotating the entire assembly by 63° and shifting it by 50 mm preserved full credit. Turning the glass alone by 63° scored 0.85. Adding 0.3 N of finger contact on the key scored 0.75. Removing the support contact between the post and shelf left only the post and glass points, for 0.35.

## Reproduction

Run `gib check tasks/pour_over_stand` and `gib verify tasks/pour_over_stand`. The starting score is zero. The real halfway prefix earns **0.35** for the seated upright and registered glass while the left hand still holds the shelf. The full reference takes about 57 simulated seconds including settling. The deadline is 900 seconds.

## Provenance

The design adapts the project's AsPictured assembly D13, `tasks/assembly/projects/d13.py` (source SHA-256 `30ee062943658624177973dc0ae363afc3d5843feb5df6de67ad3d014e6acadc`). This version resizes the joinery for stock YAM fingers, reshapes the cup and rim, and adds the inlay, dowels, enamel and fired stripes. The project-authored solids and convex parts were built offline with Manifold and exported in millimetres. Each NPZ holds vertex and face arrays with numbered collision parts. The wood textures and end grain were generated procedurally for this task. These project assets may be distributed with the task. No third-party mesh or texture packs are included. The stock station and renderer retain the terms documented in the repository's THIRD_PARTY.md.
