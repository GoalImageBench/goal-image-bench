"""Synthetic records exercise the eligibility boundary without using any online model."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image
from simple_rua.recording.decisions import FORMAT, MissingEvidence

from gib.agents import ASTRA, OPUS, Session
from gib.registry import MAX_TASK_BYTES, REVIEW_FRAME, create, load, select, write_json
from gib.registry.branch import digest
from gib.registry.evidence import evaluation, identity, read, run_key, submission, validate_live
from gib.registry.history import snapshot
from gib.registry.release import check_evaluation, check_packet, freeze


class Admission(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.root = root / "tasks"
        path = create(self.root / "unit_case", "franka")
        cfg = path / "task.toml"
        cfg.write_text(
            cfg.read_text()
            .replace("# Set time_limit_s before verification.", "time_limit_s = 100")
            .replace("goals = []", 'goals = ["final"]')
        )
        for name in ["reference.py", "score.py"]:
            (path / name).write_text('raise RuntimeError("Static test must never execute task Python")')
        self.task = task = load(path)
        for name in task.labels:
            Image.new("RGB", (960, 720)).save(task.picture(name))
        self.entry = entry = identity(task, digest())
        self.verification = dict(
            entry, scores=[dict(progress=1)] * 2, partial=dict(initial=0, progress=0.2, tick=8)
        )
        self.git("init", "-q")
        self.git("config", "user.email", "tests@example.invalid")
        self.git("config", "user.name", "GIB")
        self.git("commit", "-qm", "Base", "--allow-empty")
        self.base = self.git("rev-parse", "HEAD")
        self.commit()
        self.run = run = root / "output/unit_evidence"
        (run / "trace").mkdir(parents=True)
        (run / "video").mkdir()
        for name in (
            "video/scene.mp4",
            "video/timeline.jsonl",
            "frames.jsonl",
            "events.jsonl",
            "trace/interface.json",
            "trace/robot_tools.json",
            "goals.json",
        ):
            (run / name).write_bytes(b"synthetic")
        self.launch("codex", ASTRA, "high")
        write_json(run / "verification.json", self.verification)
        write_json(
            run / "trace/decisions.json",
            dict(
                schema=FORMAT,
                requests=[
                    dict(
                        request="one",
                        duration_ns=100 * 10**9,
                        calls=[dict(id=1, tool="run", at_ns=100 * 10**9 - 1)],
                    )
                ],
            ),
        )
        write_json(
            run / "trace/target_costs.json",
            dict(online_ns=100 * 10**9, tools=[dict(call=1, start_ns=100 * 10**9 - 1, duration_ns=0)]),
        )
        write_json(run / "score.json", dict(progress=0.39))
        self.budget(2 * 10**9)

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.root.parent, text=True).strip()

    def commit(self):
        self.git("add", "tasks")
        self.git("commit", "-qm", "Task")
        self.sha = snapshot(self.task)

    def launch(self, agent, model, effort):
        launch = dict(agent=agent, model=model, effort=effort)
        write_json(
            self.run / "entry.json",
            dict(self.entry, **launch, role="live", fast=False, version_cli="fixture", git_commit=self.sha),
        )
        from simple_rua.agents import HARNESSES

        flags = [agent, "--model", HARNESSES[agent].evaluation_model(model)]
        if effort:
            flags.extend(["--effort", effort])
        if agent == "opencode":
            flags = [
                "opencode",
                "--standalone",
                "run",
                *flags[1:],
                "--agent",
                "robot",
                "--title",
                "SimpleRUA",
                "--format",
                "json",
                "--file",
                "../obs/start.png",
                "--",
                "Check the scene",
            ]
        write_json(self.run / "trace/invocation.json", dict(launch, argv=flags))
        write_json(
            self.run / "trace/permissions.json",
            dict(
                harness=agent,
                receipts=[dict(model=model, effort=effort, tier=None, request="one")],
                violations=[],
                failures=[],
                service_tier=None,
            ),
        )

    def packet(self):
        receipt = evaluation(self.run, self.entry)
        check_evaluation(self.task, receipt)
        select(self.task, receipt["id"])
        self.task = load(self.task.path)
        self.review_frame(self.task.path)
        return submission(receipt, self.verification, self.entry)

    def review_frame(self, folder):
        file = folder / REVIEW_FRAME
        file.parent.mkdir(exist_ok=True)
        Image.new("RGB", (960, 720)).save(file)

    def record_video(self):
        import av

        video = self.run / "video"
        options = {
            "movflags": "frag_keyframe+empty_moov+default_base_moof",
            "video_track_timescale": "1000000",
        }
        with av.open(str(video / "scene.mp4"), "w", options=options) as clip:
            stream = clip.add_stream("libx264", rate=25)
            stream.width, stream.height = 960, 720
            stream.options = {"tune": "zerolatency", "bf": "0", "threads": "1"}
            for color in ("red", "blue"):
                clip.mux(stream.encode(av.VideoFrame.from_image(Image.new("RGB", (960, 720), color))))
            clip.mux(stream.encode())
        (video / "timeline.jsonl").write_text('{"pts_us":0}\n{"pts_us":40000}\n')

    def cli(self, *args):
        return subprocess.check_output(
            [sys.executable, "-IB", "-m", "gib.cli", *args], cwd=self.root.parent, text=True
        )

    def budget(self, ns):
        write_json(
            self.run / "script_audit.json",
            dict(
                budget_ns=2 * 10**9,
                totals_ns=[ns - 1, ns + 1, ns],
                total_ns=ns,
                calls=[dict(call=1, duration_ns=ns)],
            ),
        )
        write_json(
            self.run / "timing.json",
            dict(
                online_ns=100 * 10**9,
                reference_ns=100 * 10**9 + ns - 1,
                extra_ns=ns - 1,
                script_ns=ns,
                script_count=1,
            ),
        )

    def test_ssh_admits_task_only_and_binds_mode(self):
        from gib.protocol import CONTRIBUTOR, REMOTE_EVALUATION
        from gib.registry.evidence import digest

        trace = self.run / "trace"
        for path in (self.run / "entry.json", trace / "invocation.json"):
            write_json(path, dict(read(path), **CONTRIBUTOR, tools=["clock"]))
        events = trace / "adapter-events.jsonl"
        rows = [
            dict(kind="start", request_id="one", at_ns=700),
            dict(kind="end", request_id="one", at_ns=800, calls=[], final=True),
        ]
        events.write_text("".join(json.dumps(dict(r, recorded_ns=900)) + "\n" for r in rows))
        path = trace / "permissions.json"
        write_json(path, dict(read(path), adapter=dict(version=1, events_sha256=digest(events))))
        (trace / "session.jsonl").write_text("")
        write_json(
            trace / "decisions.json",
            dict(schema=FORMAT, requests=[dict(request="1", duration_ns=1200, calls=[])]),
        )
        write_json(trace / "target_costs.json", dict(online_ns=1200, tools=[]))
        write_json(
            self.run / "timing.json",
            dict(online_ns=1200, reference_ns=1200, extra_ns=0, script_ns=0, script_count=0),
        )
        write_json(
            self.run / "script_audit.json",
            dict(
                budget_ns=2 * 10**9,
                totals_ns=[0] * 3,
                total_ns=0,
                calls=[],
                rounds=[[], [], []],
                selected_round=0,
            ),
        )
        packet = self.packet()
        result = packet["evaluation"]
        self.assertEqual(result["schema"], REMOTE_EVALUATION)
        self.assertTrue(result["eligible"])
        self.assertEqual(result["run_type"], "contributor")
        write_json(self.task.path / "submission.json", packet)
        self.assertEqual(check_packet(self.task)["task"], self.task.id)
        for field, value in (("schema", "gib.evaluation.v1"), ("run_type", "official")):
            changed = dict(result, **{field: value})
            changed["run_key"] = run_key(changed)
            with self.assertRaises(ValueError):
                check_evaluation(self.task, changed)
        events.write_text("")
        with self.assertRaisesRegex(ValueError, "SSH contributor evidence"):
            evaluation(self.run, self.entry)

    def test_streaming_receipts_bind_attempts_and_source_log(self):
        from simple_rua.recording import causal

        from gib.registry import evidence

        trace = self.run / "trace"
        program = read(trace / "decisions.json")
        program["schema"] = causal.FORMAT
        group = program["requests"][0]
        group.update(outcome="completed", delay_ns=0, final=False, resume={"result": 1})
        group["calls"][0].update(
            rpc_id=3, call_id="a", arguments={}, delay_ns=0, dispatch="now", upper_bound=False
        )
        write_json(trace / "decisions.json", program)
        events = trace / "adapter-events.jsonl"
        at = 500 + 100 * 10**9 - 1
        facts = [
            dict(kind="start", request_id="one", at_ns=500),
            dict(kind="call", request_id="one", at_ns=at, index=0, call_id="a", tool="run"),
            dict(kind="end", request_id="one", at_ns=at + 1, calls=["a"]),
            dict(kind="bind", request_id="one", call_id="a", rpc_id=3, sent_ns=at),
            dict(kind="ingress", rpc_id=3, at_ns=at),
            dict(kind="returned", rpc_id=3, at_ns=at + 20),
            dict(kind="delivered", request_id="one", call_id="a", at_ns=at + 50),
        ]
        events.write_text("".join(json.dumps(dict(f, recorded_ns=at + 100)) + "\n" for f in facts))
        permissions = read(trace / "permissions.json")
        permissions["adapter"] = dict(version=1, events_sha256=evidence.digest(events))
        write_json(trace / "permissions.json", permissions)
        live = dict(event="tool.end", id=1, shell_start_ns=at, result=dict(data=dict(exit_code=0)))
        (trace / "session.jsonl").write_text(json.dumps(live) + "\n")
        audit_file = self.run / "script_audit.json"
        audit = read(audit_file)
        trials = [[dict(call=1, exit_code=0, duration_ns=t)] for t in audit["totals_ns"]]
        audit.update(rounds=trials, selected_round=2, calls=trials[2])
        write_json(audit_file, audit)
        self.assertTrue(validate_live(self.run, self.entry)["eligible"])
        # A late batch can include a reply beyond the deadline. Require its
        # complete source identity and leave the frozen timing unchanged.
        with events.open("a") as stream:
            for kind, stamp in (("start", at + 60), ("end", at + 70)):
                row = dict(kind=kind, request_id="later", at_ns=stamp, recorded_ns=at + 110)
                if kind == "end":
                    row.update(calls=[], final=True)
                print(json.dumps(row), file=stream)
        permissions["adapter"]["events_sha256"] = evidence.digest(events)
        permissions["receipts"].append(dict(permissions["receipts"][0], request="later"))
        write_json(trace / "permissions.json", permissions)
        self.assertEqual(validate_live(self.run, self.entry)["timing"], read(self.run / "timing.json"))
        permissions["receipts"][-1]["request"] = "unrelated"
        write_json(trace / "permissions.json", permissions)
        with self.assertRaisesRegex(ValueError, "receipts"):
            validate_live(self.run, self.entry)
        permissions["receipts"].pop()
        write_json(trace / "permissions.json", permissions)
        trials[0][0]["exit_code"] = 1
        write_json(audit_file, audit)
        with self.assertRaisesRegex(ValueError, "exit codes"):
            validate_live(self.run, self.entry)
        trials[0][0]["exit_code"] = 0
        write_json(audit_file, audit)
        write_json(trace / "decisions.json", dict(program, schema=FORMAT))
        with self.assertRaisesRegex(ValueError, "streaming decision format"):
            validate_live(self.run, self.entry)
        group["calls"][0]["delay_ns"] = 1
        write_json(trace / "decisions.json", program)
        with self.assertRaisesRegex(MissingEvidence, "dispatch delay"):
            validate_live(self.run, self.entry)
        group["calls"][0]["delay_ns"] = 0
        write_json(trace / "decisions.json", program)
        permissions["receipts"][0].pop("request")
        write_json(trace / "permissions.json", permissions)
        with self.assertRaisesRegex(ValueError, "receipts"):
            validate_live(self.run, self.entry)
        events.write_bytes(b"altered")
        with self.assertRaisesRegex(ValueError, "altered"):
            validate_live(self.run, self.entry)

    def test_exact_limits_and_release(self):
        result = self.packet()
        self.assertGreater(result["evaluation"]["timing"]["reference_ns"], 100 * 10**9)
        write_json(self.task.path / "submission.json", result)
        self.assertEqual(freeze(self.root)["tasks"], [check_packet(self.task)])
        (self.task.path / "score.py").write_text("changed")
        with self.assertRaises(ValueError):
            check_packet(self.task)

    def test_rename_preserves_receipt_and_checks_current_inputs(self):
        packet = self.packet()
        write_json(self.task.path / "submission.json", packet)
        old_digest = self.task.digest()
        path = self.task.path.rename(self.root / "simplified_unit_case")
        cfg = path / "task.toml"
        cfg.write_text(cfg.read_text().replace("unit_case", path.name).replace("Unit case", "Fit a gear"))
        self.task = load(path)
        self.commit()
        self.assertEqual(self.task.digest(), old_digest)
        row = check_packet(self.task)
        self.assertEqual((row["task"], row["name"]), (path.name, "Fit a gear"))
        self.assertEqual(freeze(self.root)["tasks"], [row])
        self.assertEqual(read(path / "submission.json"), packet)
        for file in ("score.py", "scene.py", "reference.py", "assets/part.bin"):
            p = path / file
            old = p.read_bytes() if p.exists() else None
            p.write_text("modified")
            with self.subTest(file=file), self.assertRaisesRegex(ValueError, "task_sha256"):
                check_packet(self.task)
            if old is None:
                p.unlink()
            else:
                p.write_bytes(old)
        for folder in ("../unit_case", "missing", path.name, None):
            receipt = dict(packet["evaluation"], task=folder)
            receipt["run_key"] = run_key(receipt)
            with self.subTest(folder=folder), self.assertRaises(ValueError):
                check_evaluation(self.task, receipt)
        Image.new("RGB", (480, 360)).save(path / REVIEW_FRAME)
        with self.assertRaisesRegex(ValueError, "resolution"):
            check_packet(self.task)

    def test_task_size_includes_review_files_and_tracked_caches(self):
        folder = self.task.path
        write_json(folder / "submission.json", self.packet())
        used = sum(f.stat().st_size for f in folder.rglob("*") if f.is_file())
        with (folder / "README.md").open("wb") as f:
            f.truncate(25 * 1024 * 1024 - used)
        cache = folder / "__pycache__" / "ignored.pyc"
        cache.parent.mkdir()
        cache.write_bytes(b"x")
        self.assertIn("OK", self.cli("check", folder))
        self.git("add", "-f", str(cache))
        with self.assertRaisesRegex(ValueError, "26214401 bytes.*26214400 bytes.*by 1 byte") as error:
            self.task.check()
        self.assertEqual(len(str(error.exception).splitlines()), 6)
        self.assertIn("README.md", str(error.exception).splitlines()[1])

    def test_pr_counts_each_blob_path_in_head_not_history_or_worktree(self):
        folder = self.task.path
        write_json(folder / "submission.json", self.packet())
        (folder / "README.md").write_text("Test")
        script = Path(__file__).resolve().parents[1] / "scripts/check-pr.py"
        command = [sys.executable, "-IB", script, self.base, "HEAD"]
        # Highly compressible, identical blobs under two paths. Leave neither in the checkout.
        paths = [folder / "assets" / ".hidden", folder / "__pycache__" / "forced.pyc"]
        for path in paths:
            path.parent.mkdir(exist_ok=True)
            with path.open("wb") as f:
                f.truncate(MAX_TASK_BYTES // 2)
        self.git("add", "-f", "tasks")
        self.git("commit", "-qm", "Oversized package")
        for path in paths:
            path.unlink()
        result = subprocess.run(command, cwd=self.root.parent, text=True, capture_output=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("25 MiB", result.stderr)
        for path in paths:
            self.assertIn(str(path.relative_to(folder)), result.stderr)
        self.commit()
        subprocess.check_output(command, cwd=self.root.parent)

    def test_pack_checks_final_bytes_before_replacing_either_file(self):
        from types import SimpleNamespace
        from unittest.mock import patch

        from gib.evaluator.flow import submit

        self.record_video()
        folder = self.task.path
        receipt = evaluation(self.run, self.entry)
        write_json(self.run / "evaluation.json", receipt)
        manifest, packet = folder / "task.toml", folder / "submission.json"
        args = SimpleNamespace(cmd="pack", run=self.run, verification=None)
        with patch("gib.evaluator.flow.rescore", return_value=read(self.run / "score.json")):
            submit(args, self.task, self.run.parent / "pack", self.entry)
            expected = manifest.read_bytes(), packet.read_bytes()
            used = sum(f.stat().st_size for f in folder.rglob("*") if f.is_file())
            select(load(folder), "old")
            write_json(packet, {"old": True})
            self.review_frame(folder)
            image = folder / REVIEW_FRAME
            before = manifest.read_bytes(), packet.read_bytes(), image.read_bytes()
            with (folder / "README.md").open("wb") as f:
                f.truncate(MAX_TASK_BYTES - used + 1)
                task = load(folder)
                entry = identity(task, digest())
                with self.assertRaisesRegex(ValueError, "26214401 bytes"):
                    submit(args, task, self.run.parent / "pack", entry)
                self.assertEqual((manifest.read_bytes(), packet.read_bytes(), image.read_bytes()), before)
                f.truncate(MAX_TASK_BYTES - used)
            submit(args, task, self.run.parent / "pack", entry)
            self.assertEqual((manifest.read_bytes(), packet.read_bytes()), expected)

    def test_pr_task_id_is_unique_and_title_uses_it(self):
        existing = self.sha
        packet = self.packet()
        (self.task.path / "README.md").write_text("Test")
        write_json(self.task.path / "submission.json", packet)
        self.commit()
        script = Path(__file__).resolve().parents[1] / "scripts/check-pr.py"

        def check(base, title):
            return subprocess.run(
                [sys.executable, "-IB", script, base, self.sha],
                cwd=self.root.parent,
                env=dict(os.environ, PR_TITLE=title),
                text=True,
                capture_output=True,
            )

        title = "Add task unit_case: Fit a gear"
        valid = check(self.base, title)
        self.assertEqual(valid.returncode, 0)
        self.assertNotIn("::warning::", valid.stderr)
        self.assertIn("already exists", check(existing, title).stderr)
        for bad in ("Add task Unit case: Fit a gear", "Add task other: Fit a gear", "Add task unit_case: "):
            result = check(self.base, bad)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("::warning::Suggested PR title", result.stderr)

        (self.task.path / REVIEW_FRAME).unlink()
        self.commit()
        with self.assertRaisesRegex(ValueError, REVIEW_FRAME):
            check_packet(self.task)
        rejected = check(self.base, title)
        self.assertNotEqual(rejected.returncode, 0)
        self.assertIn(REVIEW_FRAME, rejected.stderr)

    def old_submission(self):
        """Create a submitted task on an earlier, real Git tree, then advance the upstream runtime."""
        from gib.registry.branch import ALLOWED, RUNTIME

        original = self.sha
        self.git("checkout", "-q", "--detach", self.base)
        runtime = self.root.parent / "src/gib/runtime"
        runtime.mkdir(parents=True)
        for name in ALLOWED:
            (runtime / name).write_bytes(b"# prior edition\n" + (RUNTIME / name).read_bytes())
        self.git("add", "src")
        self.git("commit", "-qm", "Earlier simulator")
        self.base = self.git("rev-parse", "HEAD")
        self.git("restore", "--source", original, "--worktree", "--", "tasks")
        self.commit()
        self.entry["simulator_sha256"] = digest(lambda name: (runtime / name).read_bytes())
        self.verification.update(self.entry)
        write_json(self.run / "verification.json", self.verification)
        self.launch("codex", ASTRA, "high")
        (self.task.path / "README.md").write_text("Example")
        write_json(self.task.path / "submission.json", self.packet())
        self.commit()
        self.git("checkout", "-q", "--detach", self.base)
        for name in ALLOWED:
            (runtime / name).write_bytes((RUNTIME / name).read_bytes())
        self.git("commit", "-qam", "New simulator")
        self.upstream = self.git("rev-parse", "HEAD")
        self.git("checkout", "-q", "--detach", self.sha)

    def test_old_submission_survives_upstream_sync_and_release(self):
        self.old_submission()
        validator = Path(__file__).resolve().parents[1] / "scripts/check-pr.py"
        for sync in (False, True):
            if sync:
                self.git("merge", "-q", "--no-ff", self.upstream)
            subprocess.check_output(
                [sys.executable, "-IB", validator, self.upstream, "HEAD"], cwd=self.root.parent
            )
        head = self.git("rev-parse", "HEAD")
        self.git("checkout", "-q", "--detach", self.upstream)
        self.git("merge", "-q", "--no-ff", head)
        self.git("commit", "-qm", "Later main update", "--allow-empty")
        (row,) = freeze(self.root)["tasks"]
        self.assertEqual(row["simulator_sha256"], digest())
        self.assertEqual(row["verified_simulator_sha256"], self.entry["simulator_sha256"])
        packet = self.task.path / "submission.json"
        packet.write_bytes(packet.read_bytes() + b"\n")
        with self.assertRaisesRegex(ValueError, "committed packet"):
            freeze(self.root)
        self.commit()
        with self.assertRaisesRegex(ValueError, "intact task merge"):
            freeze(self.root)

    def test_trust_only_an_exact_framework_tip_merged_into_main(self):
        self.old_submission()
        root = self.root.parent

        def commit(tree, *parents):
            flags = [arg for parent in parents for arg in ("-p", parent)]
            return self.git("commit-tree", tree + "^{tree}", *flags, "-m", "Fixture")

        main = commit(self.base + "^", self.base + "^")
        synced = commit(self.base, main, self.base)
        later = commit(self.upstream, synced, self.upstream)
        row = check_packet(self.task, upstream=later)
        self.assertEqual(row["verified_simulator_sha256"], self.entry["simulator_sha256"])
        for invalid in (
            commit(self.upstream, main, self.upstream),  # The task forked at an unpublished intermediate.
            commit(self.upstream, main, self.base),  # Merge changed the framework.
            commit(self.base, main, self.base, self.upstream),  # Octopus merge.
        ):
            with self.subTest(invalid=invalid), self.assertRaisesRegex(ValueError, "first-parent"):
                check_packet(self.task, upstream=invalid)
        from gib.registry.history import trusted_base

        ordinary = commit(self.sha, main, self.sha)
        self.assertFalse(trusted_base(root, ordinary, self.sha))

    def test_old_base_does_not_cover_changed_inputs_or_resigned_packet(self):
        self.old_submission()
        self.git("merge", "-q", "--no-ff", self.upstream)
        (self.task.path / "score.py").write_text("changed")
        with self.assertRaisesRegex(ValueError, "committed submission"):
            check_packet(self.task, upstream=self.upstream)
        packet = self.task.path / "submission.json"
        write_json(packet, dict(read(packet), task_sha256=self.task.digest()))
        self.commit()
        with self.assertRaisesRegex(ValueError, "simulator_sha256"):
            check_packet(self.task, upstream=self.upstream)

    def test_reverted_runtime_change_cannot_supply_its_own_baseline(self):
        self.old_submission()
        runtime = self.root.parent / "src/gib/runtime/dynamics.py"
        self.git("restore", "--source", self.upstream, "--worktree", "--", "src")
        packet = self.task.path / "submission.json"
        packet.write_bytes(packet.read_bytes() + b"\n")
        self.git("commit", "-qam", "Change source and packet together")
        self.git("restore", "--source", self.base, "--worktree", "--", "src")
        self.git("commit", "-qam", "Hide source change")
        self.assertTrue(runtime.read_bytes().startswith(b"# prior edition"))
        with self.assertRaisesRegex(ValueError, "only its own task folder"):
            check_packet(self.task, upstream=self.upstream)

    def test_historical_release_requires_an_intact_merge(self):
        self.old_submission()
        with self.assertRaisesRegex(ValueError, "intact task merge"):
            freeze(self.root)
        self.git("checkout", "-q", "--detach", self.upstream)
        self.git("merge", "-q", "--no-ff", "--no-commit", self.sha)
        (self.task.path / "README.md").write_text("Edited during integration")
        self.git("commit", "-qam", "Conflict edit")
        with self.assertRaisesRegex(ValueError, "integration merge changed"):
            freeze(self.root)

    def test_original_evaluation_after_site_removal(self):
        from unittest.mock import patch

        from gib.registry import site_migration
        from gib.registry.history import git

        root = self.root.parent
        (root / "site").mkdir()
        (root / "site/sample").write_text("unrelated")
        self.git("add", "site")
        original_tree = self.git("write-tree")
        site_tree = self.git("rev-parse", original_tree + ":site")
        self.git("restore", "--staged", "site")

        # Only the new history exists. Hold the original commit bytes in memory.
        new = self.sha
        old_parent = self.git("commit-tree", original_tree, "-m", "Before removal")
        raw = git(root, "cat-file", "commit", new)
        original = raw.replace(self.git("rev-parse", "HEAD^{tree}").encode(), original_tree.encode(), 1)
        original = original.replace(self.base.encode(), old_parent.encode(), 1)
        old = git(root, "hash-object", "-t", "commit", "--stdin", data=original).decode().strip()
        self.sha = old
        self.launch("codex", ASTRA, "high")
        receipt = evaluation(self.run, self.entry)
        with self.assertRaises(ValueError):
            check_evaluation(self.task, receipt)
        proof = (new, (old_parent, self.base))
        with (
            patch.object(site_migration, "SITE_TREE", site_tree),
            patch.dict(site_migration.EVALUATIONS, {old: proof}),
        ):
            check_evaluation(self.task, receipt)
            with self.assertRaisesRegex(ValueError, "PR history"):
                check_evaluation(self.task, receipt, head=self.base)
            for bad in [(new, (self.base, self.base)), (new, (old_parent, new)), (self.base, *proof[1:])]:
                with self.subTest(bad=bad), patch.dict(site_migration.EVALUATIONS, {old: bad}):
                    with self.assertRaises(ValueError):
                        check_evaluation(self.task, receipt)
            with patch.object(site_migration, "SITE_TREE", "0" * 40), self.assertRaises(ValueError):
                check_evaluation(self.task, receipt)
        with self.assertRaises(ValueError):
            git(root, "cat-file", "-t", old)

    def test_shallow_history_cannot_authenticate_an_old_submission(self):
        self.old_submission()
        path = self.root.parent / "shallow"
        self.git("clone", "-q", "--depth=1", self.root.parent.as_uri(), str(path))
        with self.assertRaisesRegex(ValueError, "complete history"):
            freeze(path / "tasks")

    def test_latest_matching_verification_and_explicit_override(self):
        from gib.evaluator.flow import find_verification

        out = self.run.parent / "next-eval"
        out.mkdir()
        paths = []
        for index, change in enumerate(
            (
                {},
                {"task": "old_name", "reference_video": False},
                {"platform_sha256": "0" * 64},
                {"task_sha256": "0" * 64},
                {"simulator_sha256": "0" * 64},
                {"scores": [{"progress": 1}]},
                {"partial": {"initial": 0, "progress": 0}},
            )
        ):
            folder = self.run.parent / f"previous-{index}"
            folder.mkdir()
            path = folder / "verification.json"
            write_json(path, dict(self.verification, **change))
            os.utime(path, (2_000_000_000 + index,) * 2)
            paths.append(folder)
        self.assertEqual(find_verification(out, self.entry, None)["task"], "old_name")
        self.assertEqual(find_verification(out, self.entry, paths[0]), self.verification)
        with self.assertRaisesRegex(ValueError, "platform_sha256"):
            find_verification(out, self.entry, paths[2])
        self.assertIsNone(find_verification(out, dict(self.entry, time_limit_s=500), None))

    def test_eval_reuses_verification_but_verify_always_runs(self):
        from contextlib import nullcontext
        from types import SimpleNamespace
        from unittest.mock import patch

        from gib.evaluator import flow

        prepared = SimpleNamespace(digest=self.task.digest())
        for cmd, cached, video, expected in (
            ("eval", False, False, 1),
            ("eval", True, False, 0),
            ("verify", True, False, 1),
            ("verify", True, True, 1),
        ):
            out = self.run.parent / f"{cmd}-{cached}-{video}"
            out.mkdir()
            args = SimpleNamespace(cmd=cmd, git_commit=self.sha, verification=None, video=video)
            report = dict(self.verification, reference_video=False)
            if not cached:
                report["time_limit_s"] = 40
            write_json(self.run / "verification.json", report)
            with (
                self.subTest(cmd=cmd, cached=cached, video=video),
                patch.object(flow, "prepare", return_value=nullcontext(prepared)),
                patch.object(flow, "verify") as verify,
                patch.object(flow, "run_episode", side_effect=RuntimeError("model boundary")) as live,
            ):
                if cmd == "eval":
                    with self.assertRaisesRegex(RuntimeError, "model boundary"):
                        flow.dispatch(args, self.task, out, digest())
                    if cached:
                        self.assertEqual(read(out / "verification.json"), report)
                else:
                    flow.dispatch(args, self.task, out, digest())
                    live.assert_not_called()
                    self.assertEqual(verify.call_args.kwargs, {"video": video})
                self.assertEqual(verify.call_count, expected)

    def test_quick_verification_still_requires_live_video(self):
        write_json(self.run / "verification.json", dict(self.verification, reference_video=False))
        evaluation(self.run, self.entry)
        (self.run / "video/scene.mp4").unlink()
        with self.assertRaisesRegex(FileNotFoundError, "scene.mp4"):
            evaluation(self.run, self.entry)

    def test_changed_reference_is_verified_once_for_submit_and_pack(self):
        from contextlib import nullcontext
        from types import SimpleNamespace
        from unittest.mock import patch

        from gib.evaluator import flow

        self.record_video()
        receipt = evaluation(self.run, self.entry)
        write_json(self.run / "evaluation.json", receipt)
        (self.task.path / "reference.py").write_text("def actions(): yield dict(tool='gripper', width=0.04)")
        current = identity(self.task, digest())
        prepared = SimpleNamespace(task=self.task, digest=self.task.digest())

        def trial(run, p, entry, *, requests):
            self.assertFalse(entry["reference_video"])
            run.mkdir()
            if entry["probe"]:
                write_json(run / "partial.json", self.verification["partial"])
            return dict(progress=1)

        with (
            patch.object(flow, "prepare", return_value=nullcontext(prepared)) as prepare,
            patch.object(flow, "run_episode", side_effect=trial) as execute,
        ):
            for cmd in ("submit", "pack"):
                out = self.run.parent / cmd
                out.mkdir()
                args = SimpleNamespace(cmd=cmd, evaluation=self.run.name, run=self.run, verification=None)
                flow.submit(args, load(self.task.path), out, current)
                self.assertEqual(read(self.task.path / "submission.json")["evaluation"], receipt)
                self.assertEqual(execute.call_count, 2)
            prepare.assert_called_once()

    def test_pack_renamed_task_reuses_verification(self):
        from types import SimpleNamespace
        from unittest.mock import patch

        from gib.evaluator.flow import submit

        self.record_video()
        receipt = evaluation(self.run, self.entry)
        write_json(self.run / "evaluation.json", receipt)
        path = self.task.path.rename(self.root / "gear_train")
        manifest = path / "task.toml"
        manifest.write_text(
            manifest.read_text().replace("unit_case", path.name).replace("Unit case", "Fit gears")
        )
        current = load(path)
        args = SimpleNamespace(cmd="pack", run=self.run, verification=None)
        with (
            patch("gib.evaluator.flow.prepare") as prepare,
            patch("gib.evaluator.flow.rescore", return_value=read(self.run / "score.json")) as rescore,
        ):
            submit(args, current, self.run.parent / "pack", identity(current, digest()))
            prepare.assert_not_called()
            rescore.assert_called_once()
        self.assertEqual(read(path / "submission.json")["evaluation"], receipt)
        self.assertEqual(check_packet(load(path))["task"], path.name)

    def test_evaluation_before_display_names(self):
        from gib.registry import input_file, task_digest

        folder = self.task.path
        cfg = folder / "task.toml"
        original = cfg.read_text()
        cfg.write_text(original.replace('name = "Unit case"\n', ""))
        self.git("commit", "-am", "Before task.name", "-q")
        files = [f.relative_to(folder).as_posix() for f in folder.rglob("*") if f.is_file()]
        legacy = task_digest(filter(input_file, files), lambda f: (folder / f).read_bytes(), legacy=True)
        receipt = evaluation(self.run, self.entry)
        receipt.update(git_commit=self.git("rev-parse", "HEAD"), task_sha256=legacy)
        receipt["run_key"] = run_key(receipt)
        cfg.write_text(original.replace("unit_case", "renamed_task"))
        task = load(folder.rename(self.root / "renamed_task"))
        self.assertNotEqual(legacy, task.digest())
        check_evaluation(task, receipt)
        receipt.update(task_sha256=task.digest())
        receipt["run_key"] = run_key(receipt)
        with self.assertRaisesRegex(ValueError, "task_sha256"):
            check_evaluation(task, receipt)

    def test_contact_overflow_blocks_verify_and_eval(self):
        from contextlib import chdir, nullcontext
        from types import SimpleNamespace
        from unittest.mock import Mock, patch

        import mujoco
        import numpy as np
        from simple_rua.tools.bridge import Bridge

        from gib.evaluator import flow
        from gib.runtime.dynamics import Dynamics, InvalidPhysics

        # Force a real native constraint allocation failure on the first substep.
        boxes = "".join(
            f'<body pos="{i} 0 1"><freejoint/><geom type="box" size=".3 .3 .3" condim="6"/></body>'
            for i in range(8)
        )
        model = mujoco.MjModel.from_xml_string(
            '<mujoco><size memory="128K"/><option cone="elliptic" jacobian="dense"/>'
            f'<worldbody><geom type="plane" size="1 1 .1"/>{boxes}</worldbody></mujoco>'
        )

        def supervise(run, *args, driver, **kwargs):
            data = mujoco.MjData(model)
            data.time = 1.25
            data.qpos[2::7] = 0.295
            if warning == mujoco.mjtWarning.mjWARN_BADQACC:
                # On auto-reset only BADQACC survives the preceding constraint overflow.
                data.qfrc_applied[0] = 1e20
            solver = SimpleNamespace(mj_data=data, step=lambda *_: mujoco.mj_step(model, data))
            sim = SimpleNamespace(solver=solver, solver_substeps=2, a=None, b=None, control=None)
            driver.runtime = SimpleNamespace(
                lock=nullcontext(), tick=0, step=1, submit=lambda *_: {}, advance=lambda: Dynamics.step(sim)
            )
            driver.frame = 1  # The first motion starts after the initial exposure.
            driver.source = Mock()
            driver.source.before.return_value = 0
            driver.bridge = Bridge(run, driver, Mock(), shell=False, driver=driver)
            with patch.object(driver.runtime, "submit", side_effect=RuntimeError("bad action")):
                self.assertEqual(driver.bridge.call("gripper", {"width": 0.04}), {"error": "bad action"})
            driver.bridge.call("gripper", {"width": 0.04})
            self.fail("Invalid physics returned as ordinary tool feedback")

        prepared = SimpleNamespace(
            task=self.task,
            digest=self.task.digest(),
            sensor=Mock(),
            layouts={"final": {}},
            cameras={"initial": {}, "final": {}},
            images={key: np.zeros((4, 4, 3), np.uint8) for key in self.task.labels},
            wrist_images={},
        )
        session = Mock()
        evidence = session.start.return_value
        evidence.fast = False
        evidence.harness = SimpleNamespace(
            name="codex", model=ASTRA, effort="high", version=lambda: "fixture"
        )
        actions = dict(full=[dict(tool="gripper", width=0.04)], partial=None)
        for cmd, warning in (
            ("verify", mujoco.mjtWarning.mjWARN_CNSTRFULL),
            ("eval", mujoco.mjtWarning.mjWARN_CNSTRFULL),
            ("eval", mujoco.mjtWarning.mjWARN_BADQACC),
        ):
            out = self.run.parent / f"{cmd}-{warning.name}"
            out.mkdir()
            args = SimpleNamespace(
                cmd=cmd, git_commit=self.sha, verification=self.run, session=session, video=False
            )
            with (
                self.subTest(cmd=cmd, warning=warning),
                chdir(out),  # Keep MuJoCo's native warning log inside the test directory.
                patch.object(flow, "prepare", return_value=nullcontext(prepared)),
                patch.object(flow, "invoke", return_value=actions),
                patch("gib.agents.sandbox.prepare_sandbox"),
                patch("simple_rua.runner.supervise", side_effect=supervise),
                self.assertRaisesRegex(InvalidPhysics, rf"{warning.name} at 1\.250000 s"),
            ):
                flow.dispatch(args, self.task, out, digest())
            self.assertFalse((out / ("verification.json" if cmd == "verify" else "evaluation.json")).exists())

    def test_pack_freeze_and_dispatch_without_live_model(self):
        from contextlib import nullcontext
        from types import SimpleNamespace
        from unittest.mock import patch

        from gib.evaluator.flow import dispatch
        from gib.registry.release import run_suite

        self.record_video()
        task = self.task.path
        (task / "score.py").write_text(
            "def score(record,goals): return dict(progress=record.last['progress'])"
        )
        self.commit()
        entry = identity(self.task, digest())
        write_json(self.run / "verification.json", dict(self.verification, **entry, reference_video=False))
        launch = self.run / "entry.json"
        write_json(launch, dict(read(launch), **entry, git_commit=self.sha))
        write_json(self.run / "goals.json", {"final": {}})
        (self.run / "frames.jsonl").write_text('{"tick":0,"progress":1.0}\n')
        write_json(self.run / "score.json", dict(progress=1.0))

        # Only the GPU and model are replaced. Exercise real scoring and receipt creation.
        live = SimpleNamespace(cmd="eval", git_commit=self.sha, verification=self.run)
        prepared = SimpleNamespace(digest=self.task.digest())
        with (
            patch("gib.evaluator.flow.prepare", return_value=nullcontext(prepared)),
            patch("gib.evaluator.flow.run_episode") as run,
        ):
            dispatch(live, self.task, self.run, digest())
            run.assert_called_once_with(
                self.run, prepared, dict(entry, role="live", git_commit=self.sha), live=live
            )
        receipt = read(self.run / "evaluation.json")
        self.assertTrue(read(self.run / "report.json")["eligible"])
        self.assertEqual(receipt["git_commit"], self.sha)
        self.assertEqual(receipt["id"], self.run.name)
        self.assertEqual(receipt["run_key"], run_key(receipt))
        self.cli("pack", task, "--run", self.run)
        packed = read(task / "submission.json")
        self.cli("submit", task, "--eval", self.run.name)
        self.assertEqual(read(task / "submission.json"), packed)
        with Image.open(task / REVIEW_FRAME) as frame:
            self.assertEqual(frame.size, (960, 720))
            self.assertGreater(frame.getpixel((0, 0))[2], 245)
        self.cli("check", task, "--submission")
        release = Path(self.cli("freeze", "--root", self.root).strip().splitlines()[-1])
        session = Session("claude", OPUS, "high", False)
        args = SimpleNamespace(release=release, root=self.root, session=session)
        output = self.run / "suite"
        output.mkdir()

        actual = subprocess.run
        launches = []
        report = dict(valid=True)

        def evaluate(argv, **kwargs):
            if argv[0] == "git":
                return actual(argv, **kwargs)
            launches.append(argv)
            stdout, check = kwargs["stdout"], kwargs["check"]
            self.assertTrue(check)
            self.assertEqual(argv[4:], ["eval", str(task), *session.flags()])
            print(self.run, file=stdout)
            write_json(self.run / "report.json", report)

        with patch("subprocess.run", side_effect=evaluate):
            run_suite(args, output)
            self.assertEqual(read(output / "results.json")[0]["task"], self.task.id)
            report.update(run_type="contributor")
            rejected = self.run / "suite-contributor"
            rejected.mkdir()
            with self.assertRaisesRegex(ValueError, "Contributor runs"):
                run_suite(args, rejected)
            self.assertFalse((rejected / "results.json").exists())
            write_json(release, dict(read(release), platform_sha256="0" * 64))
            with self.assertRaisesRegex(ValueError, "platform_sha256"):
                run_suite(args, output)
            self.assertEqual(len(launches), 2)

    def test_renderer_is_mandatory(self):
        packet = self.packet()
        self.assertEqual(packet["renderer"], "IsaacSimRTX")
        for change in (
            {"renderer": "SensorCamera"},
            {"simulator": "other"},
            {"protocol": "gib.deployment.v1"},
            {"goals": ["other"]},
            {"wrist_protection": {}},
        ):
            write_json(self.task.path / "submission.json", dict(packet, **change))
            with self.assertRaisesRegex(ValueError, "Incompatible evidence"):
                check_packet(self.task)

    def test_any_valid_progress_can_be_submitted(self):
        for progress in (0, 0.3999999, 0.4, 0.4000001, 1.0):
            with self.subTest(progress=progress):
                write_json(self.run / "score.json", dict(progress=progress))
                result = self.packet()["evaluation"]
                self.assertTrue(result["eligible"])
                self.assertEqual(result["progress"], progress)

    def test_over_budget_run_is_ineligible(self):
        write_json(self.run / "score.json", dict(progress=0))
        self.budget(2 * 10**9 + 1)
        result = validate_live(self.run, self.entry)
        self.assertFalse(result["valid"])
        self.assertFalse(result["eligible"])
        with self.assertRaises(ValueError):
            self.packet()

    def test_custom_provider(self):
        p = self.run / "trace/invocation.json"
        write_json(
            p, dict(read(p), argv=["codex", "exec", "--model", ASTRA, "-c", 'model_provider="fixture"'])
        )
        self.assertFalse(validate_live(self.run, self.entry)["eligible"])

    def test_fast_requires_receipt(self):
        entry = self.run / "entry.json"
        write_json(entry, dict(read(entry), fast=True))
        with self.assertRaises(ValueError):
            validate_live(self.run, self.entry)
        p = self.run / "trace/permissions.json"
        row = read(p)
        row["receipts"][0]["tier"] = "priority"
        row["service_tier"] = "priority"
        write_json(p, row)
        self.assertTrue(validate_live(self.run, self.entry)["eligible"])

    def test_historical_opus_and_pr_on_base(self):
        """The static job runs base code, with only tasks restored from the head."""
        self.record_video()
        self.launch("claude", OPUS, "high")
        folder = self.task.path
        evaluated = self.sha
        write_json(self.run / "score.json", dict(progress=0.8))
        old = evaluation(self.run, self.entry)
        self.assertTrue(old["eligible"])
        # Simulate an intact receipt from before the submission policy changed.
        old["eligible"] = False
        old["run_key"] = run_key(old)
        write_json(self.run / "evaluation.json", old)
        self.assertEqual(old["label"], "Opus-5.6 High x Claude Code")
        (folder / "wood.bin").write_bytes(b"updated asset")
        (folder / "README.md").write_text("A different finish")
        self.review_frame(folder)
        cfg = folder / "task.toml"
        cfg.write_text(cfg.read_text().replace("= 100", "= 25"))
        self.commit()
        current = load(folder)
        verify = self.run.parent / "updated"
        verify.mkdir()
        entry = identity(current, digest())
        write_json(verify / "verification.json", dict(self.verification, **entry))
        self.cli("submit", folder, "--eval", self.run.name, "--verification", verify)
        with Image.open(folder / REVIEW_FRAME) as frame:
            self.assertGreater(frame.getpixel((0, 0))[2], 245)
        current = load(folder)
        self.assertEqual(current.evaluation, self.run.name)
        self.assertEqual(current.digest(), entry["task_sha256"])
        self.assertNotEqual(current.digest(), old["task_sha256"])
        self.assertEqual(old["git_commit"], evaluated)
        self.assertEqual(check_packet(current)["time_limit_s"], 25)
        self.assertEqual(old["time_limit_s"], 100)
        self.assertEqual(old["timing"]["script_ns"], 2_000_000_000)
        self.assertEqual(read(folder / "submission.json")["evaluation"], old)
        self.commit()
        head = self.sha
        self.git("checkout", "--detach", "-q", self.base)
        self.git("restore", "--source", head, "--worktree", "--", "tasks")
        with self.assertRaisesRegex(ValueError, "PR history"):
            check_packet(current)
        validator = Path(__file__).resolve().parents[1] / "scripts/check-pr.py"
        subprocess.check_output([sys.executable, "-IB", validator, self.base, head], cwd=self.root.parent)

    def test_dirty_before_eval(self):
        from unittest.mock import patch

        from gib.cli import main

        (self.root.parent / "notes.txt").write_text("other work")
        for name in (".DS_Store", "images/.DS_Store", "images/Thumbs.db", "desktop.ini"):
            (self.task.path / name).write_bytes(b"metadata")
        self.assertEqual(self.task.check(), self.entry["task_sha256"])
        self.assertEqual(snapshot(self.task), self.sha)
        for name in ("score.py", "scene.py", "images/final.png", "asset.bin", "sim/extra.dat"):
            path = self.task.path / name
            path.parent.mkdir(exist_ok=True)
            old = path.read_bytes() if path.exists() else None
            path.write_bytes(b"changed")
            with (
                patch.object(sys, "argv", ["gib", "eval", str(self.task.path)]),
                patch("gib.evaluator.flow.dispatch") as start,
                self.assertRaisesRegex(ValueError, "Commit"),
            ):
                main()
            start.assert_not_called()
            if old is None:
                path.unlink()
            else:
                path.write_bytes(old)
        self.git("checkout", "-q", "--detach", self.base)
        self.git("restore", "--source", self.sha, "--worktree", "--", "tasks")
        with self.assertRaisesRegex(ValueError, "Commit"):
            snapshot(self.task)

    def test_key_commit_and_selection(self):
        packet = self.packet()
        receipt = packet["evaluation"]
        self.assertEqual(receipt["label"], "Astra-6.3 High x Codex")
        for change in [dict(progress=0.3), dict(git_commit=self.base), dict(id="other")]:
            with self.assertRaisesRegex(ValueError, "key"):
                check_evaluation(self.task, dict(receipt, **change))
        for change in [
            dict(progress=1.01),
            dict(progress=True),
            dict(eligible=0),
            dict(agent="opencode"),
            dict(effort="medium"),
            dict(task_sha256="e" * 64),
            dict(git_commit=self.base),
            dict(time_limit_s=101),
            dict(script_budget_ns=0),
            dict(valid=False),
        ]:
            other = dict(receipt, **change)
            other["run_key"] = run_key(other)
            with self.assertRaises(ValueError):
                check_evaluation(self.task, other)
        write_json(self.task.path / "submission.json", packet)
        select(self.task, "another")
        with self.assertRaisesRegex(ValueError, "select"):
            check_packet(load(self.task.path))

    def test_profiles_are_not_the_runtime_registry(self):
        from gib.agents import resolve
        from gib.cli import parser

        for flags, agent, model, effort, admitted in [
            ([], "codex", ASTRA, "high", True),
            (["--profile", "opus-high"], "claude", OPUS, "high", True),
            (["--model", OPUS], "claude", OPUS, "high", True),
            (["--agent", "agy", "--model", "Gemini"], "agy", "Gemini", None, False),
            (["--agent", "opencode", "--model", "example/vision"], "opencode", "example/vision", None, False),
            (["--agent", "claude", "--effort", "low"], "claude", OPUS, "low", False),
            (["--agent", "codex", "--model", "other"], "codex", "other", "high", False),
        ]:
            with self.subTest(agent=agent, flags=flags):
                session = resolve(parser().parse_args(["eval", "task", *flags]))
                self.assertEqual(session, Session(agent, model, effort, False))
                self.assertEqual(session, resolve(parser().parse_args(["suite", "file", *session.flags()])))
                self.launch(agent, model, effort)
                result = validate_live(self.run, self.entry)
                self.assertTrue(result["valid"])
                self.assertEqual(result["eligible"], admitted)
        for flags in [
            ["--agent", "agy"],
            ["--agent", "opencode", "--model", "abc"],
            ["--profile", "opus-high", "--fast"],
            ["--profile", "astra-high", "--agent", "claude"],
        ]:
            with self.assertRaises(ValueError):
                resolve(parser().parse_args(["eval", "task", *flags]))

    def test_local_evidence_is_rechecked(self):
        write_json(self.run / "evaluation.json", evaluation(self.run, self.entry))
        (self.run / "frames.jsonl").write_text("edited")
        with self.assertRaises(subprocess.CalledProcessError) as result:
            subprocess.check_output(
                [sys.executable, "-IB", "-m", "gib.cli", "submit", self.task.path, "--eval", self.run.name],
                cwd=self.root.parent,
                stderr=subprocess.STDOUT,
            )
        self.assertIn(b"Local evidence differs", result.exception.output)
