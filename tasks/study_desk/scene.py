"""One settled study desk seen by the same three cameras as every live frame."""

import json
from pathlib import Path

import airpods
import lamp
import macbook
import props
from layout import shelf

from gib.sdk import Scene


def setup(label: str) -> Scene:
    scene = Scene(camera=None)
    shelf(scene, label == "initial")
    props.add(scene, label)
    macbook.add(scene, label)
    airpods.add(scene, label)
    lamp.add(scene, label)
    if label == "desk":
        # Use the released rigid-body poses of the full-score reference.
        final = json.loads((Path(__file__).parent / "assets" / "desk.json").read_text())
        for name, body in scene.objects.items():
            pose = final[name]
            body.update(xyz=pose[:3], xyzw=pose[3:])
    return scene
