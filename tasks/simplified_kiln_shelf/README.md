# Load five pots into a two-shelf kiln with a kiln fork (`simplified_kiln_shelf`)

One Franka Panda picks up a twin-tine kiln fork, loads five glazed pots onto their pictured pedestals inside a two-shelf test kiln, and puts the fork back on its cradle. The pots cannot be placed by hand. Every kiln pedestal sits 80 to 165 mm behind the open mouth, and the Panda's fingers only reach 47 mm past its 205 mm wide palm.

| Pot | Starts on | Pictured pedestal | Facing |
|---|---|---|---|
| `vase_celadon`, jade bud vase, 68 g | wooden trivet | lower shelf, back | any |
| `bowl_cobalt`, deep blue bowl, 74 g | wooden trivet | lower shelf, front | any |
| `mug_charcoal`, charcoal mug, 82 g | slate coaster | lower shelf, window side | handle towards the back wall |
| `jar_ochre`, lidded ginger jar, 88 g | wooden trivet | upper shelf, back | any |
| `pitcher_terracotta`, spouted pitcher, 78 g | wooden trivet, turned 90° | upper shelf, front | spout out of the kiln mouth |

The fork's two tines straddle a pedestal and lift the pot by its foot, which overhangs the pedestal on both sides. The bowl and the pitcher stand in front of the vase and the jar, so a shelf has to be loaded from the back. Two small inspection lights, one above each shelf, make the cold interior visible through the window.

## Why the goal images are needed

"Load the five pots into the kiln with the fork" does not say which pot goes on which shelf, which stand at the back, or where the spout and handle point. Any of the 120 ways to assign five pots to five pedestals fits that sentence. The front view, `kiln_close`, looks through the quartz window and the open mouth and shows every pot on its pedestal. The stock view, `kiln`, shows the same final state from the camera the robot works with, including the fork back on its cradle.

## Scale

The task is `simplified_` because the objects are smaller than real ones, so that a loaded kiln, five trivets and the fork fit within the Panda's reach.

- **Kiln:** 240 × 216 × 224 mm outside. A real test kiln with a similar chamber, the [Olympic Hot Box E](https://www.theceramicshop.com/product/3787/olympic-hot-box-e/), is about 406 × 406 × 394 mm outside because its walls are much thicker.
- **Pots:** bodies 44 to 62 mm wide and 30 to 48 mm tall, about two thirds of everyday size. Their weights match hollow stoneware, and the lidded jar is closed but hollow inside. A [stoneware espresso cup](https://www.chefsdeal.com/p/china-cups-mugs-and-saucers/cac-china-fr-35) is listed at 2.5 × 2.25 in, about 64 × 57 mm, and the mug here is 44 × 46 mm.
- **Fork:** 347 mm long and 921 g, the weight of its steel tines, walnut handle and brass fittings. Flared brass cheeks guide the fingers onto the grip.

## Initial stability

Each pot stands on a flat 20 × 22 mm pedestal top that lies well inside its foot. The fork rests on a walnut cradle with two supports and low side rails. In four seconds of idle simulation nothing moves more than 0.31 mm.

## Scoring

Only the final 0.5 s counts. A pot is credited when it rests on a pedestal, has settled (at most 2.5 mm and 2.5° of drift) and touches nothing else. Position credit is full within 7 mm and reaches zero at 22 mm. Facing credit is full within 10° and zero at 28° for the mug and pitcher. The vase, bowl and jar may be turned any way and are checked for tilt only.

- **Pots, 25 points:** 5 for each pot on its pictured pedestal.
- **Full shelves, 30 points:** 15 for each shelf once every pedestal on it holds a pot.
- **Ready to fire, 45 points:** all five pedestals hold a pot and the fork is back on its cradle.

A kiln is fired only when the whole load is in place, so an incomplete load cannot pass 0.35. Shelf and ready credit are multiplied by the share of pots that match the picture, so a full kiln with two pots exchanged still earns 0.595.

`test_score.py` checks 16 cases on a recorded reference run: free rotation of the symmetric pots, a reversed pitcher and mug, two exchanges between shelves, a leaning pot, pots touching the floor or wall, contact with the fork, a fork still held or left in the kiln, a missing support and a pot that is still sliding. It also checks that progress never drops as the reference works through its steps (`0.05`, `0.10`, `0.15`, `0.35`, `0.55`, `1.0`).

## Known limitations

- The station camera looks down on the roof and sees little of the kiln's interior. In the goal state less than a tenth of any pot shows through the window. The robot has to take the pedestal positions from `kiln_close` and the supplied camera calibration, and it has almost no view of a pot once it is inside.
- The kiln stays cold. There is no door, and nothing models heat or glaze.
- Two pots can be carried or pushed on the fork together. The scorer only checks where they end up.

## Assets and licenses

All geometry and the brick and wood textures are generated in Python (`kiln.py`) with `numpy`, `trimesh`, `scipy` and `Pillow`. There are no third-party meshes or images, so no redistribution permissions are needed. There is no custom Newton patch (`solver_substeps = 1`).
