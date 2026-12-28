# Two-tier egg dispenser

Fit a gravity-fed wooden dispenser to the green counter base. The first goal, `lower_and_return`, shows the exposed cross-pin, the direction of the lower tray and the two balls already queued at the stop. In `loaded` the upper tray hides those connections. The last ball waits in a small saddle at its high end. The relative placement of the two trays, the return and the three balls defines the task.

## Mechanics

The 338 × 112 mm base is fixed to the worktop at the four visible brass screws. It carries a cantilever on the left and guide cheeks along the edges. The three assemblies and three balls are free rigid bodies. The lower tray (119 g) slides under the cantilever. The return (121 g) straddles the lower tray, with its shoe overlapping the projecting tongue. The upper tray (139 g) has two open hooks underneath. They fit around the green 11 mm cross-pin. The other end rests on the cantilever.

The two lanes have opposite 15.3% grades. A shallow V centres each 40 mm, 21 g wooden ball. A short reverse slope at the start of the upper lane keeps the last ball in reserve. Release it beyond that crest and it rolls toward the bend, drops into the curved return, changes direction and joins the lower queue.

The stock dual YAM station uses its standard Newton contact model. Each bank, cheek, hook lip and foot has a convex collider. The turn is divided into wedges along the arc. Each ball uses four convex sectors of an icosphere to keep the contact surface round under the vertex limit. The spherical shape is intentional. The balls represent play-set eggs. Small edge roundovers and screw heads are finish details, and the contact faces approximate them with flat stock.

## Reference and checks

The reference uses six public `move_j` calls with synchronized 14-value waypoints. The left gripper seats the lower tray and the right lowers the return over its tongue. The left then feeds two balls into the open lane. It grasps the upper tray by both side rails, tilts it about 12 degrees, feeds the hooks onto the pin and rotates the heel down. It releases the third ball in the saddle and withdraws to home. The pickups rely on finger friction and the assembled parts stay in place under gravity.

The scorer checks the last half-second of the record. Each credited part must be released throughout, and make supporting contact in at least 80% of samples. Contacts above 0.005 N count. Timber landmarks across each footprint and joint must stay within 5 mm of the goal and 1.5 mm of their final positions. Balls must remain within 7 mm of their pictured centres and 2 mm of their final centres.

| Points | Physical condition |
| ---: | --- |
| 20 | Lower tray seated on the base |
| 13 | Return seated on the base |
| 10 | Both seated, with the return mouth registered to the lower tray within 4 mm |
| 24 | Upper tray resting on the cantilever and the seated return, with both pin locations within 4 mm of the hook centres |
| 33 | 11 per occupied position on its correctly supported tray |

All six ball assignments are considered. Ball spin, choice of hand, assembly order and path are unrestricted. The intermediate picture helps reveal the joints. Only the final stable assembly is scored.

Both independent verification runs reached 1.0 in 46.243 seconds without triggering wrist protection. The verifier found a prefix with 0.54 progress at tick 5775. Relabelling the three balls in all six orders left the final score unchanged.

A public-motion test produced 0.20 after seating the lower tray, 0.43 after the return and 0.65 after both lower balls. For a wrong-state test the final pickup was unchanged and the release moved from approximately −110 mm to −64 mm along table x. The third ball passed through the bend and came to rest at x ≈ −34 mm on the lower tray. This received 0.89 because the upper saddle was empty.

## Provenance

This is a new procedural implementation of the AsPictured D06 wooden egg-run design for the standard dual YAM station. The counter mount, grip clearances, profiles, contact pieces, wood grain atlas and brass hardware are generated in `scene.py`. The task contributes its own geometry, textures and reference waypoints for redistribution with the benchmark. The robot and worktop come from the benchmark station. There are no external asset downloads or simulator patches.
