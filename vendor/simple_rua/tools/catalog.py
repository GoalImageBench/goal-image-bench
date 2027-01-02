"""Shared public contract for motion, kinematics and validated motion batches."""

from dataclasses import dataclass
from functools import reduce
from operator import or_
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, create_model


class Arguments(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)


@dataclass(frozen=True)
class ToolSpec:
    arguments: type[Arguments]
    description: str
    motion: bool = False

    def validate(self, args):
        return self.arguments.model_validate(args).model_dump(exclude_none=True)

    def public(self, name):
        return dict(name=name, description=self.description, inputSchema=self.arguments.model_json_schema())


def batch(tools):
    actions = [
        create_model(f"{name}_action", __base__=tool.arguments, tool=(Literal[name], ...))
        for name, tool in tools.items()
        if tool.motion
    ]
    model = create_model(
        "Execute", __base__=Arguments, actions=(list[reduce(or_, actions)], Field(min_length=1))
    )
    return ToolSpec(
        model,
        "Run these motions in order after validating the list. Stop on interruption "
        "or failure. Return the final observation, intermediate_images and history_path (JSON). "
        "Intermediate frames use the last exposure at or before each action end, without pausing.",
    )
