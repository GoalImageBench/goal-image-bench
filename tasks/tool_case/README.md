# The metrology drawer

Put four measuring instruments away in a walnut bench cabinet. The drawer starts halfway in, with both brass bars over the empty cutouts. A spirit level and a laser distance meter lie face down on split rests. A digital angle gauge lies face down on the bench. A try square stands on its stock with its blade upright.

## Reading the pictures

The rear tools have the same length and similar footprints. A direction such as “put the two long instruments at the back” leaves their order, polarity and insertion depth unspecified. The cutouts also allow a tool to lie flat without engaging its keeper.

* `open` shows how far the drawer extends, where the bars park and which parts of the empty slots lie under brass lips.
* `loaded` shows each tool just outside its keeper. The plumb vial, laser keypad, square blade and gauge display distinguish the faces and ends.
* `secured` shows the four tools shifted toward the centre, with the bars across them. Each outer end fits against a rubber foot. The inner ends sit under the fixed brass keepers. In particular the tip of the steel rule threads under a narrow bridge.
* `closed` shows the final position of the drawer front and pull. The instruments remain secured inside.

Only these goal views use detail cameras. Initial and live observations use the stock dual YAM station cameras. The scorer only checks the final state and a short interval of settling.

## Mechanism and reference

The cabinet and the two split rests are fixed to the bench. The rests leave room for a finger underneath a tool while turning it onto its edge. A 520 g drawer rests on the plinth. Its side runners slide under overhanging lips, with end blocks to stop pullout and an internal crosspiece to stop inward travel after 166 mm. Each 65 g brass-finished bar slides 35 mm in channels fixed to the front and rear walls. The drawer and the two bars are free bodies constrained by contact.

Each bar has two rubber heels that push the tools inwards by about 14 mm on the return stroke. The heels and keepers secure opposite ends of the tools. Under the cabinet ceiling two fixed shoulders reduce clearance from 74 to 60 mm at the sides. The 70 mm high thumb pieces can only pass inside those shoulders. A fully parked heel also projects beyond the side clearance at the mouth. Either obstruction can stop the drawer.

The public reference uses synchronized `move_j` commands and stock YAM inverse kinematics. One hand pulls the drawer open. The two hands slide the bars apart. Each hand rolls its inverted instrument by 78 degrees in the air, lowers it onto a split rest and releases it on edge. The hands change grasp, carry the tools to the bench, tip them face up and load the rear pockets. One hand tips the square by the blade while the other prepares to turn the gauge on the vacant right rest. The hands lower the front pair into place, return the bars and push the drawer shut.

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
| 0.05 | Drawer carries this captured tool into the cabinet |

The scorer measures the body and a distal point in drawer coordinates. The pocket permits sliding between `loaded` and `secured`. Full lowering allows 8 mm of horizontal error relative to that path, 1.8 mm of depth error and 5 degrees of orientation error. Full capture requires at least 2 mm of overlap underneath the lip. Credit tapers through the ranges in `score.py`. Bar position is measured at both guide shoes. Full retention allows 5.5 mm of lateral error, enough clearance for the thumb piece to pass the cabinet shoulder. The bar must stay within 2.5 mm of its guide in height and along the drawer.

The last 0.4 s must show release and stability within 1.25 mm and 1.2 degrees, allowing one camera interval at the boundary. Tool and bar stability are measured relative to the drawer. Drawer stability is measured relative to the table. Closure credit grows with insertion and saturates within 4 mm of the closed goal on the runners. An empty drawer earns zero.

## Physical checks

The following scores come from Newton simulations driven by the public YAM interface. The intermediate scores are diagnostics on prefixes of the reference trace.

| Test | Progress |
| --- | ---: |
| Open the drawer and park both bars | 0.000 |
| Drop both rear instruments straight onto their final centres | 0.128 |
| Lower the rear pair into the open ends of the slots | 0.240 |
| Lower all four into their slots | 0.480 |
| Try to close with all four loaded but both bars still parked | 0.480 |
| Return both bars and engage the keepers | 0.800 |
| Stow the secured drawer and withdraw | 1.000 |

The direct drops left one end of each instrument on the drawer floor and the other on top of the centre keeper. Contact heights were 15.6 and 44.6 mm, with tilts of 15.9 and 16.2 degrees. The tools earned placement and some alignment credit. Neither earned lowering credit. In the second altered trajectory the right bar's heel caught the cabinet side at the mouth, leaving 133.7 mm of travel. All four instruments were still short of their keepers. They retained their lowering credit.

## Provenance

This is an original layout. All task meshes, artwork, hardware and material patterns are generated in `scene.py` and `workshop.py` for use and redistribution with this benchmark. The lettering uses Pillow's bundled default font at render time. The task includes no separate font files, downloaded models, textures or third-party photographs. The standard YAM station and table keep the project's upstream notices.
