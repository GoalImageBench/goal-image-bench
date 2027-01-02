# Park two toy cars on the bedside table

Set both cars on their wheels, side by side in the pictured order. Stand the bottle
behind them and match the angle of the mirror by the lamp. The image specifies the
spacing of the toiletries and which car faces which way.

Use the standard Franka view and the 900 second clock. The scene is adapted from
OrganizeIt oi_0568 using the reviewed As Pictured Set B messy and tidy transforms.
All objects are dynamic. Both layouts were allowed to settle under gravity in Newton.
Both layouts shift 100 mm toward the base to preserve reach on the larger table.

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

## Geometry and sources

Dimensions below are mesh extents along the local stable axes. Masses and
friction are estimates for tabletop objects, with lightweight or partly empty
packaging. Rigid approximations include closed tools, fixed lids and other parts
that move together. The simulation uses the stock solver. Textures were
downsampled and JPEG encoded. Dense surfaces were decimated with UVs and normals.
Collision parts are convex pieces from the Newton export.

| Object | Size in mm | Mass in g | Friction | Convex parts | Equivalent rotations |
| --- | --- | ---: | ---: | ---: | --- |
| toy_car | 52.6 × 120.3 × 45.2 | 82 | 0.85 | 20 | identity only |
| lamp | 179.1 × 179.1 × 400.0 | 720 | 0.65 | 3 | 180° about z |
| skincare_bottle | 37.5 × 69.5 × 160.9 | 103 | 0.65 | 3 | identity only |
| cosmetic_jar | 74.4 × 77.4 × 62.7 | 78 | 0.65 | 3 | any about z |
| mirror | 141.2 × 109.9 × 250.0 | 286 | 0.65 | 3 | identity only |
| perfume | 73.5 × 31.5 × 110.0 | 100 | 0.65 | 1 | 180° about z |
| toy_car_2 | 48.2 × 105.2 × 32.1 | 65 | 0.85 | 17 | identity only |

### Credits

Source and attribution follow the [OrganizeIt asset register](https://huggingface.co/datasets/JunshanHuang/OrganizeIt-Dataset/blob/main/asset_licenses.csv).
Where a row says release, the listed credit and terms apply to the distribution.
The [dataset notices](https://huggingface.co/datasets/JunshanHuang/OrganizeIt-Dataset/blob/main/NOTICES.md)
describe the limits of attribution for individual upstream meshes. Trademarks
belong to their respective owners.

- `toy_car` (toy_car-1-1) · `robotwin:urdf:toy_car:006` · [RoboTwin 2.0](https://huggingface.co/datasets/TianxingChen/RoboTwin2.0/tree/main) · [MIT](https://opensource.org/license/mit) (release). RoboTwin 2.0 / objaverse/toy_car/006 (MIT release)
- `lamp` (lamp-1-1) · `objaverse:glb:table_lamp:1` · [Sketchfab via Objaverse](https://sketchfab.com/3d-models/lamp-a2-c0a26335369947419d833134143a8aa7) · [CC-BY-4.0](https://creativecommons.org/licenses/by/4.0/) (model). Lamp_A2 by Joseph.Dilisi, CC BY 4.0, via Sketchfab / Objaverse. https://sketchfab.com/3d-models/lamp-a2-c0a26335369947419d833134143a8aa7
- `skincare_bottle` (skincare_bottle-1-1) · `sketchfab:glb:dove_flat_bottle:unknownspace_18c4461bd0494b65b2abadb713bbf5a9` · [Sketchfab](https://sketchfab.com/3d-models/cosmetic-bottles-dove-18c4461bd0494b65b2abadb713bbf5a9) · [CC-BY-4.0](http://creativecommons.org/licenses/by/4.0/) (model). Cosmetic bottle's - Dove (Dove Flat Bottle) by Unknown Space, licensed under CC BY 4.0, via Sketchfab: https://sketchfab.com/3d-models/cosmetic-bottles-dove-18c4461bd0494b65b2abadb713bbf5a9
- `cosmetic_jar` (cosmetic_jar-1-1) · `sketchfab:glb:skincare_cream_jar:productviz_ccf4247aaf5949a3835974784075e03f` · [Sketchfab](https://sketchfab.com/3d-models/skincare-packaging-tube-jar-cream-bottle-ccf4247aaf5949a3835974784075e03f) · [CC-BY-4.0](http://creativecommons.org/licenses/by/4.0/) (model). Skincare Packaging – Tube, Jar & Cream Bottle (Skincare Cream Jar) by ProductViz, licensed under CC BY 4.0, via Sketchfab: https://sketchfab.com/3d-models/skincare-packaging-tube-jar-cream-bottle-ccf4247aaf5949a3835974784075e03f
- `mirror` (mirror-1-1) · `objaverse:glb:mirror:2` · [Sketchfab via Objaverse](https://sketchfab.com/3d-models/mirror-ikea-trensum-258799ba04874be4a972b13eaf180fa0) · [CC-BY-4.0](https://creativecommons.org/licenses/by/4.0/) (model). MIRROR - IKEA TRENSUM by YouniqueĪdeaStudio, CC BY 4.0, via Sketchfab / Objaverse. https://sketchfab.com/3d-models/mirror-ikea-trensum-258799ba04874be4a972b13eaf180fa0
- `perfume` (perfume-1-1) · `objaverse:glb:perfume:0` · [Sketchfab via Objaverse](https://sketchfab.com/3d-models/05-parfum-c6de4b728fb74cddaa5ca1e156e45c17) · [CC-BY-4.0](https://creativecommons.org/licenses/by/4.0/) (model). 05 Parfum by Pedro França, CC BY 4.0, via Sketchfab / Objaverse. https://sketchfab.com/3d-models/05-parfum-c6de4b728fb74cddaa5ca1e156e45c17
- `toy_car_2` (toy_car-2-1) · `robotwin:urdf:toy_car:011` · [RoboTwin 2.0](https://huggingface.co/datasets/TianxingChen/RoboTwin2.0/tree/main) · [MIT](https://opensource.org/license/mit) (release). RoboTwin 2.0 / objaverse/toy_car/011 (MIT release)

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
