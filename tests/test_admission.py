"""Synthetic records exercise the eligibility boundary without using any online model."""

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image
from simple_rua.recording.decisions import FORMAT

from gib.agents import ASTRA, OPUS, Session
from gib.registry import REVIEW_FRAME, create, load, select, write_json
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
        return submission(receipt, self.verification, self.entry)

    def review_frame(self, folder):
        file = folder / REVIEW_FRAME
        file.parent.mkdir()
        Image.new("RGB", (960, 720)).save(file)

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
        self.review_frame(path)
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

    def test_pr_task_id_is_unique_and_title_uses_it(self):
        existing = self.sha
        packet = self.packet()
        (self.task.path / "README.md").write_text("Test")
        self.review_frame(self.task.path)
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
        self.assertEqual(check(self.base, title).returncode, 0)
        self.assertIn("already exists", check(existing, title).stderr)
        for bad in ("Add task Unit case: Fit a gear", "Add task other: Fit a gear", "Add task unit_case: "):
            self.assertIn("PR title", check(self.base, bad).stderr)

    def test_pack_renamed_task_reuses_verification(self):
        from types import SimpleNamespace
        from unittest.mock import patch

        from gib.evaluator.flow import submit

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

    def test_pack_freeze_and_dispatch_without_live_model(self):
        from contextlib import nullcontext
        from types import SimpleNamespace
        from unittest.mock import patch

        from gib.evaluator.flow import dispatch
        from gib.registry.release import run_suite

        task = self.task.path
        (task / "score.py").write_text(
            "def score(record,goals): return dict(progress=record.last['progress'])"
        )
        self.commit()
        entry = identity(self.task, digest())
        write_json(self.run / "verification.json", dict(self.verification, **entry))
        launch = self.run / "entry.json"
        write_json(launch, dict(read(launch), **entry, git_commit=self.sha))
        write_json(self.run / "goals.json", {"final": {}})
        (self.run / "frames.jsonl").write_text('{"tick":0,"progress":0.39}\n')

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
        self.cli("check", task, "--submission")
        release = Path(self.cli("freeze", "--root", self.root).strip().splitlines()[-1])
        session = Session("claude", OPUS, "high", False)
        args = SimpleNamespace(release=release, root=self.root, session=session)
        output = self.run / "suite"
        output.mkdir()

        actual = subprocess.run
        launches = []

        def evaluate(argv, **kwargs):
            if argv[0] == "git":
                return actual(argv, **kwargs)
            launches.append(argv)
            stdout, check = kwargs["stdout"], kwargs["check"]
            self.assertTrue(check)
            self.assertEqual(argv[4:], ["eval", str(task), *session.flags()])
            print(self.run, file=stdout)
            write_json(self.run / "report.json", dict(valid=True))

        with patch("subprocess.run", side_effect=evaluate):
            run_suite(args, output)
            self.assertEqual(read(output / "results.json")[0]["task"], self.task.id)
            write_json(release, dict(read(release), platform_sha256="0" * 64))
            with self.assertRaisesRegex(ValueError, "platform_sha256"):
                run_suite(args, output)
            self.assertEqual(len(launches), 1)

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

    def test_ineligible(self):
        for progress in [0.4, 0.4000001, 0.999]:
            write_json(self.run / "score.json", dict(progress=progress))
            with self.assertRaises(ValueError):
                self.packet()
        write_json(self.run / "score.json", dict(progress=0))
        self.budget(2 * 10**9 + 1)
        self.assertFalse(validate_live(self.run, self.entry)["valid"])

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
        self.launch("claude", OPUS, "high")
        folder = self.task.path
        evaluated = self.sha
        old = evaluation(self.run, self.entry)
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
            dict(progress=0.4),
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
