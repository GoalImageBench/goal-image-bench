# Route and interlock a cable on a harness board

A loose cable is clipped to a board at its middle, with both halves lying in rows. The robot routes them round three pegs as an electrician lays out a wiring harness. The two ends finish by hooking round each other at the top peg. There one half lies over the other on the right side and under it on the left side, so the order of the moves matters.

## Reading the pictures

- **Initial.** The cable lies flat on the board in two sets of rows, left and right of the clip. The three pegs are free.
- **Goal 1 · Close view.** The finished route from above the front edge of the board. It shows which strand is on top at each of the three crossings and on which side of each peg the cable passes.
- **Goal 2 · Standard observation.** The same state in the full station view with both wrist feeds.

Both goals show the same state. Neither shows the order of work.

The finished route, followed from the clip:

- **Right half.** Once round the right peg, over itself, along the back of the top peg, down its left side and **over** the left half.
- **Left half.** Round the outside of the left peg, along the front of the top peg and **over** the right half.

## Construction and control

| Part | Size | Notes |
|---|---|---|
| Cable, braided | 10 mm thick, 1.325 m long, 161 g | 587.5 mm to the left of the clip, 737.5 mm to the right. 107 nodes, 12.5 mm apart. |
| Board | 480 × 330 × 6 mm | fixed to the table |
| Pegs | 28 mm across, 45 mm high | fixed at the left, right and top of the board |
| Clip | 22 × 22 mm saddle | holds three nodes at the middle of the cable |

The cable is one deformable rope with contact against itself, the board, the pegs and the grippers. Friction coefficients are 0.5 for the cable, 0.4 for the board and 0.25 for the pegs. Nothing but the clip holds it in place.

The reference solves the arm kinematics offline and sends six `move_j` paths. The right hand takes the right end round its peg and behind the top peg, and lays it down. The left hand takes the left end round its peg, in front of the top peg and over the right half. The right hand then picks its end up again and brings it down over the left half. That end cannot be finished in one go, because the strand it has to cross is not there yet.

## Progress

The score is the sum of the marks divided by 100, taken over the last 15 samples, half a second at 30 Hz. It is 0 while a gripper touches the cable or any part of the cable moves 3 mm or more within the window.

| Component | Points | Evidence |
|---|---:|---|
| Left half at the left peg | 6 | The angle that the half sweeps round the peg, seen from above, is within 60° of the picture. |
| Left half at the top peg | 6 | As above, and the left peg is right. |
| Right half at the right peg | 9 | As above. |
| Right half at the top peg | 9 | As above, and the right peg is right. |
| Turn | 10 | The right half crosses over itself in a full turn round the right peg. |
| Right crossing | 10 | The left half lies over the right half. |
| Left crossing | 10 | The right half lies over the left half. |
| Interlock | 30 | All crossings match the picture, with none missing or added, and both halves pass all pegs correctly. |
| Ends | 10 | Interlock holds and both ends lie within 45 mm of their places in the picture. |

A crossing is identified by the closed loop that the cable makes there and by the pegs inside that loop. The strand on top must be more than 5 mm higher than the other. Slack curls that enclose no peg do not count, and neither do two crossings that undo each other. The shape of the cable between the pegs is therefore free.

## Checks

`gib verify` ran the reference twice in Isaac Sim RTX on Newton 1.9.0. Both runs scored 1.0 over 40.577 s with identical records and no wrist safety event. After the six motions the score was 0, 0, 0.28, 0, 0.50 and 1.00. The fourth is 0 because the left hand still holds its end.

`python tasks/harness_routing/test_score.py DIR` reads `frames.jsonl` and `goals.json` of a reference run and edits copies of the last samples.

| Outcome | Score |
|---|---:|
| Finished | 1.00 |
| Any one of the three crossings with the wrong strand on top | 0.50 |
| All three crossings reversed, as in the mirrored order | 0.30 |
| Only the right half routed | 0.28 |
| Only the left half routed | 0.12 |
| Both halves pulled straight | 0.00 |
| A gripper still on the cable, or the cable still moving | 0.00 |
| Start | 0.00 |

The initial cable moves by less than 0.3 mm in the first second and then lies still. The goal is the rest shape of a physics run of the reference. Set up on its own it relaxes by 0.2 mm in 10 s and keeps its score.

## Limitations

- The scorer sees the centre line of the cable. It does not measure how tight the cable lies against the pegs.
- The pegs and the board are fixed, so the cable cannot pull them over.
- Contacts are sampled at 30 Hz. A brief touch between samples can be missed.

## Review evidence

`assets/rollout-final.png` is the last frame of the selected Opus-5.6 High x Claude Code run, which scored 1.0. It is for reviewers only. The scene, reference, scorer and model never read it.

## Provenance

All shapes and colours are generated by `scene.py` and `layout.py`. `assets/routed.csv` is the recorded rest shape of the cable. No external meshes, textures, photographs or model-generated images are used.
