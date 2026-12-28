# Review and releases

## Pull requests

The task workflow checks one changed task directory using the base revision of the validator. It checks the new task ID against the base tree, verifies the PR title and reads the manifest, image structure and submission evidence index. Confirm that `task.name` describes the task and that no open contribution claims the same ID. The job does not import task Python, run a model, install task-specific dependencies or provision a GPU.

1. Review the [14 checklist items](../CONTRIBUTING.md#checklist-before-submission). Check the standard initial and raw camera views, ordered goals, intermediate labels and selected model's terminal frame against the score trajectories. Identify what would be hard to specify about the final state in words. Compare key visual and collision dimensions with real objects. A task scaled outside that range needs the `simplified_` prefix and an explanation.
2. Inspect the contributor's scene, reference, scorer and any simulator patch. Check hulls against visible geometry, contacts and friction, rigid part connectivity, gravity after release, collision shortcuts, equivalent solutions, partial credit, score reversibility and misleading wrong states. Require a reason for every physics change. Compare patched and unpatched behavior under fixed actions and with the flexible objects removed.
3. Check out the exact PR state on an isolated GPU host. Run `gib check tasks/<id> --submission` and `gib verify tasks/<id>`. Inspect the image comparisons, videos, score components and partial case. An invalid execution is a failed check.
4. Check the reported run against the [submission criteria](../CONTRIBUTING.md#checklist-before-submission), including the strict progress threshold. Compare the evaluated task, scorer and deadline with the submitted version. Review videos from your own verification and rerun. Authors do not need to share recordings. Keep private run records separate from the public PR.

## Deployment v2 evidence

Use a full Git checkout. The static job validates the receipt against an ancestor of the PR head, even though it executes the validator from the base branch. Preserve the evaluated commit when merging. A shallow checkout, squash or rebase that loses the commit prevents historical verification. The run key checks local consistency. Only an independent evaluation measures model performance on the final version.

Use a fresh verification and model run for v2 when migrating from v1. Rebuild task patches against the new base. Earlier episodes belong to the platform revision that produced them. Replay old decisions there when investigating historical results. A frozen replay cannot be submitted as a new model attempt.

`gib replay` compares the public interface, actual robot schemas, goal states, privileged samples, motion and protection events, target costs, video presentation timestamps and score. `comparison.json` lists the checks. Video packets are checked against the frame index. RTX sampling noise and host timings can vary across runs. `performance.json` reports session time, committed physics, rendering and encoding costs, protection counts and private lookahead statistics. Pre-encoded frames include both compression and mux time. The report separates checkpoint capture, restoration and RTX history rebuild time, and counts discarded complete ticks. These costs can overlap.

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
SIMPLE_RUA_CODEX_FIXTURE=1 SIMPLE_RUA_CLI_FIXTURES=1 python -m unittest discover -s tests
```

The optional fixtures exercise the installed Codex, Claude Code, Antigravity and OpenCode CLIs against loopback servers with isolated homes. They test MCP transport and timing without spending model quota. For a GPU check, install the separate Isaac environment and run `GIB_TEST_ISAAC=1 python -m unittest discover -s tests -p test_isaac.py`. This validates camera projection, the first exposure after a cut, and serial versus speculative execution with rigid bodies, rope, cloth and wrist protection. Run `GIB_TEST_ISAAC=1 python -m unittest discover -s tests -p test_deployment.py` for both stations through the real CLI and MCP transport. The temporary tasks measure gripper motion to exercise the verification harness. They are test fixtures only and are never installed as contributor templates. In a fresh repository, preview both empty stations. In a task checkout, run verify for each reviewed task.
