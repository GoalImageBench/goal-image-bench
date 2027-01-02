# Review and releases

## Branches

Keep `main` as the default branch for the framework and empty stations. Contributors fork only `main` and submit one task at a time to `task`. If a task PR targets `main`, change its base to `task` before review.

Publish framework updates on `main`. The **Sync main into task** workflow merges each published tip into `task` with the collection as the first parent. It checks that the task tree is unchanged and everything outside `tasks/` matches the framework. Keep task history out of `main`.

If a contributor forks during a sync, the PR check waits for their framework revision. If the sync fails, inspect the workflow log and rerun it on `main`. A maintainer can also run `bash scripts/sync-task.sh` from a clean, full checkout of the published `main` tip with push access. After syncing, rerun affected checks. Contributors can keep their original branches and evaluation commits.

Use a merge commit for each accepted task. Keep `task` as the first parent and the reviewed PR head as the second. Run release checks and `gib freeze` from `task` with complete history.

## Pull requests

The task workflow checks one changed task directory using the base revision of the validator. It checks the new task ID against the base tree, requires the selected model's final frame and reads the manifest, image structure and submission evidence index. Title formatting issues produce a warning. Confirm that `task.name` describes the task and that no open contribution claims the same ID. The job does not import task Python, run a model, install task-specific dependencies or provision a GPU.

1. Review the [15 checklist items](../CONTRIBUTING.md#checklist-before-submission). Check that the initial layout is stable and realistic. The author may choose a custom external camera. Confirm that at least one full-frame final goal uses the initial camera with the robot at home. Check the raw observations, ordered goals, intermediate labels and selected model's terminal frame against the score trajectories. Identify what would be hard to specify about the final state in words. Compare key visual and collision dimensions with real objects. A task scaled outside that range needs the `simplified_` prefix and an explanation.
2. Inspect the contributor's scene, reference, scorer and any simulator patch. Check hulls against visible geometry, contacts and friction, rigid part connectivity, gravity after release, collision shortcuts, equivalent solutions, partial credit, score reversibility and misleading wrong states. Require a reason for every physics change. Compare patched and unpatched behavior under fixed actions and with the flexible objects removed.
3. Check out the exact PR state on an isolated GPU host. Run `gib check tasks/<id> --submission` and `gib verify tasks/<id> --video`. Inspect the image comparisons, videos, score components and partial case. The default `gib verify` skips reference videos. To watch just one saved trial, use `gib replay tasks/<id> --run "$VERIFY_DIR/reference-1"`. An invalid execution is a failed check.
4. Confirm that the PR reports the unrounded progress score from one valid [Astra or Opus evaluation](../CONTRIBUTING.md#model-evaluation). Check the model and score against `submission.json`. Compare the evaluated task, scorer and deadline with the submitted version. Review videos from your own verification and rerun. Authors do not need to share recordings. Keep private run records separate from the public PR.

When deciding which PRs to accept, give priority to tasks where either model scores **below 0.4**. A single valid run satisfies the model evaluation requirement at any score, including 0.4 and 1.0.

## Deployment v2 evidence

Use a full Git checkout. The static job validates the receipt against an ancestor of the PR head, even though it executes the validator from the base branch. Preserve the evaluated commit when merging. A shallow checkout, squash or rebase that loses the commit prevents historical verification. The run key checks local consistency. Only an independent evaluation measures model performance on the final version.

Use a fresh verification and model run for v2 when migrating from v1. Rebuild task patches against the new base. Earlier episodes belong to the platform revision that produced them. Replay old decisions there when investigating historical results. A frozen replay cannot be submitted as a new model attempt.

`gib replay` records video and compares the public interface, actual robot schemas, goal states, privileged samples, motion and protection events, target costs, exposure timeline and score. `comparison.json` lists the checks. RTX sampling noise and host timings can vary across runs. `performance.json` reports sample, render and encode counts, session time, committed physics, rendering and encoding costs, and protection events. Historical traces may also contain counters for discarded work. Rendering and encoding can overlap.

## Freeze and evaluate a release

Only put reviewed folders in the release root. Run `gib freeze --root tasks` to write a manifest to the new output directory. Store reviewed manifests in `releases/` and tag the corresponding checkout to preserve all task files and the environment lock. A manifest references those files by digest.

```sh
gib suite releases/<version>.json --root tasks
```

Replace the placeholder with a release file. The suite command uses the operator's GPU and model quota. It checks the frozen platform and every task digest before invoking a model. It starts a separate process for each task and records a local results index after each episode. This keeps task patches independent. Run separate commands on separate hosts or GPUs for independent tasks. The one-off eval command also works without a release manifest. No maintainer service allocates compute.

## Test the software

```sh
uv sync --frozen
source .venv/bin/activate
python -m unittest discover -s tests
SIMPLE_RUA_CODEX_FIXTURE=1 SIMPLE_RUA_CLI_FIXTURES=1 QWEN_ADAPTER_CLI="$(command -v qwen)" python -m unittest discover -s tests
```

The optional fixtures exercise the [seven pinned CLIs](harness-adapter.md#implemented-linux-modes) against loopback servers with isolated homes. Install all seven on `PATH` for full coverage. Check the skip list for missing clients. To run just these cases, append `-p 'test_adapter_*.py'`. The fixtures test MCP transport and timing without spending model quota. A fixture run is ineligible for submission.

For a GPU check, install the separate Isaac environment and run `GIB_TEST_ISAAC=1 python -m unittest discover -s tests -p test_isaac.py`. This validates camera projection, explicit scene resets and agreement between uninterrupted and partitioned advancement through a protection event with rigid bodies, rope and cloth. Run `GIB_TEST_ISAAC=1 python -m unittest discover -s tests -p test_deployment.py` for both stations through the real CLI and MCP transport. The temporary tasks measure gripper motion to exercise the verification harness. They are test fixtures only and are never installed as contributor templates. In a fresh repository, preview both empty stations. In a task checkout, run verify for each reviewed task.

### Reference verification timing

We ran each fixture twice on one shared RTX PRO 6000 Blackwell Max-Q at framework commit `7b6181a`, first with default verification and then with `--video`. Each command rebuilt and checked the same two static images, then executed two independent full solutions. Times are measured wall seconds. Total includes setup, execution, scoring and teardown. Frame counts cover the trials, including the independent partial solution when present.

| Fixture | Mode | Setup | Partial | Run 1 | Run 2 | Total | Samples | Rendered | Encoded |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Franka | Video | 49.44 | 19.24 | 18.88 | 18.09 | 109.37 | 214 | 214 | 214 |
| Franka | Default | 45.04 | 13.07 | 9.76 | 10.11 | 81.25 | 214 | 3 | 0 |
| Dual YAM | Video | 58.26 | Prefix | 70.33 | 67.57 | 200.00 | 786 | 786 | 786 |
| Dual YAM | Default | 49.83 | Prefix | 18.79 | 17.02 | 89.85 | 786 | 2 | 0 |

Franka executed two timed gripper commands and a separate one-command partial solution. Dual YAM played the first three prerecorded spring bouquet segments in a simple marker scene for 13.04 simulated seconds per trial. Both modes produced identical action ticks, state and contact records, sampling timelines, events and scores. We decoded all 1,000 recorded frames and checked their presentation times. Setup varies with load. These measurements apply to the two fixtures only.
