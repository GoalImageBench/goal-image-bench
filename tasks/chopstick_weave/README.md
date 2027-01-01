# Weave chopsticks in two storeys to carry a bowl and a cup

Eight chopsticks lock into each other in two storeys. Four lie on upturned cups and form a wide square. Four more stand on the middle of its sides and close a small ring above the gap, turning the other way round. That ring carries a bowl, the bowl carries two more chopsticks, and those carry a small cup. Every chopstick of the two rings rests on its seat at one end and on the next chopstick at the other. None reaches a second seat. Take one away and the chopstick that lay on it drops to the table, while the rest of its ring sags after it.

## Reading the pictures

- **Initial.** Four cups stand mouth down in a loose cluster. Eight lacquered chopsticks, two ivory ones, a bowl and a small blue cup lie or stand around them.
- **Goal 1 (intermediate) · Woven.** Both closed rings from the front and above, before anything stands on them. Below, red lies over green, green over black, black over blue and blue over red, with each gold-banded end on its cup. Above, orange lies over lime, lime over turquoise, turquoise over pink and pink over orange. Orange rests on red, pink on green, turquoise on black and lime on blue, with the gold-banded ends outside. The bowl hides crossings later.
- **Goal 2 · Served.** The finished arrangement in the full standard station view. The bowl stands on the upper ring alone, the ivory chopsticks lie side by side across its rim, and the small cup stands on both of them.

The images fix how far apart the cups stand, which chopstick belongs to which storey, which one follows which round each ring, which lower chopstick carries which upper one, on which side of the centre each one passes and which lies on top at each of the twelve crossings. "Weave two rings of four chopsticks, one on the other" also describes the mirror image, two rings that turn the same way, and every other order of colours. The order of work is not shown.

## Construction and control

| Part | Size (mm) | Mass (g) |
|---|---|---:|
| Chopstick, square wood, ten pieces | 225 × 8 × 8 | 11 |
| Cup, stoneware, upside down, four pieces | 60 high, 46 wide at the top, 66 at the rim | 180 |
| Bowl, stoneware | 36 high, 80 wide, foot 72 wide | 120 |
| Small cup, stoneware | 40 high, 50 wide | 60 |

In the goal the cups stand 143 mm from the centre. Each lower chopstick passes 80 mm beside the centre and each upper one 20 mm. All parts move freely with a friction coefficient of 0.6. Nothing is glued, notched or constrained. The goal poses are poses at rest, recorded from the reference run.

There are 16 parts to move, and neither ring can be built by laying one chopstick after the other. The last one has to go over one neighbour and under the other. An upper chopstick ends 30 mm short of the opposite side of the square, so it cannot be laid across it either. The reference first sets out the four cups. In each storey the left arm then puts one chopstick on its seat and holds its inner end up, by 8° below and 11.5° above. The right arm lays two others round the ring, each on the one before it, and brings the last one in sideways, over its neighbour and under the raised one. Only then does the left arm lower the first chopstick onto the last, which closes the ring. The bowl, the ivory chopsticks and the small cup follow. The 14 `move_j` paths come from offline inverse kinematics.

## Progress

The score is the sum of the marks divided by 100, taken over the final 15 samples, half a second at 30 Hz.

| Component | Points | Evidence |
|---|---:|---|
| Ends | 4 | One point per lower chopstick whose banded end rests on an upright cup of its own, within 35 mm of the axis. The chopstick is off the table. |
| Lower crossings | 4 | One point per crossing with the right chopstick on top and bearing on the lower one. The upper one is on its cup. |
| Lower ring | 10 | All four lower crossings hold together. |
| Upper crossings | 4 | On a closed lower ring, one point per upper chopstick that rests on its own lower one and on the next upper one, on the right side of both, and touches no other lower chopstick, cup, ivory chopstick or table. |
| Upper ring | 28 | All four upper chopsticks hold together. |
| Bowl | 20 | On a closed upper ring, the bowl is upright within 15°, rests on at least two of its chopsticks and touches neither the lower storey nor a cup or the table. |
| Pair | 15 | On that bowl, a third for each ivory chopstick that rests on it level within 15° and touches no cup, ring or table, and a third when the two lie parallel within 20°. |
| Small cup | 15 | On that pair, the small cup is upright within 15° and rests on both ivory chopsticks and nothing else. |

Single chopsticks earn little, because each of them can be propped up without the ring. Everything above the lower ring counts only while that ring is closed.

Two chopsticks cross when their axes meet in plan or miss each other by no more than 8 mm, the width of a chopstick. So a tip that only just lies on its neighbour counts. A contact counts when it carries at least 0.01 N in 70% of the samples. A part earns nothing while a gripper touches it or while it moves more than 1.5 mm or about 2° in the window.

Equivalences: the assembly may stand anywhere on the table and face any way, because every test uses the parts themselves. The four cups are interchangeable, and so are the two ivory chopsticks. The bowl and the small cup may be turned about their axes. The ivory chopsticks may cross the bowl in any direction. The order of work and the choice of hand are free. The eight colours are not interchangeable.

## Checks

`gib verify` ran the reference twice in Isaac Sim RTX on Newton 1.9.0. Both runs scored 1.0 over 118.443 s and 14 motions with identical records, no wrist safety event and no contact between the arms.

In CPU rehearsals of the same physics the reference scored 1.0. Its last motion ended after 117.0 s, without a wrist safety event or a contact between the arms. The score after the 14 motions was 0, 0, 0, 0.01, 0.03, 0.05, 0.18, 0.18, 0.18, 0.19, 0.20, 0.50, 0.85 and 1. Both goal layouts were also started in physics by themselves. They stood for 40 s with less than 0.02 mm of drift, and the final one scored 1.0. The start layout did not move in 40 s after it had settled by 0.26 mm.

The reference was also run with the drop point of every part shifted in a random horizontal direction, followed by 40 s of rest. It scored 1.0 in 20 of 20 runs with 2 mm and in 12 of 12 runs with 4 mm. Over the last 20 s no part moved faster than 0.008 mm/s on average. In the worst run, one with 4 mm, a longer record shows an upper chopstick creeping at up to 0.016 mm/s. It moved 1.4 mm in two minutes. Continued from its last pose, the assembly stopped creeping after another 25 s and still scored 1.0 after 500 s.

With one chopstick taken out of the woven goal, the one that had lain on it dropped to the table within 5 s, in either storey.

`python tasks/chopstick_weave/test_score.py REFERENCE_DIR` edits copies of the last samples of a reference run.

| Outcome | Score |
|---|---:|
| Reference, the whole assembly moved 50 mm and turned 57°, two cups or the ivory chopsticks exchanged | 1.00 |
| One lower chopstick pulled out by 20 mm, with its tip only just on the next one | 1.00 |
| Small cup missing, still held or standing in the bowl | 0.85 |
| Ivory chopsticks crossed at 40° | 0.80 |
| One ivory chopstick and the small cup missing | 0.75 |
| Both storeys and bowl only | 0.70 |
| Bowl missing, held, upside down or partly on the lower storey | 0.50 |
| Any one of the four upper crossings reversed or one without load, an upper chopstick also on the table, a cup or a second lower one | 0.21 |
| One upper chopstick missing, held or reversed | 0.20 |
| Lower storey only, upper storey turning the same way as the lower one, turned by a quarter or with two colours exchanged | 0.18 |
| Any one of the four lower crossings reversed or one without load, an upper chopstick under its lower one | 0.07 |
| One lower chopstick missing, held, reversed, pulled out by 30 mm or on the table, or its cup held | 0.05–0.06 |
| Two lower colours exchanged, or one of each storey | 0.04–0.05 |
| Mirror image of the whole assembly | 0.04 |
| Everything still moving, or start | 0.00 |

## Limitations

- Contacts are sampled at 30 Hz. A brief touch between samples can be missed.
- A correct crossing whose upper chopstick is not on its seat earns no partial mark.
- The collision shape of the small cup is closed at the top, because nothing goes into it.
- Lacquered chopsticks can be more slippery than the friction used here.

## Review evidence

TODO (selected model run)

## Provenance

All shapes, glazes and colours are generated by `scene.py` from fixed seeds. No external meshes, textures, photographs or model-generated images are used.
