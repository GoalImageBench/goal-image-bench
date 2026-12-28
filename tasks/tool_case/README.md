# The metrology drawer

Pack a bench-mounted measuring set and slide the drawer home. The `loaded` image shows the four pockets, instrument faces, and which end of each instrument belongs where. Look for the plumb vial on the left end of the level, the laser meter's keypad, the square's offset blade, and the angle gauge's digital readout. The `closed` view shows where the brass pull and front board should finish. The contents are hidden at that point.

The spirit level, laser distance meter and digital angle gauge start on narrow edges. The square stands on its stock with the blade upright. Their correct faces point in different directions. A vertical grasp and yaw alone cannot produce the illustrated arrangement. A 10 mm recess surrounds each tool. The square has a separate raised support under the thin steel blade. The rear rim restricts finger clearance and a tool sitting on the rim can catch under the cabinet.

## Mechanism and reference

The walnut housing and long plinth form one fixed bench fixture. A 520 g drawer rests on the plinth. Its side runners slide under two overhanging lips, with end blocks to stop pullout and an internal crosspiece to stop inward travel after 166 mm. This is a free rigid body constrained by Newton contacts throughout the motion. The cabinet underside is 48 mm above the tabletop. Packed tools top out at 42 mm before trim.

The public reference uses only synchronized `move_j` calls and the stock station's YAM inverse kinematics. Both arms straddle the rear pair, sweep their high edges to roll them flat under gravity, pinch them again and release over the pockets. Their offset grips leave room between the forearms. For the front pair the left arm tips the square by its blade and picks up the stock. The right arm tips and seats the gauge. Finally the left fingers push the pull to the rear stop and both arms withdraw.

The padded insert is rigid. Its rectangular collision strips approximate the rounded edges of the cuts. Bevels, screws, printed scales, switches and optics are finish details. Each instrument is one rigid body with a static face, including the spirit vials and readouts. The drawer is the moving mechanism. There are no simulator changes.

## Scoring and equivalences

The scorer checks final placement in the drawer frame. There is no required grasp, arm choice, move order or intermediate pause. Each instrument can earn 0.25.

| Credit | Physical evidence |
| --- | --- |
| 0.04 | Released, bearing on the drawer and near its own pocket |
| 0.06 | Face and long axis aligned with the image |
| 0.10 | Both the body and a distal landmark seated at the correct depth |
| 0.05 | Seated tool transported into the cabinet as the drawer closes |

Credit tapers between the tolerances in `score.py`. Full seating allows 8 mm horizontal error at the body and landmark, 1.8 mm depth error and 5 degrees of orientation error. The square's second point is at the blade tip. The faces and asymmetric details distinguish end-for-end rotations. The final 0.4 s must show release and stability within 1.25 mm and 1.2 degrees, allowing one camera interval at the boundary. Tool stability is measured in the drawer frame so that the contents retain credit in transit. Drawer stability is measured against the table. Closure credit grows with insertion and saturates within 4 mm of the closed goal on the runners. Closing an empty drawer earns zero.

## Physical checks

These results come from Newton runs with public arm actions.

| Test | Progress |
| --- | ---: |
| Close the empty drawer using only the last four reference commands | 0.00 |
| Place the rear pair and retract | 0.40 |
| Seat all four and leave the drawer open | 0.80 |
| Change the gauge placement yaw from 0 to 90 degrees and close the drawer | 0.79 |
| Pack all four in the pictured orientations and close | 1.00 |

The nearly square gauge fits crosswise and the chest still closes. At 89.75 degrees of measured error this tool gets 0.04 for reaching its pocket. The other three retain full credit.

## Provenance

This is an original layout. All task meshes, artwork, hardware and material patterns are generated in `scene.py` and `workshop.py` for use and redistribution with this benchmark. The lettering uses Pillow's bundled default font at render time. The task includes no separate font files, downloaded models, textures or third-party photographs. The standard YAM station and table keep the project's upstream notices.
