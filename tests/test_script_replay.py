"""Replay must measure the script that ran during the episode."""

import json
import os
import shlex
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from simple_rua.recording.scripts import ScriptPackage, ScriptRecorder

from gib.evaluator import audit


class ScriptReplayTest(unittest.TestCase):
    def setUp(self):
        self.base = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.root = self.base / "agent's run"
        self.work = self.root / "work"
        self.work.mkdir(parents=True)
        (self.root / "obs").mkdir()
        self.recorder = ScriptRecorder(self.root)
        self.scratch = self.base / "scratch"
        self.scratch.mkdir()

    def record(self, result, cmd="true"):
        self.recorder.run(7, cmd, lambda _: result)
        self.recorder.close()

    def test_motion_only_record_needs_no_script_python(self):
        with patch("simple_rua.recording.scripts._python", side_effect=AssertionError):
            self.recorder.close()
            report = audit.audit(self.root, 1000)
        self.assertEqual(report["rounds"], [[], [], []])
        self.assertEqual(report["total_ns"], 0)

    @unittest.skipUnless(sys.platform == "linux", "Linux command sandbox")
    def test_sandbox_never_uses_an_external_python(self):
        from simple_rua.system.linux.landlock import python_executable

        private = self.base / "agent-python"
        private.mkdir()
        with patch.object(sys, "prefix", str(self.base)):
            with self.assertRaisesRegex(RuntimeError, "setup-agent"):
                python_executable()
            (private / "python").symlink_to(sys.executable)
            with self.assertRaisesRegex(RuntimeError, "setup-agent"):
                python_executable()

    @unittest.skipUnless(sys.platform == "linux", "Linux command sandbox")
    def test_landlock_keeps_truncation_and_all_available_isolation(self):
        from simple_rua.system.linux.landlock import _ruleset

        with self.assertRaisesRegex(RuntimeError, "truncation"):
            _ruleset(2)
        for abi, size in ((3, 8), (4, 16), (5, 16), (6, 24)):
            with self.subTest(abi=abi):
                attrs, writable = _ruleset(abi)
                self.assertEqual(len(attrs), size)
                self.assertEqual(int.from_bytes(attrs[:8], "little"), (1 << (15 if abi < 5 else 16)) - 1)
                self.assertFalse(writable & (1 << 15))
        self.assertEqual(_ruleset(6)[0][16:], (3).to_bytes(8, "little"))

    @unittest.skipUnless(os.environ.get("GIB_TEST_AGENT") == "1", "requires the installed Linux sandbox")
    def test_private_interpreter_live_and_three_audit_rounds(self):
        from PIL import Image
        from simple_rua.system.linux.landlock import python_executable
        from simple_rua.tools import sandbox

        from gib.agents.sandbox import prepare_sandbox
        from gib.embodiments import resolve

        run = self.base / "live"
        for name in ("obs", "work", "trace"):
            (run / name).mkdir(parents=True)
        Image.new("RGB", (16, 16)).save(run / "obs/goal.png")
        prepare_sandbox(run, resolve("franka").describe(None))
        recorder = ScriptRecorder(run)
        cmd = """python3 - <<'PY'
import sys, numpy as np
from kinematics import fk, ik, wrist_camera_pose
q = ik([[0, 0, 0.2, 0], [0.1, 0, 0.15, 45]])
np.testing.assert_allclose(fk(q)[:, :3], [[0, 0, 0.2], [0.1, 0, 0.15]], atol=3e-4)
assert wrist_camera_pose(q)[0].shape == (2, 3)
print(sys.executable)
print(sys.version.split()[0])
PY"""
        result = recorder.run(1, cmd, lambda text: sandbox.run(run, text))
        self.assertEqual(result["exit_code"], 0, result)
        executable, version = result["output"].splitlines()
        self.assertEqual(Path(executable).resolve(), python_executable())
        self.assertTrue(version.startswith("3.12."))
        recorder.close()
        self.assertEqual(ScriptPackage(run).manifest["python"], version)
        report = audit.audit(run, 18_000_000_000)
        self.assertEqual([len(r) for r in report["rounds"]], [1, 1, 1])

    def test_relocated_snapshot_preserves_data_and_original_command(self):
        (self.work / "input").write_text("saved")
        prefix = f"cd {shlex.quote(str(self.work))} && "
        cmd = prefix + 'test "$(cat input)" = saved && printf %s ' + shlex.quote(prefix)
        self.record(dict(exit_code=0), cmd)
        relocated = self.root.rename(self.base / "moved")
        (relocated / "work/input").write_text("new")
        package = ScriptPackage(relocated)

        def run(root, command):
            proc = subprocess.run(["/bin/sh", "-c", command], cwd=root / "work", capture_output=True)
            self.assertEqual(proc.stdout.decode(), prefix)
            return dict(exit_code=proc.returncode, duration_ns=100)

        self.assertEqual(len(list(package.replay(self.scratch, run, rounds=3))), 3)
        self.assertEqual(package.calls[0]["cmd"], cmd)

    def test_legacy_manifest_keeps_unrelated_paths_and_charges_nonzero_exits(self):
        cmd = "cd /other/work && true"
        self.record(dict(exit_code=2), cmd)
        path = self.root / "scripts/manifest.json"
        manifest = json.loads(path.read_text())
        del manifest["work_dir"]
        path.write_text(json.dumps(manifest))

        def run(root, command):
            self.assertEqual(command, cmd)
            return dict(exit_code=2, duration_ns=80)

        records = list(ScriptPackage(self.root).replay(self.scratch, run))
        self.assertEqual(records, [dict(call=7, exit_code=2, duration_ns=80)])

    def test_second_round_failure_prevents_report(self):
        self.record(dict(exit_code=0))
        replies = [dict(exit_code=code, duration_ns=100) for code in (0, 1)]
        with (
            patch.object(audit, "PACKAGES", []),
            patch.object(audit, "_preflight", None),
            patch.object(audit, "MEASURE", side_effect=replies) as measured,
            self.assertRaisesRegex(ValueError, "call 7 exited with 1 .*expected live exit code 0"),
        ):
            audit.audit(self.root, 1000)
        self.assertEqual(measured.call_count, 2)
        self.assertFalse((self.root / "script_audit.json").exists())

    def test_replay_success_cannot_replace_a_live_failure(self):
        self.record(dict(exit_code=1))
        calls = ScriptPackage(self.root).replay(self.scratch, lambda *_: dict(exit_code=0, duration_ns=1))
        with self.assertRaisesRegex(ValueError, "expected live exit code 1"):
            next(calls)

    def test_recording_requires_an_integer_exit_code(self):
        self.record(dict(exit_code=False))
        with self.assertRaisesRegex(ValueError, "Missing live exit code"):
            ScriptPackage(self.root)

    def test_first_trial_with_median_total_breaks_a_tie(self):
        trials = [[dict(call=k, exit_code=0, duration_ns=t) for k, t in enumerate(pair, 1)]
                  for pair in ((10, 20), (20, 10), (25, 15))]
        self.assertEqual(audit._select_trial([(1, 0), (2, 0)], trials), ([30, 30, 40], 0))

    def test_saved_report_must_select_the_complete_median_trial(self):
        event = dict(event="tool.end", shell_start_ns=0, id=7, result=dict(data=dict(exit_code=1)))
        (self.base / "session.jsonl").write_text(json.dumps(event) + "\n")
        totals = [30, 20, 40]
        trials = [[dict(call=7, exit_code=1, duration_ns=t)] for t in totals]
        report = dict(rounds=trials, totals_ns=totals, selected_round=0, calls=trials[0])
        audit.check_script_trials(self.base, report)
        for change in (dict(totals_ns=[30, 21, 40]), dict(selected_round=1), dict(calls=trials[2])):
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, "trial selection"):
                audit.check_script_trials(self.base, dict(report, **change))
