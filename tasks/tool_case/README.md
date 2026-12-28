# The metrology drawer

Reorient four instruments, fit them into a sliding drawer and secure them for storage. Two captive brass bars cross the empty pockets in the initial scene. The three goal views show how the contents and hardware fit together.

* `loaded` shows the open drawer with the bars parked against the outside stops. The plumb vial on the left end of the level, the laser meter's keypad, the square's offset blade and the angle gauge's display specify which face and which end belong where.
* `secured` shows the same instruments with both bars slid inward. The padded undersides now bridge the tools, and the thumb pieces line up with the opening in the cabinet.
* `closed` shows the final position of the drawer front and pull. The instruments remain inside.

The spirit level, laser distance meter and digital angle gauge start on narrow edges. The square stands on its stock with the blade upright. Their intended top faces point in different directions. The 10 mm deep pockets leave little room for the fingers. A raised support carries the thin steel blade of the square.

## Mechanism and reference

The walnut cabinet and long plinth form one fixed bench fixture. A 520 g drawer rests on the plinth. Its side runners slide under overhanging lips, with end blocks to stop pullout and an internal crosspiece to stop inward travel after 166 mm. Each 65 g brass-finished retainer slides 35 mm in channels fixed to the front and rear walls. Both the drawer and the two retainers are free rigid bodies constrained by contact.

The cabinet ceiling is 74 mm above the table. Two fixed shoulders under the ceiling reduce clearance to 60 mm near the sides. The thumb pieces rise to 70 mm. Leaving a bar outboard brings its thumb piece against the shoulder partway through closing. Moving the bars inward clears that obstruction and brings the pads 2–8 mm above the packed tools, less than the depth of the pockets.

The public reference uses synchronized `move_j` calls and the stock station's YAM inverse kinematics. The arms pinch the ribbed thumb pieces and slide the retainers apart. Each hand rolls one instrument flat under gravity, pinches it and releases it over its pocket. The arms repeat the operation with the other two instruments, tipping the square by its blade and picking it up by its stock. Both hands return the retainers to the inside stops. The left fingers then push the pull to the rear stop and both arms withdraw.

The insert and the rubber pads are rigid. Rectangular collision strips approximate the rounded edges of the cuts. Bevels, screws, printed scales, switches and optics are finish details. Each instrument is a single rigid body with static vials or readouts. The task uses unmodified Newton physics.

## Scoring and equivalences

The scorer checks the final arrangement in the drawer frame. Either arm can operate either bar. Any grasp, move order or combination of simultaneous motions can earn the same score. Each instrument can earn 0.25.

| Credit | Physical evidence |
| --- | --- |
| 0.04 | Released, bearing on the drawer and near its own pocket |
| 0.04 | Face and long axis aligned with the image |
| 0.08 | Both the body and a distal landmark seated at the correct depth |
| 0.04 | The retainer over this seated tool has slid inward |
| 0.05 | The drawer has carried this seated tool into the cabinet |

Credit tapers between the tolerances in `score.py`. Full seating allows 8 mm of horizontal error at the body and landmark, 1.8 mm of depth error and 5 degrees of orientation error. The square's second point is at the blade tip. The faces and asymmetric details distinguish end-for-end rotations. The scorer checks both ends of each bar within its guides. Full retention allows 5.5 mm of lateral error at either end, enough for the thumb piece to clear the corresponding cabinet shoulder. The bar must stay within 2.5 mm of the guide in height and along the drawer.

The final 0.4 s must show release and stability within 1.25 mm and 1.2 degrees, allowing one camera interval at the boundary. Tool and bar stability are measured in the drawer frame so the contents retain credit in transit. Drawer stability is measured against the table. Closure credit grows with insertion and saturates within 4 mm of the closed goal on the runners. An empty drawer earns zero in every position.

## Physical checks

These are Newton runs using the public arm interface. The shortened and altered runs use the same scene and scorer as the complete reference.

| Test | Progress |
| --- | ---: |
| Close the empty drawer with the final four commands | 0.000 |
| Try the two rear placements without moving the bars aside | 0.102 |
| Seat the rear pair with the bars outboard | 0.320 |
| Fit all four tools with the bars outboard | 0.640 |
| Attempt to close the loaded drawer without returning the bars | 0.741 |
| Return both bars over the four instruments before closing | 0.800 |
| Stow the secured drawer and withdraw | 1.000 |

With the bars left across the empty pockets, the two instruments caught on the brass and came to rest at angles of 23° to their targets. Both received some placement credit and neither received seating credit. With the tools correctly fitted but the bars left outboard, the thumb pieces hit the cabinet shoulders. After the hands withdrew, the drawer was 83.6 mm short of the closed position.

## Provenance

This is an original layout. All task meshes, artwork, hardware and material patterns are generated in `scene.py` and `workshop.py` for use and redistribution with this benchmark. The lettering uses Pillow's bundled default font at render time. The task includes no separate font files, downloaded models, textures or third-party photographs. The standard YAM station and table keep the project's upstream notices.
