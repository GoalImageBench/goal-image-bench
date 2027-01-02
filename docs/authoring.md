# Author API

## Manifest and images

Use a unique `task.id` that matches the folder, such as `spice_caddy`. Start with a lowercase ASCII letter, use lowercase letters and digits within words and separate words with one underscore. The ID has a 64-character limit. Set `task.name` to a short, single-line title such as "Assemble a wooden spice caddy". The CLI suggests a title from the ID when you omit `--name`.

Goal labels start with a lowercase ASCII letter and allow lowercase letters, digits and underscores up to 64 characters. `task.version` is a numeric x.y.z string. Choose `task.station` from `franka` and `dual_yam`. Set a positive whole number of seconds in `task.time_limit_s`. The `images.goals` array holds one or more unique ordered labels. The reserved label `initial` is implicit. A preview of the blank station can have zero goals and no time limit.

Commit your inputs before [model evaluation](../CONTRIBUTING.md#model-evaluation). The submission command sets `submission.evaluation` in the manifest. This field selects a run by folder name and has no effect on the scene or score.

Implement `scene.py` with the signature `setup(label: str) -> gib.sdk.Scene`. It is called once per label in manifest order, starting with initial. Construct a fresh scene on each call. Resolve files from the task module's `__file__`. Package all assets locally. Avoid absolute paths, network dependencies, undeclared files and nondeterministic random state.

For each label the verifier renders the layout at robot home with Newton and Isaac Sim RTX and compares it with `images/<label>.png`. Only those PNGs belong in the images directory. The model receives the freshly rendered goals. Resave older images with `gib preview tasks/<id> --save --replace` after inspecting the new preview.

RTX sampling introduces small pixel variations. The verifier requires equal RGB dimensions, whole-frame mean absolute error at most 1.5 and mean absolute error at most 8.0 in every sliding 24×24 window, in 8-bit channel values. The report includes exact equality, calibration, pixel digest, changed pixel count and error statistics. Frame zero must pass the same image check. Robot joints and object poses are checked separately against the initial setup with absolute tolerance 1e-6.

## Scene data

Use `from gib.sdk import Scene, Camera`. All asset positions are in metres relative to the centre of the tabletop, with x right, y away and z up. Quaternions for scene objects use xyzw. The robot tools have their own documented argument order. Each label uses the same named geometry, collision parts, materials, topology and fixed objects. Layouts can move dynamic bodies and deform flexible assets. Ordinary tasks do not need a physics patch.

| Interface | Data |
|---|---|
| `Scene(camera=None, solver_substeps=1)` | Each layout can specify an external camera. `None` selects the station default. Substeps may be 1, 2 or 4 per drive interval. |
| `Camera(eye, target, up, fx, fy, cx, cy)` | External pinhole. Supply eye and target. Up defaults to +z. Use a nonparallel up vector for a vertical view. Optional intrinsics in pixels inherit the station values. |
| `scene.mesh(name, mesh, xyz=..., mass=...)` | A local trimesh.Trimesh, mass in kg, optional xyzw, fixed, friction, linear RGB, roughness, metallic and a list of convex collision meshes in hulls. Default collision uses one convex hull. Pass explicit pieces for concave cavities. |
| `scene.visual(name, mesh, ...)` | Attach another visible surface in the local frame of an existing rigid body. It shares the body's motion and leaves mass, inertia and collision shapes unchanged. |
| `scene.light(name, xyz=..., radius=..., color=..., intensity=...)` | One disk emitter per rigid body. Supply its centre and radius in metres and linear RGB in [0, 1]. Optional `xyzw` rotates the local −z emission direction. |
| `scene.box(name, size, xyz=..., mass=...)` | Full side lengths and mesh options. Uses a box collider. |
| `scene.rope(name, nodes, radius=..., node_mass=...)` | Ordered Nx3 nodes, metres, kg per moving node, optional friction, pinned node indices and 0–255 sRGB. |
| `scene.cloth(name, nodes, triangles, color=...)` | Nx3 nodes, zero-based triangle indices, single or per-triangle 0–255 sRGB. Material inputs include density in kg/m², mu, young, thickness, damping and radius. |

Check the [asset scale and task name](../CONTRIBUTING.md#asset-scale-and-task-names) before recording evidence. Default flexible assets preserve rest edge lengths across layouts within 2%. Stationary pins stay put.

### Camera views

The external camera in `setup("initial")` supplies the initial image and every live observation. Choose its position, viewing direction and intrinsics for your task. Reuse that camera for [at least one full-frame final goal](../CONTRIBUTING.md#choosing-goal-images). Additional goals can each use a different external camera. Each call to `Scene()` defaults to the station camera, even when the initial layout uses a custom one.

For example, a task with goals `final` and `detail` can use the same live view for `initial` and `final`, plus a top-down view for `detail`. In `setup(label)`, select the camera before adding the scene objects.

```python
live = Camera(eye=(0, -0.7, 0.6), target=(0, 0, 0.05))
detail = Camera(eye=(0, 0, 0.4), target=(0, 0, 0), up=(0, 1, 0))
scene = Scene(camera=detail if label == "detail" else live)
```

Dual YAM combines a 1280×720 external view and two 640×360 wrist views below it. Franka returns the original 960×720 external image. Its synchronized 1280×720 wrist image is available separately at `wrist_image_path`. This virtual camera uses the nominal D415 RGB field of view (69° horizontal, 42° vertical). Its optical centre is at (46.5, 0, 36) mm in `panda_hand`, with a 32° tilt toward the fingertips. The physical housing and collision geometry are unchanged. The model can open this file with `view_image` or Python. Preview writes the optional views under the run's `images/wrist/` directory. Only the primary images belong in the submitted task.

The station fixes wrist camera mounts and image resolutions. Keep raw images uncropped. The agent can crop or zoom its own copies. Calibration is supplied in `robot.camera` for live observations, `robot.goal_cameras` for goals in attachment order and `robot.wrist_cameras` for the fixed mounts. The sandbox `camera` module projects points using the live external view.

The robot can review a goal with `observe_goal(index=2)` or `observe_goal(label="detail")`. Use one selector. Indexing starts at 1 and omitting the selector returns the first goal. Each reply includes the label, 1-based index, image path and external calibration. Attachment order is independent of the number of physical cameras in a live observation. Choose labels that make the relationship between multiple views or stages clear.

### Light intensity

Use a nonnegative constant or a `gib.sdk.PoseMap`. For example, `PoseMap("b", "a", "translation", axis=(1, 0, 0), breaks=(0.03, 0.06), values=(50, 125, 20))` selects an intensity from the displacement of b along a's local x axis. The values apply up to and including 3 cm, then up to and including 6 cm, then above 6 cm. Use `"twist"` for signed rotation in radians about the specified unit axis. Both inputs must be moving rigid bodies. The renderer samples the current pose at each exposure.

Pass `surface=(mesh, diffuse_rgb)` to add a double-sided emissive surface. Supply a triangle mesh in the body's local frame and its linear diffuse color. The surface emits the source color scaled by intensity and adds no contacts. Keep the declaration identical across layouts.

### Glass and multiple surfaces

Use a closed mesh with an inner and outer wall for clear glass. Set `glass_ior` to the index of refraction and use low roughness for a polished surface. Isaac Sim binds its OmniGlass material. The glass surface must be untextured and nonmetallic. Separate surfaces can carry their own textures.

```python
scene.mesh("jar", shell, xyz=position, mass=0.115, hulls=colliders, glass_ior=1.49, roughness=0.04)
scene.visual("jar", cork, roughness=0.74)
scene.visual("jar", contents, roughness=0.6)
```

For a sealed container, include the cap in the collision geometry and the total mass in `mass`. Give any independently moving part its own body. Every layout must include the same surfaces and materials.

## Reference motion

Implement `reference.py` with `actions()` returning an iterable of JSON dictionaries. Each dictionary contains `tool`, its keyword arguments at top level, and an optional nonnegative `delay_s` before dispatch. Each call waits for feedback. The reference ends with one second of simulated settling inside the same deadline. It runs twice from a fresh physical state.

| Station | Public reference motions |
|---|---|
| Franka | `move_j(points)` with seven angles, `move_l(points)` with [x,y,z,qw,qx,qy,qz], `move_xyzyaw(points)` with [x,y,z,yaw_degrees], `gripper(width)` with total Panda Hand gap in metres from 0 to 0.08 |
| Dual YAM | `move_j(points)` with synchronized 14-value waypoints, six angles plus normalized opening for left, then six plus opening for right. Opening ranges from 0 closed to 1 open. |

Each wrist has a mandatory 50 N force limit, including during holds. On a trigger, the whole robot attempts to reverse up to 100 ms of measured arm motion and keeps its jaw openings. Both arms of a YAM station retreat together. Allow time for protection and inspect `events.jsonl` when a reference stalls or is interrupted.

Use radians for joint angles and a list of waypoints for points. Directly setting physical states, moving objects with external forces and changing robot capabilities invalidate a reference. If a full trajectory has no convenient intermediate state, you may also implement `partial_actions()` with the same interface to demonstrate partial credit.

The verifier expands both action lists before execution. Each motion still waits for the next eligible observation, including camera latency, and the final one-second settling period counts toward the deadline. Default verification skips rendering after the first physical exposure of each run. Use `gib verify tasks/my_task --video` to record every run, including any independent partial solution.

You can also inspect one saved trial. Set `RUN` to its directory, for example `output/<verification-id>/reference-1`. Run `gib rescore tasks/my_task --run "$RUN"` to recompute the score or `gib replay tasks/my_task --run "$RUN"` to render a video and compare the recorded evidence.

## Progress

Implement `score.py` with `score(record, goals)` returning a JSON object containing numeric `progress` in [0, 1]. Include a useful breakdown for review. Choose the stages, constraints, symmetries, tolerances and treatment of history yourself. Describe any stability interval or release criterion. Provide tests for misleading partial states or alternative valid results in the PR.

The record is re-iterable. `record.first`, `record.last` and each iterated frame are dictionaries containing tick, seconds, step, moving, state, poses and contacts. Poses map movable object names to [x,y,z,qx,qy,qz,qw] or to material-ordered Nx3 node coordinates. Contacts include body names, contact position xyz, signed distance_m and normal_N. Static geometry can share the world body. Samples come from the 30 Hz exposure stream plus the terminal boundary. A short contact between samples may be missed. The goals dictionary maps labels to the corresponding pose dictionaries.

Use `record.events` for short motion and protection events. Each entry contains `time_ns`, `event` and `data`. A prefix score can access events only through the last included frame. The event log includes `safety.trigger` and `safety.end` with the trigger arms, force readings, history start and outcome. A deadline may cut off a retreat before the end event.

Scoring runs after the robot session. The verifier checks repeatability, full credit in both runs and at least one real partial outcome strictly between the starting progress and 1. It samples trajectory prefixes on progressively finer grids or uses the explicit partial actions. These numerical checks complement human review of the semantics.
