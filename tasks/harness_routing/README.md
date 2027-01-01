# Weave ten wires on a harness board

Ten loose wires lie beside a harness board, each held in a clip at one end. Six come from the front and four from the sides. The robot weaves them into one flat mat, as the breakout of a wiring harness is laced on a form board. At each of the 24 crossings the picture fixes which wire lies on top. A wire that must pass under another has to be in place first, and one that must pass over has to be out of the way, so the hands keep folding wires back and laying them out again. The last side wire crosses close to the loose ends of the front wires. Only 33 to 42 mm of each front wire lie beyond it, so a front wire that is laid short or with a curled end misses that crossing.

## Reading the pictures

- **Initial.** Every wire lies in a narrow loop behind its own clip. The middle of the board is empty.
- **Goal 1 · Close view.** The finished weave from above the front edge of the board. It shows which wire is on top at every crossing.
- **Goal 2 · Standard observation.** The same state in the full station view with both wrist feeds.

Both goals show the same state. Neither shows the order of work.

The front wires are red, orange, yellow, green, blue and violet from the left. Black and teal come from the left, brown and pink from the right. Going away from the clip, a front wire crosses black, brown, teal and pink. Only green goes over and under in turn all the way. Red and yellow pass **under, over, under, under**, orange **over, under, over, over**, blue **under, over, over, over** and violet **over, under, under, under**. The result is not a plain weave, and words would have to list all 24 crossings.

| From the front | Red | Orange | Yellow | Green | Blue | Violet |
|---|---|---|---|---|---|---|
| Pink | under | over | under | under | over | under |
| Teal | under | over | under | over | over | under |
| Brown | over | under | over | under | over | under |
| Black | under | over | under | over | under | over |

## Construction and control

| Part | Size | Notes |
|---|---|---|
| Wires, braided | 10 mm thick, 0.12 kg/m | six of 345 mm from the front, four of 555 mm from the sides, one node every 15 mm |
| Board | 530 × 510 × 6 mm with two side wings of 265 × 335 mm | fixed to the table, rubber surface |
| Clips | 14 × 17 mm saddles | hold the first two nodes of each wire |
| Lanes | front wires at 45, 120 and 195 mm on both sides of the middle, side wires 75 mm apart | centre lines, the outer lanes sit at ±195 mm |

Each wire is one deformable rope with contact against itself, the other wires, the board, the clips and the grippers. Friction coefficients are 0.5 between wires and 0.8 on the board. Only the clips hold the wires.

The reference solves the arm kinematics offline and sends 19 `move_j` paths with 24 grasps. It lays the side wires one after another from the front. Before each one, the front wires that must pass under it are laid out straight and those that must pass over it are out of the way, either still in their first loop or folded back. No front wire is folded more than once. While it folds a wire the wrist makes about half a turn, so that the loose end lies straight in the free strip next to the wire and is easy to take again. A side wire is longer than one arm can follow, so the first hand puts its end down in the middle and the other hand takes over. Both hands lay out front wires at the same time where the forearms leave room.

## Progress

The score is the sum of the marks divided by 100, taken over the last 15 samples, half a second at 30 Hz. It is 0 while a gripper touches a wire or any part of a wire moves 5 mm or more within the window.

| Component | Points | Evidence |
|---|---:|---|
| Woven | 24 | Share of the 11 places where a front wire changes between over and under from one side wire to the next in the picture and both crossings match the picture. |
| Wires | 16 | Share of the ten wires whose crossings all match the picture. |
| Pattern | 50 | All 24 crossings match the picture. |
| Ends | 10 | Share of the ten wires whose crossings all match and whose loose end lies within 45 mm of its place. |

A crossing counts when the wire on top is more than 5 mm higher than the other. Two crossings that undo each other are left out. Wires of the same family must not cross. The shape of a wire between its crossings is free.

Laying one family across the other without weaving earns nothing, because then only every second crossing at a change is right. A weave in which every wire is laid once and none is folded back earns at most 0.26, whatever the order. A loose end that is out of place costs one point as long as the crossings are right.

## Checks

`gib verify` ran the reference twice in Isaac Sim RTX on Newton 1.9.0. Both runs scored 1.0 over 149.343 s and 19 motions with identical records, no wrist safety event and no contact between the arms. The score is 0 through motion 8 except for 0.03 after motion 5, at most 0.11 through motion 14 and 0.15, 0.28 and 0.33 after motions 15 to 17. Motion 18 completes the weave and motion 19 takes the arms home.

The reference also ran with every grasp point and every drop point shifted by 2 mm in random directions. It scored 1.0 in all 31 runs, each with its own random seed, on two machines.

`python tasks/harness_routing/test_score.py DIR` reads `frames.jsonl` and `goals.json` of a reference run and edits copies of the last samples.

| Outcome | Score |
|---|---:|
| Finished | 1.00 |
| One loose end out of place, all crossings right | 0.99 |
| Three loose ends out of place, all crossings right | 0.97 |
| All ten loose ends out of place, all crossings right | 0.90 |
| Any one of the 24 crossings with the wrong wire on top | 0.40 to 0.45 |
| One front wire too short to reach the pink wire | 0.43 to 0.45 |
| Two neighbouring crossings on one side wire reversed | 0.34 to 0.42 |
| Plain weave, every wire over and under in turn | 0.32 |
| One front wire missing | 0.31 to 0.35 |
| The last side wire missing | 0.30 |
| No wire folded back, best of all orders | 0.26 |
| Only the first side wire laid | 0.03 |
| All front wires on top of all side wires, or the other way round | 0.00 |
| Every crossing reversed | 0.00 |
| A gripper still on a wire, or a wire still moving | 0.00 |
| Start | 0.00 |

The wires move by less than 0.3 mm in the first second of the initial state and then lie still. The goal is the rest shape of a physics run of the reference, 20 s after its last motion. Set up by itself and left alone for 40 s, it scores 1.0 throughout and no part of a wire moves by more than 1 mm in half a second.

## Limitations

- The scorer sees the centre lines of the wires. It does not measure how even or tight the weave is.
- Half of the points need the complete pattern, because one wrong crossing leaves two wires loose in the mat.
- A curled loose end costs little when the crossings are right. It matters through the weave itself, because a short end misses the last side wire.
- The clips and the board are fixed, so the wires cannot pull them off.
- The score can fall for a while, because folding a wire back opens crossings that were right.
- A wire that hangs over others can keep trembling in the simulation, by about 1 mm in half a second. The rest limit of 5 mm allows for that.
- Contacts are sampled at 30 Hz. A brief touch between samples can be missed.

## Review evidence

`assets/rollout-final.png` is the last full-resolution frame of the selected Opus-5.6 High x Claude Code run. It scored 0.36 at 863.3 s of the 900 s limit. The model laid black, brown and teal with all 18 of their crossings right, folding five front wires back on the way. The last side wire, pink, failed. Its end slipped from the gripper near the orange wire and never reached red. The blue wire ends short of it. Yellow and violet pass under pink and their curled ends come back under it, so they cross it twice and would pull free. Only orange and green cross pink as in the picture, which makes 20 of 24.

The model counted 22 of 24 in its closing message, because it took yellow and violet as crossed. With those two counted the score would be 0.39.

## Provenance

All shapes and colours are generated by `scene.py` and `layout.py`. `assets/routed.csv` is the recorded rest shape of the wires. No external meshes, textures, photographs or model-generated images are used.
