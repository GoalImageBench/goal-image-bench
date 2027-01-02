"""Deployment rules. Static task validation imports only the standard library."""

DEPLOYMENT = "gib.deployment.v2"
SUBMISSION = "gib.submission.v3"
EVALUATION = "gib.evaluation.v1"
CONTRIBUTOR = dict(run_type="contributor", execution_mode="ssh", timing_mode="serial")
REMOTE_EVALUATION = "gib.contributor.v1"
RELEASE = "gib.release.v2"
CONTROL_HZ = 250
CAMERA_HZ = 30
LIMIT_N = 50.0
HISTORY_MS = 100
DRIVE_MS = 2
# Reject sustained overload during a retreat, allowing the initial impact to decay.
OVERLOAD_SAMPLES = 10
SETTLE_TICKS = 125
POSITION_TOLERANCE = 0.06
POLICY = dict(
    limit_n=LIMIT_N,
    history_ms=HISTORY_MS,
    sample_ms=DRIVE_MS,
    overload_samples=OVERLOAD_SAMPLES,
    settle_ticks=SETTLE_TICKS,
    tolerance_rad=POSITION_TOLERANCE,
    scope="whole_embodiment",
    gripper="hold_measured",
)
EVIDENCE = (
    "entry.json",
    "verification.json",
    "trace/permissions.json",
    "trace/invocation.json",
    "trace/decisions.json",
    "trace/target_costs.json",
    "trace/robot_tools.json",
    "trace/interface.json",
    "script_audit.json",
    "timing.json",
    "frames.jsonl",
    "events.jsonl",
    "goals.json",
    "score.json",
    "video/timeline.jsonl",
    "video/scene.mp4",
)
