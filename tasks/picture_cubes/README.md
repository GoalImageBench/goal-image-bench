# Nine cubes, six pictures, one wall

A classic wooden picture puzzle. Nine beech cubes carry one ninth of a different picture on every face. Turn and stack them into a wall, three wide and three high, whose front shows the picture in the goal image. The wanted tile of each cube starts turned sideways, on top, underneath or upside down at the back.

## Reading the picture

- **Initial.** Nine cubes lie apart on the table, five in reach of the left arm and four in reach of the right. Three target tiles stand on their side, one faces up, two face the table and three are upside down at the back. Only two of the nine can be seen in the initial image.
- **Goal · Picture.** The standard station view of the finished wall. The front shows a steam train under a balloon and an aeroplane. The top faces show parts of other pictures and follow from the front.

The image fixes which of the six faces each cube shows, which slot it takes and which way up it stands. Each cube has 24 orientations and nine possible slots. A sentence can name the train, but it cannot say which tile belongs where without describing all nine. The five other pictures (a fish, a snail, a sailing boat, a teapot and a whale) use the same six colours, so colour alone does not identify a tile. Their tiles are shuffled between the cubes and turned at random.

## Construction and control

The cubes are 45 mm wide with 1.6 mm chamfers and weigh 64 g, about 0.71 g/cm³ for beech. The printed squares leave a 3 mm wooden border. Every cube is one free rigid body with one convex collider. Nothing holds the wall together except gravity and friction (coefficient 0.5).

The reference solves both arms' kinematics offline and sends 17 synchronized `move_j` paths. A slanted grasp picks each cube up, turns it a quarter and sets it down. The three upside-down cubes need two such turns with a new grasp between them. The arms then stack row by row in turn from above, with the fingers on the front and back faces so that the neighbours do not block them. The outer cubes come down a few millimetres outside their slot and slide in. The third row is close to the top of the arms' reach.

## Progress

The score is the sum of the marks divided by 100, taken over the final fifteen samples, half a second at 30 Hz.

| Component | Points | Evidence |
|---|---:|---|
| Turned | 4 | An equal share for each released cube that rests with its target tile the right way up, facing any side. |
| Seams | 42 | 3.5 points for each of the twelve seams between neighbouring tiles of the picture. |
| Picture | 54 | All nine cubes stand in place and are released. The weakest cube sets the mark. |

A seam counts when both of its cubes show the right tile, the right way up, in the right slots of one common wall. It is worth the fit of its worse cube. Fit is full through 5 mm and 6° and falls linearly to zero at 15 mm and 20°. A counted cube must be free of the grippers and move less than 1.5 mm and 2° during the window. The bottom row must bear on the table, the second row on the first and the third on the second. A bearing needs at least 0.01 N in 70 % of the samples.

The picture is the purpose of the puzzle, so more than half of the points wait for the last cube. A wall with one cube missing scores 0.39.

## Equivalent results

The wall may stand anywhere on the table and face any direction. The scorer fits one horizontal position and heading for all nine cubes and keeps the best total. Heights are absolute. The nine target tiles are all different, so no cubes are interchangeable, and the front tile fixes the whole orientation of its cube.

## Checks

`python tasks/picture_cubes/test_score.py [reference directory]` scores exact poses with contacts derived from geometry.

| Outcome | Score |
|---|---:|
| Pictured wall, or the same wall moved 79 mm and −38 mm and turned 57° | 1.00 |
| Start | 0.00 |
| One cube upright and alone | 0.004 |
| Two cubes correctly joined | 0.04 |
| Bottom row complete | 0.08 |
| Two rows complete | 0.27 |
| Eight cubes in place | 0.39 |
| One upper corner cube turned within the picture | 0.39 |
| One bottom cube in any of its 23 wrong orientations | at most 0.36 |
| One cube still held | 0.39 |
| Two neighbours swapped | 0.32 |
| Top row shifted by half a cube | 0.29 |
| Every cube shows a side or back face | 0.11 |
| Columns in mirror order, upper rows exchanged, or 20 mm gaps between columns | 0.11 |
| Any of the five other pictures, complete | at most 0.02 |
| Picture laid flat, or wall still sliding | 0.00 |

`gib verify` ran the reference twice in Isaac Sim RTX on Newton 1.9.0. Both runs scored 1.0 over 121.510 s with identical records and no wrist safety event. The score was 0.04 with all nine cubes turned, 0.11 with the bottom row complete, 0.21 with two rows complete, 0.39 with eight cubes in place and 1 at the end. A cube that nobody has touched does not move after the first second.

In a test in physics every cube was gripped and put down 2 mm off its place, each time in a random direction. All eight runs scored 1.0 without a wrist safety event.

## Limitations

- A stacked pair is a correct fragment of the picture in any heading, so a wall of wrong faces can still earn one seam.
- A wall that faces away from the camera scores in full if its picture is complete.
- The printed tiles are cosmetic. The scorer reads cube poses and does not look at the rendered picture.

## Review evidence

`assets/rollout-final.png` is the last full-resolution frame of the selected Opus-5.6 High x Claude Code run. It scored 0.1622 at 864.9 s of the 900 s limit. The model had six cubes in place at 711 s and 0.236. It then sent both arms to the middle at once. They met, the wall was knocked apart, and one cube went back before the end. Four cubes still stand as the lower left corner of the picture.

A smaller version of this task with six cubes came first. The same model solved it with 1.0 in 828 s.

## Provenance

All six illustrations are original and drawn from simple shapes by `art.py`. The beech grain is generated from seeded noise. No external textures, meshes, photographs or model-generated images are included.
