# Six cubes, six pictures, one wall

A classic wooden picture puzzle. Six beech cubes carry one sixth of a different picture on every face. Turn and stack them into a wall, three wide and two high, whose front shows the picture in the goal image. The wanted tile of each cube starts turned sideways, on top, underneath or upside down at the back.

## Reading the picture

- **Initial.** Six cubes lie apart on the table, three in reach of each arm. Two target tiles stand on their side, one towards the camera and one away from it. One faces up, two face the table and one is upside down at the back. Only two of the six can be seen in the initial image.
- **Goal · Picture.** The standard station view of the finished wall. The front shows a steam train. The top faces show parts of other pictures and follow from the front.

The image fixes which of the six faces each cube shows, which slot it takes and which way up it stands. Each cube has 24 orientations and six possible slots. A sentence can name the train, but it cannot say which tile belongs where without describing all six. The five other pictures (a fish, a snail, a sailing boat, a teapot and a whale) use the same six colours, so colour alone does not identify a tile. Their tiles are shuffled between the cubes and turned at random.

## Construction and control

The cubes are 45 mm wide with 1.6 mm chamfers and weigh 64 g, about 0.71 g/cm³ for beech. The printed squares leave a 3 mm wooden border. Every cube is one free rigid body with one convex collider. Nothing holds the wall together except gravity and friction (coefficient 0.5).

The reference solves both arms' kinematics offline and sends nine synchronized `move_j` paths. A slanted grasp picks each cube up, turns it a quarter and sets it down with the target tile upright. The upside-down cube needs two such turns with a new grasp between them. The arms then stack from above, with the fingers on the front and back faces so that the neighbours do not block them. The outer cubes come down 3 mm outside their slot and slide in.

## Progress

The score is the sum of the marks divided by 100, taken over the final fifteen samples, half a second at 30 Hz.

| Component | Points | Evidence |
|---|---:|---|
| Turned | 6 | One point per released cube that rests with its target tile the right way up, facing any side. |
| Seams | 63 | Nine points for each of the seven seams between neighbouring tiles of the picture. |
| Picture | 31 | All six cubes stand in place and are released. The weakest cube sets the mark. |

A seam counts when both of its cubes show the right tile, the right way up, in the right slots of one common wall. It is worth the fit of its worse cube. Fit is full through 5 mm and 6° and falls linearly to zero at 15 mm and 20°. A counted cube must be free of the grippers and move less than 1.5 mm and 2° during the window. Lower cubes must bear on the table, upper cubes on a cube that bears on the table. A bearing needs at least 0.01 N in 70 % of the samples.

## Equivalent results

The wall may stand anywhere on the table and face any direction. The scorer fits one horizontal position and heading for all six cubes and keeps the best total. Heights are absolute. The six target tiles are all different, so no cubes are interchangeable, and the front tile fixes the whole orientation of its cube.

## Failure cases

`python tasks/picture_cubes/test_score.py [reference directory]` scores exact poses with contacts derived from geometry.

| Outcome | Score |
|---|---:|
| Pictured wall, or the same wall moved 79 mm and −38 mm and turned 57° | 1.00 |
| Start | 0.00 |
| One cube upright and alone | 0.01 |
| Two cubes correctly joined | 0.11 |
| One upper corner cube turned within the picture | 0.50 |
| One lower middle cube in any of its 23 wrong orientations | at most 0.42 |
| One cube still held | 0.50 |
| Two neighbours swapped | 0.33 |
| Upper row shifted by half a cube | 0.24 |
| Every cube shows a side or back face | 0.15 |
| Columns in mirror order, or 20 mm gaps between columns | 0.15 |
| Rows exchanged | 0.06 |
| Any of the five other pictures, complete | at most 0.03 |
| Picture laid flat, or wall still sliding | 0.00 |

`gib verify` ran the reference twice in Isaac Sim RTX on Newton 1.9.0. Both runs scored 1.0 over 72.243 s with no wrist safety event. The score was 0.05 with five cubes upright, 0.15 with two joined, 0.32 with the lower row and one upper cube, 0.50 with five cubes in place and 1 at the end.

## Limitations

- A stacked pair is a correct fragment of the picture in any heading, so a wall of wrong faces can still earn one seam.
- A wall that faces away from the camera scores in full if its picture is complete.
- The printed tiles are cosmetic. The scorer reads cube poses and does not look at the rendered picture.

## Review evidence

`assets/rollout-final.png` is the last frame of the selected Opus-5.6 High x Claude Code run, which scored 1.0. It is for reviewers only. The scene, reference, scorer and model never read it.

## Provenance

All six illustrations are original and drawn from simple shapes by `art.py`. The beech grain is generated from seeded noise. No external textures, meshes, photographs or model-generated images are included.
