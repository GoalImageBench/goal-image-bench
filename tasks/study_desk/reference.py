"""Use the paired, absolute joint targets and jaw openings from the physical replay."""

import json
from pathlib import Path


def actions():
    return json.loads((Path(__file__).parent / "assets" / "trajectory.json").read_text())
