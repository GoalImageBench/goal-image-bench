"""CPU Newton regression tests for both physical embodiments and their common clock."""

import tempfile
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import mujoco
import numpy as np
import warp as wp

from gib.embodiments import OFFICIAL, resolve
from gib.runtime.build import compile_scene
from gib.runtime.dynamics import InvalidPhysics
from gib.runtime.session import Runtime
from gib.sdk import Scene


class RuntimeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = Path(cls.enterClassContext(tempfile.TemporaryDirectory()))
        cls.enterClassContext(wp.ScopedDevice("cpu"))
        for name in OFFICIAL:
            compile_scene(cls.root / name, name, {"initial": Scene()})

    def robot(self, name):
        self.events = []
        c = resolve(name).create_controller(
            self.root / name, SimpleNamespace(send=self.events.append), threading.Event()
        )
        return Runtime(c, rewindable=True)

    def test_kinematics_match_newton_and_sandbox(self):
        from gib.embodiments.queries import sandbox_module

        for name in OFFICIAL:
            r = self.robot(name)
            device = resolve(name)
            world = r.sim.world
            public = device.describe(world)
            offline = {}
            exec(sandbox_module(public), offline)
            state = r.measure()
            for side in ("left", "right") if name == "dual_yam" else (None,):
                with self.subTest(station=name, arm=side):
                    args = {"arm": side} if side else {}
                    actual = state[side] if side else state
                    start = 7 if side == "right" else 0
                    q = state["joint_pos"][start : start + 6] if side else state["joints"]
                    pose = r.query("solve_fk", dict(joints=q, **args))
                    np.testing.assert_allclose(pose["xyz"], actual["xyz"], atol=6e-6)
                    self.assertAlmostEqual(abs(np.dot(pose["quat_wxyz"], actual["quat_wxyz"])), 1, places=6)
                    fk = offline["fk"]([q, q], **args)
                    np.testing.assert_allclose(fk[0], pose["xyz"] + pose["quat_wxyz"], atol=1e-12)
                    camera, axes = offline["wrist_camera_pose"](q, **args)
                    self.assertEqual(camera.shape, (3,))
                    np.testing.assert_allclose(axes.T @ axes, np.eye(3), atol=1e-12)
                    target = [-0.18 if side == "left" else 0.18, 0, 0.06, 90]
                    goals = [target, [2, 2, 2, 0], fk[1].tolist(), [0, 0, 0.2, 0, 0, 0, 0]]
                    result = r.query("solve_ik_batch", dict(poses=goals, **args))["results"]
                    self.assertEqual([x["success"] for x in result], [True, False, True, False])
                    self.assertNotIn("joints", result[1])
                    joint = result[0]["joints"]
                    np.testing.assert_allclose(offline["ik"](target, **args), joint, atol=1e-10)
                    np.testing.assert_allclose(offline["fk"](joint, **args)[:3], target[:3], atol=3e-4)
                    np.testing.assert_allclose(offline["ik"](fk[0], seed=q, **args), q, atol=1e-10)
                    self.assertEqual(
                        r.query("solve_fk_batch", dict(joints=[q, q], **args))["results"], [pose, pose]
                    )
                    self.assertEqual(r.tick, 0)
                    self.assertEqual(r.measure(), state)

    def test_discarded_solver_failure(self):
        r = self.robot("franka")
        r.advance()
        cp = r.checkpoint()
        data = r.sim.solver.mj_data
        for warning in (
            mujoco.mjtWarning.mjWARN_CONTACTFULL,
            mujoco.mjtWarning.mjWARN_CNSTRFULL,
            mujoco.mjtWarning.mjWARN_BADQPOS,
            mujoco.mjtWarning.mjWARN_BADQVEL,
            mujoco.mjtWarning.mjWARN_BADQACC,
        ):
            with self.subTest(warning=warning):
                data.warning.number[warning] = 1
                data.warning.lastinfo[warning] = data.narena
                self.assertFalse(r.advance(tentative=True))
                r.restore(cp)
                self.assertEqual(data.warning.number[warning], 0)
                self.assertEqual(data.warning.lastinfo[warning], 0)
                r.advance()
                data.warning.number[warning] = 1
                with self.assertRaisesRegex(InvalidPhysics, warning.name):
                    r.advance()
                r.restore(cp)

    def test_independent_loads(self):
        for name in OFFICIAL:
            r = self.robot(name)
            self.assertGreaterEqual(r.sim.solver.mj_model.narena, 256 * 1024**2)
            c = r.controller
            for _ in range(30):
                r.advance()
            np.testing.assert_allclose(c.wrist_forces(), 0, atol=0.001)
            cp = r.checkpoint()
            for i, wrist in enumerate(c.wrists):
                link = "panda_hand" if name == "franka" else wrist + "/gripper"
                j = r.sim.world.links[link]
                for axis in range(3):
                    r.restore(cp)
                    for _ in range(120):
                        for state in (r.sim.a, r.sim.b):
                            state.body_f.numpy()[j, axis] = 10
                        r.advance()
                    np.testing.assert_allclose(c.wrist_forces(), np.eye(len(c.wrists))[i] * 10, atol=0.03)
            self.assertEqual(self.events, [])

    def test_retreat_while_carrying_one_bar_with_both_arms(self):
        """Only the wrist trigger is injected. The shared load is a free Newton body."""
        root = Path(self.enterContext(tempfile.TemporaryDirectory())) / "world"
        scene = Scene()
        scene.box("bar", (0.46, 0.035, 0.046), xyz=(0, 0, 0.023), mass=0.18, friction=0.85)
        compile_scene(root, "dual_yam", {"initial": scene})
        events = []
        c = resolve("dual_yam").create_controller(
            root, SimpleNamespace(send=events.append), threading.Event()
        )
        runtime = Runtime(c, rewindable=True)

        def waypoint(height, opening):
            point = []
            for side, x in (("left", -0.186), ("right", 0.186)):
                joints = c.solve_ik(x, 0, height, yaw=90, arm=side)["joints"]
                point.extend([*joints, opening])
            return point

        def finish(job):
            for _ in range(1800):
                if "result" in job:
                    return job["result"].motion
                runtime.advance()
            self.fail("Motion failed to finish")

        poses = [(0.125, 1), (0.057, 1), (0.026, 1), (0.026, 0.26), (0.060, 0.26), (0.090, 0.26)]
        start = runtime.snapshot()["poses"]["bar"][2]
        lift = runtime.submit("move_j", dict(points=[waypoint(*p) for p in poses]))
        self.assertEqual(finish(lift), "completed")
        self.assertGreater(runtime.snapshot()["poses"]["bar"][2], start + 0.05)
        job = runtime.submit("move_j", dict(points=[waypoint(0.15, 0.26)]))
        for _ in range(49):
            runtime.advance()
        self.assertEqual(c.touching(), {"left", "right"})
        height = runtime.snapshot()["poses"]["bar"][2]
        with patch.object(c, "wrist_forces", return_value=np.array([51.0, 0.0])):
            runtime.advance()
        self.assertEqual(finish(job), "interrupted")
        self.assertEqual(runtime.safety.last["status"], "retreated")
        self.assertEqual(c.touching(), {"left", "right"})
        self.assertLess(runtime.snapshot()["poses"]["bar"][2], height - 0.004)

    def test_opposing_loads_do_not_cancel_across_wrists(self):
        r = self.robot("dual_yam")
        for _ in range(30):
            r.advance()
        links = [r.sim.world.links[side + "/gripper"] for side in ("left", "right")]
        for _ in range(120):
            for state in (r.sim.a, r.sim.b):
                state.body_f.numpy()[links, 0] = [10, -10]
            r.advance()
        np.testing.assert_allclose(r.controller.wrist_forces(), [10.0, 10.0], atol=0.03)

    def test_batch_interruption_and_deadline(self):
        from simple_rua.environment import TaskSpec
        from simple_rua.recording.driver import TargetDriver
        from simple_rua.tools.bridge import Bridge

        for limit in (0.2, 0.012):
            with self.subTest(limit=limit):
                r = self.robot("dual_yam")
                c = r.controller
                rgb = np.zeros((4, 4, 3), dtype=np.uint8)
                spec = TaskSpec(
                    "test",
                    "Exercise whole-robot protection.",
                    {},
                    rgb,
                    30,
                    tools=resolve("dual_yam").tools,
                    metadata=dict(physics_hz=250, time_limit_s=limit),
                )
                env = SimpleNamespace(
                    spec=spec,
                    render_sample=lambda _: rgb,
                    public_state=lambda state: state,
                    evaluate=lambda row, seconds: None,
                )
                source = SimpleNamespace(before=lambda *a: 0, after=lambda *a: None)
                driver = TargetDriver(env, source)
                driver.stop = c.stop
                driver.runtime = r
                c.output = driver
                root = Path(self.enterContext(tempfile.TemporaryDirectory()))
                (root / "obs").mkdir()
                log = []
                bridge = driver.bridge = Bridge(
                    root, driver, lambda kind, **kw: log.append((kind, kw)), False, driver=driver
                )

                def append(frame, publish):
                    frame.host["frame"] = driver.frame - 1
                    publish(frame)

                driver.recorder = SimpleNamespace(append=append)
                append(driver.sample(), bridge.publish)
                joints = c.measure()["joint_pos"]
                joints[0] += 0.4
                move = dict(tool="move_j", points=[joints])
                with patch.object(c, "wrist_forces", return_value=np.array([51.0, 0.0])):
                    result = bridge.call("execute", dict(actions=[move, move]))
                self.assertEqual(r.step, 1)
                triggers = [kw["data"] for kind, kw in log if kind == "safety.trigger"]
                self.assertEqual(len(triggers), 1)
                self.assertEqual(
                    (triggers[0]["at_ms"], triggers[0]["source_ms"], triggers[0]["call"]), (2, 0, 1)
                )
                self.assertIsNone(driver.motion_call)
                if driver.timed_out:
                    self.assertEqual(driver.now, 12_000_000)
                    self.assertTrue(r.safety.active)
                    self.assertIn("error", result)
                    self.assertFalse(any(k == "safety.end" for k, _ in log))
                else:
                    self.assertEqual(limit, 0.2)
                    self.assertIn("interrupted", result["data"]["error"])
                    safety = result["data"]["state"]["safety"]
                    self.assertEqual(safety["status"], "blocked")
                    self.assertEqual(safety["arms"], ["left"])
                    self.assertGreaterEqual(bridge.latest.target_ns, safety["end_ms"] * 10**6)

    def test_physical_overload(self):
        for name in OFFICIAL:
            with self.subTest(station=name):
                r = self.robot(name)
                for _ in range(30):
                    r.advance()
                link = "panda_hand" if name == "franka" else "right/gripper"
                j = r.sim.world.links[link]
                for _ in range(24):
                    for buf in (r.sim.a, r.sim.b):
                        buf.body_f.numpy()[j, 2] = -85
                    r.advance()
                    if r.safety.active:
                        break
                self.assertTrue(r.safety.active)
                for buf in (r.sim.a, r.sim.b):
                    buf.body_f.numpy()[j, 2] = 0
                for _ in range(1200):
                    r.advance()
                    if r.is_idle():
                        break
                self.assertTrue(r.is_idle())
                arm = "arm" if name == "franka" else "right"
                self.assertEqual(r.safety.last["arms"], [arm])
                self.assertGreaterEqual(r.safety.last["forces_n"][arm], 50.0)
                self.assertEqual(r.safety.last["status"], "retreated")

    def test_restore_before_wrist_limit(self):
        for name in OFFICIAL:
            r = self.robot(name)
            c = r.controller
            for _ in range(30):
                r.advance()
            cp = r.checkpoint()
            for _ in range(125):
                r.advance(tentative=True)
            for _ in range(2):
                r.restore(cp)
                with patch.object(c, "wrist_forces", return_value=np.full(len(c.wrists), 50.0)):
                    self.assertFalse(r.advance(tentative=True))
                self.assertEqual(self.events, [])
                self.assertTrue(r.is_idle())
            r.restore(cp)
            np.testing.assert_array_equal(r.safety.save_state()[0], cp.safety[0])

    def test_whole_robot_and_interruption(self):
        for name, phase, trigger in [
            ("franka", 1, [50.0]),
            ("dual_yam", 0, [50.0, 0.0]),
            ("dual_yam", 1, [0.0, 51.0]),
            ("dual_yam", 0, [60.0, 60.0]),
        ]:
            with self.subTest(name=name, phase=phase, forces=trigger):
                r = self.robot(name)
                c = r.controller
                q = c.measure().get("joints") or c.measure()["joint_pos"]
                q[0] += 0.35
                if name == "dual_yam":
                    q[7] -= 0.35
                job = r.submit("move_j", dict(points=[q]))
                with self.assertRaises(ValueError):
                    r.checkpoint()
                for _ in range(47):
                    r.advance()
                history = np.stack(r.safety.history)
                loads = [np.full(len(trigger), 49.99), np.full(len(trigger), 49.99)]
                loads[phase] = np.array(trigger)
                with patch.object(c, "wrist_forces", side_effect=loads):
                    r.advance()
                self.assertTrue(r.safety.active)
                self.assertEqual(r.safety.last["at_ms"], 47 * 4 + 2 * (phase + 1))
                self.assertEqual(r.safety.last["source_ms"], r.safety.last["at_ms"] - 100)
                self.assertEqual(r.safety.last["arms"], [k for k, v in zip(c.wrists, trigger) if v >= 50])
                goal = history[phase + 1]
                np.testing.assert_allclose(r.safety.path[-1], goal, atol=1e-7)
                if name == "dual_yam":
                    self.assertTrue(np.all(np.abs((goal - c.arm_positions())[[0, 6]]) > 0.01))
                hold = c.target.copy()
                with self.assertRaises(ValueError):
                    r.submit("move_j", dict(points=[q]))
                for _ in range(1200):
                    r.advance()
                    if r.is_idle():
                        break
                self.assertEqual(job["result"].motion, "interrupted")
                self.assertEqual(r.safety.last["status"], "retreated")
                self.assertGreater(r.tick, 48)
                np.testing.assert_allclose(c.arm_positions(), goal, atol=0.06)
                finger = np.setdiff1d(np.arange(len(hold)), c.arm_indices)
                np.testing.assert_array_equal(c.target[finger], hold[finger])
                self.assertEqual(
                    [e.kind for e in self.events],
                    ["motion.begin", "safety.trigger", "safety.end", "motion.end"],
                )

    def test_eval_has_no_prediction_switches(self):
        from gib.cli import parser

        cli = parser()
        self.assertNotIn("lookahead", vars(cli.parse_args(["eval", "task"])))
        for option in ("--lookahead", "--no-lookahead"):
            with self.subTest(option=option), patch("sys.stderr"), self.assertRaises(SystemExit):
                cli.parse_args(["eval", "task", option])

    def test_patch_capabilities_and_solver_history(self):
        from gib.evaluator.episode import Driver
        from gib.runtime.dynamics import _FlexSolver

        device = resolve("franka")
        f = Path(self.enterContext(tempfile.TemporaryDirectory())) / "world"
        scene = Scene()
        scene.rope(
            "rope",
            [[i * 0.02, 0.1, 0.04] for i in range(8)],
            radius=0.005,
            node_mass=0.002,
            color=(40, 90, 60),
        )
        compile_scene(f, "franka", {"initial": scene})
        task = SimpleNamespace(branch={"rewindable": True})
        env = SimpleNamespace(
            embodiment=device,
            p=SimpleNamespace(folder=f, task=task),
            spec=SimpleNamespace(fps=30, metadata={"physics_hz": 250, "time_limit_s": 1}),
        )
        with Driver(env, None).open_runtime(threading.Event()) as serial:
            self.assertIsNone(serial.newton)
            self.assertEqual(serial.tick, 0)
            c = serial.controller
        with self.assertRaisesRegex(ValueError, "requires"):
            Runtime(c, rewindable=True, patched=True)
        solver = c.sim.solver
        solver.history = np.array([0.0])
        original = _FlexSolver.step

        def step(self, *args, **kwargs):
            self.history += 1
            return original(self, *args, **kwargs)

        def save(self):
            return {"history": self.history}

        def restore(self, values):
            self.history[:] = values["history"]

        self.enterContext(patch.object(_FlexSolver, "step", step))
        self.enterContext(patch.object(_FlexSolver, "save_state", save, create=True))
        self.enterContext(patch.object(_FlexSolver, "restore_state", restore, create=True))
        r = Runtime(c, rewindable=True, patched=True)
        self.assertEqual(solver.history[0], 0.0)
        r.advance()
        cp = r.checkpoint()
        for _ in range(17):
            r.advance()
        r.restore(cp)
        self.assertEqual(solver.history[0], 2.0)
        with patch.object(_FlexSolver, "restore_state", lambda self, values: None):
            r.advance()
            with self.assertRaisesRegex(RuntimeError, "failed to restore"):
                r.restore(cp)

    def test_stuck_and_gripper(self):
        for name in OFFICIAL:
            r = self.robot(name)
            c = r.controller
            if name == "franka":
                job = r.submit("gripper", dict(width=0.02))
            with patch.object(c, "wrist_forces", return_value=np.full(len(c.wrists), 60.0)):
                for _ in range(40):
                    r.advance()
            self.assertEqual(len([e for e in self.events if e.kind == "safety.trigger"]), 1)
            self.assertEqual(r.safety.last["source_ms"], 0)
            self.assertEqual(r.safety.last["status"], "blocked")
            self.assertTrue(r.safety.latched)
            with self.assertRaises(ValueError):
                r.submit("move_j", {})
            r.advance()
            self.assertFalse(r.safety.latched)
            if name == "franka":
                self.assertEqual(job["result"].motion, "interrupted")
            with patch.object(c, "wrist_forces", return_value=np.array([np.nan])):
                with self.assertRaises(FloatingPointError):
                    r.advance()
