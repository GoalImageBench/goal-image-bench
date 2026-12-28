<h1 align="center">Goal Image Bench</h1>

<p align="center">
  Given a goal image, Robot Use Agents (RUAs) can now accomplish complex, long-horizon manipulation tasks.<br>
  <strong>But where are their limits?</strong><br>
  <strong>And how long would it take them to complete these tasks in the real world?</strong>
</p>

**Goal Image Bench** is a community-built benchmark for robotic manipulation in simulation. We measure how much of a visual goal an agent can achieve and how long a person would have to wait.

We’re collecting the first set of tasks. [Contribute a task](#contribute-a-task) · [Author guide](docs/authoring.md) · [Evaluation protocol](protocols/deployment-v2.md)

## From a picture to a plan

Imagine showing a robot a photo of your desk and asking it to *put everything back like this*. The picture tells it which way the notebook should face, where the cables belong and how much space to leave for writing. Swap in a photo of the same desk set up for a video call, and the robot has a different job.

The hard part is working backward from the result. A part that belongs at the top of an assembly may have to come off first to make room underneath. Pulling one end of a cable can undo a loop the robot just made. The agent has to choose a sequence of grasps, watch what actually moves and recover when a step goes wrong.

Each task starts with a live camera view and one or more goal images. The agent controls a simulated robot and receives updated images and robot state as it acts. A second angle can reveal a hidden connection.

**Can the agent infer the missing steps from the finished object alone?** We can test this by keeping the starting scene and final goal fixed, then repeating the task with an extra image of an intermediate step.

## How long would you wait?

If your meeting starts in five minutes, a perfectly arranged desk after ten minutes is still too late.

Each task has a deadline and a **progress score from 0 to 1**. Together, progress and elapsed time tell us how far the robot got before the deadline and how quickly it finished when it succeeded. The scorer can inspect physical state and contact history hidden from the agent, so it can distinguish a stable assembly from one the gripper is still holding up.

We estimate how long a person would wait for a real robot using a shared [evaluation clock](protocols/deployment-v2.md) in simulation. Model reasoning, camera feedback and robot motion all take time. The clock counts overlapping work once and excludes delays from running the simulator.

## Contribute a task

What can you show a robot in a picture that it still struggles to do? Start with an empty station and design your own scene, goal images, deadline and scoring rules.

| Station | Robot | Cameras |
| --- | --- | --- |
| `franka` | One Franka Panda with an 80 mm Panda Hand | External view |
| `dual_yam` | Two I2RT YAM arms | External view and two fixed wrist cameras |

Both stations use **Newton** for physics and **Isaac Sim RTX** for rendering. Keep the station cameras fixed for the initial scene and raw observations. Goal images can use separate external views. You can work with rigid objects, ropes and cloth. If your task needs different rope or cloth dynamics, you can include a [task-specific Newton patch](docs/architecture.md#a-task-specific-newton-patch).

### What makes a good task?

- **The image matters.** The goal shows a shape, arrangement or spatial relationship that would be difficult to specify precisely in words alone.
- **The scale makes sense.** Use plausible real-world dimensions. If you enlarge or shrink objects beyond that range, [prefix the task ID with `simplified_`](CONTRIBUTING.md#asset-scale-and-task-names) and explain why.
- **The robot can solve it.** Your reference solution scores **1.0 twice** using only public robot commands.
- **Progress is measurable.** A reachable intermediate state earns meaningful partial credit.
- **The task is challenging.** One validated run with **Astra-6.3 High x Codex** or **Opus-5.6 High x Claude Code** scores **below 0.4** before rounding.

[View the full submission checklist](CONTRIBUTING.md#checklist-before-submission) · [Check current model support](CONTRIBUTING.md#model-evaluation)

### Get started

Use Linux x86-64, an NVIDIA RTX GPU with a compatible driver, Git, uv and Python 3.12. The renderer runs in a separate Python 3.11 environment. See [renderer setup](CONTRIBUTING.md#renderer-setup) for the NVIDIA license step or to reuse an existing installation. If you plan to submit a task, clone your fork. Preview and verification require no model account.

```bash
git clone https://github.com/ru-arcl/goal-image-bench.git
cd goal-image-bench
uv sync --frozen
uv venv --python 3.11 .venv-isaac
uv pip install --python .venv-isaac/bin/python --extra-index-url https://pypi.nvidia.com \
  'isaacsim[all,extscache]==5.0.0.0'
uv pip install --python .venv-isaac/bin/python 'warp-lang==1.8.1'
source .venv/bin/activate
gib doctor
gib new my_task --name "Assemble a wooden toy" --station dual_yam
gib preview tasks/my_task
```

Choose a unique lowercase snake_case ID for the folder and a descriptive `--name` for readers. Use `--station franka` for a single arm. The first preview may take a few minutes to compile shaders.

Follow the [author guide](docs/authoring.md) to implement your task. Include the initial image and every goal image alongside the code that reproduces them. Verify the task on **your own GPU** and evaluate it using **your own model quota**. Open **one pull request per task**. Maintainers independently verify and rerun tasks before publishing results.

<details>
<summary><strong>Verify, evaluate and submit</strong></summary>

For third-party tasks, start with `gib check`. It reads the package without running task code. Review and isolate unfamiliar Python and physics patches before preview or verification.

```bash
gib preview tasks/my_task --save
gib check tasks/my_task
gib verify tasks/my_task
```

Verification rebuilds the images, checks the live starting frame, runs the reference twice and tests for partial credit. Inspect the videos and test a plausible wrong result against your scorer.

Install one of the [supported agent CLIs](CONTRIBUTING.md#model-evaluation). The script sandbox requires Linux Landlock and Python 3.12 at `/usr/bin/python3`. Set `VERIFY_DIR` to the folder printed by `gib verify`. Run the setup script once, then commit your task before using model quota.

```bash
bash scripts/setup-agent.sh
git add tasks/my_task
git commit -m "Prepare my_task for evaluation"
gib eval tasks/my_task --profile astra-high --verification "$VERIFY_DIR"
```

Use `--profile opus-high` for Claude Code. You can also [evaluate Gemini and OpenCode](CONTRIBUTING.md#model-evaluation).

Pick one qualifying run. Set `EVAL_ID` to its folder name under `output/`.

```bash
gib submit tasks/my_task --eval "$EVAL_ID"
gib check tasks/my_task --submission
```

You can keep improving the task after the evaluation. The selected run stays tied to its Git commit. The reference and image checks apply to the task you submit. Keep that commit in the PR history and include only `tasks/my_task/` with its images, `task.toml` and generated `submission.json`. Keep videos and raw runs local.

</details>

<details>
<summary><strong>Replay or rescore a saved run</strong></summary>

Check out the commit recorded in `evaluation.json` and set `RUN_DIR` to the saved evaluation directory. Neither command calls the model.

```bash
gib rescore tasks/my_task --run "$RUN_DIR"
gib replay tasks/my_task --run "$RUN_DIR"
```

</details>

[Architecture](docs/architecture.md) · [Review and releases](docs/review.md) · [Asset sources and licenses](THIRD_PARTY.md)
