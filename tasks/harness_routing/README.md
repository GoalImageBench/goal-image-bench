# Weave nine wires on a harness board

Nine loose wires lie beside a harness board, each held in a clip at one end. Six come from the front and three from the sides. The robot weaves them into one flat mat, as the breakout of a wiring harness is laced on a form board. At each of the 18 crossings the picture fixes which wire lies on top. A wire that must pass under another has to be in place first, and one that must pass over has to be out of the way, so the hands keep folding wires back and laying them out again.

## Reading the pictures

- **Initial.** Every wire lies in a narrow loop behind its own clip. The middle of the board is empty.
- **Goal 1 · Close view.** The finished weave from above the front edge of the board. It shows which wire is on top at every crossing.
- **Goal 2 · Standard observation.** The same state in the full station view with both wrist feeds.

Both goals show the same state. Neither shows the order of work.

The front wires are red, orange, yellow, green, blue and violet from the left. Black and teal come from the left, brown from the right. Going away from the clip, a front wire crosses black, brown and teal. Four of them pass over and under in turn: red and yellow begin **under**, orange and green begin **over**. The other two break the rhythm: blue passes under black and then **over two** side wires in a row, violet passes over black and then **under two**. The result is not a plain weave, and words would have to list all 18 crossings.

| From the front | Red | Orange | Yellow | Green | Blue | Violet |
|---|---|---|---|---|---|---|
| Teal | under | over | under | over | over | under |
| Brown | over | under | over | under | over | under |
| Black | under | over | under | over | under | over |

## Construction and control

| Part | Size | Notes |
|---|---|---|
| Wires, braided | 10 mm thick, 0.12 kg/m | six of 330 mm from the front, three of 555 mm from the sides, one node every 15 mm |
| Board | 530 × 485 × 6 mm with two side wings of 265 × 275 mm | fixed to the table, rubber surface |
| Clips | 14 × 17 mm saddles | hold the first two nodes of each wire |
| Lanes | front wires at 45, 120 and 195 mm on both sides of the middle, side wires 75 mm apart | centre lines, the outer lanes sit at ±195 mm |

Each wire is one deformable rope with contact against itself, the other wires, the board, the clips and the grippers. Friction coefficients are 0.5 between wires and 0.8 on the board. Only the clips hold the wires.

The reference solves the arm kinematics offline and sends 18 `move_j` paths with 22 grasps. It lays the side wires one after another from the front. Before each one, the front wires that must pass under it are laid out straight and those that must pass over it are folded back. No front wire is folded more than once. While it folds a wire the wrist makes about half a turn, so that the loose end lies straight in the free strip next to the wire and is easy to take again. A side wire is longer than one arm can follow, so the first hand puts its end down in the middle and the other hand takes over. Both hands lay out front wires at the same time where the forearms leave room.

## Progress

The score is the sum of the marks divided by 100, taken over the last 15 samples, half a second at 30 Hz. It is 0 while a gripper touches a wire or any part of a wire moves 5 mm or more within the window.

| Component | Points | Evidence |
|---|---:|---|
| Woven | 24 | Share of the 10 places where a front wire changes between over and under from one side wire to the next in the picture and both crossings match the picture. |
| Wires | 16 | Share of the nine wires that are finished: all crossings of the wire match the picture and its loose end lies within 45 mm of its place. |
| Pattern | 60 | All nine wires are finished. |

A crossing counts when the wire on top is more than 5 mm higher than the other. Two crossings that undo each other are left out. Wires of the same family must not cross. The shape of a wire between its crossings is free.

Laying one family across the other without weaving earns nothing, because then only every second crossing of a front wire is right.

## Checks

TODO official numbers from `gib verify`. On the CPU, without rendering, the reference scored 1.0 in 135 s and 18 motions, with no wrist safety event and no contact between the arms. Its score is 0 through motion 8 except for 0.02 after motion 5, at most 0.12 through motion 13 and 0.17, 0.24 and 0.28 after motions 14 to 16. Motion 17 completes the weave and motion 18 takes the arms home.

The reference also ran with every grasp point and every drop point shifted by 2 mm in random directions. It scored 1.0 in all 24 runs, each with its own random seed, and in the two runs without a shift.

`python tasks/harness_routing/test_score.py DIR` reads `frames.jsonl` and `goals.json` of a reference run and edits copies of the last samples.

| Outcome | Score |
|---|---:|
| Finished | 1.00 |
| One loose end bunched up 60 mm short of its place | 0.38 |
| Any one of the 18 crossings with the wrong wire on top | 0.32 to 0.36 |
| Plain weave, blue and violet over and under in turn like the others | 0.35 |
| Two neighbouring crossings on one side wire reversed | 0.25 to 0.35 |
| One front wire missing | 0.28 to 0.30 |
| The last side wire missing | 0.18 |
| Only the first side wire laid | 0.02 |
| All front wires on top of all side wires, or the other way round | 0.00 |
| Every crossing reversed | 0.00 |
| A gripper still on a wire, or a wire still moving | 0.00 |
| Start | 0.00 |

The wires move by less than 0.3 mm in the first second of the initial state and then lie still. The goal is the rest shape of a physics run of the reference, 20 s after its last motion. Set up by itself and left alone for 40 s, it scores 1.0 throughout and no part of a wire moves by more than 0.5 mm in half a second.

## Limitations

- The scorer sees the centre lines of the wires. It does not measure how even or tight the weave is.
- More than half of the points need the complete pattern, because one wrong crossing leaves two wires loose in the mat.
- The clips and the board are fixed, so the wires cannot pull them off.
- The score can fall for a while, because folding a wire back opens crossings that were right.
- A wire that hangs over others can keep trembling in the simulation, by about 2 mm in half a second. The rest limit of 5 mm allows for that.
- Contacts are sampled at 30 Hz. A brief touch between samples can be missed.

## Review evidence

TODO

## Provenance

All shapes and colours are generated by `scene.py` and `layout.py`. `assets/routed.csv` is the recorded rest shape of the wires. No external meshes, textures, photographs or model-generated images are used.
