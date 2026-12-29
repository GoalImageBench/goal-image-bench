"""CPU checks of data-only light declarations, current-pose sampling and USD updates."""

import json
import tempfile
import unittest
from copy import deepcopy
from dataclasses import replace
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, Mock, patch

import numpy as np
from pxr import Sdf, Usd, UsdGeom, UsdLux
from scipy.spatial.transform import Rotation

from gib.runtime.build import compile_scene
from gib.sdk import PoseMap, Scene
from gib.stations.isaac import light_attributes, update_lights
from gib.stations.materials import disk_light
from gib.stations.rtx import Sensors, intrinsics
from gib.stations.stage import matrices, sample


class Lights(unittest.TestCase):
    def setUp(self):
        self.scene = Scene()
        for i, name in enumerate(("a", "b", "c")):
            self.scene.box(name, (0.02,) * 3, xyz=(0.03 * i, 0, 0.1), mass=0.1, fixed=i == 2)
        self.params = dict(xyz=(0, 0, 0.03), radius=0.01, color=(0.2, 0.8, 0.9))
        self.mapping = PoseMap("b", "a", "translation", (1, 0, 0), (0.03, 0.06), (51, 125, 17))

    def test_constant_without_binding_or_surface(self):
        self.scene.light("c", intensity=43, **self.params)
        spec = self.scene.objects["c"]["light"]
        stage = Usd.Stage.CreateInMemory()
        disk_light(stage, "/Emit", spec, spec["intensity"])
        light = UsdLux.DiskLight.Get(stage, "/Emit/Source")
        self.assertEqual(light.GetIntensityAttr().Get(), 43)
        self.assertFalse(stage.GetPrimAtPath("/Emit/Mesh"))
        self.assertAlmostEqual(light.GetRadiusAttr().Get(), self.params["radius"])

    def test_only_numeric_levels_between_transforms_and_cloth(self):
        from gib.stations.camera import TABLE_Z, external

        cal = external("franka", None)
        q = np.array([[0, 0, 0, 0, 0, 0, 1], [0.04, 0, 0, 0, 0, 0, 1]])
        nodes = np.array([[0, 1, 2]], dtype="<f4")
        sensor = Sensors.__new__(Sensors)
        sensor.world = Mock(ids={"a": 0, "b": 1})
        sensor.world.state.body_q.numpy.return_value = q
        sensor.world.state.particle_q.numpy.return_value = nodes
        sensor.hands = sensor.mounts = sensor.segments = []
        sensor.cloth = [slice(None)]
        sensor.socket, sensor.stream = Mock(), BytesIO(bytes(6))
        sensor.bytes, sensor.shapes = 3, {"external": (1, 1, 3)}
        sensor.embodiment = SimpleNamespace(compose_observation=lambda views: views["external"])
        camera = np.eye(4)
        camera[:3, :3] = (np.array(cal["R"]) * [1, -1, -1]).T
        camera[3, :3] = np.array(cal["C"]) + [0, 0, TABLE_Z]
        prefix = (
            b"S" + np.asarray(intrinsics(cal), "<f8").tobytes() + matrices(q).tobytes() + camera.tobytes()
        )
        for sensor.lights, levels in (
            ([], b""),
            ([self.mapping.data(self.scene.objects)], np.float32(125).tobytes()),
        ):
            sensor.rgb(cal, settle=True)
            sensor.socket.sendall.assert_called_with(prefix + levels + nodes.tobytes())

    def test_multilevel_translation_and_restore(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.scene.light("a", intensity=self.mapping, **self.params)
        layouts = {"initial": self.scene, "mid": deepcopy(self.scene), "end": deepcopy(self.scene)}
        layouts["mid"].objects["b"]["xyz"] = (0.05, 0, 0.1)
        layouts["end"].objects["b"]["xyz"] = (0.08, 0, 0.1)
        poses = compile_scene(root / "world", "dual_yam", layouts)
        data = json.loads((root / "world/scene.json").read_text())
        mapping = data["lights"]["a"]["intensity"]
        for label, expected in (("initial", 51), ("mid", 125), ("end", 17), ("initial", 51)):
            transforms = matrices(np.array([poses[label]["b"], poses[label]["a"]]))
            self.assertEqual(sample(mapping, {"a": 1, "b": 0}, transforms), expected)
        layouts["end"].objects["a"]["light"]["intensity"]["values"][0] = 0
        with self.assertRaisesRegex(ValueError, "changed asset a"):
            compile_scene(root / "invalid", "dual_yam", layouts)

    def test_export_and_receive_mixed_sources_with_cloth(self):
        import warp as wp

        from gib.runtime.build import renderer
        from gib.stations.camera import external

        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        s = self.scene
        # Deliberately nonalphabetical order, with the constant source in the middle.
        s.objects["a"] = s.objects.pop("a")
        s.light("b", intensity=self.mapping, **self.params)
        s.light("c", intensity=43, **self.params)
        angle = replace(self.mapping, motion="twist", breaks=(0.2,), values=(15, 99))
        s.light("a", intensity=angle, **self.params)
        nodes = [[x, y, 0.2] for x in (-0.02, 0.02) for y in (-0.02, 0.02)]
        s.cloth("fabric", nodes, [[0, 2, 3], [0, 3, 1]])
        moved = deepcopy(s)
        moved.objects["b"].update(xyz=(0.05, 0, 0.1), xyzw=Rotation.from_euler("x", 0.5).as_quat())
        layouts = compile_scene(root / "world", "franka", {"initial": s, "moved": moved})
        peer = MagicMock()
        peer.makefile.return_value.read.side_effect = lambda n: b"K" if n == 1 else bytes(n)
        with (
            wp.ScopedDevice("cpu"),
            patch("gib.stations.rtx.command", return_value=["unused"]),
            patch("gib.stations.rtx.socket.socketpair", return_value=(peer, MagicMock())),
            patch("gib.stations.rtx.subprocess.Popen"),
        ):
            sensor = renderer(root / "world", "franka")
        self.addCleanup(sensor.close)
        data = json.loads((root / "renderer/stage.json").read_text())
        stage = Usd.Stage.Open(str(root / "renderer/scene.usdc"))
        lights = [light_attributes(stage, path) for path in data["lights"]]
        self.assertEqual(len(lights), 2)
        static = next(
            p
            for p in stage.Traverse()
            if p.IsA(UsdLux.DiskLight) and p.GetParent().GetParent().GetName() == "root"
        )
        world = sensor.world
        for label, mode, values in (
            ("initial", b"S", (51, 15)),
            ("moved", b"F", (125, 99)),
            ("initial", b"R", (51, 15)),
        ):
            world.place(world.meta["home"], layouts[label])
            if mode == b"R":
                sensor.reset_history()
            sensor.rgb(external("franka", None), settle=mode == b"S")
            packet = BytesIO(peer.sendall.call_args.args[0])
            self.assertEqual(packet.read(1), mode)
            packet.read(32 + 128 * len(data["transforms"]))
            with Sdf.ChangeBlock():
                update_lights(lights, packet)
            self.assertEqual(packet.read(), world.state.particle_q.numpy().tobytes())
            self.assertEqual(static.GetAttribute("inputs:intensity").Get(), 43)
            for name, level in zip(("b", "a"), values, strict=True):
                parent = stage.GetPrimAtPath(f"/root/body{world.ids[name]}")
                mount = next(p for p in parent.GetChildren() if p.GetName().startswith("Emitter"))
                self.assertEqual(mount.GetChild("Source").GetAttribute("inputs:intensity").Get(), level)

    def test_relative_pose_in_a_rotated_frame(self):
        r = Rotation.from_euler("zy", (1.4, 0.2))
        displacement = self.mapping.data(self.scene.objects)
        angle = replace(self.mapping, motion="twist", axis=(0, 0, 1), breaks=(-1, 1)).data(self.scene.objects)
        for x, expected in ((-2, 51), (0.2, 125), (2, 17)):
            v = (r * Rotation.from_euler("z", x)).as_quat()
            q = matrices(np.array([[1, 2, 3, *r.as_quat()], [*(r.apply([0.04, 0, 0]) + [1, 2, 3]), *v]]))
            self.assertEqual(sample(displacement, {"a": 0, "b": 1}, q), 125)
            self.assertEqual(sample(angle, {"a": 0, "b": 1}, q), expected)

    def test_authored_geometry_and_emission_follow_the_source(self):
        mesh = self.scene.objects["b"]["mesh"]
        self.scene.light("a", intensity=self.mapping, surface=(mesh, (0.1, 0.2, 0.3)), **self.params)
        stage = Usd.Stage.CreateInMemory()
        mount = UsdGeom.Xform.Define(stage, "/Body")
        mount.AddTranslateOp().Set((1, 2, 3))
        disk_light(stage, "/Body/Emit", self.scene.objects["a"]["light"], 51)
        surface = UsdGeom.Mesh.Get(stage, "/Body/Emit/Mesh")
        np.testing.assert_allclose(surface.GetPointsAttr().Get(), mesh.vertices)
        source = UsdLux.DiskLight.Get(stage, "/Body/Emit/Source")
        position = source.ComputeLocalToWorldTransform(Usd.TimeCode.Default()).ExtractTranslation()
        np.testing.assert_allclose(position, (1, 2, 3.03))
        attrs = light_attributes(stage, "/Body/Emit")
        for level in (51, 125, 17, 0, 51):
            with Sdf.ChangeBlock():
                update_lights([attrs], BytesIO(np.array([level], dtype="<f4").tobytes()))
            self.assertEqual(source.GetIntensityAttr().Get(), level)
            np.testing.assert_allclose(attrs[2].Get(), np.array(self.params["color"]) * level)

    def test_reject_invalid_data(self):
        for change in (
            dict(reference="c"),
            dict(body="missing"),
            dict(body="a"),
            dict(motion="custom"),
            dict(axis=(0, 0, 0)),
            dict(breaks=(2, 1)),
            dict(breaks=(0, np.inf)),
            dict(values=(1,)),
            dict(values=(1, 2, -1)),
        ):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.scene.light("a", intensity=replace(self.mapping, **change), **self.params)
        for change in (
            dict(radius=0),
            dict(intensity=np.nan),
            dict(xyz=(0, 0, np.inf)),
            dict(xyzw=(0, 0, 0, 0)),
            dict(color=(1, 2, 3)),
        ):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.scene.light("a", **(dict(self.params, intensity=2) | change))

    def test_reject_invalid_emissive_triangles_before_export(self):
        vertices = self.scene.objects["b"]["mesh"].vertices
        for faces in ([[0, 1, 2, 3]], [[0, 1, 2.5]], [[0, 1, 2.0]], [0, 1, 2], [[0, 1, 9]], []):
            mesh = SimpleNamespace(vertices=vertices, faces=faces)
            with self.subTest(faces=faces), self.assertRaisesRegex(ValueError, "integer indices"):
                self.scene.light("a", intensity=2, surface=(mesh, (1, 1, 1)), **self.params)
