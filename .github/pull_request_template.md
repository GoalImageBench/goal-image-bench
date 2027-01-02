<!-- For a task submission, choose GoalImageBench/goal-image-bench:task as the base.
Start your branch from main in your fork. Framework changes target main.
Title format: Add task <task_id>: <brief>
Use the exact, unique, lowercase snake_case folder ID, including simplified_ when required.
Replace the prompts below and keep videos, private traces and raw run files local. -->

## Task overview

<!-- Give the human-readable task.name and describe the physical goal in one or two sentences.
Link the reference actions, scorer and submission.json at the PR head commit. -->

## Why is a goal image needed? (Why isn't language alone enough?)

<!-- Describe the final arrangement. Which two outcomes could match a short instruction?
Which orientation, spacing or correspondence would take a long description?
Point to the view that makes the distinction clear. Focus on specifying the final state. -->

## Scene and goals

<!-- Embed full-resolution PNGs from this PR in the order below. Replace OWNER, REPO, SHA, TASK and LABEL.
The initial layout sets the live external camera, which may be custom. Include at least one
full-frame final goal from that same view with the robot at home. -->

**Initial scene**

![Initial scene](https://raw.githubusercontent.com/OWNER/REPO/SHA/tasks/TASK/images/initial.png)

<!-- Repeat for every goal in manifest order. Unmarked goals show the final state.
For an earlier stage, use a label such as **Goal 1 (intermediate)** and explain what it reveals. -->

**Goal 1**

![Goal 1](https://raw.githubusercontent.com/OWNER/REPO/SHA/tasks/TASK/images/LABEL.png)

**Selected model rollout · Final frame** — <!-- Give the unrounded score, elapsed time and what the robot accomplished. -->

![Selected rollout final frame](https://raw.githubusercontent.com/OWNER/REPO/SHA/tasks/TASK/assets/rollout-final.png)

## Evaluation

<!-- One valid model run is enough. We welcome any score from 0 to 1.
Copy the model label and all three scores from submission.json. -->
- **Model** — <!-- Astra-6.3 High x Codex or Opus-5.6 High x Claude Code -->
- **Evaluated commit** — <!-- Link the exact Git commit. -->
- **Changes since the selected evaluation** — <!-- Summarize any changes or write "None". -->

| Run | Progress (unrounded) | Episode time (s) | Public motions |
| --- | ---: | ---: | ---: |
| Current reference 1 | | | |
| Current reference 2 | | | |
| Selected evaluation | | | |

## Score trajectories

<!-- Include the start, meaningful gains and losses, and the terminal sample.
If progress stayed flat, explain the attempts. Identify any intermediate scores computed offline.
Use a separate table for each reference if their trajectories differ. -->

### Current reference runs

| Time (s) | Motion | Physical state | Progress |
| ---: | ---: | --- | ---: |
| 0 | 0 | Initial | |
| | | | |
| | | Terminal | |

### Selected model run

| Time (s) | Motion | Physical state | Progress |
| ---: | ---: | --- | ---: |
| 0 | 0 | Initial | |
| | | | |
| | | Terminal | |

## Submission checklist

<!-- Complete all 15 items with task-specific evidence. For the scale item, report key dimensions.
If you used simplified_, state the original and simulated sizes and why you changed them.
For initial state stability, describe how objects that could tip, slide or roll are supported. -->

- [ ] **Goal image necessity** — I explained above why language alone would make this goal difficult to specify.
- [ ] **Meaningful challenge** — The robot must infer how to reach the pictured outcome through physical manipulation.
- [ ] **Goal clarity** — The images show the relationships that determine the score. I included extra angles or intermediate views where needed.
- [ ] **Visual fidelity** — The geometry and materials look realistic in the robot's camera views.
- [ ] **Real-world asset scale** — I checked the assets against plausible real-world dimensions. For any enlargement or reduction outside that range, I used the `simplified_` task prefix and explained the scale change and its reason here.
- [ ] **Initial state stability** — I verified that the starting arrangement is realistic and that every object has stable support before the robot acts.
- [ ] **Physical realism** — I reviewed the run locally and checked that contacts, grasping and release behave plausibly.
- [ ] **Feasibility** — The selected robot could reasonably perform the task on a real tabletop.
- [ ] **Reference solution** — My solution scored **1.0 in two independent runs** within the deadline using only public robot actions.
- [ ] **Scoring quality** — My scorer awards meaningful partial credit, handles equivalent solutions and rejects a plausible incorrect outcome I tested.
- [ ] **Model evaluation** — I completed one validated run with **Astra-6.3 High x Codex** or **Opus-5.6 High x Claude Code** and reported its unrounded progress score in this PR.
- [ ] **Required files and images** — The task folder is at most 25 MiB and includes the code, assets, receipt and review frame. The scene reproduces the initial PNG and every goal PNG.
- [ ] **Asset provenance** — I documented asset sources and redistribution permissions, and explained any custom Newton patch.
- [ ] **Submission check** — `gib check tasks/my_task --submission` passed for the revision in this PR.
- [ ] **Evaluated commit in branch history** — The selected evaluation's Git commit is an ancestor of the submitted revision.
