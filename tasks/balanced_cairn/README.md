# Balance six river stones into a counterweighted cairn

Stack six river stones into a freestanding cairn 164 mm tall. The long slab sits far off centre on a narrow stone and cannot stay there by itself. A heavy dark stone on its short end holds it down, and only then can the far end carry its own stone. The stones have no simple names and no regular faces, so the pictures say which stone goes where, which side is up and how each is turned.

## Reading the pictures

- **Initial.** All six stones lie apart on the table, each at rest on a worn flat. The grey base is already in place. The brown neck and the dark counterweight lie on their sides.
- **Goal 1 · Close view.** The finished cairn from low at the front edge of the table. It shows the neck, its seat on the base, the overhang of the slab and the veins that fix each heading. The slab hides most of the neck in the standard view.
- **Goal 2 · Standard observation.** The same arrangement in the full station view with both wrist feeds.

Both goals show the same state. Neither picture shows the order of work or that one hand has to steady the slab.

## Construction and control

| Stone | Size (mm) | Mass (g) | Stands on | Start |
|---|---|---:|---|---|
| base, grey | 115 × 76 × 38 | 651 | table | in place |
| neck, brown | 53 × 42 × 45 | 193 | base | on its side, 78° from its final attitude |
| slab, blue-green | 141 × 53 × 16 | 258 | neck | flat |
| weight, dark basalt | 64 × 52 × 46 | 329 | short end of the slab | on its side, 76° from its final attitude |
| far, cream | 50 × 36 × 26 | 79 | long end of the slab | flat |
| cap, red | 45 × 30 × 24 | 53 | weight | flat |

`stones.py` builds each stone as a lopsided superellipsoid worn by a few planes. Densities are 2.60 to 2.72 g/cm³, and 3.00 for the basalt. The contact shape is one convex hull with at most 62 vertices. The visible surface is that hull with its creases rounded, and it lies at most 1.8 mm inside. All stones move freely, with a friction coefficient of 0.7. Nothing is glued, pinned or constrained.

The top of the neck reaches 16 mm to either side of its axis along the slab. The combined centre of mass of what it carries, measured towards the long end, decides whether the slab stays:

| On the neck | Centre of mass (mm) | |
|---|---:|---|
| slab | 21.0 | tips |
| slab, far | 31.5 | tips |
| slab, weight | −3.5 | stays |
| slab, weight, far | 4.7 | stays |
| all four | 2.7 | stays |

The reference solves the arm kinematics offline and sends five `move_j` paths. The left hand turns the neck upright onto the base. It then lays the slab on the neck and keeps hold of it while the right hand turns the counterweight upright onto the short end. The left hand lets go and sets the far stone. The right hand adds the cap. Each grasp closes on two worn side flats, 28 to 50 mm apart. Joint targets include the sag caused by the payload.

## Progress

The score is the sum of the marks divided by 100.

| Joint | Points |
|---|---:|
| neck on base | 15 |
| slab on neck | 25 |
| weight on slab | 20 |
| far on slab | 20 |
| cap on weight | 20 |

A joint earns points when all of these hold over the last 15 samples, half a second at 30 Hz.

- **Bearing.** The two stones touch with at least 0.02 N in 70% of the samples, and so does every joint below them down to the table. The base rests on its pictured underside within 5°.
- **Freestanding.** No gripper, table or other stone offers the stone, or any stone below it, a second way to pass load down. A stray stone lying on top does no harm.
- **Still.** The stone, and every stone below it, moves less than 1.5 mm and 2°.
- **Pose.** The pose relative to the stone below matches the picture. Credit is full through 8 mm and 10° and falls linearly to zero at 20 mm and 25°. The worse of the two counts.

Equivalences: the cairn may stand anywhere on the table and face any way. The order of work and the choice of hand are free. No stone has a symmetry, so none may be turned over, turned round or exchanged. A joint is judged against its own neighbour, so one misplaced stone does not cancel correct joints elsewhere.

The initial scene scores 0 and every stone in it lies still on a flat, with its centre of mass at least 11 mm inside the edge. A slab held by a gripper earns nothing until it is released.

## Checks

`gib verify` ran the reference twice in Isaac Sim RTX on Newton 1.9.0. Both runs scored 1.0 over 47.310 s with identical records and no wrist safety event. The largest final joint errors were 1.0 mm and 1.2°. After the five motions the score was 0.15, 0.15, 0.15, 0.80 and 1.00. The goal layout settled by less than 1 mm per joint and stood still.

The cairn forgives small placement errors. In a test in physics the reference put every stone down off its place by a fixed distance, each in its own random direction.

| Error of every stone | Runs that stood | Scores |
|---|---:|---|
| 2 mm | 4 of 4 | 1.0 |
| 4 mm | 4 of 4 | 0.99 to 1.0 |
| 6 mm | 3 of 4 | 0.73 to 0.93, the fourth 0.15 |

Wrong stacks, settled for 3 s in physics from an edited goal layout:

| Outcome | Score |
|---|---:|
| No counterweight: the slab and far stone fall | 0.15 |
| Slab upside down, the stones above set where they belong on the correct side: they fall | 0.15 |
| Counterweight upside down | 0.60 |
| Counterweight and cap turned 180° | 0.60 |
| Far stone and cap exchanged | 0.60 |
| Everything above the neck turned 180° | 0.75 |
| Far stone 30 mm too far in | 0.80 |

A separate robot run released the slab before the counterweight was down. The slab fell and the run scored 0.15.

`python tasks/balanced_cairn/test_score.py DIR` reads `frames.jsonl` and `goals.json` of a reference run and edits copies of the last samples. A cairn moved 80 mm and turned 57° keeps 1.0. A gripper left on the slab, a prop under it, contact with the table or a missing load from slab to neck give 0.15. A cap that is upside down, turned 180° or still sliding gives 0.80.

## Limitations

- A cairn whose upper part faces the wrong way on the neck stands as well as the right one and loses only the slab joint, so it scores 0.75.
- A wrongly turned counterweight also costs the cap its points, because the cap is judged against the stone below it.
- Contacts are sampled at 30 Hz. A brief touch between samples can be missed.
- Every stone is a single convex body, so the pits and hollows of real stones are absent.

## Provenance

All shapes, veins and grain are generated locally from fixed seeds by `stones.py` and `scene.py`. No external meshes, textures, photographs or model-generated images are used.
