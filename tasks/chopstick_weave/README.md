# Weave five chopsticks between five cups to carry a bowl and a cup

Five chopsticks lock into each other between five upturned cups. The closed ring carries a bowl over the gap, the bowl carries two more chopsticks, and those carry a small cup. Each chopstick of the ring rests on its own cup at one end and on the next chopstick at the other. None reaches a second cup, so every one falls unless the other four are in place. The ring closes in one handedness only, and the pictures give it.

## Reading the pictures

- **Initial.** Five cups stand mouth down in a loose cluster. Five lacquered chopsticks, two ivory ones, a bowl and a small blue cup lie or stand around them.
- **Goal 1 (intermediate) · Woven.** The closed ring from the front and above, before anything stands on it. Red lies over green, green over black, black over turquoise, turquoise over blue and blue over red. Each gold-banded end is on its cup. The bowl hides crossings later.
- **Goal 2 · Served.** The finished arrangement in the full standard station view. The bowl stands on the ring alone, the ivory chopsticks lie side by side across its rim, and the small cup stands on both of them.

The images fix how far apart the cups stand, which chopstick follows which round the ring, which end is outside, on which side of the centre each one passes and which lies on top at each crossing. "Weave five chopsticks into a star" also describes the mirror image and every other order of colours. The order of work is not shown.

## Construction and control

| Part | Size (mm) | Mass (g) |
|---|---|---:|
| Chopstick, square wood, seven pieces | 225 × 8 × 8 | 11 |
| Cup, stoneware, upside down, five pieces | 60 high, 46 wide at the top, 66 at the rim | 180 |
| Bowl, stoneware | 36 high, 80 wide, foot 72 wide | 120 |
| Small cup, stoneware | 40 high, 50 wide | 60 |

In the goal the cups stand 166 mm from the centre, and each chopstick passes 27 mm beside it. All parts move freely with a friction coefficient of 0.6. Nothing is glued, notched or constrained. The goal poses are poses at rest, recorded from the reference run.

There are 14 parts to move, and the ring cannot be built by laying one chopstick after the other. The last one has to go over one neighbour and under the other. The reference first sets out the five cups. The left arm then puts red on its cup and holds its inner end up by 9°. The right arm lays blue on red, turquoise on blue and black on turquoise, each at its own angle. It slides green along its own axis over black and under red. Only then does the left arm lower red onto green, which closes the ring. The bowl, the ivory chopsticks and the small cup follow. The ten `move_j` paths come from offline inverse kinematics.

## Progress

The score is the sum of the marks divided by 100, taken over the final 15 samples, half a second at 30 Hz.

| Component | Points | Evidence |
|---|---:|---|
| Ends | 5 | One point per chopstick of the ring whose banded end rests on an upright cup of its own, within 35 mm of the axis. The chopstick is off the table. |
| Crossings | 10 | Two points per crossing with the right chopstick on top and bearing on the lower one. The upper one is on its cup. |
| Closed | 20 | All five crossings hold together. |
| Bowl | 25 | On a closed ring, the bowl is upright within 15°, rests on at least two chopsticks of the ring and touches neither a cup nor the table. |
| Pair | 20 | On that bowl, a third for each ivory chopstick that rests on it level within 15° and touches no cup, ring or table, and a third when the two lie parallel within 20°. |
| Small cup | 20 | On that pair, the small cup is upright within 15° and rests on both ivory chopsticks and nothing else. |

Single chopsticks earn little, because each of them can be propped up without the ring. The tiers count only while the ring under them is closed.

A contact counts when it carries at least 0.01 N in 70% of the samples. A part earns nothing while a gripper touches it or while it moves more than 1.5 mm or about 2° in the window.

Equivalences: the assembly may stand anywhere on the table and face any way, because every test uses the parts themselves. The five cups are interchangeable, and so are the two ivory chopsticks. The bowl and the small cup may be turned about their axes. The ivory chopsticks may cross the bowl in any direction. The order of work and the choice of hand are free. The five colours are not interchangeable.

## Checks

`gib verify` ran the reference twice in Isaac Sim RTX on Newton 1.9.0. Both runs scored 1.0 over 94.143 s with identical records, no wrist safety event and no contact between the arms. The score after the ten motions was 0, 0, 0, 0.01, 0.04, 0.07, 0.10, 0.35, 0.80 and 1. Both goal layouts were also started in physics by themselves. They stood for 20 s with less than 0.02 mm of drift, and the final one scored 1.0.

The reference was also run with the drop point of every part shifted in a random horizontal direction. It scored 1.0 in 8 of 8 runs with 2 mm and in 8 of 8 runs with 4 mm.

`python tasks/chopstick_weave/test_score.py REFERENCE_DIR` edits copies of the last samples of a reference run.

| Outcome | Score |
|---|---:|
| Reference, the whole assembly moved 50 mm and turned 57°, or equal parts exchanged | 1.00 |
| Small cup missing, still held or standing in the bowl | 0.80 |
| Ivory chopsticks crossed at 40° | 0.73 |
| One ivory chopstick missing | 0.67 |
| Ring and bowl only | 0.60 |
| Bowl missing, held, upside down or partly on a cup | 0.35 |
| Any one of the five crossings reversed, or one without load | 0.13 |
| One chopstick or cup of the ring missing, held, reversed or on the table | 0.10–0.12 |
| Two colours exchanged | 0.07–0.09 |
| Mirror image of the whole assembly | 0.05 |
| Everything still moving, or start | 0.00 |

## Limitations

- Contacts are sampled at 30 Hz. A brief touch between samples can be missed.
- A correct crossing whose upper chopstick is not on its cup earns no partial mark.
- The collision shape of the small cup is closed at the top, because nothing goes into it.
- Lacquered chopsticks can be more slippery than the friction used here.

## Review evidence

`assets/rollout-final.png` is the last full-resolution frame of the selected Opus-5.6 High x Claude Code run. It scored 1.0 at 630.8 s of the 900 s limit. The ring closed at 445 s and the small cup was released at 622 s.

An earlier run of the same model on the same task ended with 0.35 at 880.9 s. Its offline scripts went over the budget of the evaluator, so that run is not valid. A smaller version with three chopsticks and a bowl came first. The same model solved it with 1.0 in 416 s.

## Provenance

All shapes, glazes and colours are generated by `scene.py` from fixed seeds. No external meshes, textures, photographs or model-generated images are used.
