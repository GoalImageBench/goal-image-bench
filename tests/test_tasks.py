import json
import os
import runpy
import tempfile
import threading
import unittest
import xml.etree.ElementTree as ET
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np
from PIL import Image
from simple_rua.agents import Opening
from yam_arena import station
from yam_arena.analysis import read_stl

from gib.cli import parser
from gib.evaluator.flow import program
from gib.registry import create, load, write_json
from gib.registry.branch import RUNTIME, digest, resolve
from gib.sdk import Camera, Scene
from gib.validation.scoring import check_reference, grade, value
from gib.validation.views import compare


class Packages(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.folder = create(self.root / "blank", "dual_yam")
        self.toml = self.folder / "task.toml"

    def manifest(self, goals='["front","rear"]'):
        self.toml.write_text(
            self.toml.read_text()
            .replace("# Set time_limit_s before verification.", "time_limit_s = 420")
            .replace("[]", goals)
        )

    def test_empty(self):
        task = load(self.folder)
        self.assertEqual(task.name, "Blank")
        self.assertEqual(task.labels, ("initial",))
        self.assertFalse(list((self.folder / "images").iterdir()))
        self.assertEqual(runpy.run_path(str(self.folder / "scene.py"))["setup"]("initial"), Scene())
        self.assertFalse((self.folder / "score.py").exists())
        self.assertFalse((self.folder / "reference.py").exists())
        with self.assertRaises(ValueError):
            task.check()
        with self.assertRaises(FileExistsError):
            create(self.folder, "franka")

    def test_identifiers_and_display_names(self):
        title = 'Arrange the “three” books on shelf "B"'
        path = create(self.root / "shelf_2", "franka", title)
        self.assertEqual(load(path).name, title)
        for slug in ("SpiceCaddy", "spiceCaddy", "a__b", "3_tasks", "bad_", "_bad", "a-b", "a" * 65):
            with self.subTest(slug=slug), self.assertRaisesRegex(ValueError, "task ID"):
                create(self.root / slug, "franka")
        for title in ("", "  ", "Two\nlines", "padded ", "spice_caddy", 123):
            with self.subTest(title=title), self.assertRaisesRegex(ValueError, "task.name"):
                create(self.root / "unused", "franka", title)
        self.toml.write_text(self.toml.read_text().replace('name = "Blank"\n', ""))
        with self.assertRaisesRegex(ValueError, "task.name"):
            load(self.folder)

    def test_images_required_and_static(self):
        self.manifest()
        t = load(self.folder)
        self.assertEqual(t.budget_ns, 8_400_000_000)
        for file in ("scene.py", "score.py", "reference.py"):
            (self.folder / file).write_text('raise RuntimeError("must never execute")')
        for k in t.labels:
            with self.assertRaises(ValueError):
                t.check()
            Image.new("RGB", (12, 10)).save(t.picture(k))
        original = t.check()
        (self.folder / "submission.json").write_text("{}")
        self.assertEqual(t.check(), original)
        Image.new("RGB", (12, 10), "red").save(t.picture("rear"))
        self.assertNotEqual(t.check(), original)
        (self.folder / "alias").symlink_to(self.toml)
        with self.assertRaises(ValueError):
            t.check()

    def test_labels(self):
        raw = self.toml.read_text()
        for g in ('["initial"]', '["a","a"]', '["../x"]', '[""]'):
            self.toml.write_text(raw.replace("[]", g))
            with self.assertRaises(ValueError):
                load(self.folder)
        self.toml.write_text(raw + "\n[wrist]\nfx=400\n")
        with self.assertRaises(ValueError):
            load(self.folder)

    def test_branch(self):
        self.enterContext(patch.dict(os.environ))
        folder = self.folder / "sim"
        folder.mkdir()
        raw = self.toml.read_text()
        for name in ("controller.py", "cord.py"):
            sub = self.root / name
            sub.mkdir()
            first = (RUNTIME / name).read_text().splitlines()[0]
            delta = (
                f"--- a/src/gib/runtime/{name}\n+++ b/src/gib/runtime/{name}\n"
                f"@@ -1,2 +1,2 @@\n-{first}\n+# custom\n {(RUNTIME / name).read_text().splitlines()[1]}\n"
            ).encode()
            (folder / "changes.patch").write_bytes(delta)
            base = digest()
            self.toml.write_text(
                raw + f'\n[simulator]\nbase_sha256="{base}"\npatch_sha256="{sha256(delta).hexdigest()}"\n'
            )
            if name == "controller.py":
                with self.assertRaises(ValueError):
                    resolve(load(self.folder), sub)
            else:
                self.assertEqual(resolve(load(self.folder), sub), sha256(delta).hexdigest())
                self.assertTrue((sub / "branch" / name).read_text().startswith("# custom"))
                self.assertEqual(digest(), base)
        (folder / "changes.patch").write_bytes(b"")
        with self.assertRaises(ValueError):
            load(self.folder)

    def test_scoring_prefix_hides_future_protection(self):
        from gib.validation.scoring import Record

        frames = [dict(seconds=0.004 * n, tick=n) for n in range(3)]
        events = [dict(time_ns=n * 10**6) for n in (2, 4, 6)]
        for name, rows in (("frames", frames), ("events", events)):
            (self.folder / (name + ".jsonl")).write_text("".join(json.dumps(row) + "\n" for row in rows))
        for stop, count in ((1, 0), (2, 2), (3, 3)):
            self.assertEqual(Record(self.folder, stop).events, tuple(events[:count]))

    def test_progress(self):
        folder = self.folder
        write_json(folder / "goals.json", {})
        (folder / "frames.jsonl").write_text("".join(json.dumps({"tick": n}) + "\n" for n in range(9)))
        (folder / "check_progress").write_text("prefix")
        self.assertEqual(grade(lambda r, g: dict(progress=r.last["tick"] / 8), folder), dict(progress=1.0))
        with self.assertRaises(ValueError):
            grade(lambda r, g: dict(progress=int(r.last["tick"] == 8)), folder)


class Contract(unittest.TestCase):
    def test_glass_and_attached_meshes(self):
        import trimesh

        from gib.runtime.build import asset_id, body

        scene = Scene()
        jar = trimesh.creation.cylinder(radius=0.024, height=0.06)
        scene.mesh("jar", jar, xyz=(0, 0, 0.03), mass=0.1, glass_ior=1.49, roughness=0.04)
        part = scene.objects["jar"]
        before = asset_id(part)
        with tempfile.TemporaryDirectory() as tmp:
            bare = body(Path(tmp), "jar", part)
            scene.visual("jar", trimesh.creation.icosphere(radius=0.01), color=(0.6, 0.1, 0.0))
            filled = body(Path(tmp), "jar", part)
            with np.load(Path(tmp) / "jar.npz") as arrays:
                for meta in filled["visual"]:
                    self.assertLess(arrays[meta["faces"]].max(), len(arrays[meta["vertices"]]))
        for key in ("mass", "com", "inertia", "collision", "pose"):
            self.assertEqual(bare[key], filled[key])
        glass, content = filled["visual"]
        self.assertEqual(glass["glass_ior"], 1.49)
        self.assertNotIn("glass_ior", content)
        self.assertNotEqual(before, asset_id(part))
        with self.assertRaises(ValueError):
            scene.visual("missing", jar)
        for invalid in (1.0, float("nan")):
            with self.assertRaisesRegex(ValueError, "Glass requires"):
                body(None, "jar", dict(part, glass_ior=invalid))

    def test_panda_d415_framing(self):
        from scipy.spatial.transform import Rotation
        from yam_arena.urdf import forward_kinematics

        from gib.embodiments.franka import wrist
        from gib.stations.camera import ASSETS

        camera = wrist()
        lens = camera.lens
        np.testing.assert_allclose(camera.pos, [0.0465, 0, 0.036])
        self.assertEqual((lens.width, lens.height), (1280, 720))
        centre = np.array([lens.width, lens.height]) / 2
        np.testing.assert_allclose([lens.cx, lens.cy], centre)
        focal = np.array([lens.fx, lens.fy])
        np.testing.assert_allclose(np.rad2deg(2 * np.arctan(centre / focal)), [69, 42])
        axes = Rotation.from_quat(camera.rot_xyzw).as_matrix() * [1, -1, -1]

        def project(points):
            v = (points - camera.pos) @ axes
            self.assertTrue(np.all(v[..., 2] > 0))
            return v[..., :2] / v[..., 2:] * focal + [lens.cx, lens.cy]

        tcp = project(np.array([0, 0, 0.1034]))
        np.testing.assert_allclose(tcp, [640, 403], atol=0.5)
        # At full opening the outer edges of both pads extend 21 px beyond the frame.
        bodies = json.loads((ASSETS / "scene.json").read_text())["bodies"]
        for gap, right_pad in ((0, [512, 641]), (0.04, [247, 438]), (0.08, [-21, 236])):
            q = dict(panda_finger_joint1=gap / 2, panda_finger_joint2=gap / 2)
            links = forward_kinematics(ASSETS / "panda.urdf", q, root="panda_hand")
            bounds = []
            for name in ("panda_leftfinger", "panda_rightfinger"):
                pad = bodies[name]["visual"][0]
                pose = pad["pose"]
                with np.load(ASSETS / (name + ".npz")) as mesh:
                    points = Rotation.from_quat(pose[3:]).apply(mesh[pad["vertices"]]) + pose[:3]
                link = links[name]
                uv = project(points @ link[:3, :3].T + link[:3, 3])
                self.assertTrue(np.all((uv[:, 1] > 0) & (uv[:, 1] < lens.height)))
                bounds.append([uv[:, 0].min(), uv[:, 0].max()])
            np.testing.assert_allclose(np.add(bounds[0], bounds[1][::-1]), lens.width, atol=1)
            np.testing.assert_allclose(bounds[1], right_pad, atol=1)

    def test_panda_hand(self):
        import warp as wp
        from simple_rua_envs.panda.robot import DEFAULT_GRIPPER, GRIPPERS, HOME

        from gib.runtime import controller
        from gib.runtime.build import compile_scene
        from gib.runtime.session import Runtime

        folder = Path(self.enterContext(tempfile.TemporaryDirectory())) / "world"
        compile_scene(folder, "franka", {"initial": Scene()})
        with wp.ScopedDevice("cpu"):
            arm = controller.load(folder)
            c = controller.Controller(
                arm, DEFAULT_GRIPPER, SimpleNamespace(send=lambda row: None), threading.Event()
            )
        runtime = Runtime(c, rewindable=False)
        hand = arm.rig["robot"]["gripper"]
        self.assertEqual(hand["type"], DEFAULT_GRIPPER)
        self.assertEqual(hand["width_limits"], [0, GRIPPERS[DEFAULT_GRIPPER]])
        self.assertEqual(c.measure()["width"], 0.08)
        np.testing.assert_allclose(arm.qpos, HOME)
        np.testing.assert_allclose(c.model.jnt_range[7:9], [[0, 0.04]] * 2)
        limits = ET.parse(folder / "planner.urdf").findall("./joint[@type='prismatic']/limit")
        self.assertEqual([float(x.get("upper")) for x in limits], [0.04, 0.04])
        for width in (-0.001, 0.080001, 0.14):
            with self.assertRaisesRegex(ValueError, "gap"):
                c.validate_actions([dict(tool="gripper", width=width)])
        for width in (0, 0.032, 0.08):
            c.submit("gripper", {"width": width})
            with c.lock:
                for _ in range(250):
                    runtime.advance()
                    if c.job is None:
                        break
            self.assertIsNone(c.job)
            np.testing.assert_allclose(arm.qpos[7:], width / 2, atol=1e-5)
            self.assertFalse(c.touching())

    def test_yam_rewind_during_cloth_freefall(self):
        from gib.runtime import yam
        from gib.runtime.build import compile_scene

        scene = Scene()
        nodes = [[x, y, 0.06] for x in (-0.02, 0.02) for y in (-0.02, 0.02)]
        scene.cloth("square", nodes, [[0, 2, 3], [0, 3, 1]])
        folder = Path(self.enterContext(tempfile.TemporaryDirectory())) / "world"
        compile_scene(folder, "dual_yam", {"initial": scene, "goal": scene})
        from gib.runtime.session import Runtime

        c = Runtime(
            yam.YamController(yam.load(folder), SimpleNamespace(send=lambda row: None), threading.Event()),
            rewindable=True,
        )

        def particles():
            return np.stack([c.sim.a.particle_q.numpy(), c.sim.a.particle_qd.numpy()])

        c.advance()
        endpoint = c.checkpoint()
        before = particles()
        c.advance()
        after = particles()
        self.assertFalse(np.array_equal(before, after))
        from dataclasses import replace

        arrays, before_step, ncon = endpoint.physics
        bad = arrays.copy()
        del bad["particle_qd"]
        with self.assertRaisesRegex(ValueError, "particle_qd"):
            c.restore(replace(endpoint, physics=(bad, before_step, ncon)))
        self.assertEqual(c.tick, 2)
        np.testing.assert_array_equal(particles(), after)

        for _ in range(32):
            c.advance()
        self.assertGreater(c.controller.data.ncon, 0)
        c.sim.a.particle_f.numpy()[0, 0] = 1
        c.sim.b.body_f.numpy()[0, 0] = 1
        c.sim.control.joint_f.numpy()[0] = 1
        c.restore(endpoint)
        self.assertEqual(c.controller.data.ncon, 0)
        np.testing.assert_array_equal(particles(), before)
        for name, array in c.checkpoint().physics[0].items():
            np.testing.assert_array_equal(array, arrays[name], err_msg=name)
        c.advance()
        np.testing.assert_array_equal(particles(), after)

    def test_yam_gripper_materials_preserve_triangles(self):
        import newton as nt
        from yam_arena import YAM_URDF

        from gib.runtime.yam import gripper_surfaces

        for name in ("gripper", "tip_left", "tip_right"):
            xyz = read_stl(YAM_URDF.parent / "assets" / (name + ".stl")).reshape(-1, 3)
            source = nt.Mesh(xyz, np.arange(len(xyz)), compute_inertia=False)
            body, detail = gripper_surfaces(name, source)
            self.assertLess(max(body.color), 0.3)
            for part in (body, detail):
                np.testing.assert_array_equal(part.vertices, source.vertices)
            faces = np.concatenate([part.indices.reshape(-1, 3) for part in (body, detail)])
            np.testing.assert_array_equal(faces[faces[:, 0].argsort()], source.indices.reshape(-1, 3))
            if name == "gripper":
                self.assertGreater(detail.metallic, body.metallic)
            else:
                self.assertGreater(detail.roughness, body.roughness)
                self.assertLess(detail.texture.max(), 85)

    def test_yam_cover_normals(self):
        # Inward-facing triangles on these flat panels show up as dark speckles.
        for link, center in (("link2", 0.0), ("link3", -0.060)):
            parts = station.ARM_PARTS[link]
            shell = read_stl(parts["white"])
            letters = read_stl(parts["engraving"])
            self.assertTrue(np.allclose(letters[:, :, 1], center - 0.0275, atol=5e-6))
            for offset in (-0.028, -0.0275, -0.026, 0.026, 0.028):
                with self.subTest(link=link, offset=offset):
                    mesh = letters if offset == -0.0275 else shell
                    panel = mesh[np.all(abs(mesh[:, :, 1] - center - offset) < 5e-6, axis=1)]
                    self.assertGreater(len(panel), 0)
                    normals = np.cross(panel[:, 1] - panel[:, 0], panel[:, 2] - panel[:, 0])
                    self.assertTrue(np.all(normals[:, 1] * offset > 0))

    def test_score_validation(self):
        for x in (True, "0", None, -1, float("nan"), float("inf"), 1.1):
            with self.assertRaises(ValueError):
                value({"progress": x})
        with self.assertRaises(ValueError):
            check_reference([{"progress": 1.0}, {"progress": 0.999}])

    def test_camera(self):
        with self.assertRaises(TypeError):
            Scene(wrist=Camera([0, 0, 0], [1, 0, 0]))
        external = Camera((0, -1, 0.5), (0, 0, 0.5), fx=300, fy=310)
        c = external.calibration(dict(K=np.eye(3)))
        self.assertEqual(c["K"][0][0], 300)
        self.assertAlmostEqual(np.linalg.det(c["R"]), 1.0)
        with self.assertRaises(ValueError):
            Camera((0, 0, 0), (0, 0, 1)).calibration(c)
        a = np.zeros((3, 4, 3), dtype=np.uint8)
        b = a.copy()
        b[1, 2, 0] = 1
        self.assertTrue(compare(a, a)["match"])
        self.assertFalse(compare(a, b)["match"])
        self.assertFalse(compare(a, b[:2])["match"])

    def test_rtx_noise_and_small_moved_object(self):
        expected = np.full((160, 240, 3), 100, dtype=np.uint8)
        sampled = expected + 1
        report = compare(expected, sampled, rtx=True)
        self.assertTrue(report["match"])
        self.assertFalse(report["exact"])
        self.assertFalse(compare(expected, expected + 2, rtx=True)["match"])
        sampled[61:73, 90:102] = 190
        report = compare(expected, sampled, rtx=True)
        self.assertLess(report["mae"], 1.5)
        self.assertGreater(report["max_local_mae"], 8)
        self.assertFalse(report["match"])

    def test_cli(self):
        self.assertFalse(parser().parse_args(["eval", "x"]).fast)
        self.assertTrue(parser().parse_args(["eval", "x", "--fast"]).fast)
        self.assertEqual(
            Opening(
                "", {}, (), {"image_path": "start"}, tuple(dict(image_path=f"g{i}") for i in range(1, 4))
            ).images,
            ("g1", "g2", "g3", "start"),
        )

    def test_action_filter(self):
        for tool in ("run", "write_state", "gripper"):
            with self.assertRaises(ValueError):
                program([dict(tool=tool)], "dual_yam")
        self.assertEqual(
            program([dict(tool="gripper", width=0.03, delay_s=0.012)], "franka")[0]["duration_ns"], 12000000
        )
