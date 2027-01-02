# gib.deployment.v2

**Required simulator and renderer** — Both Franka and dual YAM use Newton + Isaac Sim RTX. This applies to every goal, initial image, external and wrist observation, reference run, evaluation and replay. The platform fixes the rendering pipeline. Missing RTX support is a hard error. Simulation patches cannot override this choice. Submissions must identify `simulator = "newton"` and `renderer = "IsaacSimRTX"`.

## Public interface

Every submission selects one official station and supplies a nonempty ordered list of goals. The model receives the re-rendered goals in that order followed by the actual initial observation. Each goal carries its own label, image path and external camera calibration. `observe_goal()` defaults to the first goal. Specify a 1-based index or a label to review a particular goal. The initial external camera drives the live view. Wrist mounts and observation layout belong to the station.

The official station declares its tools and argument models. The same declarations govern MCP, permissions, batch actions, reference validation and frozen requests. Both stations have IK. Dual YAM requires an arm selector for IK and a complete synchronized 14-value waypoint for each move. Only Franka exposes a separate gripper command.

## Whole-robot protection

Newton advances at two 2 ms drive intervals per control cycle. After each drive interval the platform measures each wrist's gravity-compensated force magnitude in newtons. Internal solver subdivisions leave this cadence unchanged. The limit applies to arm motions, grasping, idle holds and retreats.

At or above 50 N on any wrist, interrupt the whole station, cancel pending motion and hold measured jaw openings. Attempt to retrace the last 100 ms of measured arm joint positions on a shared, rate-limited clock. Use the available history at startup. A retreat consumes evaluation time. Objects keep moving under contact and gravity, cameras continue exposing, and the video retains the maneuver. The interrupted action cannot resume automatically. A batch ends on interruption.

An impact during a retreat never starts a nested retreat. Ten consecutive overloaded intervals during retreat cause a protective hold. Also hold if the trajectory is infeasible or arm tracking error exceeds 0.06 rad after 125 settling ticks. The next normal motion requires completion of protection and a below-limit reading. Motion requests during protection are rejected. The deadline still ends the episode. The latest protection event is visible in observations and all confirmed events are recorded for replay. Task scoring determines the effect on progress.

## Time and delivery

The shared SimpleRUA scheduler inherits the AsPictured clock. Each evaluation has three distinct durations. Host wall time includes computation, launch and transport. Physics advances in 4 ms control ticks with two 2 ms drive updates each. The evaluation clock starts at the initial observation and accounts for response generation, motion and observation dependencies in integer nanoseconds. The model sees elapsed and remaining evaluation time using clock().

The [Harness Adapter](../docs/harness-adapter.md) identifies each inference attempt, the commands it emits, its native end and the conditions that release dispatch and resumption. Calls may stream before a response ends or wait for the entire response. A client may have several outstanding RPCs. Charge time spent in the service and the Harness after each prerequisite is met. A delayed log or slow simulation cannot add time to the measured interval. Commands must arrive in nondecreasing deployment order. The actuator serves motions in order while independent observations can sample during a motion. A control tick completes before an equal-time exposure. The deadline takes precedence at equality.

Cameras expose at 30 Hz. A frame is available after 10 ms and can be at most 100 ms old at request time. Motion feedback cannot show a frame taken before the end of that motion. The action and state ledger ends at submission or the task deadline.

Live evaluations, references and replays use the same forward-only driver. While the next tool time is unknown, the worker waits. Once the decision source establishes the next boundary, the driver computes the intervening control ticks and camera exposures in order. Time spent computing those ticks or waiting for evidence on the host does not change their deployment timestamps.

Live evaluations, replays and `gib verify --video` render each confirmed sample once and queue it for video encoding. By default, precomputed reference actions only require pixels for the initial and goal checks and the first physical frame of each trial. All later exposures retain their timing, state, contacts and protection events, including the wait for motion feedback. Both modes require two full scores and a reachable partial score.

The model, its official API service and its Harness are evaluated together. Measured service and network latency count, including time to the first executable tool call. Simulator throughput affects the host duration of the run.

## Audit and eligibility

Every executed run-tool script is archived and charged, including failures. Online tool time for scripts is zero. After the episode the evaluator serializes audit jobs per user on the host, reconstructs inputs and runs three complete rounds on two available logical CPUs with single-threaded numerical libraries. The first round with the median **total** determines script cost. The inclusive budget is `time_limit_s * 20_000_000` nanoseconds. The 420 s and 900 s limits therefore give 8.4 s and 18 s respectively.

Each replay starts in an independent snapshot of the original working directory. The recording preserves the exact command. When it begins with a literal `cd <original-work-directory> && ` using the shell-quoted recorded path, replay binds that initial `cd` to the restored directory. Paths elsewhere in the command are left untouched. Every call in every round must return the same exit code as the live call, including nonzero codes. A mismatch stops the audit before it can issue a timing report.

When packaging a streaming run, retain the local `trace/session.jsonl`. The packer compares each trial with the original tool results and verifies which trial supplied the script times. Keep this log private.

The report preserves online_ns, reference_ns, script_ns and script_count. Repricing scripts can increase reference_ns past the deadline. That alone does not invalidate a run. A script total above budget does. Time audits from different machines are local measurements. Maintainers remeasure on their reference hardware.

The model can use only published robot observations, calibration, actions and registered utilities. The online evaluation records permissions, model, reasoning effort and tier evidence. Official runs use this clock. Codex Fast is optional. A missing default-tier label is recorded as null. Explicit Fast requests need a matching priority or fast receipt. The task author pays for their own model use.

Task submissions require one valid **Astra-6.3 High x Codex** or **Opus-5.6 High x Claude Code** evaluation. Report its unrounded progress score in the PR. The full range from 0 to 1 is eligible. See the [review guide](../docs/review.md#pull-requests) for how reviewers use the score.

Formal evaluation requires committed task inputs. The `gib.evaluation.v1` receipt identifies the commit, evaluated task digest, engine and CLI versions, timing and evidence hashes. The `gib.submission.v3` packet combines one chosen historical receipt with current image and reference validation. Check model progress and timing against the evaluated commit’s settings. Check reference scores and images against the PR revision. The historical score makes no claim about the performance of a later revision.

### SSH contributor runs

For task admission only, [SSH evaluations](../CONTRIBUTING.md#ssh-contributor-runs) use the `gib.contributor.v1` receipt with `run_type=contributor`, `execution_mode=ssh` and `timing_mode=serial`. The Linux host measures elapsed monotonic time from each outgoing observation or reply to the next incoming request or completion. The opening interval includes client startup. Transport and CLI shutdown count. No client timestamp enters this calculation. Calls execute one at a time on the existing deployment driver, with the same task deadline, camera, physics, scoring and script budget. The client still supplies native model and tool evidence. The simplified clock cannot reconstruct overlap between model generation and tool execution. These results are excluded from official comparisons and release scores.
