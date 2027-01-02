# Architecture

One task folder is the unit of contribution, validation and versioning. A checkout contains the platform, fixed station assets and its dependency lock. The command line is the same on contributor and reviewer machines. No server or model token is needed to render a task, verify a reference, replay decisions or recompute a score.

| Layer | Responsibility |
|---|---|
| `src/gib/registry` | Parse manifests, identify inputs, run author entry points, build private material modules and validate release records |
| `src/gib/sdk` | Author-facing scene data and external camera calibration |
| `src/gib/embodiments` | Official device registry, tool schemas, station construction, observation composition, published limits and camera mounts |
| `src/gib/stations` | Shared resources, calibration math, USD export and the Isaac Sim RTX worker |
| `src/gib/runtime` | Compile rigid and flexible geometry, create Newton models and apply fixed controllers |
| `src/gib/validation` | Compare images, read privileged records and check progress |
| `src/gib/evaluator` | Orchestrate reference, model and replay through the same controller, audit and timing path |
| `src/gib/agents` | Agent session selection, native evidence checks, restricted scripts and a client for frozen public actions |
| `vendor/` | Pinned robot descriptions, SimpleRUA transport, scheduling and native CLI integration |

## Execution boundary

The CLI resolves the task and optional patch before importing the runtime. Scene construction runs in a short-lived Python subprocess with a filtered environment. It writes numerical geometry and label-specific layouts.

Newton's `SolverMuJoCo` runs dynamics on the CPU. SAPIEN supplies the Franka pose and Pinocchio kinematics helpers. The YAM covers and recessed lettering are visual meshes only. The URDF hulls determine arm collisions.

Both stations use Isaac Sim 5.0 RTX in synchronous RealTimePathTracing mode with frame generation disabled. Preview, image verification, references, model observations, recordings and replays share the renderer. Newton exports visual geometry through ViewerUSD once. A private socket sends body and camera transforms, rope segments and cloth vertices to one dedicated Kit process. Each rendered exposure updates every view from the same sample. Kit renders at zero simulation delta with the timeline paused. Newton alone advances physics.

The platform owns the lighting, white oak maps and wrist mounts. The external camera can change per label. Kit assumes square pixels, so the renderer covers the full field using the shorter pixel focal length and resamples the corresponding raster axis to recover the requested pinhole intrinsics. Static labels and frame zero use fresh render products with physics held fixed for lighting convergence. Video recording uses one synchronized capture per exposure.

## Runtime ownership

The evaluator resolves a station once. Static registration is a closed list maintained by the platform. It accepts no author-provided device code. The controller translates commands to drive targets and reads measurements. Only the runtime advances Newton. Both stations use the [same protection policy](../protocols/deployment-v2.md#whole-robot-protection). Physical retreat never restores the world or clears render history.

The driver advances physics only to confirmed target times. While it awaits a call or a confirmed deadline it leaves the simulation, camera and recorder unchanged. A delayed call can require computing many intervening ticks. The public observation, rendering input and privileged scoring record are separate projections of the same physical sample. Only confirmed frames reach the video encoder. Its bounded queue can wait for capacity without dropping frames.

For precomputed reference motions, `reference_video` in `verification.json` records whether the verifier requested a movie. Older verifications recorded video. By default the driver renders the first physical sample for image validation, then records state at each exposure and the terminal boundary. The bridge waits for feedback on the same target clock. In `video/frames.jsonl` these runs have `encoded: false`, with `source_frame: null` after the initial image. The sample clock in `video/timeline.jsonl` remains available for replay. With `verify --video`, live evaluations and replays, the recorder also checks each MP4 timestamp against the timeline.

Scene initialization and explicit changes of scene still clear the renderer's temporal history. Ordinary motion and protective retreats run continuously. The controller samples both wrists on dual YAM even when no motion is active. Solver state restoration remains available to isolated regression tests.

The evaluator supplies the goals in manifest order, then the actual initial camera observation, with public calibration and robot information. It owns the evaluation clock and motions. The model's script interpreter sees its working directory and read-only observations. Scoring receives a separate copy of the state log and goal coordinates through a short-lived process. No author scoring function participates in the online controller.

### Action history and optional views

`execute` takes a fixed list of motions. On completion or interruption it returns one final image, the primary paths in `intermediate_images` and a `history_path` pointing to a JSON array in action order. Each entry contains `step`, `motion`, `end_ns`, `sample_ns`, `state`, `image_path` and, for Franka, `wrist_image_path`. All paths are relative to the model's work directory. The state belongs to the exposure. Both timestamps use the evaluation clock.

An intermediate action uses the last confirmed exposure at or before completion, with up to one camera period of lag. Adjacent short actions can share an exposure. The final action retains the normal post-motion observation. The runner keeps intermediate files private until the batch ends. It adds no waits, extra camera samples or model callbacks. Skipped actions and internal waypoints have no entries.

Franka attaches only the external image. For an image such as `../obs/step-003.png`, the same exposure's wrist image is available at `../obs/wrist/step-003.png`. This also applies to initial observations, goals and independent observations. Dual YAM retains the two wrist panels in its primary image. Record the platform digest when comparing results across interface revisions.

### Kinematics

Both stations expose `solve_fk(joints)`, `solve_fk_batch(joints)`, `solve_ik(x, y, z, yaw=...)` (or `quat_wxyz=...`) and `solve_ik_batch(poses)` over MCP. Supply `arm="left"` or `arm="right"` for YAM. Omit the arm for Franka. A joint vector has six YAM angles or seven Franka angles in radians, excluding the gripper. Batches accept up to 64 rows and return ordered `results`. An IK row is `[x,y,z,yaw_deg]` or `[x,y,z,qw,qx,qy,qz]` in table coordinates and metres. Each IK result reports success or failure and, when the solver ran, the position and rotation residuals.

The sandbox has a read-only copy of the same robot model and vectorized solver. The Python functions take one vector or a rectangular array of vectors. An optional IK seed can be shared or supplied per target. Unseeded queries use fixed robot geometry and the target. Supply measured joints as the seed to start near the current posture. The solver checks joint limits and the Franka Cartesian workspace. It does not check collisions or command motion.

```python
from kinematics import fk, ik, wrist_camera_pose

poses = [[-0.18, 0, 0.12, 90], [-0.18, 0, 0.06, 90]]
q, ok, metres, radians = ik(poses, arm="left", return_info=True)
if ok.all():
    tcp = fk(q, arm="left")
    centres, rotations = wrist_camera_pose(q, arm="left")
```

Failed Python IK rows contain NaNs. Each camera rotation maps right, down and forward to table axes. Offline scripts run under the existing budget, including any calls to these helpers. Independent replay measures each complete sandbox invocation, including startup and failed commands. Only the model can submit robot actions.

## Agent sessions

`gib eval` and `gib suite` use the [Harness Adapter contract](harness-adapter.md). Each integration reports three kinds of events, identifies the matching MCP transactions and declares its dispatch and resume conditions. The common scheduler owns the clock. The registry applies the submission criteria after the score and clock audit are complete. A run can be valid for research even if its model is ineligible for task admission.

| Entry | Model and timing |
|---|---|
| `--agent codex --model gpt-6.3-astra --effort high` | `--profile astra-high` is the default. Codex supplies request spans, response events and model receipts. Only Codex supports `--fast`. |
| `--agent claude --model claude-opus-5-6 --effort high` | `--profile opus-high` selects Claude Code. A private relay observes the Messages response. Native tool-result events confirm delivery. |
| `--agent dsh --model "$DEEPSEEK_MODEL" --effort high` | Headless DeepSeek Messages. The client probe checks the selected effort and tool list on each request. |
| `--agent kimi --model "$KIMI_MODEL"` | Native Moonshot transport with opening image attachments. |
| `--agent qwen --model "$QWEN_MODEL"` | DashScope Chat Completions. Qwen reads the supplied PNGs using the robot image tool. |
| `--agent agy --model "$GEMINI_MODEL"` | With `GEMINI_API_KEY`, a per-run loopback relay attaches the ordered images and times the provider stream. With `AGY_USE_LOGIN=1`, CLI 1.6.5 uses its local planner records for Neon High and a restricted reader for images. |
| `--agent opencode --model "$OPENCODE_MODEL"` | OpenCode v2 uses a private provider alias to route streaming chat completions through the timing relay. Use an [OpenCode model](https://opencode.ai/docs/console/models/) with the OpenAI-compatible chat completions endpoint as `opencode/<model>`. For another provider, set `GIB_OPENCODE_BASE_URL` to its API root, including any `/v1` suffix, and choose `provider/<model>`. Set `OPENCODE_API_KEY` for the selected endpoint if required. |

The relays listen on loopback and restrict access to the session. Timing records contain no request bodies or provider keys. The validator rejects incomplete telemetry. A CLI step that includes tool execution cannot stand in for a provider interval. See the [supported modes](harness-adapter.md#implemented-linux-modes) for the boundaries measured in each client.

## Evaluation history

Before starting an evaluation, the CLI compares the task inputs on disk with the blobs in Git. The digest covers code, assets, configuration, ordered goal labels, PNGs and any patch. The digest omits `task.id`, `task.name`, the `[submission]` selection, the root README, generated `submission.json`, Python caches and the review-only `assets/rollout-final.png`. A rename leaves the input digest unchanged. The separate platform identity covers the installed source and station data.

The Git commit fixes the evaluated revision. The folder recorded in the receipt locates the original files inside that commit. The validator reads those blobs directly and verifies their digest, using the original digest format for commits that predate `task.name`. It checks the current inputs separately against the reference evidence.

Each `output/<id>/evaluation.json` records the evaluated commit, identity, engine versions, CLI, model, progress, timing and a SHA-256 index of local evidence. The run key is the SHA-256 digest of the sorted compact JSON receipt with `run_key` omitted. It detects inconsistent files. Anyone controlling the machine can generate a replacement receipt, so the digest alone cannot authenticate a provider call. Maintainers rerun tasks independently.

`gib submit` reads the selected folder, recomputes its evidence and checks the original revision against Git. The public `submission.json` embeds that receipt under `evaluation` alongside the current task identity and reference checks. The same selection can be set manually in `task.toml` before calling `gib submit tasks/my_task`.

```toml
[submission]
evaluation = "261228-114523-my_task-eval-claude-a54db23c2f10"
```

`gib pack tasks/my_task --run "$RUN_DIR"` accepts a full run path and applies the same checks. Replay and rescoring use the original task and platform revision.

### Historical submissions

CI checks each task against the IDs and review rules on the upstream `task` branch. For a stock task verified on an earlier simulator, the validator locates the commit that last introduced its `submission.json` on the contributor branch’s first-parent history. It rechecks the committed inputs, the exact packet and the evaluated ancestor at that commit.

The validator reads simulator source blobs at the unique merge base with `task`. It trusts commits on the first-parent history of `task` and exact framework tips integrated by a [two-parent merge](review.md#branches). An integrated framework tip must have an empty task tree apart from `.gitkeep`, and all files outside `tasks/` must match the merge result. This lets contributors start from `main` without copying the task collection. The validator reads Git data without executing historical code. Changed inputs require a matching submission. A new packet establishes a new baseline.

Use a normal two-parent merge, with upstream first, and keep the reviewed task tree intact. After integration, `gib freeze` recovers those parents from the merge that introduced the packet. Shallow history, ambiguous ancestry, conflict edits to the merged task and squash or rebase operations that lose this provenance cannot establish historical admission. Use the current simulator for a fresh verification if the evidence is unavailable. Task-specific Newton patches must still apply to the active runtime. Releases bind `simulator_sha256` to the runtime that will execute the suite and record a different admission digest as `verified_simulator_sha256`.

## A task-specific Newton patch

Keep a clean copy of the benchmark revision for verification. Develop your change in a separate Git branch or worktree. Include the difference in this task's `sim/changes.patch`, together with `sim/reason.md` explaining its motivation, observable effects, reproduction and comparisons with the baseline. The submission PR changes only the task folder.

From the development branch, export a plain unified patch against the selected clean base. Write it to the task folder in the clean worktree.

```sh
git diff "$BASE" -- src/gib/runtime/cord.py src/gib/runtime/fabric.py src/gib/runtime/dynamics.py > "$TASK_DIR/sim/changes.patch"
sha256sum "$TASK_DIR/sim/changes.patch"
```

Run `gib doctor` in the clean worktree for the Newton base digest. Set `base_sha256` and `patch_sha256` in the task's optional `[simulator]` table to those two digests. Run preview, verify and eval from that clean worktree. The per-run copy is rebuilt from the clean base and the declared patch every time. The loader fails on changed digests or unexpected paths. Removing the simulator table also requires removing its patch.

Changes are limited to `cord.py`, `fabric.py` and the bodies of `_configure_flexes` and `_FlexSolver` in `dynamics.py`. The official driver, robot limits, force and velocity controls, wrist mounts, render pipeline, score harness and time accounting remain fixed. Keep Newton as the physics engine. A solver that writes a desired result, changes the robot or inspects the goal to produce forces is ineligible.

The path and syntax checks catch mistaken edits. They cannot establish the semantics of arbitrary Python. A patch runs inside the simulation process. Code review, separate credentials and an isolated machine or disposable environment are essential before evaluating outside submissions. A local receipt or digest establishes internal consistency only. The maintainers' own rerun is the independent measurement.

### Historical solver declarations

The parser still accepts a boolean `rewindable` field in an older task's `[simulator]` table. It has no effect on execution. New patches need only the two digests described above. The evaluation driver never requests a checkpoint from a solver.

## Adding an official station

Register the built-in ID in `src/gib/embodiments/__init__.py`. Implement `Embodiment` and `MotionController`, including a distinct calibrated sensor per arm and a feasible whole-station retreat planner. Keep task parsing free of simulator dependencies. Test tool schemas, published measurements and camera crops against the implementation. The registration is private to the platform. Task folders cannot supply executable station classes.
