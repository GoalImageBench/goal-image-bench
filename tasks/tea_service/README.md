# Set out tea for three beside a notebook

Turn the spout to the left and put two cups behind the teapot and one
in front. Match the stagger of the three cups, the corner with the bookmark
and the direction of the yellow pen. The cup handles illustrate one valid yaw.

Use the standard Franka view and the 900 second clock. The scene is adapted from
OrganizeIt oi_0973 using the original As Pictured Set A messy and tidy transforms.
All objects are dynamic. Both layouts were allowed to settle under gravity in Newton.

## Scoring

Each body must be released and still for the last 0.4 s of the record. At every
sample in that window it must be free of robot contact, within 1.5 mm of its
last position and have absolute quaternion dot product at least 0.9998 with
its final orientation. A held or moving body loses only its own credit. Contacts
between exposures may be missed.

Use the 3D error of each asset origin, including height, and the smallest 3D
rotation angle after the symmetries below. For error x and cutoff b, the factor
is 1 up to 5, then 1 − ((x − 5)/(b − 5))² below b, then 0. Multiply the factors
for position (b = 30 mm) and rotation (b = 20°). For example, a 15 mm displacement
with no rotation gets 0.84. A correctly centred object on its side gets zero
unless equivalent under the listed rules.

Average all objects, misses included, to obtain Q. Subtract the initial pose-only
quality Q₀ and report max(0, Q − Q₀)/(1 − Q₀). There is no credit for earlier
placements undone later. Run `python test_score.py` in this folder to check the
thresholds, matching and history tests.

The three identical cups may trade places. Maximize the number in tolerance first, then the sum of their scores.

## Geometry and sources

Dimensions below are mesh extents along the local stable axes. Masses and
friction are estimates for tabletop objects, with lightweight or partly empty
packaging. Each prop is a rigid body. Any lid, page, handle or button
moves with its parent object. The simulation uses the stock solver. Textures were
downsampled and JPEG encoded. Dense surfaces were decimated with UVs and normals.
Collision parts are convex pieces from the Newton export.

| Object | Size in mm | Mass in g | Friction | Convex parts | Equivalent rotations |
| --- | --- | ---: | ---: | ---: | --- |
| teapot | 95.3 × 173.9 × 157.2 | 295 | 0.65 | 15 | identity only |
| tea_cup | 84.5 × 120.8 × 108.8 | 178 | 0.65 | 64 | any about z |
| notebook | 124.7 × 190.0 × 16.9 | 182 | 0.65 | 4 | identity only |
| pen | 15.1 × 141.6 × 16.4 | 18 | 0.85 | 1 | any about y |
| tea_cup_2 | 84.5 × 120.8 × 108.8 | 178 | 0.65 | 64 | any about z |
| tea_cup_3 | 84.5 × 120.8 × 108.8 | 178 | 0.65 | 64 | any about z |

### Credits

Source and attribution follow the [OrganizeIt asset register](https://huggingface.co/datasets/JunshanHuang/OrganizeIt-Dataset/blob/main/asset_licenses.csv).
Where a row says release, the listed credit and terms apply to the distribution.
The [dataset notices](https://huggingface.co/datasets/JunshanHuang/OrganizeIt-Dataset/blob/main/NOTICES.md)
describe the limits of attribution for individual upstream meshes. Trademarks
belong to their respective owners.

- `teapot` (teapot-1-1) · `objaverse:obj:teapot:14` · [RoboCasa / Objaverse](https://huggingface.co/datasets/robocasa/robocasa-assets/tree/main) · [CC-BY-4.0](https://creativecommons.org/licenses/by/4.0/) (release). RoboCasa robocasa-assets / Objaverse / teapot_14 (CC-BY-4.0 release)
- `tea_cup` (teecup-1-1) · `sgbot:obj:cup:3` · [SG-Bot dataset](https://sites.google.com/view/sg-bot/dataset) · [MIT](https://opensource.org/license/mit) (release). SG-Bot dataset / cup/cup_3 (MIT release)
- `notebook` (notebook-1-1) · `robotwin:glb:092_notebook:0` · [RoboTwin 2.0](https://huggingface.co/datasets/TianxingChen/RoboTwin2.0/tree/main) · [MIT](https://opensource.org/license/mit) (release). RoboTwin 2.0 / 092_notebook:0 (MIT release)
- `pen` (pen-1-1) · `robotwin:glb:058_markpen:4` · [RoboTwin 2.0](https://huggingface.co/datasets/TianxingChen/RoboTwin2.0/tree/main) · [MIT](https://opensource.org/license/mit) (release). RoboTwin 2.0 / 058_markpen:4 (MIT release)
- `tea_cup_2` (teecup-2-1) · `sgbot:obj:cup:3` · [SG-Bot dataset](https://sites.google.com/view/sg-bot/dataset) · [MIT](https://opensource.org/license/mit) (release). SG-Bot dataset / cup/cup_3 (MIT release)
- `tea_cup_3` (teecup-3-1) · `sgbot:obj:cup:3` · [SG-Bot dataset](https://sites.google.com/view/sg-bot/dataset) · [MIT](https://opensource.org/license/mit) (release). SG-Bot dataset / cup/cup_3 (MIT release)

The Google Research textures named above are licensed separately under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

## RoboTwin project notice

```text
MIT License

Copyright (c) 2025 Tianxing Chen (陈天行)

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```
