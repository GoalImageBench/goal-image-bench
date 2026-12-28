# The metrology drawer

Put four measuring instruments away in a walnut bench cabinet. The drawer starts shut and bolted, with two brass bars over the empty cutouts. All four tools start face down outside the case. The spirit level and laser distance meter lie on split rests, and the digital angle gauge lies flat on the bench. The try square rests on the edge of its thick stock and the far end of its thinner blade.

## Reading the pictures

The rear tools have the same length and similar footprints. A direction such as “put the two long instruments at the back” leaves their order, polarity and insertion depth unspecified. The square has graduations on both sides. Putting it away requires choosing which face of the steel rule points up and which edge of its stock sits against the divider. A tool can lie flat in any of the cutouts without engaging its keeper.

* `open` shows the bolt withdrawn on the right, how far the drawer extends, where the bars park and which parts of the empty slots lie under brass lips.
* `loaded` shows each tool just outside its keeper. The plumb vial, laser keypad, square blade and gauge display distinguish the faces and ends.
* `secured` shows the four tools shifted toward the centre, with the bars across them. Each outer end fits against a rubber foot. The inner ends sit under the fixed brass keepers. In particular the tip of the steel rule threads under a narrow bridge.
* `closed` shows the brass bolt projecting from its channel across the right end of the drawer front. The instruments remain secured inside.

Only these goal views use detail cameras. Initial and live observations use the stock dual YAM station cameras. The scorer only checks the final state and a short interval of settling.

## Mechanism and reference

The cabinet and the two split rests are fixed to the bench. The rests leave room for a finger underneath a tool while turning it onto its edge. A 520 g drawer rests on the plinth. Its side runners slide under overhanging lips, with end blocks to stop pullout and an internal crosspiece to stop inward travel after 166 mm. Each 65 g brass-finished bar slides 35 mm in channels fixed to the front and rear walls. The drawer, bars and bolt are free bodies constrained by contact.

Each bar has two rubber heels that push the tools inwards by about 14 mm on the return stroke. The heels and keepers secure opposite ends of the tools. Under the cabinet ceiling two fixed shoulders reduce clearance from 74 to 60 mm at the sides. The 70 mm high thumb pieces can only pass inside those shoulders. A fully parked heel also projects beyond the side clearance at the mouth. Either obstruction can stop the drawer.

A 73 g sliding bolt runs in a slotted housing on the outside of the right cheek. A flange on the tail of the bolt strikes the housing at one end of the stroke and a fixed stop at the other. With the bolt extended, the tip overlaps 20 mm of the drawer front, leaving 4 mm of play in the direction of travel. A 36 mm pull on the tab frees the drawer. Pushing the bolt in before the drawer is home puts it directly in the path of the front panel.

The public reference uses synchronized `move_j` commands and stock YAM inverse kinematics. The right hand retracts the bolt, and the left hand pulls the drawer open. The hands slide the two bars apart. Each hand rolls an inverted instrument by 78 degrees in the air, lowers it onto a split rest and releases it on edge. The hands change grasp, stand the tools on the bench, tip them face up and load the rear pockets.

The empty rests now serve a second pair of tools. The left hand lifts the square by its stock and turns it until the blade points up. It regrips the other end of the stock to clear the upright steel rule. The right hand takes the gauge to the other rest. The hands stand these tools on the bench and tip them face up. They lower them into the front pockets, return the bars, push the drawer shut and re-engage the bolt.

The insert and rubber pads are rigid. Rectangular collision strips approximate rounded corners. Bevels, screws, scales, switches and optics are finish details. The instruments each have a single rigid body and static vials or readouts. The task uses unmodified Newton physics.

## Scoring and equivalences

Each instrument can earn 0.25. Either hand may operate any tool or bar. The scorer accepts any grasp and order, including sliding a tool under its keeper independently of the bar.

| Credit | Evidence per instrument |
| --- | --- |
| 0.04 | Released, bearing on the drawer and near its own pocket |
| 0.04 | Correct face and long axis near the slot centreline |
| 0.04 | Body and inner end lowered to the correct depth |
| 0.04 | Inner end under the keeper |
| 0.04 | Corresponding bar over the captured tool |
| 0.03 | Drawer carries this captured tool into the cabinet |
| 0.02 | Bolt crosses the closed front panel while the captured tool remains inside |

The scorer measures the body and a distal point in drawer coordinates. The pocket permits sliding between `loaded` and `secured`. Full lowering allows 8 mm of horizontal error relative to that path, 1.8 mm of depth error and 5 degrees of orientation error. Full capture requires at least 2 mm of overlap underneath the lip. Credit tapers through the ranges in `score.py`. Bar position is measured at both guide shoes. Full retention allows 5.5 mm of lateral error, enough clearance for the thumb piece to pass the cabinet shoulder. The bar must stay within 2.5 mm of its guide in height and along the drawer.

The last 0.4 s must show release and stability within 1.25 mm and 1.2 degrees, allowing one camera interval at the boundary. Tool and bar stability are measured relative to the drawer. Drawer and bolt stability are measured relative to the table. Closure credit grows with insertion and saturates within 4 mm of the closed goal on the runners. The bolt must remain in its guide, with at most 3 mm of height and fore-aft error at either end. Bolt credit requires the front panel to be behind the tongue and increases with lateral overlap up to 15 mm. An empty drawer earns zero even if it is closed and locked.

## Physical checks

All tests used the public YAM interface in Newton. Scores in the middle of a motion sequence come from replaying the scorer on the trace up to that point.

| Test | Progress |
| --- | ---: |
| Pull on the drawer with the bolt still engaged | 0.000 |
| Try inserting the square without flipping it | 0.017 |
| Lower both rear tools into the open ends of the slots | 0.240 |
| Lower all four tools into their slots | 0.480 |
| Try to close the loaded drawer with the bars still outboard | 0.480 |
| Return the bars and engage all four keepers | 0.800 |
| Close the loaded and secured drawer, leaving the bolt withdrawn | 0.920 |
| Re-engage the bolt and withdraw both hands | 1.000 |

Pulling on the locked drawer took up only 3.97 mm of slack. In another run the robot drew the empty drawer out, extended the bolt and then tried to close the drawer. The front panel hit the other side of the tongue, stopping 30.34 mm short. Both trajectories recorded direct contact between the drawer and the bolt.

For the wrong-face test the left hand turned the square on the bench without flipping it, changed grip and tried to load it with the blade pointing into the drawer. The blade came to rest on the insert and the stock caught on the left bar. At rest the square was 165.54 degrees from its target orientation. It earned some proximity credit and no credit for alignment or insertion.

The last two omissions test separate mechanisms. Leaving the bars outboard brought a rubber heel up against the cabinet side, stopping the drawer 133.72 mm short. All four tools stayed in their cutouts but none was under its keeper. Closing the drawer with both bars engaged and withdrawing without the bolt left only the final 0.02 per tool unearned.

In a final test the robot locked the loaded drawer, withdrew the bolt again and pulled the drawer back out. It stopped 161.67 mm from the closed target with all four tools still captured. Progress fell from 1.000 to 0.802, retaining the storage credit and losing the bolt and almost all the closure credit.

## Provenance

This is an original layout. All task meshes, artwork, hardware and material patterns are generated in `scene.py` and `workshop.py` for use and redistribution with this benchmark. The lettering uses Pillow's bundled default font at render time. The task includes no separate font files, downloaded models, textures or third-party photographs. The standard YAM station and table keep the project's upstream notices.
