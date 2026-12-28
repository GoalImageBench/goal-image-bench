# Source and asset provenance

This is a new local repository. The implementation reuses existing station assets and the validated deployment clock. The source identifiers below make those pieces traceable. This file does not grant redistribution rights.

| Material | Source |
|---|---|
| `vendor/simple_rua`, `vendor/simple_rua_envs` and clock tests | SimpleRUA revision `6e79545683ad5e5198348d0b886dce1592e2709b`. Adapted camera attachments, controller selection, native CLI permissions, request timing, provider relays and tests. License and upstream notices in `vendor/licenses/`. |
| Newton controllers, material modules, camera and script audit | Adapted from the local AsPictured workspaces, including the deployment checkout at `e6988e7`. |
| `vendor/yam_arena` | Station and kinematics subset of yam-isaac-lab-arena, sourced from the local archive identified as `bd62771e60320433893bd1d2df0fc79b5ddcd6d1` in the upstream Newton setup notes. The I2RT package notice is `vendor/yam_arena/assets/yam/LICENSE.i2rt`. |
| `src/gib/stations/panda` | AsPictured Newton station export. The arm mesh bundle derives from the ManiSkill Panda assets. See `vendor/licenses/THIRD_PARTY_NOTICES.md` and `vendor/licenses/MANISKILL_LICENSE`. |
| Panda Hand | [Franka Robotics franka_description 0.10.1](https://github.com/frankarobotics/franka_ros/tree/0.10.1/franka_description), Apache 2.0, see `vendor/licenses/FRANKA_LICENSE`. Converted hand and finger DAE geometry, normals, material groups and hand STL to NPZ. Adapted `franka_hand.xacro` and `inertial.yaml` into the station descriptions. The benchmark retains its drive gains and force limits. |
| `src/gib/stations/panda/oak_*.jpg` | [White Oak Veneer](https://polyhaven.com/a/white_oak_veneer) by Jenelle van Heerden, Poly Haven, [CC0](https://polyhaven.com/license). Unmodified 2K JPG diffuse, OpenGL normal and roughness maps at 0.5 m per repeat. The station UVs align grain with the long edge. |
| `site/lib` | [three.js](https://github.com/mrdoob/three.js) r188 core, module and `RoomEnvironment`, MIT, see `site/lib/three-LICENSE.txt`. Only the import path in `RoomEnvironment.js` changed. |
| `site/fonts/InstrumentSans.woff2` | [Instrument Sans](https://github.com/Instrument/instrument-sans), SIL Open Font License 1.1, see `site/fonts/OFL.txt`. The handwriting inside the photo images was drawn with Reenie Beanie, also under the OFL. |
| `site/img/print-*.webp`, `site/img/blank-*.webp` | Photo sheets built from "polaroid blank559", a [scan marked public domain on Flickr](https://live.staticflickr.com/4541/27062170719_275b210a5b_b.jpg), combined with project images. |
| `site/film` | YAM arm, gripper and White Oak Veneer from the stations above, reduced for the web. The spice caddy meshes and textures were generated for this project. The motion is hand-authored and is not a recorded run. |
| Isaac Sim RTX | Install NVIDIA Isaac Sim and Kit separately under their NVIDIA license terms. The repository does not bundle these binaries. |

The YAM linear gripper uses the station STL triangles with separate finishes for the triangular jaws, contact faces and guide rails. Appearance references are the [I2RT Linear 4310](https://doc.i2rt.com/products/end-effectors) and [Franka Hand](https://franka.de/franka-hand). Panda Hand colours, roughness and metalness are visual estimates from product photos. The wrist-mounted [D415](https://www.realsenseai.com/product-family/d415-family/) visual housing was rebuilt to the original mesh bounds. No manufacturer photographs are packaged.

Before public distribution, the project owners must select the repository license and confirm redistribution rights for the upstream code, YAM station covers, Franka and camera meshes. The original upstream notices refer to some datasets and paths absent from this subset. No task layouts from those datasets are included.
