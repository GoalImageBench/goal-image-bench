# Twist cube

Match a scrambled, corner-mounted 2×2 puzzle to a six-face pattern. The high view
(`pattern`) shows the three faces available to the grippers. The `front` and
`reverse` views show the same target from opposite sides, including the three
downward faces. Follow the orientation of the blue and green checks and the
order of the red/orange and white/yellow bands. The stand gives the pattern a
fixed orientation on the table.

## Mechanics

The 76 mm cube sits on its body diagonal in a brass three-sided seat. The
fastened pedestal and the seated corner stay fixed. A diagonal pin keys the
hub to that corner. Three crossed shafts end in six mushroom caps. Each of
the other seven corners is an independent 36 g Newton rigid body. A rounded
shell transmits pressure to its neighbours, and a diagonal neck connects it
to a spherical octant that slides behind the caps. Each body has three convex
contact pieces. The shell collider includes the thickness of the vinyl and
approximates the fillets and running clearances. The internal sliding surfaces
model lubricated plastic. The fixture's fine trim and fasteners are visual detail.

The moving corners have six free coordinates each. Contact with the hub,
other corners and fingers determines all motion. There are no programmed
turns, angle detents, assistive forces or simulator changes. There is play
under load. A strong pinch, a shallow grasp or a turn across a badly misaligned
seam can jam or pop a corner. The three faces adjacent to the clamped corner
stay unavailable for independent turns.

## Pattern and motion

In cube coordinates, +X points up and right, +Y up and left, and +Z up toward
the near edge of the table. A letter denotes a positive right-handed quarter
turn of the corresponding positive layer. A prime reverses it. Starting from
solid colors, the target is X² Y² Z². The initial state adds Y′ Z′ Y′ X′.
The construction uses those permutations once to attach three permanent vinyl
meshes to each corner. Both layouts share those exact meshes and materials.

The reference uses four synchronized public `move_j` commands. The right arm
turns X, the left turns Y, the right turns Z, and the left turns Y again.
Each wrist approaches along the face normal and pinches across a single
layer. It rolls, opens gradually and clears the puzzle before the next grasp.
The commands include small allowances for wrist compliance and slip. The
other arm waits at home. All seven movable corners change orientation. An
enumeration of the six possible signed quarter turns found no solution in
three or fewer moves.

## Scoring and checks

Every corner has a unique triple of colors. Each moving corner contributes
one seventh of the score. Over the final half second, measure the largest
distance between any of its three sticker centers and its corresponding target,
and the largest rotation error. A corner receives full credit within 5.5 mm
and 7°. Its credit tapers linearly to zero at 17.5 mm or 30°, whichever
penalizes it more. These tolerances accommodate bearing play while keeping
the sticker tolerance under half the 38 mm pitch. A popped corner (its local
hub origin displaced by more than the 16.5 mm cap offset) or loaded arm
contact during this interval invalidates the result.

The score depends only on the released arrangement. Equivalent routes and
complete revolutions are accepted. Checks on ideal poses included replacing
the final turn with three inverse turns and adding four more turns of the
same layer. Both retained full credit. The actual robot trace started at zero,
reached 1/7 after two turns, and reached 3/7 when stopped one turn short.
In that last case the puzzle still looks square but four corners carry the
wrong colors. The complete CPU replay reached 1.0. The largest final sticker error
was 4.79 mm and the largest angular error was 6.27°. A separate replay with
13.8 seconds of extra pauses also reached full credit. The final turn briefly
binds under pressure. At 30 Hz the deepest recorded solver overlap was
1.00 mm at an internal cap, 0.84 mm between moving corners and 0.71 mm at
a pad. The maximum sticker drift in the last second was below 0.002 mm.

## Assets

All task geometry, colors and finishes are original procedural work generated
by `scene.py` and distributed under the repository terms. The four PNGs are
Isaac Sim RTX renders of this scene on the stock dual YAM station. No external
models, textures or puzzle logos are used.
