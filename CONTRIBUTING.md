# Submit one task

Use your own RTX GPU and model quota. Submit one task per pull request. Keep all changes in one folder under `tasks/`. Choose the task ID and [check the asset scale](#asset-scale-and-task-names) before running a model.

## Checklist before submission

Complete all 15 items in the [PR template](.github/pull_request_template.md). Give a short, task-specific reason or measurement for each check. The [PR description](#pr-description) includes the images and scores that support these checks.

### Task design

- [ ] **Goal image necessity** — I explained above why language alone would make this goal difficult to specify.
- [ ] **Meaningful challenge** — The robot must infer how to reach the pictured outcome through physical manipulation.
- [ ] **Goal clarity** — The images show the relationships that determine the score. I included extra angles or intermediate views where needed.

### Simulation quality

- [ ] **Visual fidelity** — The geometry and materials look realistic in the robot's camera views.
- [ ] **Real-world asset scale** — I checked the assets against plausible real-world dimensions. For any enlargement or reduction outside that range, I used the `simplified_` task prefix and explained the scale change and its reason here.
- [ ] **Initial state stability** — I verified that the starting arrangement is realistic and that every object has stable support before the robot acts.
- [ ] **Physical realism** — I reviewed the run locally and checked that contacts, grasping and release behave plausibly.
- [ ] **Feasibility** — The selected robot could reasonably perform the task on a real tabletop.

### Evaluation

- [ ] **Reference solution** — My solution scored **1.0 in two independent runs** within the deadline using only public robot actions.
- [ ] **Scoring quality** — My scorer awards meaningful partial credit, handles equivalent solutions and rejects a plausible incorrect outcome I tested.
- [ ] **Model difficulty** — I completed one validated run with **Astra-6.3 High x Codex** or **Opus-5.6 High x Claude Code**. Its unrounded progress was **below 0.4**. [Check current model support](#model-evaluation).

### Submission

- [ ] **Required files and images** — The task contains its code, assets, receipt and review frame. Its scene reproduces the initial PNG and every goal PNG.
- [ ] **Asset provenance** — I documented asset sources and redistribution permissions, and explained any custom Newton patch.
- [ ] **Submission check** — `gib check tasks/my_task --submission` passed for the revision in this PR.
- [ ] **Evaluated commit in branch history** — The selected evaluation's Git commit is an ancestor of the submitted revision.

Keep reference and model videos local. You do not need to upload or link them.

## Initial state stability

Check how each object would rest in the real scene. Inspect the initial image and the actual contact surfaces, then let the scene settle under gravity with the robot idle. In the PR, describe what supports the objects most likely to tip, slide or roll.

For example, a long, thin rod balanced on one end may stay upright in a perfectly still simulation. A realistic setup could lay it on the table or hold it upright in a stable rack. What matters is whether the support makes sense for the object and the setting.

## Asset scale and task names

Choose a repository-wide unique `task.id` in lowercase snake_case. The directory and PR title use this ID. Write `task.name` as a short description for readers. For example, `gib new spice_caddy --name "Assemble a wooden spice caddy" --station dual_yam` creates `tasks/spice_caddy/task.toml` with both fields. Check existing folders and open PRs before choosing an ID.

Use dimensions that make sense for the real objects the task depicts. Check the visible meshes and collision geometry in metres. Compare key dimensions with a physical object, a product specification or a typical example of the same kind. For a tabletop toy, compare with a physical toy of that kind. If a design represents a full-size object, use that object as the reference.

If you deliberately enlarge or shrink an object beyond a plausible size, including to adjust difficulty or reach, **prefix the task ID with `simplified_`**. In the scale checklist item, state the real and simulated dimensions, which features changed and why. For example, a watch assembly with a 308 mm case that gives the robot room to grasp its parts belongs under `tasks/simplified_watch_assembly/`. Compare the case diameter with a typical wristwatch and describe any separate changes to the gripping surfaces.

To rename a task, move its folder and update `task.id` together. Edit `task.name` independently. Keep the selected evaluation, its receipt and the evaluated commit in the branch history. Describe the rename in the PR. A metadata-only change requires no new reference or model run.

## What to include

| Path inside the task | Purpose |
|---|---|
| `task.toml` | Folder ID, human-readable name, version, station, positive time limit in seconds, ordered goal labels and selected evaluation ID |
| `scene.py` | Implement `setup(label)` for initial and every declared label |
| `images/initial.png` | Initial frame in the live camera configuration |
| `images/<label>.png` | One RGB PNG per declared goal in the specified order |
| `score.py` | Define fractional progress over privileged state and history |
| `reference.py` | Solve the task through the public robot motion interface |
| `README.md` | Explain intent, what the images specify, stage credit, equivalences, failure cases, known limitations and asset permissions |
| `submission.json` | Current verification summary and receipt for the selected run |
| `assets/rollout-final.png` | Full final video frame of the selected qualifying model run, for review only |
| `assets/` | Local task resources when needed |
| `sim/changes.patch`, `sim/reason.md` | Only when the default Newton behavior needs a task-specific change |

The author sets the time limit for everyone. Use the same assets across views. Use `Scene(camera=None)` for the initial layout and preserve the station's calibration, full frame and resolution in every raw observation. The model may crop or zoom an image after receiving it. See [authoring](docs/authoring.md) for signatures and units.

## Choosing goal images

Use goal images to make the required outcome unambiguous. Every task **must include at least one full-frame goal image of the final state**. It must use exactly the same view as `observe()` with the robot at home. Use `Scene(camera=None)` at the station's native resolution. Franka shows the fixed external view. Dual YAM combines the fixed external view and both wrist views in one image. Close-ups and intermediate goals are optional and cannot replace this image.

If that image uniquely specifies the goal, stop. One image of a study desk is enough when it shows where everything belongs. If a materially different, incorrect result would look the same, add only the views needed to tell them apart. For a different angle, change only the external camera. Both YAM wrist mounts stay fixed.

Use an intermediate goal only when the final state hides a required object, position or condition. If tools must occupy specific slots in a closed drawer, show the closed drawer as the final goal. Add just one image of the open drawer with the tools in place and label it **intermediate**.

Leave the actions to the robot. Omit step-by-step instructions, staged demonstrations, galleries of close-ups and separate images for each scoring criterion.

## Renderer setup

Follow the installation steps in the README from the checkout root. Newton uses Python 3.12. The headless renderer requires Python 3.11 with Isaac Sim 5.0.0.0, its extension cache and Warp 1.8.1. Keep those packages separate from Newton's Warp install. If you already have that environment, set `GIB_ISAAC_PYTHON` to its absolute Python executable path and skip creating `.venv-isaac`. The default GPU is device 0. Use `GIB_ISAAC_GPU` to select a different Kit device.

Review the NVIDIA Omniverse license before running the renderer. If you accept its terms, set `OMNI_KIT_ACCEPT_EULA=YES` in your shell for headless execution. Run `gib doctor` to check package versions and `gib preview` to test rendering on your GPU. A failed capture leaves Isaac and Kit logs in the output directory under `renderer/`.

Regenerate images and verification evidence from older renderers before submitting. Compare the new PNGs before using `--save --replace`.

## Develop your task

Start with an empty `franka` or `dual_yam` station. Both use Newton physics and Isaac Sim RTX rendering. Follow the [author guide](docs/authoring.md) to build your scene, reference solution and scorer.

## Verify the reference

After implementing the scene and declaring the labels, write the actual submission PNGs and test your scorer and solution.

```sh
gib preview tasks/my_task --save
gib check tasks/my_task
gib verify tasks/my_task
```

Use `--save --replace` to explicitly replace existing PNGs. Without `--save`, preview writes only to the output directory. Look at the rebuilt images, the reference videos and the privileged records. Check at least one visually plausible incorrect result. Explain how the score treats it. A 0/1 scorer is ineligible. Verification needs a reachable partial score and two full scores. Submit a real robot solution even if you used direct object manipulation during development.

## Model evaluation

`gib eval` and `gib suite` support four agent CLIs. Install your chosen CLI on `PATH`. Use your own GPU and model quota. Run `bash scripts/setup-agent.sh` once per installation.

| CLI | Example selection | Setup |
|---|---|---|
| Codex | `--profile astra-high` | Sign in to Codex with access to `gpt-6.3-astra`. Fast is optional with `--fast`. |
| Claude Code | `--profile opus-high` | Sign in to Claude Code or set `ANTHROPIC_API_KEY` with access to `claude-opus-5-6`. |
| Antigravity | `--agent agy --model "$GEMINI_MODEL"` | Set `GEMINI_API_KEY` and choose a Gemini model supported by your CLI. |
| OpenCode v2 | `--agent opencode --model "$OPENCODE_MODEL"` | Choose a `provider/model` that supports images and tools. See [provider setup](docs/architecture.md#agent-sessions). |

**Commit the task before a model run.** Include the scene, scorer, reference, images, assets, manifest and any simulator patch. Unrelated work elsewhere in the repository can stay uncommitted. Preview and reference verification work while you edit.

```sh
git add tasks/my_task
git commit -m "Prepare my_task for evaluation"
```

For submission, choose **one** of the following. Set `VERIFY_DIR` to the folder printed by `gib verify` or omit `--verification` to verify in the same command.

| Accepted run | Command |
|---|---|
| **Astra-6.3 High x Codex** | `gib eval tasks/my_task --profile astra-high --verification "$VERIFY_DIR"` |
| **Opus-5.6 High x Claude Code** | `gib eval tasks/my_task --profile opus-high --verification "$VERIFY_DIR"` |

Each completed evaluation prints a new folder under `output/`. Look for `"eligible": true` in `report.json`. One valid run with unrounded progress **below 0.4** qualifies. Exactly 0.4 does not. The other models are available for experiments.

## Submit a pull request

You can change assets, images, scoring or other task inputs after evaluation. Choose any qualifying run for this task. Keep its original commit in your branch history so reviewers can reproduce that revision. Squashing or rebasing away the evaluated commit breaks the link.

Copy the last frame of the selected model video into `assets/rollout-final.png` at its original resolution. This file is review evidence. Keep it out of the scene, reference, scorer and model inputs. Adding this frame does not require another run.

Set `EVAL_ID` to the original run folder name under `output/`, including the old task ID if you renamed the task.

```sh
EVAL_ID=261228-114523-my_task-eval-claude-a54db23c2f10
gib submit tasks/my_task --eval "$EVAL_ID"
gib check tasks/my_task --submission
git add tasks/my_task
git commit -m "Submit my_task with its selected evaluation"
```

`gib submit` checks the run files against `evaluation.json` and writes the ID to `[submission] evaluation` in `task.toml`. It creates `submission.json` with the selected run key, evaluated commit, model result and current reference scores. If the task changed, the command verifies the new images, scoring and robot solution. Supply `--verification "$VERIFY_DIR"` to reuse a matching verification. Submission never calls a model.

## PR description

Open a PR containing only the task folder. Use the title `Add task <task_id>: <brief>`, replacing the placeholders with the exact folder ID and a short description. For example, `Add task simplified_watch_assembly: Fit the gear train, bridge and crown`.

Follow the [template](.github/pull_request_template.md) in order.

1. **Task overview** — Give the human-readable task name and describe the physical outcome in one or two sentences.
2. **Why is a goal image needed? (Why isn't language alone enough?)** — Focus on specifying the final state. Give an example of two arrangements a short description could fit. Explain which directions, correspondences or measurements would be awkward to spell out and which view makes them clear. For a tilted cube, a description would have to name the far face, define which edge is up and locate each colour relative to that edge. The views show those relationships together. A sequence of moves answers a different question.
3. **Scene and goals** — Embed the initial scene, every goal in manifest order and the selected model's final frame. Label each [intermediate goal](#choosing-goal-images) explicitly, for example **Goal 1 (intermediate)**. Explain what the final state hides. Caption the model frame with its unrounded progress below 0.4 and what remained incomplete. Use direct image links pinned to the submitted commit so reviewers can inspect all images inline.
4. **Evaluation** — Copy the current reference scores, selected model label and unrounded progress from `submission.json`. Link the evaluated commit and summarize changes since that run.
5. **Score trajectories** — Show how both references and the selected model progressed. Include the start, meaningful gains and losses, and the terminal sample with times or motion numbers and the physical state. Combine matching reference trajectories. If progress stayed flat, show what the robot attempted and why it earned no additional credit. Label scores recomputed on partial histories as offline diagnostics. Only terminal scores are official.
6. **Submission checklist** — Complete all 15 items with evidence, including how the initial layout is supported, the scale comparison and any reason for simplification.

Keep `output/` private, including videos, model traces, credentials and raw records. Maintainers independently verify and rerun accepted tasks.
