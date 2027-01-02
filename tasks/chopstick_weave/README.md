# Weave chopsticks in three storeys to carry a bowl and a cup

Twelve chopsticks lock into each other in three storeys. Four lie on upturned cups and form a wide square. Four more stand on its sides and close a smaller square above it, turning the other way round. The last four stand on the sides of that one and close a small ring above the gap, turning like the first. The small ring carries a bowl, the bowl carries two more chopsticks, and those carry a small cup. Every chopstick of the three rings rests on its seat at one end and on the next chopstick at the other. In the middle and the top storey none reaches a second seat. In the lowest one the inner end passes 8 mm above the next cup, so a chopstick without its neighbour comes to lie on two cups, which does not count.

## Reading the pictures

- **Initial.** Four cups stand mouth down in a loose cluster. Twelve lacquered chopsticks, two ivory ones, a bowl and a small blue cup lie or stand around them.
- **Goal 1 (intermediate) · Woven.** All three closed rings from above, before anything stands on them. In the lowest, red lies over green, green over black, black over blue and blue over red, with each gold-banded end on its cup. In the middle, orange lies over lime, lime over turquoise, turquoise over pink and pink over orange. Orange rests on red, pink on green, turquoise on black and lime on blue. At the top, white lies over violet, violet over yellow, yellow over grey and grey over white. White rests on orange, violet on pink, yellow on turquoise and grey on lime. The gold-banded ends are always outside. The bowl hides crossings later.
- **Goal 2 · Served.** The finished arrangement in the full standard station view. The bowl stands on the top ring alone, the ivory chopsticks lie side by side across its rim, and the small cup stands on both of them.

The images fix how far apart the cups stand, which chopstick belongs to which storey, which one follows which round each ring, which chopstick carries which one of the next storey, on which side of the centre each one passes and which lies on top at each of the twenty crossings. "Weave three rings of four chopsticks, one on the other" also describes the mirror image, rings that all turn the same way, and every other order of colours. The order of work is not shown.

## Construction and control

| Part | Size (mm) | Mass (g) |
|---|---|---:|
| Chopstick, square wood, fourteen pieces | 230 × 8 × 8 | 11 |
| Cup, stoneware, upside down, four pieces | 60 high, 46 wide at the top, 66 at the rim | 180 |
| Bowl, stoneware | 36 high, 80 wide, foot 72 wide | 120 |
| Small cup, stoneware | 40 high, 50 wide | 60 |

In the goal the cups stand 146 mm from the centre. The chopsticks pass 100 mm beside the centre in the lowest storey, 75 mm in the middle and 22 mm at the top. All parts move freely with a friction coefficient of 0.6. Nothing is glued, notched or constrained. The goal poses are poses at rest, recorded from the reference run.

There are 20 parts to move, and no ring can be built by laying one chopstick after the other. The last one has to go over one neighbour and under the other. A chopstick of the middle storey ends 6 mm short of the opposite side of the lowest square and one of the top storey 19 mm short of the opposite side of the middle one, so neither can simply be laid across. The reference first sets out the four cups. In each storey one arm then puts a chopstick on its seat and holds its inner end up, by 8° or 10°. The other arm lays two more round the ring, each on the one before it, and brings the last one in sideways, over its neighbour and under the raised one. Only then is the first chopstick lowered onto the last, which closes the ring. The left arm holds in the lowest and the top storey and the right arm in the middle one. The bowl, the ivory chopsticks and the small cup follow. The 19 `move_j` paths come from offline inverse kinematics.

## Progress

The score is the sum of the marks divided by 100, taken over the final 15 samples, half a second at 30 Hz.

| Component | Points | Evidence |
|---|---:|---|
| Ends | 3 | A quarter for each chopstick of the lowest storey whose banded end rests on an upright cup of its own, within 35 mm of the axis. The chopstick touches neither the table nor another cup. |
| Lowest crossings | 3 | A quarter for each crossing with the right chopstick on top and bearing on the lower one. The upper one is on its cup. |
| Lowest ring | 7 | All four of these crossings hold together. |
| Middle crossings | 3 | On a closed lowest ring, a quarter for each chopstick of the middle storey that rests on its own one below and on the next one of its storey, on the right side of both, and touches neither a second one below nor the opposite one of its storey, no cup and not the table. |
| Middle ring | 14 | All four chopsticks of the middle storey hold together. |
| Top crossings | 4 | The same for the top storey, on a closed middle ring. |
| Top ring | 26 | All four chopsticks of the top storey hold together. |
| Bowl | 15 | On a closed top ring, the bowl is upright within 15°, rests on at least two of its chopsticks and touches neither a lower storey nor a cup or the table. |
| Pair | 10 | On that bowl, a third for each ivory chopstick that rests on it level within 15° and touches no cup, ring or table, and a third when the two lie parallel within 20°. |
| Small cup | 15 | On that pair, the small cup is upright within 15° and rests on both ivory chopsticks and nothing else. |

Single chopsticks earn little, because each of them can be propped up without the ring. Every storey counts only while the ring below it is closed.

Two chopsticks cross when their axes meet in plan or miss each other by no more than 8 mm, the width of a chopstick. So a tip that only just lies on its neighbour counts. A contact counts when it carries at least 0.01 N in 70% of the samples. A part earns nothing while a gripper touches it or while it moves more than 1.5 mm or about 2° in the window.

A part that has fallen costs its own stage and the later ones, not the stages that still stand. A small cup that has toppled onto the rings, or an ivory chopstick that leans on them, leaves the marks of the rings as they are. The exception is a prop. A part of a later stage that stands on the table or on a cup, or that a gripper touches, and pushes a chopstick or the bowl up from below with more force than its neighbour or support in the assembly, takes the mark of what it holds.

A chopstick of the top storey passes 4 mm above one of the lowest storey on its way out. The pictures cannot show whether the two touch, so a contact there costs nothing.

Equivalences: the assembly may stand anywhere on the table and face any way, because every test uses the parts themselves. The four cups are interchangeable, and so are the two ivory chopsticks. The bowl and the small cup may be turned about their axes. The ivory chopsticks may cross the bowl in any direction. The order of work and the choice of hand are free. The twelve colours are not interchangeable.

## Checks

`gib verify` ran the reference twice in Isaac Sim RTX on Newton 1.9.0. Both runs scored 1.0 over 166.377 s and 19 motions with identical records, no wrist safety event and no contact between the arms.

In CPU rehearsals of the same physics the reference scored 1.0. Its last motion ended after 164.8 s, without a wrist safety event or a contact between the arms. The score after the 19 motions was 0, 0, 0, 0.01, 0.02, 0.04, 0.13, 0.13, 0.13, 0.14, 0.15, 0.30, 0.30, 0.30, 0.31, 0.32, 0.60, 0.85 and 1. Both goal layouts were also started in physics by themselves. They stood for 40 s with at most 0.15 mm of drift, and the final one scored 1.0. The start layout did not move in 40 s after it had settled by 0.26 mm.

The reference was also run with the drop point of every part shifted in a random horizontal direction, followed by 40 s of rest. It scored 1.0 in all 32 runs: 14 with 2 mm, 4 with 3 mm, 12 with 4 mm and 2 with 5 mm. Over the last 20 s no part moved faster than 0.013 mm/s on average. The two runs with the most creep at 2 mm and at 4 mm were given 300 s of rest. A top chopstick moved 2.5 mm and 2.9 mm in that time. The creep did not stop, and both still scored 1.0.

One chopstick at a time was taken out of the woven goal. In the middle and the top storey the one that had lain on it reached the table within 5 s in all eight cases. In the lowest storey it came to lie on the next cup, and the middle chopstick above the gap reached the table, in all four cases.

Single parts were also dropped beside their places from the finished state, each in one to three ways, and left for 10 s. In 51 of 52 runs the score matched the storeys and parts that were still in place, to within 0.04. In the other one a top chopstick was put down 31 mm to the side and 40 mm further in. It still lay over and under the right neighbours, everything stood, and the score was 1.0. In 24 more runs the small cup fell on its side onto the rings. It stayed there in six of them and rolled to the table in the others. The score was 0.85 every time.

`python tasks/chopstick_weave/test_score.py REFERENCE_DIR` edits copies of the last samples of a reference run. The places and contacts of the fallen parts come from the simulations above.

| Outcome | Score |
|---|---:|
| Reference, the whole assembly moved 50 mm and turned 57°, two cups or the ivory chopsticks exchanged | 1.00 |
| Any one chopstick pulled out by 19 mm (lowest storey), 17 mm (middle) or 32 mm (top), with its tip only just on the next one | 1.00 |
| Small cup missing, still held, standing in the bowl, or toppled onto the rings, at rest or rolling | 0.85 |
| Ivory chopsticks crossed at 40° | 0.82 |
| One ivory chopstick and the small cup missing, or the ivory chopstick leaning on the rings | 0.78 |
| Three storeys and bowl only | 0.75 |
| Bowl missing, held, upside down, tipped off the centre or partly on the middle storey | 0.60 |
| Any one of the four top crossings reversed or one without load, a top chopstick also on the table, a cup or a second one below, or held up by a prop | 0.33 |
| One top chopstick missing, held, reversed or fallen onto the storeys below | 0.32–0.33 |
| Two storeys only, top storey turning the same way as the middle one, turned by a quarter or with two colours exchanged | 0.30 |
| The same faults in the middle storey, or a top chopstick under its lower one | 0.13–0.15 |
| Lowest storey only | 0.13 |
| Any one of the four lowest crossings reversed or one without load, a middle chopstick under its lower one | 0.05 |
| One lowest chopstick missing, held, reversed, pulled out by 29 mm, on the table, on two cups or held up by a prop, or its cup held | 0.04–0.05 |
| Mirror image of the whole assembly, two lowest colours exchanged | 0.03 |
| Everything still moving, or start | 0.00 |

## Limitations

- Distances are not graded. A chopstick that has shifted but still carries and is carried by the right ones counts.
- Contacts are sampled at 30 Hz. A brief touch between samples can be missed.
- A correct crossing whose upper chopstick is not on its seat earns no partial mark.
- The collision shape of the small cup is closed at the top, because nothing goes into it.
- Lacquered chopsticks can be more slippery than the friction used here.

## Review evidence

`assets/rollout-final.png` is the last full-resolution frame of the selected Opus-5.6 High x Claude Code run. It scored 0.03 at 828.0 s of the 900 s limit. The model set out the cups and had the four lowest chopsticks on them at 578 s, with three of their four crossings right. The inner end of red lay on the front cup beside green, not over it, so this square never closed. The model took it as closed and went on.

The middle storey did not close either. At 697 s, while the model slid pink in, green dropped off the front cup, and pink ended up on the table. In the top storey violet struck yellow at 766 s. Yellow, violet and grey each came to rest with one end on the table. The bowl, the ivory chopsticks and the small cup stayed where they were.

At the end only black and blue lie on their own cups and over the right neighbour. In its closing message the model says that the task is not finished.

## Provenance

All shapes, glazes and colours are generated by `scene.py` from fixed seeds. No external meshes, textures, photographs or model-generated images are used.
