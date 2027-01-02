"""Public boundary between a trusted environment and one SimpleRUA episode.

Create a fresh environment for each episode. Only task instructions, robot
conventions, public state, pixels and execute() responses reach the agent.
"""
import time
from collections.abc import Iterator
from contextvars import ContextVar
from dataclasses import dataclass, field
from threading import Event as StopEvent
from typing import TYPE_CHECKING, Protocol

from .system import host

if TYPE_CHECKING:
    from numpy import ndarray
    from .tools.catalog import ToolSpec

bridge_call = ContextVar("bridge_call", default=None)  # Private, never part of tool arguments.

MOTIONS = ("move_j", "move_l", "move_xyzyaw", "gripper")



@dataclass(frozen=True)
class Goal:
    label: str
    image: "ndarray"
    calibration: dict
    wrist_rgb: "ndarray | None" = None

    def public(self, index):
        name = "goal.png" if index == 1 else f"goal_{index}.png"
        data = dict(index=index, label=self.label, image_path=f"../obs/{name}", camera=self.calibration)
        if self.wrist_rgb is not None:
            data["wrist_image_path"] = f"../obs/wrist/{name}"
        return data


@dataclass(frozen=True)
class TaskSpec:
    task_id: str
    instruction: str | None
    robot: str | dict                # Public, fixed coordinates, limits and conventions
    start: "ndarray"                 # RGB uint8 H x W x 3, immutable once published
    fps: int
    goals: tuple[Goal, ...] = ()
    tools: dict[str, "ToolSpec"] = field(default_factory=dict)
    policy: str | None = None        # Optional scripted baseline, module:function
    metadata: dict = field(default_factory=dict)  # Recording only

    def goal_list(self):
        return tuple(goal.public(i) for i, goal in enumerate(self.goals, 1))

    def goal_at(self, index=None, label=None):
        if index is not None and label is not None:
            raise ValueError("Choose either index or label")
        if label is None and index is None:
            index = 1
        for goal in self.goal_list():
            if (type(index) is int and index == goal["index"]) or label == goal["label"]:
                return goal
        raise ValueError("Unknown goal index or label")

    def __post_init__(self):
        if not self.task_id or not isinstance(self.fps, int) or self.fps <= 0:
            raise ValueError("Expected task_id and a positive fps")
        if not (self.instruction or "").strip() and not self.goals:
            raise ValueError("Expected an instruction or a goal image")
        if len({g.label for g in self.goals}) != len(self.goals):
            raise ValueError("Duplicate goal label")
        images = (self.start, *(g.image for g in self.goals))
        for image in images:
            if image.ndim != 3 or image.shape[2] != 3 or image.dtype.name != "uint8" or not image.size:
                raise ValueError("Expected a nonempty uint8 RGB image")
        if any(n % 2 for n in self.start.shape[:2]):
            raise ValueError("Video dimensions must be even")

    def get_robot_spec(self):
        return {"description": self.robot} if isinstance(self.robot, str) else self.robot


@dataclass(frozen=True)
class Evaluation:
    """Environment-owned payload. Only terminated requests an early stop."""
    success: bool | None = None
    metrics: dict = field(default_factory=dict)
    terminated: bool = False
    reason: str | None = None

    def __post_init__(self):
        if self.success is not None and not isinstance(self.success, bool):
            raise TypeError("Environment success must be bool or None")
        if not isinstance(self.terminated, bool) or not isinstance(self.metrics, dict):
            raise TypeError("Expected a boolean terminated flag and a metrics dictionary")


@dataclass(frozen=True)
class Frame:
    tick: int
    rgb: "ndarray | None"            # None repeats the preceding RGB only when encoding video
    state: dict                      # Public robot measurements at this tick
    evaluation: Evaluation | None = None
    step: int = 0
    moving: bool = False
    paused_ns: int = 0               # Cumulative excluded duration on this clock
    wall_ns: int = field(default_factory=time.time_ns)
    mono_ns: int = field(default_factory=host.frame_clock)
    gripper_gap_m: float | None = None  # Optional replay measurement, independent of state keys
    host: dict | None = None          # Private monotonic timestamps, never part of state
    target_ns: int | None = None     # Optional independent presentation and scoring clock
    terminal: bool = False
    wrist_rgb: "ndarray | None" = None  # Optional separate view from the same exposure


@dataclass(frozen=True)
class Event:
    kind: str
    tick: int
    data: dict = field(default_factory=dict)
    wall_ns: int = field(default_factory=time.time_ns)
    mono_ns: int = field(default_factory=time.monotonic_ns)


@dataclass(frozen=True)
class MotionResult:
    step: int
    end_tick: int
    motion: str = "completed"
    waypoint: int = 1
    detail: str = ""


class Environment(Protocol):
    spec: TaskSpec

    def stream(self, stop: StopEvent) -> Iterator[Frame | Event]:
        """Advance continuously in real time, yielding samples and timed events."""
        ...

    def execute(self, tool: str, arguments: dict) -> MotionResult | dict:
        """One blocking robot call on a separate thread while stream() advances."""
        ...

    def close(self) -> None:
        """Stop workers and release pending calls, including on agent failure."""
        ...
