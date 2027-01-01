# Balance ten river stones into a counterweighted bridge

Two long slabs reach towards each other from two narrow stones and leave a gap of 28 mm. Each slab lies far off centre and falls into the gap unless a heavy stone on its outer end holds it down. A flat cream stone closes the gap and rests on both slabs, and a small red stone stands on top. The stones have no simple names and no regular faces, so the pictures say which stone goes where, which side is up, how each is turned and how far apart the two piles stand.

## Reading the pictures

- **Initial.** All ten stones lie apart on the table, each at rest on a worn flat. The grey base on the left is already in place. The two necks and the two counterweights lie on their sides.
- **Goal 1 · Close view.** The finished bridge from low at the front edge of the table. It shows both necks, their seats on the bases, the overhang of the slabs and the gap under the cream stone. The slabs hide most of the necks in the standard view.
- **Goal 2 · Standard observation.** The same arrangement in the full station view with both wrist feeds.

Both goals show the same state. Neither picture shows the order of work or that one hand has to steady each slab.

## Construction and control

| Stone | Size (mm) | Mass (g) | Stands on | Start |
|---|---|---:|---|---|
| left base, grey | 117 × 76 × 38 | 652 | table | in place |
| right base, sand | 117 × 76 × 38 | 652 | table | flat |
| left neck, brown | 53 × 41 × 45 | 193 | left base | on its side, 78° from its final attitude |
| right neck, light green | 53 × 41 × 45 | 193 | right base | on its side, 78° |
| left slab, rust | 141 × 52 × 16 | 259 | left neck | flat, on the right of the table |
| right slab, blue-green | 141 × 52 × 16 | 259 | right neck | flat, on the left of the table |
| left counterweight, dark green | 64 × 52 × 46 | 330 | outer end of the left slab | on its side, 75° |
| right counterweight, black | 64 × 52 × 46 | 330 | outer end of the right slab | on its side, 76° |
| span, cream | 106 × 37 × 22 | 175 | inner ends of both slabs | flat |
| cap, red | 44 × 30 × 23 | 53 | span | flat |

`stones.py` builds each stone as a lopsided superellipsoid worn by a few planes. The right base and neck and the left slab and counterweight are mirror images of their partners in shape, with their own colours and veins. Densities are 2.60 to 2.72 g/cm³, and 3.00 for the counterweights. The contact shape is one convex hull with at most 62 vertices, and the visible surface is that hull with its creases rounded. Each stone rests on four corners of its worn flat, so that a stone set a few millimetres off its place stays where it is put. All stones move freely, with a friction coefficient of 0.7. Nothing is glued, pinned or constrained. The bridge is 142 mm tall and 326 mm long.

The top of each neck reaches 19 mm towards the gap and 17 mm away from it. The combined centre of mass of what it carries, measured towards the gap, decides whether the slab stays:

| On one neck | Centre of mass (mm) | |
|---|---:|---|
| slab | 21.0 | tips |
| slab, counterweight | −3.5 | stays |
| slab, counterweight, half of the span | 5.8 | stays |
| slab, counterweight, half of the span and cap | 8.1 | stays |

The reference solves the arm kinematics offline and sends eleven `move_j` paths. The right hand sets the second base down at its distance from the first. Then each half is built in the same way. The hand on that side turns the neck upright onto the base. The other hand reaches over from the far side, lays the slab on the neck and keeps hold of it while the first hand turns the counterweight upright onto the outer end. Then the slab is let go. With both halves standing, the left hand lays the span across the gap and the right hand adds the cap.

## Progress

The score is the sum of the marks divided by 100.

| Joint | Points |
|---|---:|
| right base beside the left base | 5 |
| each neck on its base | 5 + 5 |
| each slab on its neck | 10 + 10 |
| each counterweight on its slab | 10 + 10 |
| span on both slabs | 27 |
| cap on the span | 18 |

A joint earns points when all of these hold over the last 15 samples, half a second at 30 Hz.

- **Bearing.** The two stones touch with at least 0.02 N in 70% of the samples, and so does every joint below them down to the table. The span has to bear on both slabs. Each base rests on its pictured underside within 5°.
- **Freestanding.** No gripper, table or other stone offers the stone, or any stone below it, a second way to pass load down. A stray stone lying on top does no harm.
- **Still.** The stone, and every stone below it, moves less than 1.5 mm and 2°.
- **Pose.** The pose relative to the stone below matches the picture. Credit is full through 8 mm and 10° and falls linearly to zero at 20 mm and 25°. The worse of the two counts. The right base is judged against the left one, and the span against the slab where it fits worse.

Equivalences: the bridge may stand anywhere on the table and face any way. The order of work and the choice of hand are free. No stone has a symmetry, so none may be turned over, turned round or exchanged. A joint is judged against its own neighbour, so one misplaced stone does not cancel correct joints elsewhere.

The initial scene scores 0 and every stone in it lies still on a flat, with its centre of mass at least 10 mm inside the edge. A slab held by a gripper earns nothing until it is released.

## Checks

`gib verify` ran the reference twice in Isaac Sim RTX on Newton 1.9.0. Both runs scored 1.0 over 90.677 s with identical records, no wrist safety event and no contact between the arms. The largest final joint errors were 3.9 mm and 2.3°. After the eleven motions the score was 0.05, 0.10, 0.10, 0.10, 0.30, 0.35, 0.35, 0.35, 0.55, 0.82 and 1. A slab earns nothing while a hand holds it. The goal layout settled by about 2 mm in the first second and stood in a rest test of 40 s.

The bridge forgives small placement errors. In a test in physics the reference put every stone down off its place by a fixed distance, each in its own random direction.

| Error of every stone | Runs that stood | Scores |
|---|---:|---|
| 2 mm | 4 of 4 | 1.0 |
| 4 mm | 7 of 7 | 0.90 to 1.0 |
| 6 mm | 6 of 7 | 0.59 to 0.91, the seventh 0.14 |

Wrong bridges, settled for 4 s in physics from an edited goal layout:

| Outcome | Score |
|---|---:|
| Both counterweights missing, everything else set where it belongs: both slabs fall | 0.15 |
| One counterweight missing: that slab falls and takes the span with it | 0.35 |
| The two slabs exchanged: both fall | 0.15 |
| One upper half turned 180° on its neck, no span | 0.45 |
| Span upside down | 0.55 |
| Both halves right, span and cap still on the table | 0.55 |
| Counterweights exchanged | 0.80 |
| Right half 30 mm too far out | 0.80 |
| Right half 45 mm too far out | 0.68 |

`python tasks/balanced_cairn/test_score.py DIR` reads `frames.jsonl` and `goals.json` of a reference run and edits copies of the last samples. A bridge moved 80 mm and turned 57° keeps 1.0. A gripper left on one slab, a prop under it, contact with the table or a missing load from slab to neck give 0.35, because the span and the cap depend on that slab. A cap that is upside down, turned 180° or still sliding gives 0.82.

## Limitations

- A counterweight that is turned or exchanged can hold its slab as well as the right one and costs only its own joint.
- The span still reaches when the halves stand up to 45 mm too far apart. That costs the base joint and part or all of the span joint.
- Contacts are sampled at 30 Hz. A brief touch between samples can be missed.
- Every stone is a single convex body, so the pits and hollows of real stones are absent.

## Review evidence

`assets/rollout-final.png` is the last full-resolution frame of the selected Opus-5.6 High x Claude Code run. It scored 0.05 at 855.2 s of the 900 s limit. The model set the right base in its place. It put both necks on their bases in the wrong attitude, 77° and 175° from the picture. Each slab tipped off at least once, because the model let go of it before the counterweight was down. Later both slabs balanced alone for a while, moved outward, but the counterweights slid off when they were released.

An earlier run of the same model on the same layout also scored 0.05. In that run two misplaced stones kept creeping in the simulation. The contact corners of the stones were changed after it.

## Provenance

All shapes, veins and grain are generated locally from fixed seeds by `stones.py` and `scene.py`. No external meshes, textures, photographs or model-generated images are used.
