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

A request has a response interval and a serial sequence of tools. A streamed command keeps its original send offset if it precedes response completion. A later send is aligned to the end of that response. The next request waits for both branches. The driver waits for response telemetry when necessary and rejects inconsistent timestamps. Delayed telemetry and host stalls do not become extra action time. A control tick completes before an equal-time exposure. The deadline takes precedence at equality.

Cameras expose at 30 Hz. A frame is available after 10 ms and can be at most 100 ms old at request time. Motion feedback cannot show a frame taken before the end of that motion. The action and state ledger ends at submission or the task deadline. Live evaluations on both official stations support tentative simulation at up to 0.95× within an 8 s window. The window pauses at 32 MiB of encoded packets or 128 MiB of estimated private snapshot and sample data. RGB delivery and encoder queues have independent slot limits. A call commits only the valid prefix. A predicted protection event stops speculation before the event can be published. The confirmed simulation determines whether protection occurs.

Only a cut that invalidates rendered exposures resets RTX and starts a new video prediction chain. Replay ray-tracing history from valid scene samples. Reference actions and frozen requests always run serially.

Live evaluations use lookahead by default with stock Newton physics. Every task with a physics patch defaults to serial execution, even when it declares restoration support. Enabling lookahead on a patch requires both `gib eval --lookahead` and a validated [restoration implementation](../docs/architecture.md#optional-idle-restoration-for-flexible-solvers). Use `--no-lookahead` to force serial scheduling.

## Audit and eligibility

Every executed run-tool script is archived and charged, including failures. Online tool time for scripts is zero. After the episode the evaluator serializes audit jobs per user on the host, reconstructs inputs and runs three complete rounds on two available logical CPUs with single-threaded numerical libraries. The round with the median **total** determines script cost. The inclusive budget is `time_limit_s * 20_000_000` nanoseconds. The 420 s and 900 s limits therefore give 8.4 s and 18 s respectively.

The report preserves online_ns, reference_ns, script_ns and script_count. Repricing scripts can increase reference_ns past the deadline. That alone does not invalidate a run. A script total above budget does. Time audits from different machines are local measurements. Maintainers remeasure on their reference hardware.

The model can use only published robot observations, calibration, actions and registered utilities. The online evaluation records permissions, model, reasoning effort and tier evidence. All four agent sessions use this clock. Task admission requires one valid **Astra-6.3 High x Codex** or **Opus-5.6 High x Claude Code** evaluation with unrounded progress strictly below 0.4. Codex Fast is optional. A missing default-tier label is recorded as null. Explicit Fast requests need a matching priority or fast receipt. The task author pays for their own model use.

Formal evaluation requires committed task inputs. The `gib.evaluation.v1` receipt identifies the commit, evaluated task digest, engine and CLI versions, timing and evidence hashes. The `gib.submission.v3` packet combines one chosen historical receipt with current image and reference validation. Check model progress and timing against the evaluated commit’s settings. Check reference scores and images against the PR revision. The historical score makes no claim about the performance of a later revision.
