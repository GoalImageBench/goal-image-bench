"""Reference checks and opt-in end-to-end GPU exercises with small scoring fixtures."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from gib.protocol import DEPLOYMENT


class Reference(unittest.TestCase):
    def test_fast_reference_rejects_incomplete_second_run(self):
        from types import SimpleNamespace
        from unittest.mock import patch

        from gib.evaluator import flow

        actions = dict(full=[dict(tool="gripper", width=0.04)], partial=None)
        prepared = SimpleNamespace(task=SimpleNamespace(station="franka"))
        with (
            tempfile.TemporaryDirectory() as root,
            patch.object(flow, "invoke", return_value=actions),
            patch.object(flow, "run_episode", side_effect=[{"progress": 1}, {"progress": 0.999}]) as run,
        ):
            with self.assertRaisesRegex(ValueError, "full progress"):
                flow.verify(Path(root), prepared, {})
            self.assertEqual([c.args[0].name for c in run.call_args_list], ["reference-1", "reference-2"])
            self.assertTrue(all(c.args[2]["reference_video"] is False for c in run.call_args_list))
            self.assertFalse((Path(root) / "verification.json").exists())

    def test_fast_reference_checks_actual_initial_image(self):
        from types import SimpleNamespace

        import numpy as np
        from simple_rua.recording.driver import Exposure

        from gib.evaluator.episode import Driver

        start = np.zeros((32, 32, 3), dtype=np.uint8)
        spec = SimpleNamespace(start=start, fps=30, metadata=dict(physics_hz=250, time_limit_s=1))
        with tempfile.TemporaryDirectory() as root, (Path(root) / "frames.jsonl").open("w") as trace:
            env = SimpleNamespace(spec=spec, trace=trace, render_sample=lambda _: 255 - start)
            driver = Driver(env, None, record_video=False)
            exposure = Exposure({"host": {}}, 0, 0)
            driver.render(exposure)
            with self.assertRaisesRegex(ValueError, "frame zero differs"):
                driver.evaluate(exposure)
            self.assertFalse(json.loads((Path(root) / "initial_diff.json").read_text())["match"])


@unittest.skipUnless(os.environ.get("GIB_TEST_ISAAC") == "1", "requires an RTX GPU and Isaac Sim")
class Deployment(unittest.TestCase):
    def cli(self, *args):
        result = subprocess.run(
            [sys.executable, "-IB", "-m", "gib.cli", *map(str, args)],
            cwd=self.root,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
        )
        self.assertEqual(result.returncode, 0, result.stdout[-3200:])
        return Path(result.stdout.splitlines()[0])

    def test_reference_and_replay(self):
        import av

        from gib.evaluator.ledger import compare_replay

        for station in ("franka", "dual_yam"):
            with self.subTest(station=station), tempfile.TemporaryDirectory() as root:
                self.root = Path(root)
                task = self.cli("new", "smoke", "--station", station)
                manifest = task / "task.toml"
                manifest.write_text(
                    manifest.read_text()
                    .replace("# Set time_limit_s before verification.", "time_limit_s = 8")
                    .replace("goals = []", 'goals = ["top","detail","rear"]')
                )
                (task / "scene.py").write_text("""from gib.sdk import Camera,Scene
def setup(label):
    camera = None if label in ("initial","top") else Camera((.22 if label=="rear" else -.22,-.5,.6),(0,0,0))
    scene = Scene(camera=camera)
    scene.box("marker",(.035,.035,.035),mass=.1,xyz=(0 if label=="initial" else .05,0,.0175))
    return scene
""")
                (task / "reference.py").write_text(
                    """from simple_rua_envs.yam import HOME,joint_pos
def actions():
    q=joint_pos(HOME)
    q[6]=q[13]=.15
    yield dict(tool="move_j",points=[q],delay_s=.0231)
"""
                    if station == "dual_yam"
                    else """def actions():
    yield from partial_actions()
    yield dict(tool="gripper",width=.012,delay_s=.1307)
def partial_actions():
    yield dict(tool="gripper",width=.044,delay_s=.0271)
"""
                )
                (task / "score.py").write_text("""def score(record,goals):
    assert len(goals)==3 and "marker" in record.last["poses"]
    assert all(e["time_ns"]<=round(record.last["seconds"]*1e9) for e in record.events)
    state=record.last["state"]
    opening = state["joint_pos"][6] if "joint_pos" in state else state["width"]/.08
    return dict(progress=min(1.,max(0.,(1.-opening)/.75)))
""")
                self.cli("preview", task, "--save")
                self.cli("check", task)
                out = self.cli("verify", task)
                report = json.loads((out / "verification.json").read_text())
                self.assertFalse(report["reference_video"])
                self.assertEqual(report["protocol"], DEPLOYMENT)
                self.assertEqual([r["progress"] for r in report["scores"]], [1, 1])
                self.assertTrue(0 < report["partial"]["progress"] < 1)
                original = out / "reference-1"
                recorded = self.cli("verify", task, "--video")
                full = json.loads((recorded / "verification.json").read_text())
                self.assertEqual(full, dict(report, reference_video=True))
                names = ["reference-1", "reference-2"]
                if station == "franka":
                    names.append("partial")
                for name in names:
                    fast, video = out / name, recorded / name
                    compare_replay(fast, video)
                    self.assertFalse((fast / "video/scene.mp4").exists())
                    self.assertFalse(list((fast / "obs").rglob("step-*.png")))
                    counters = json.loads((fast / "performance.json").read_text())
                    self.assertEqual(counters["rendered_frames"], 1)
                    self.assertEqual(counters["encoded_frames"], 0)
                    self.assertEqual(counters["committed_encode_ns"], 0)
                    with av.open(str(video / "video/scene.mp4")) as clip:
                        self.assertEqual(sum(1 for _ in clip.decode(video=0)), counters["samples"])
                    results = [json.loads((run / "result.json").read_text()) for run in (fast, video)]
                    for result in results:
                        result.pop("wall_ns")
                    self.assertEqual(*results)
                scripts = json.loads((original / "scripts/manifest.json").read_text())
                self.assertEqual(scripts["count"], 0)
                self.assertIsNone(scripts["python"])
                replay = self.cli("replay", task, "--run", original)
                self.assertTrue((replay / "video/scene.mp4").is_file())
                matches = json.loads((replay / "comparison.json").read_text())
                self.assertTrue(all(matches.values()))
                self.assertIn("video/timeline.jsonl", matches)
                self.assertIn("events.jsonl", matches)
                self.cli("rescore", task, "--run", original)
