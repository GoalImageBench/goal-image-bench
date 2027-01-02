"""A station has no per-episode mutable state."""

from abc import ABC, abstractmethod
from typing import Annotated, Literal

from pydantic import Field, create_model, model_validator
from simple_rua.tools.catalog import Arguments, ToolSpec


class PoseIK(Arguments):
    x: float
    y: float
    z: float
    yaw: float | None = None
    quat_wxyz: Annotated[list[float], Field(min_length=4, max_length=4)] | None = None

    @model_validator(mode="after")
    def orientation(self):
        if (self.yaw is None) == (self.quat_wxyz is None):
            raise ValueError("Provide either yaw or a four-component quat_wxyz")
        return self


def kinematic_tools(size, *, dual=False):
    arm = {"arm": (Literal["left", "right"], ...)} if dual else {}
    joints = Annotated[list[float], Field(min_length=size, max_length=size)]
    yaw = Annotated[list[float], Field(min_length=4, max_length=4)]
    quat = Annotated[list[float], Field(min_length=7, max_length=7)]
    ik = create_model("IK", __base__=PoseIK, seed=(joints | None, None), **arm)
    fk = create_model("FK", __base__=Arguments, joints=(joints, ...), **arm)
    many_ik = create_model(
        "BatchIK",
        __base__=Arguments,
        poses=(list[yaw | quat], Field(min_length=1, max_length=64)),
        seed=(joints | Annotated[list[joints], Field(min_length=1, max_length=64)] | None, None),
        **arm,
    )
    many_fk = create_model(
        "BatchFK", __base__=Arguments, joints=(list[joints], Field(min_length=1, max_length=64)), **arm
    )
    return {
        "solve_ik": ToolSpec(ik, "TCP IK without motion. Use yaw degrees or quat_wxyz. Optional joint seed."),
        "solve_fk": ToolSpec(fk, "TCP xyz and quat_wxyz for arm joints in radians, excluding gripper."),
        "solve_ik_batch": ToolSpec(
            many_ik,
            "Independent TCP targets [x,y,z,yaw_deg] or [x,y,z,qw,qx,qy,qz]. "
            "Optional joint seed or one per row. Returns ordered results with success and errors.",
        ),
        "solve_fk_batch": ToolSpec(many_fk, "Ordered TCP poses for rows of arm joints, excluding gripper."),
    }


def waypoints(size):
    class Waypoints(Arguments):
        points: list[Annotated[list[float], Field(min_length=size, max_length=size)]] = Field(min_length=1)

    return Waypoints


class Embodiment(ABC):
    @property
    @abstractmethod
    def tools(self): ...

    @abstractmethod
    def describe(self, world): ...

    @abstractmethod
    def create_controller(self, folder, output, stop): ...

    @abstractmethod
    def public_state(self, state): ...

    @abstractmethod
    def external(self): ...

    @abstractmethod
    def assets(self, data): ...

    @abstractmethod
    def visual_world(self, folder): ...

    def wrists(self, world):
        return {}

    def compose_observation(self, views):
        return views["external"]
