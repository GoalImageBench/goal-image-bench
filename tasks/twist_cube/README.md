# Twist cube

Turn a corner-mounted 2×2 cube from one scramble into another. Each of the
21 movable sticker positions changes color. The high view (`pattern`) shows
the three working faces, and `front` and `reverse` show the same target from
opposite sides. The three lower faces matter too. The brass seat fixes the
puzzle's orientation relative to the table.

## Mechanics

The 76 mm cube stands on its body diagonal in a three-sided seat. The
fastened pedestal and the seated corner stay fixed. A diagonal pin keys the
hub to that corner. Three crossed shafts end in six mushroom caps. Each of
the other seven corners is an independent 36 g Newton rigid body. A rounded
shell transmits pressure to its neighbours. A narrow diagonal neck connects it
to a spherical octant that slides behind the caps. The three convex contact
pieces approximate the shell fillets, sticker thickness and running clearances.
Low sliding friction models lubricated plastic. The stand's fine trim and
fasteners are visual detail.

The moving corners have six free coordinates each. Contact with the hub,
other corners and fingers determines all motion. There are no programmed
turns, angle detents, assistive forces or simulator changes. The three faces
adjacent to the seated corner cannot turn independently. A strong pinch, a
shallow grasp or a turn across a misaligned seam can jam or pop a corner.

## Reproducing the two scrambles

Both formulas start from the same solid-color state. The local axes are the
columns of `FRAME` in `scene.py`, expressed in table coordinates. Each letter
turns the positive layer by 90° following the right-hand rule. Read left to
right. A prime reverses a turn, and ² means two quarter turns.

| Axis | Direction in the scene | Positive face when solved | Opposite face |
| --- | --- | --- | --- |
| X | Up, right and away | Red | Orange |
| Y | Up, left and away | Green | Blue |
| Z | Up toward the near edge | White | Yellow |

| Arrangement | Formula from the solved state |
| --- | --- |
| A, initial | Z′ Y′ Z′ X² Y X Z′ X² Y′ |
| B, goal | X Z² Y′ Z′ Y Z′ X Y′ Z Y′ Z′ |

Each corner keeps its three colored vinyl meshes for the entire episode.
The scene assigns stickers once in A's local frames and positions those same
bodies in B using the two rotations of each original corner. Both scrambles
are legal and the fixed corner never moves.

### Shortest distance

Run `python tasks/twist_cube/distances.py` from the repository root to
reproduce the minimum of **13 quarter turns** or **11 face turns**. The
latter metric counts a 180° turn as one move. The checker represents each
arrangement by the destinations of its 24 stickers. The eight color triples
are unique, so matching the pictured faces identifies this permutation.

The checker searches outward from A and B with equal-cost edges. It takes
the smallest sum of distances at an intersection of the two searches.
Every path of at most 14 quarter turns has a midpoint within seven moves of
both ends. For face turns the search uses radius six, covering all paths of
at most 12 moves. Thus both searches cover every possible shorter solution.

## Public reference

The reference follows X Y Z X′ Y′ Y′ Z′ X Y′ Z′ X Y Y. Each of its 13
synchronized public `move_j` calls grips, turns, releases and retracts.
The right arm handles X and Z, the left handles Y. For a reverse turn the
wrist approaches with its pads on the other pair of edges. Small amounts of
overtravel compensate for compliance and slip. The other arm waits at home.

## Scoring

Half the credit comes from the locations of the 21 movable stickers and
half from the orientation and placement of the seven moving corners. This
gives credit for a color in its pictured slot even if that corner's other
colors are still wrong. The solver can take any route. Complete revolutions
and three inverse turns in place of a quarter turn are equivalent.

The scorer uses the worst error during the last half second after release.
It matches sticker centers one-to-one within each color, maximizing total
credit. A center within 5.5 mm earns full credit, tapering linearly to zero
at 17.5 mm, below half a slot pitch. A corner earns the smaller of the
credits for its worst sticker displacement from its own target and its
rotation error. Angular credit is full through 7° and falls linearly to
zero at 30°. These margins allow some bearing play. A popped corner
(local hub origin displaced over 16.5 mm) or loaded arm contact during the
scoring interval invalidates the result.

## Checks

In the Newton replay, A scored 0. After the first turn four stickers
matched and no corner was complete, earning 0.0952. Stopping one turn
short left ten stickers and three corners correct for 0.4524. Replacing
the last Y with Y′ in the public motion sequence scored 0.4286. Turning
Z instead gave 0.1667. All seven moving corners remained captive in both
wrong-turn tests and the fingers released the puzzle.

For an independent scoring check, the exact layouts after adding four
X turns or replacing the final Y with three Y′ turns each scored 1.0.
Displacing one pivot by 20 mm or leaving a gripper pressing on the
puzzle at the end gave zero.

## Assets

All puzzle geometry, colors and finishes are original procedural work
generated by `scene.py` and distributed under the repository terms. The four
PNGs in `images/` are Isaac Sim RTX renders of the stock dual YAM scene. No external
models, textures or puzzle logos are used.

`assets/rollout-final.png` is the final frame from the selected local model evaluation, included for review only.
