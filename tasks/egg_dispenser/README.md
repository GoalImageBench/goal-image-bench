# Two-tier egg dispenser

Fit the loose wooden parts to the green counter base and load the dispenser. The three goal views reveal different parts of the assembly.

- `cleat` looks across the back of the worktop. The lower tray is in place. Its green shoe fits under the lip in the middle of the base. The green tongue at its high end still projects into the open.
- `lower_and_return` shows the return straddling the high end. The cross-pin is exposed and two balls are queued against the lower stop.
- `loaded` shows the upper tray spanning the cantilever and the return. The last ball waits in the shallow saddle near its high end.

## Mechanics

Four visible brass screws anchor the 338 × 112 mm base. The three assemblies and three balls are free rigid bodies. The lower tray (127 g) slides under the cantilever as its shoe engages the base cleat. The shoe overlaps the lip by 13 mm with 3 mm of vertical clearance. The return (128 g) has a C-shaped opening under the curve. Its lower jaw reaches 17 mm under the tray tongue while its upper jaw laps over the tongue. Lowering either part vertically at its final position would put two solid pieces of timber through one another.

Two hooks beneath the upper tray (139 g) fit around the green 11 mm cross-pin of the return. The other end rests on the cantilever.

The two lanes have opposite 15.3% grades. A shallow V centres each 40 mm, 21 g wooden ball. A short reverse slope at the start of the upper lane keeps the last ball in reserve. Release it beyond that crest and it rolls toward the bend, drops into the curved return, changes direction and joins the lower queue.

The stock dual YAM station uses its standard Newton contact model. Each bank, cheek, hook lip and foot has a convex collider. The turn is divided into wedges along the arc. Each ball uses four convex sectors of an icosphere to keep the contact surface round under the vertex limit. The spherical shape is intentional. The balls represent play-set eggs. Small edge roundovers and screw heads are finish details, and the contact faces approximate them with flat stock.

## Reference and checks

The reference uses six public `move_j` calls with synchronized 14-value waypoints. The left gripper turns the lower tray 180° in the air, lowers it to the right of the cleat and feeds the shoe under the lip. The right gripper turns the return 90° counterclockwise as seen from above, lowers it beyond the tongue and slides it left to engage both jaws. The left then feeds two balls into the open lane. It grasps the upper tray by both side rails, tilts it about 12 degrees, feeds the hooks onto the pin and rotates the heel down. It releases the third ball in the saddle and withdraws to home. The pickups rely on finger friction and the assembled parts stay in place under gravity.

The scorer checks the last half-second of the record. Each credited part must be released throughout, and make supporting contact in at least 80% of samples. Contacts above 0.005 N count. Timber landmarks across each footprint and joint must stay within 5 mm of the goal and 1.5 mm of their final positions. Balls must remain within 7 mm of their pictured centres and 2 mm of their final centres.

| Points | Physical condition |
| ---: | --- |
| 20 | Lower tray seated on the base |
| 13 | Return seated on the base |
| 10 | Both seated, with the return mouth registered to the lower tray within 4 mm |
| 24 | Upper tray resting on the cantilever and the seated return, with both pin locations within 4 mm of the hook centres |
| 33 | 11 per occupied position on its correctly supported tray |

All six ball assignments are considered. Ball spin, choice of hand, assembly order and path are unrestricted. Only the final stable assembly is scored.

Two independent Newton and Isaac Sim RTX verification runs each scored 1.00 in 53.543 s with no wrist protection events. The verifier measured 0.00 at the start and 0.43 at tick 6691. All six movable pieces had supporting contacts in every sample over the final half-second.

In the Newton CPU replay the two pieces turned 179.6° and 89.7° between the first and last samples supported only by the corresponding gripper pads. The lower tray moved left by 24.9 mm during insertion (9.4–10.4 s) and the return by 23.9 mm (18.6–20.2 s). The six operations scored 0.20, 0.43, 0.54, 0.65, 0.89 and 1.00. All six permutations of the ball labels retained full credit.

In a separate Newton CPU test, trying to place both pieces from above without engaging the slides left the lower tray 12 mm high and tipped the return off the base. Both arms withdrew and the assembly scored 0.00. Repeating only the vertical return placement after a successful lower tray insertion put the lower jaw on top of the tongue. The return tipped out and the seated lower tray kept its 0.20.

Another test moved the last release from x ≈ −110 mm to x ≈ −64 mm, beyond the crest. The ball contacted the upper tray at 50.73 s, the return at 51.53 s and the lower tray at 51.63 s. It stopped behind the other two balls at x ≈ −35 mm. The empty upper saddle cost 11 points, giving 0.89.

## Provenance

This is a new procedural implementation of the AsPictured D06 wooden egg-run design for the standard dual YAM station. The counter mount, grip clearances, profiles, contact pieces, wood grain atlas and brass hardware are generated in `scene.py`. The task contributes its own geometry, textures and reference waypoints for redistribution with the benchmark. The robot and worktop come from the benchmark station. There are no external asset downloads or simulator patches.
