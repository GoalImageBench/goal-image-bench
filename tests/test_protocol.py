import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

import numpy as np
from PIL import Image
from simple_rua.agents.base import Opening
from simple_rua.environment import Goal, TaskSpec
from simple_rua.runner import save_images
from simple_rua.tools.bridge import Bridge


class GoalProtocol(unittest.TestCase):
    def test_optional_wrists_stay_out_of_attachments(self):
        from simple_rua.environment import Frame

        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        (root / "obs").mkdir()
        main = np.zeros((4, 6, 3), np.uint8)
        small = np.full((4, 4, 3), 42, np.uint8)
        spec = TaskSpec("test", "act", {}, main, 30, (Goal("view", main, {}, small),))
        save_images(spec, root / "obs", keys=("goal",))
        bridge = Bridge(root, SimpleNamespace(spec=spec), lambda *a, **kw: None, False)
        start = bridge.observe(0, initial=Frame(0, main, {}, wrist_rgb=small))
        goal = bridge.dispatch(1, "observe_goal", {}, {})
        opening = Opening("", {}, (), start["data"], spec.goal_list())
        self.assertEqual(opening.images, ("../obs/goal.png", "../obs/start.png"))
        for response, name in ((start, "start"), (goal, "goal")):
            self.assertEqual(response["image"], f"obs/{name}.png")
            self.assertEqual(response["data"]["wrist_image_path"], f"../obs/wrist/{name}.png")
            with Image.open(root / response["image"]) as image:
                np.testing.assert_array_equal(image, main)
            with Image.open(root / f"obs/wrist/{name}.png") as image:
                np.testing.assert_array_equal(image, small)

    def test_goals_are_independent_of_robot_and_live_view(self):
        from gib.embodiments import OFFICIAL
        from gib.evaluator.episode import Episode
        from gib.sdk import Camera
        from gib.stations.camera import external

        world = SimpleNamespace(links={"left/gripper": 0, "right/gripper": 1}, bases={})
        for station in OFFICIAL:
            for n in (1, 2, 3):
                with self.subTest(station=station, goals=n):
                    labels = ("top", "side", "rear")[:n]
                    task = SimpleNamespace(
                        station=station, goals=labels, time_limit_s=10, budget_ns=200_000_000, id="test"
                    )
                    images = {k: np.full((4, 4, 3), i, np.uint8) for i, k in enumerate(("initial", *labels))}
                    live = external(station, None)
                    cameras = {"initial": live}
                    for i, k in enumerate(labels):
                        cameras[k] = external(station, Camera((0.1 * i, -0.4, 0.7), (0, 0, 0)))
                    prepared = SimpleNamespace(
                        images=images,
                        wrist_images={},
                        sensor=SimpleNamespace(world=world),
                        cameras=cameras,
                        task=task,
                    )
                    spec = Episode(prepared, None).spec
                    self.assertIs(spec.start, images["initial"])
                    self.assertEqual(spec.robot["camera"], live)
                    self.assertEqual(spec.robot["goal_cameras"], [cameras[k] for k in labels])
                    self.assertEqual([g["label"] for g in spec.goal_list()], list(labels))
                    for i, label in enumerate(labels, 1):
                        self.assertIs(spec.goals[i - 1].image, images[label])
                        self.assertEqual(spec.goal_at(i)["camera"], cameras[label])

    def test_order_calibration_and_review(self):
        start = np.zeros((4, 4, 3), dtype=np.uint8)
        for count in (1, 2, 3):
            goals = tuple(
                Goal(label, start + i, {"cx": i * 7})
                for i, label in enumerate(("top", "detail", "side")[:count], 1)
            )
            spec = TaskSpec("test", "", {}, start, 30, goals)
            opening = Opening("", {}, (), {"image_path": "../obs/start.png"}, spec.goal_list())
            root = Path(self.enterContext(tempfile.TemporaryDirectory()))
            (root / "obs").mkdir()
            save_images(spec, root / "obs")
            bridge = Bridge(root, SimpleNamespace(spec=spec), None, False)
            self.assertEqual(opening.images[-1], "../obs/start.png")
            self.assertEqual(len(opening.images), count + 1)
            for i, goal in enumerate(goals, 1):
                res = bridge.dispatch(1, "observe_goal", dict(index=i), {})
                self.assertEqual(res, bridge.dispatch(1, "observe_goal", dict(label=goal.label), {}))
                self.assertEqual(opening.images[i - 1], res["data"]["image_path"])
                self.assertEqual(res["data"]["camera"], goal.calibration)
                with Image.open(root / res["image"]) as image:
                    np.testing.assert_array_equal(image, goal.image)
            self.assertEqual(spec.goal_at(), spec.goal_at(1))
            for bad in (
                {"index": 0},
                {"index": count + 1},
                {"label": "missing"},
                {"index": 1, "label": "top"},
            ):
                with self.assertRaises(ValueError):
                    spec.goal_at(**bad)


class StationContract(unittest.TestCase):
    def test_catalog_matches_server_and_reference(self):
        import asyncio
        import json

        from simple_rua.tools.robot import create_server

        from gib.embodiments import resolve
        from gib.evaluator.flow import program

        for name, size in (("franka", 7), ("dual_yam", 14)):
            device = resolve(name)
            root = Path(self.enterContext(tempfile.TemporaryDirectory()))
            (root / "trace").mkdir()
            spec = TaskSpec("tools", "act", {}, np.zeros((4, 4, 3), np.uint8), 30, tools=device.tools)
            env = SimpleNamespace(spec=spec, validate_actions=lambda actions: None)
            bridge = Bridge(root, env, None, False)
            specs = [v.public(k) for k, v in bridge.catalog.items()]
            with self.assertRaisesRegex(ValueError, "Missing MCP tool definitions"):
                create_server(root, bridge.allowed)
            (root / "trace/robot_tools.json").write_text(json.dumps(specs))
            server = create_server(root, bridge.allowed)
            mcp = {t.name: t for t in asyncio.run(server.list_tools())}
            self.assertEqual(set(mcp), bridge.allowed)
            for tool in specs:
                self.assertEqual(mcp[tool["name"]].inputSchema, tool["inputSchema"])
            self.assertEqual("arm" in mcp["solve_ik"].inputSchema["required"], name == "dual_yam")
            arm = {"arm": "left"} if name == "dual_yam" else {}
            q = [0.0] * (6 if arm else 7)
            for query in ("solve_ik", "solve_fk", "solve_ik_batch", "solve_fk_batch"):
                self.assertEqual("arm" in mcp[query].inputSchema["required"], bool(arm))
                self.assertFalse(bridge.catalog[query].motion)
            bridge.catalog["solve_fk"].validate(dict(joints=q, **arm))
            bridge.catalog["solve_fk_batch"].validate(dict(joints=[q, q], **arm))
            rows = [[0, 0, 0.2, 90], [0, 0, 0.2, 0, 1, 0, 0]]
            bridge.catalog["solve_ik_batch"].validate(dict(poses=rows, seed=[q, q], **arm))
            for bad_rows in ([], rows * 33, [[0, 0, 0]]):
                with self.assertRaises(ValueError):
                    bridge.catalog["solve_ik_batch"].validate(dict(poses=bad_rows, **arm))
            valid = dict(tool="move_j", points=[[0.0] * size])
            batch = bridge.catalog["execute"]
            self.assertEqual(batch.validate({"actions": [valid]})["actions"], [valid])
            program([valid], name)
            bad = [dict(tool="move_j", points=[[1.0, 2.0]]), dict(tool="move_j", points=[[False] * size])]
            if name == "dual_yam":
                bad.extend([dict(tool="gripper", width=0.02), dict(tool="move_l", points=[[1.0] * 7])])
                self.assertNotIn("gripper", json.dumps(mcp["execute"].inputSchema))
            for invalid in bad:
                with self.assertRaises(ValueError):
                    program([invalid], name)
                with self.assertRaises(ValueError):
                    batch.validate({"actions": [valid, invalid]})
        with self.assertRaises(ValueError):
            resolve("custom")

    def test_stdio_dynamic_tools(self):
        import asyncio
        import json
        import sys

        from mcp import ClientSession, StdioServerParameters
        from mcp.client.stdio import stdio_client
        from simple_rua.environment import MotionResult

        from gib.embodiments import resolve

        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        (root / "trace").mkdir()
        (root / "obs").mkdir()
        start = np.zeros((4, 4, 3), np.uint8)
        spec = TaskSpec(
            "test", "act", {}, start, 30, (Goal("view", start, {}),), tools=resolve("dual_yam").tools
        )
        save_images(spec, root / "obs")
        calls = []

        def execute(tool, args):
            calls.append(tool)
            if tool == "solve_ik":
                return {"arm": args["arm"]}
            return MotionResult(1, 1)

        env = SimpleNamespace(spec=spec, execute=execute, validate_actions=lambda actions: None)
        bridge = Bridge(root, env, lambda *args, **kw: None, False)
        bridge.observe = lambda *args: dict(image="obs/start.png", data={"state": "feedback"})
        (root / "trace/robot_tools.json").write_text(
            json.dumps([t.public(k) for k, t in bridge.catalog.items()])
        )
        params = StdioServerParameters(
            command=sys.executable,
            args=["-IB", "-m", "simple_rua.tools.robot", str(root), *sorted(bridge.allowed)],
        )

        async def run():
            async with stdio_client(params) as streams, ClientSession(*streams) as session:
                await session.initialize()
                self.assertEqual({t.name for t in (await session.list_tools()).tools}, bridge.allowed)
                query = await session.call_tool("solve_ik", dict(x=0.0, y=0.0, z=0.0, yaw=0.0, arm="left"))
                self.assertFalse(query.isError, query.content)
                self.assertIn("left", query.content[0].text)
                step = dict(tool="move_j", points=[[0.0] * 14])
                invalid = await session.call_tool(
                    "execute", dict(actions=[step, dict(tool="gripper", width=0.02)])
                )
                self.assertTrue(invalid.isError)
                self.assertEqual(calls, ["solve_ik"])
                result = await session.call_tool("execute", dict(actions=[step]))
                self.assertFalse(result.isError, result.content)
                self.assertEqual([part.type for part in result.content], ["text", "image"])
                self.assertEqual(calls, ["solve_ik", "move_j"])
                goal = await session.call_tool("observe_goal", dict(label="view"))
                self.assertFalse(goal.isError, goal.content)
                self.assertEqual(json.loads(goal.content[0].text)["index"], 1)

        with bridge.serve():
            asyncio.run(run())

    def test_composite_order(self):
        from gib.embodiments import resolve

        views = {"external": np.zeros((4, 4, 3)), "left": np.ones((2, 2, 3)), "right": np.full((2, 2, 3), 2)}
        views["wrist"] = np.full((4, 3, 3), 3)
        self.assertIs(resolve("franka").compose_observation(views), views["external"])
        image = resolve("dual_yam").compose_observation(views)
        self.assertEqual(image.shape, (6, 4, 3))
        np.testing.assert_array_equal(image[4:, :2], views["left"])
        np.testing.assert_array_equal(image[4:, 2:], views["right"])
