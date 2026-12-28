# Two-tier egg dispenser

Fit a gravity-fed wooden dispenser to the green counter base. The stop on the loose lower tray initially faces right. In the installed tray it faces left. The return starts perpendicular to its installed orientation. The first goal, `lower_and_return`, shows the exposed cross-pin, the direction of the lower tray and the two balls already queued at the stop. In `loaded` the upper tray hides those connections. The last ball waits in a small saddle at its high end. The relative placement of the two trays, the return and the three balls defines the task.

## Mechanics

The 338 × 112 mm base is fixed to the worktop at the four visible brass screws. It carries a cantilever on the left and guide cheeks along the edges. The three assemblies and three balls are free rigid bodies. The lower tray (119 g) slides under the cantilever. The return (121 g) straddles the lower tray, with its shoe overlapping the projecting tongue. The upper tray (139 g) has two open hooks underneath. They fit around the green 11 mm cross-pin. The other end rests on the cantilever.

The two lanes have opposite 15.3% grades. A shallow V centres each 40 mm, 21 g wooden ball. A short reverse slope at the start of the upper lane keeps the last ball in reserve. Release it beyond that crest and it rolls toward the bend, drops into the curved return, changes direction and joins the lower queue.

The stock dual YAM station uses its standard Newton contact model. Each bank, cheek, hook lip and foot has a convex collider. The turn is divided into wedges along the arc. Each ball uses four convex sectors of an icosphere to keep the contact surface round under the vertex limit. The spherical shape is intentional. The balls represent play-set eggs. Small edge roundovers and screw heads are finish details, and the contact faces approximate them with flat stock.

## Reference and checks

The reference uses six public `move_j` calls with synchronized 14-value waypoints. The left gripper turns the lower tray 180° in the air and slides it under the cantilever. The right gripper turns the return 90° counterclockwise as seen from above and lowers it over the tongue. The left then feeds two balls into the open lane. It grasps the upper tray by both side rails, tilts it about 12 degrees, feeds the hooks onto the pin and rotates the heel down. It releases the third ball in the saddle and withdraws to home. The pickups rely on finger friction and the assembled parts stay in place under gravity.

The scorer checks the last half-second of the record. Each credited part must be released throughout, and make supporting contact in at least 80% of samples. Contacts above 0.005 N count. Timber landmarks across each footprint and joint must stay within 5 mm of the goal and 1.5 mm of their final positions. Balls must remain within 7 mm of their pictured centres and 2 mm of their final centres.

| Points | Physical condition |
| ---: | --- |
| 20 | Lower tray seated on the base |
| 13 | Return seated on the base |
| 10 | Both seated, with the return mouth registered to the lower tray within 4 mm |
| 24 | Upper tray resting on the cantilever and the seated return, with both pin locations within 4 mm of the hook centres |
| 33 | 11 per occupied position on its correctly supported tray |

All six ball assignments are considered. Ball spin, choice of hand, assembly order and path are unrestricted. The intermediate picture helps reveal the joints. Only the final stable assembly is scored.

Both fresh Newton and Isaac Sim RTX runs scored 1.0 in 51.277 seconds with no wrist protection events. Verification found 0.43 at tick 6408.

In the Newton CPU replay, the lower tray and return turned 179.5° and 89.8° between the first and last samples supported only by the corresponding gripper pads. The six completed operations scored 0.20, 0.43, 0.54, 0.65, 0.89 and 1.00. All six permutations of the ball labels retained full credit.

In a second replay, moving the last release point from x = −110 mm to x = −64 mm sent the ball over the crest. The contact record shows the ball on the upper tray at 48.47 s, in the return at 49.27 s and on the lower tray at 49.37 s. It stopped at x ≈ −33 mm in the lower queue. The empty upper saddle cost 11 points, giving 0.89.

## Provenance

This is a new procedural implementation of the AsPictured D06 wooden egg-run design for the standard dual YAM station. The counter mount, grip clearances, profiles, contact pieces, wood grain atlas and brass hardware are generated in `scene.py`. The task contributes its own geometry, textures and reference waypoints for redistribution with the benchmark. The robot and worktop come from the benchmark station. There are no external asset downloads or simulator patches.
