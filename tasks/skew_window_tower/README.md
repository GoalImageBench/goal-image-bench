# Build a wooden window tower with a diagonal roof

Match the pictured assembly with a single Franka Panda. The task has a 900-second time limit.

## Reading the goal

The tower uses six cubes and five beams. Four feet define an irregular quadrilateral. The blue beam spans the front feet and the yellow beam spans the rear feet. Two nonparallel rails cross both beams. Two pale cubes carry the violet roof high above the open centre. Switching the ends of the rails that carry these two cubes produces another statically feasible roof.

The camera in `tower` matches the live view. The rear view shows the green foot almost hidden by the front span, along with both contacts on the yellow beam. Both depict the same final state. No placement sequence is prescribed.

## Construction

The 0.8 mm bevels on each block appear in both its visible surface and its convex collision hull. `wood.py` generates the grain from a fixed seed. The stain, size and shape identify each group. The grain carries no orientation code. The 40 mm cubes and 40 × 40 × 160 mm beams follow the section and lengths in the [HABA Education catalogue, p. 120](https://kopko.cz/content/wys_produkty/katalogy/2022/catalogue_haba_pro_2022.pdf#page=120). No catalogue artwork is included. Density of 600 kg/m³ and friction coefficient 0.55 are design assumptions. The resulting masses are approximately 38.31 g per cube and 153.42 g per beam. Two fixed 56 cm softboxes fill shadows under the beams from the front right and rear left. Both stay outside the working area and use constant power in all views. No external assets or physics patches are required.

## Scoring

Fit one planar translation and rotation to the whole assembly. Test the two assignments of each identical pair independently. Each block can take any physically equivalent orientation, including turning a beam end for end. A reflection is a different arrangement. For each assignment, pairwise alignments and a least-squares fit supply candidate transforms. The best single candidate scores the entire assembly.

A fit is full through 6 mm horizontal deviation, 3 mm height error and 6 degrees of axis misalignment. It fades linearly to zero when the worst normalized error doubles. During the last half second a scored block must move at most 1 mm and rotate at most one degree relative to its last pose, with no positive robot contact. Each required support must carry at least 0.01 N of normal force in 70% of samples. The support chain must reach the table. The thresholds are task-specific.

The four edges between feet carry 10% in total. Twelve directed support relations above the feet carry 60%. Each relation receives the lesser fit of its endpoints. The weakest block controls the last 30%. Only the terminal window counts. A roof that falls after placement loses credit, and a roof held by the robot earns no roof credit.

## What the score measures

Assembly order is free. Exchanging the two pale cubes or building the rails in the reverse order preserves the goal. A second, physically stable tower can use the opposite diagonal. In a Newton test both towers stood on four feet and all twelve block pairs carried load. Reversing the diagonal moved both pale cubes and the roof away from their pictured positions. The eight lower supports earned 40 points and the base earned 10. The four upper supports and the whole-assembly term earned zero. The resulting 0.5 measures agreement with the target. Both towers use all eleven blocks.

## Reproduction

These commands use the two configured runtimes from the checkout root.

```sh
python -B tasks/skew_window_tower/test_score.py
gib check tasks/skew_window_tower
gib verify tasks/skew_window_tower
```

The reference uses 58 public commands and no state feedback. Its grasp orientations, transit heights and release points assume the supplied starting layout. Reordering arbitrary picks can make the wrist path infeasible even if the final configuration is stable.

## Limits

The scorer uses object poses and body-pair contacts. It cannot read individual force vectors. The orientation tests ignore wood grain and treat the geometry of a cube as symmetric. The finite set of alignment candidates may leave a close assembly a little below full credit. Near the tolerance boundary a small offset can reduce both the local support terms and the whole-assembly term.
