"""Local Newton task development and evaluation."""

import argparse
import os
import sys
import time
from datetime import datetime
from pathlib import Path
from uuid import uuid4

from gib import agents
from gib.registry import STATIONS, create, load, run_id, task_id, task_name, write_json


def parser():
    root = argparse.ArgumentParser(prog="gib", description=__doc__)
    sub = root.add_subparsers(dest="cmd", required=True)
    doctor = sub.add_parser("doctor", help="Inspect the local runtime and GPU")
    doctor.add_argument("--agent", action="store_true", help="Test only the model script sandbox and audit")
    new = sub.add_parser("new", help="Create an empty robot station")
    new.add_argument("id", type=task_id)
    new.add_argument("--name", type=task_name, help="Human-readable task title")
    new.add_argument("--station", required=True, choices=STATIONS)
    new.add_argument("--parent", type=Path, default=Path("tasks"))
    freeze = sub.add_parser("freeze", help="Freeze a reviewed directory of submissions")
    freeze.add_argument("--root", type=Path, default=Path("tasks"))
    suite = sub.add_parser("suite", help="Run each task in a frozen release once using local model quota")
    suite.add_argument("release", type=Path)
    suite.add_argument("--root", type=Path, default=Path("tasks"))
    agents.options(suite)
    for cmd, help in [
        ("preview", "Render every label from scene.py"),
        ("check", "Check task package without running task code"),
        ("verify", "Rebuild images, repeat the robot reference and test progress scoring"),
        ("eval", "Run a model locally or over SSH"),
        ("replay", "Re-run recorded robot commands"),
        ("rescore", "Apply score.py to a saved record"),
        ("submit", "Select a historical evaluation and verify the current task"),
        ("pack", "Select an evaluation using its local run path"),
    ]:
        p = sub.add_parser(cmd, help=help)
        p.add_argument("task", type=Path)
        if cmd == "check":
            p.add_argument("--submission", action="store_true")
        if cmd == "verify":
            p.add_argument(
                "--video",
                action="store_true",
                help="Render and record every reference exposure. By default only task images and "
                "the first physical frame of each run are rendered.",
            )
        if cmd == "preview":
            p.add_argument("--save", action="store_true", help="Write images into the task folder")
            p.add_argument(
                "--replace", action="store_true", help="Allow overwriting submitted PNGs with --save"
            )
        if cmd in ("replay", "rescore", "pack"):
            p.add_argument("--run", required=True, type=Path)
        if cmd == "submit":
            p.add_argument("--eval", dest="evaluation", type=run_id, help="Local evaluation folder ID")
        if cmd in ("pack", "eval", "submit"):
            p.add_argument(
                "--verification",
                type=Path,
                help="Require a matching verification directory. By default reuse matching evidence "
                "or verify without reference videos. Run 'gib verify --video' for recordings.",
            )
        if cmd == "eval":
            agents.options(p)
            mode = p.add_mutually_exclusive_group()
            mode.add_argument("--remote", metavar="HOST", help="Contributor run on a Linux SSH host")
            mode.add_argument("--ssh-worker", action="store_true", help=argparse.SUPPRESS)
            p.add_argument(
                "--remote-dir", metavar="PATH", help="Linux repository root (default: ~/goal-image-bench)"
            )
            p.formatter_class = argparse.RawDescriptionHelpFormatter
            p.epilog = (
                "SSH contributor example\n"
                "  gib eval tasks/my_task --profile astra-high \\\n"
                "    --remote user@gpu-host --remote-dir /home/user/goal-image-bench"
            )
    return root


def output(label):
    p = Path("output").resolve() / (datetime.now().strftime("%y%m%d-%H%M%S-") + label)
    if p.exists():
        p = p.with_name(f"{p.name}-{time.time_ns()}")
    p.mkdir(parents=True)
    (p / "tmp").mkdir()
    os.environ["TMPDIR"] = str(p / "tmp")
    print(p, flush=True)
    return p


def main():
    root = parser()
    args = root.parse_args()
    if args.cmd in ("eval", "suite"):
        try:
            args.session = agents.resolve(args)
        except ValueError as e:
            root.error(str(e))
    if args.cmd == "eval":
        if args.remote_dir and not args.remote:
            root.error("--remote-dir requires --remote")
        if args.remote or args.ssh_worker:
            s = args.session
            if (s.agent, s.model, s.effort) not in agents.PROFILES.values():
                root.error("SSH contributor runs require --profile astra-high or opus-high")
        if args.remote:
            from gib.agents.remote import evaluate

            return evaluate(args, output("ssh-" + args.session.agent))
        if args.ssh_worker:
            if sys.platform != "linux" or sys.stdin.isatty():
                root.error("Start the Linux worker through gib eval --remote")
            # Reserve the SSH stdout stream for packets, including during native library startup.
            args.ssh_output = os.fdopen(os.dup(1), "wb")
            os.dup2(2, 1)
    os.environ.update(
        NPY_DISABLE_CPU_FEATURES="AVX512F,AVX512CD,AVX512_SKX,AVX512_CLX,AVX512_CNL,AVX512_ICL",
        OPENBLAS_CORETYPE="Haswell",
        OPENBLAS_NUM_THREADS="1",
        MKL_NUM_THREADS="1",
        OMP_NUM_THREADS="1",
        PYTHONDONTWRITEBYTECODE="1",
        MUJOCO_GL="disable",
        PYGLET_HEADLESS="1",
    )
    if args.cmd == "new":
        print(create(args.parent / args.id, args.station, args.name).resolve())
        return
    if args.cmd == "doctor":
        if args.agent:
            from gib.agents.sandbox import check_agent

            check_agent()
            return
        import platform

        import newton
        import warp as wp

        from gib.registry.branch import digest
        from gib.registry.evidence import ISAAC, RENDERER
        from gib.stations.rtx import check_runtime

        print("Python", sys.version.split()[0], "Newton", newton.__version__)
        print("Host", platform.system(), platform.machine(), *platform.libc_ver())
        print("Isaac Sim 5.0 Linux wheels target glibc 2.35 or newer.")
        check_runtime()
        print("Renderer", RENDERER, ISAAC)
        print("Newton base", digest())
        print("GPU", wp.get_device("cuda:0").name)
        print("To test the model sandbox separately, run gib doctor --agent.")
        return
    if args.cmd in ("freeze", "suite"):
        from gib.registry.release import freeze, run_suite

        out = output(args.cmd)
        if args.cmd == "freeze":
            write_json(out / "release.json", freeze(args.root))
            print(out / "release.json")
        else:
            run_suite(args, out)
        return
    task = load(args.task)
    if args.cmd == "check":
        if args.submission:
            from gib.registry.release import check_packet

            print("OK", check_packet(task))
        else:
            print("OK", task.id, task.name, task.check())
        return
    label = task.id + "-" + args.cmd
    if args.cmd == "eval":
        from gib.registry.history import snapshot

        args.git_commit = snapshot(task)
        label += "-" + args.session.agent + "-" + uuid4().hex[:12]
    out = output(label)
    from gib.registry.branch import resolve

    sim_id = resolve(task, out)
    if args.cmd == "preview":
        if args.replace and not args.save:
            raise ValueError("--replace requires --save")
        from gib.validation.views import prepare

        with prepare(task, out, save=args.save, replace=args.replace):
            print(out / "images")
        return
    from gib.evaluator.flow import dispatch

    dispatch(args, task, out, sim_id)


if __name__ == "__main__":
    main()
