# Submit one task

Use your own RTX GPU and model quota. Submit one task per pull request. Keep all changes in one folder under `tasks/`.

## Checklist before submission

### Task design

- [ ] **Goal image necessity** — I can point to a detail in the goal image that would be difficult to specify precisely in words alone.
- [ ] **Meaningful challenge** — The robot must infer how to reach the pictured outcome through physical manipulation.
- [ ] **Goal clarity** — The images show the relationships that determine the score. I included extra angles or intermediate views where needed.

### Simulation quality

- [ ] **Visual fidelity** — The geometry, materials and scale look realistic in the robot's camera views.
- [ ] **Physical realism** — I reviewed the run locally and checked that contacts, grasping and release behave plausibly.
- [ ] **Feasibility** — The selected robot could reasonably perform the task on a real tabletop.

### Evaluation

- [ ] **Reference solution** — My solution scored **1.0 in two independent runs** within the deadline using only public robot actions.
- [ ] **Scoring quality** — My scorer awards meaningful partial credit, handles equivalent solutions and rejects a plausible incorrect outcome I tested.
- [ ] **Model difficulty** — I completed one validated run with **Astra-6.3 High x Codex** or **Opus-5.6 High x Claude Code**. Its unrounded progress was **below 0.4**. [Check current model support](#model-evaluation).

### Submission

- [ ] The task includes all required files and assets. Its scene code reproduces the initial PNG and every goal PNG.
- [ ] I documented asset sources and redistribution permissions, and explained any custom Newton patch.
- [ ] `gib check tasks/my_task --submission` passed for the revision in this PR.

Keep reference and model videos local. You do not need to upload or link them.

## What to include

| Path inside the task | Purpose |
|---|---|
| `task.toml` | Folder ID, version, station, positive time limit in seconds, ordered goal labels and selected evaluation ID |
| `scene.py` | Implement `setup(label)` for initial and every declared label |
| `images/initial.png` | Initial frame in the live camera configuration |
| `images/<label>.png` | One RGB PNG per declared goal in the specified order |
| `score.py` | Define fractional progress over privileged state and history |
| `reference.py` | Solve the task through the public robot motion interface |
| `README.md` | Explain intent, what the images specify, stage credit, equivalences, failure cases, known limitations and asset permissions |
| `submission.json` | Current verification summary and receipt for the selected run |
| `assets/` | Local task resources when needed |
| `sim/changes.patch`, `sim/reason.md` | Only when the default Newton behavior needs a task-specific change |

The author sets the time limit for everyone. Use the same assets across views. The initial external calibration drives live observations. Goal views may show different configurations or details with independent external calibrations. Both YAM wrist mounts are fixed. Neither station accepts wrist overrides. See [authoring](docs/authoring.md) for signatures and units.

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

Use the folder name as the ID. Replace this example with your own.

```sh
EVAL_ID=261228-114523-my_task-eval-claude-a54db23c2f10
gib submit tasks/my_task --eval "$EVAL_ID"
gib check tasks/my_task --submission
git add tasks/my_task
git commit -m "Submit my_task with its selected evaluation"
```

`gib submit` checks the run files against `evaluation.json` and writes the ID to `[submission] evaluation` in `task.toml`. It creates `submission.json` with the selected run key, evaluated commit, model result and current reference scores. If the task changed, the command verifies the new images, scoring and robot solution. Supply `--verification "$VERIFY_DIR"` to reuse a matching verification. Submission never calls a model.

Open a PR containing only the task folder. Use the current reference scores and the historical model score from `submission.json`. Keep `output/` private, including videos, model traces, credentials and raw records. Maintainers independently verify and rerun accepted tasks.
