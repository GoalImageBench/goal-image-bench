# Set up a study desk

The two YAM arms share a 1,200 × 700 mm work surface. Lift six books from two uneven stacks. Turn each book upright, match the spine order in the goal and bring the empty steel bookends together to support the row. Open the laptop, put the mouse on the right, set the mug on its coaster and place the closed earbud case flat on the desktop just behind the mouse. Switch on the lamp and aim it at the area to the left of the computer.

The initial frame, the single goal image and every live observation use the same three station cameras at their native resolutions. The 1,280 × 1,080 frame contains the 1,280 × 720 external view above two 640 × 360 wrist views. The robot is at home for both layouts. The 17 poses in `assets/desk.json` are the settled positions and rotations from the final frame of a full-score replay. The renderer and scorer use this same arrangement.

## Physical dimensions

Dimensions below are in millimetres. Source links identify the particular editions and models used. The rigid bodies use the listed external dimensions and masses. Printed designs, internal mechanisms and material coefficients are approximations. No product is scaled to fit the gripper.

| Book, in order from the left | Thickness × page width × height | Mass in grams |
| --- | --- | --- |
| [Compilers, second edition, hardcover, 9780321486813](https://www.kriso.lt/compilers-principles-techniques-tools-2nd-edition-db-9780321486813.html) | 44 × 165 × 242 | 1,490 |
| [Mockingjay, UK paperback, 9781407132105](https://www.cobhambooks.com/products/9781407132105) | 28 × 140 × 198 | 312 |
| [三体, Chinese paperback, 9787536692930](https://www.awesomebooks.com/book/9787536692930/the-three-body-problem) | 20 × 147 × 208 | 318 |
| ISO B5 exercise book, saddle stitched | 1.6 × 176 × 250 | 60 estimated |
| [Gusti Gerendiell leather journal, 2P49-24-9](https://gusti-leather.co.uk/collections/sale/products/book-notebook-diary-sketchbook-din-a5-brown-leather-2p49-24-9) | 35 × 150 × 210 | 562 |
| [Introduction to Algorithms, third edition, paperback, 9780262533058](https://www.kriso.lt/introduction-algorithms-third-edition-db-9780262533058.html) | 44 × 203 × 229 | 1,996 |

The closed books have rigid envelope collisions. Sixteen B5 sheets at 70 g/m² and two cover faces at 120 g/m² give 59.84 g. [Paper thickness data](https://www.paper.co.uk/wp-content/uploads/2025/10/P0126-Explorer-Offset-datasheet.pdf) give 16 × 81 + 2 × 152 = 1,600 µm. The exercise book lies between the leather journal and *Compilers*. The other stack has *Mockingjay* at the bottom, *三体* in the middle and *Introduction to Algorithms* on top. All six books start flat, with each footprint inside the tabletop boundary. The shortest clearance to a desk edge is 21 mm. In a five-second idle simulation, the supported mass at each level projected at least 14.8 mm inside its contact polygon. The exercise book needs pressure from both neighbours to stay upright in the final row. The total book thickness is 172.6 mm and the combined mass is 4,738 g.

| Object | Width × depth × height | Mass in grams |
| --- | --- | --- |
| [DAISO steel bookend, 4550480670003](https://jp.daisonet.com/products/4550480670003), each | 70 × 86 × 94 | 47.26 estimated |
| [14-inch MacBook Pro with M4 Pro, 2024](https://support.apple.com/en-us/121553), nominal closed dimensions | 312.6 × 221.2 × 15.5 | 1,600 |
| [Magic Mouse, USB-C](https://support.apple.com/en-us/121931) | 57.1 × 113.5 × 21.6 | 99 |
| [AirPods 4, each](https://support.apple.com/en-us/121203) | 18.3 × 18.1 × 30.2 | 4.3 |
| [AirPods 4 USB-C case](https://support.apple.com/en-us/121203) | 50.1 × 21.2 × 46.2 | 32.3 empty, 40.9 loaded |
| [SCS-S01 mug, KINTO 27527](https://kinto-usa.com/products/27527) | 110 including handle × 75 × 75 | 250 empty |
| [UNITEA walnut coaster, KINTO 21733](https://kinto-usa.com/products/21733) | 100 × 100 × 10 | 40 |
| [Spring lamp, 10019369](https://www.lights.co.uk/p/spring-table-lamp-adjustable-arm-black-10019369.html) | Base Ø140 × 25, shade Ø130 × 170, nominal height 330 | 1,300 |

The bookends are two copies of a punched and bent T-shaped steel part. The 0.8 mm gauge, 67 mm inward tongue and 19 mm outward heel are estimates from the product outline. Each arch is open. The mass follows from the mesh volume at 7,850 kg/m³. The upright centrelines start 281.7 mm apart. Their nominal spacing around the unloaded books is 173.4 mm. Under compression the settled goal has a spacing of 171.56 mm along the row, leaving about 38 mm between the tongue tips. Each tongue supports two volumes. The end walls press against the heavy textbooks. The 1.6 mm booklet and the Chinese novel lie between these two groups.

The laptop leaves 133.4 mm clear at the front. Its deck and lid have estimated masses of 1,260 g and 340 g. Two bearing sleeves guide the lid about a horizontal axis and contact stops limit travel to the partly open and reading positions of 20° and 105°. The simulation omits full closing and the production hinge's internal friction mechanism. The 78-key US keyboard and 302.4 × 196.4 mm display area follow the product specifications.

The two earphones sit in separate cavities. They move with the closed case as one rigid assembly. The case starts on its broad face at the front of the desk. Its destination is on the desktop between the mouse and the books. The mug has a hollow bowl, 65 mm internal diameter, 67 mm cavity depth and an open handle. The white mouse shell has a low curved profile and two glide rails.

The lamp consists of a 1,030 g base and post, a 255 g swivelling head and a 15 g rocker. These mass splits are estimates. The lamp stands 327.6 mm tall at the chosen 39° tilt. A flange holds the rotating head in its bearing. The rocker has a horizontal axle and a pair of physical stops. The same scene light follows the shade in every view. It emits only while the rocker's signed rotation about the base's local X axis is above +7°. The initial angle is −14°. The switch remains in position through contact and gravity.

## Reference

The reference sends 835 pairs of joint and jaw targets in 34 public `move_j` calls. The two arms start together on the heaviest book. They grip the exposed spine of *Introduction to Algorithms*, raise it to vertical and set its bottom edge on the desk. The right hand changes grips, puts the book on the right steel tongue, then lifts *Compilers* and sets it on the opposite tongue. Meanwhile the left hand slides the coaster into position and sets the mug on it.

The right hand lifts *三体* by its exposed edge. It draws *Mockingjay* forward from the back of the desk to clear the lamp. Both hands squeeze the ends of the paperback to lift it from the bare desk and rest one corner on the lamp base. The right fingers take the exposed edge and turn the book upright beside *Compilers*.

Both hands lift the screen. The right hand slips a finger under the overhanging edge of the exercise book and turns it upright against *三体*. It slides the journal partway over the right desk edge, grips the exposed end and turns it upright. The left hand presses the rocker and rotates the shade.

A low push on the right bookend brings the two groups together. The right hand places the mouse, picks up the loaded case by its sides and lays it on its broad face behind the mouse. After the final motion, the scene settles for one second with the grippers clear. The lid ends at 105.7°, the switch at +11.65° and the shade at −88.75°.

## Scoring

The scorer checks the final half-second. Each graded placement must remain within 1.5 mm and 2° of its last pose and free of robot contact. The contact threshold is 0.02 N and a required contact must be present in at least 80% of these samples. An ordinary target placement requires 10 mm horizontal accuracy, 2 mm vertical accuracy and 6° angular accuracy.

| Feature | Points | Evidence |
| --- | ---: | --- |
| Books | 12 | Two per upright title in the correct orientation within 15 mm horizontally of its pictured slot. The support height is measured from the desk or the steel tongue. |
| Neighbouring spines | 15 | Three for each of the five ordered seams between standing books, with relative spacing within 2.5 mm, fore-aft error within 4 mm and relative rotation within 3°. An upside-down book can preserve the seam while losing its title points. |
| Steel bookends | 12 | Three per grounded tongue carrying two standing books in contact, provided the inner one also bears on a third standing book further in. Three more for that end's wall touching and fitting the outside cover. Each side and each pair count once. Identical supports can exchange sides. |
| Middle books | 8 | Four each for the Chinese novel and exercise book when upright, released and held between two standing neighbours with opposing contact. The exercise book’s bottom edge must stay within 1.5 mm of the desk. A tight fit can carry its weight by friction alone. |
| Complete row | 8 | Every seam in contact, both walls fitted, title order correct, proper support pairs and alignment. Maximum width error is 3 mm, spine offset spread 5 mm and horizontal error per axis 8 mm. |
| Coaster and mug | 10 | Four for placing the square coaster modulo quarter-turns. Two for full mug support, two for the pictured handle pose within 10° and up to two for centring. Centring credit falls linearly between 5 and 17.9 mm, where the 31 mm foot reaches the edge of the flat. |
| Mouse | 4 | Resting on the desktop at the pictured pose, allowing a half-turn of the symmetric shell. |
| Earbud case | 7 | Four for a released case lying on a broad face in direct contact with the desktop, with its centre within 10 mm of the goal horizontally and 2 mm vertically. Either broad face may face up. Three more for pointing the USB-C end towards the user within 6° of the pictured direction. |
| Laptop | 10 | The base rests on the desk, with the released screen in contact and at the pictured hinge angle. |
| Lamp | 14 | Six for the head direction and eight for switching on. The light must start off, cross the threshold during or within 0.1 s after fingertip contact and remain on throughout the final window. |

The base and each graded moving part must remain in position. The screen and head axes may deviate by 3 mm and the rocker axis by 2 mm. The actual lamp state is computed from the base and rocker poses.

## Asset provenance

All geometry, case details, key symbols, binding designs, wallpaper, wood grain and other textures were authored for this task and may be redistributed with it. Book titles and author names identify the editions. Lettering is rasterized from Lato, EB Garamond, Roboto Condensed and Noto Serif or Sans CJK. The task includes no font binaries, publisher covers, vendor meshes, downloaded product photographs or music.
