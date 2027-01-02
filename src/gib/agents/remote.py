"""SSH contributor client. Only the model CLI and its local MCP adapter run here."""

import base64
import json
import os
import select
import shlex
import subprocess
import time
from contextlib import ExitStack
from pathlib import Path

from simple_rua.agents import Opening
from simple_rua.system import host

from gib.registry import write_json


def send(stream, **packet):
    stream.write(json.dumps(packet, allow_nan=False, separators=(",", ":")).encode() + b"\n")
    stream.flush()


def receive(stream):
    line = stream.readline(64 << 20)
    if not line.endswith(b"\n"):
        raise ConnectionError("Incomplete or oversized SSH evaluation packet")
    return json.loads(line)


def command(args):
    cmd = [
        ".venv/bin/python",
        "-IB",
        "-m",
        "gib.cli",
        "eval",
        str(args.task),
        "--ssh-worker",
        *args.session.flags(),
    ]
    if args.verification:
        cmd.extend(["--verification", str(args.verification)])
    directory = shlex.quote(args.remote_dir or "goal-image-bench")
    return [
        "ssh",
        "-Ta",
        "-o",
        "ClearAllForwardings=yes",
        "--",
        args.remote,
        f"cd -- {directory} && exec {shlex.join(cmd)}",
    ]


def relay(proc, server, conn, evidence, trace):
    """Serialize robot calls and watch for a deadline even while the CLI is thinking."""
    pending = b""
    submitted = False
    with proc.stdout, (trace / evidence.harness.trace_name).open("xb") as log:
        while True:
            ready = select.select([conn.stdout, proc.stdout, server], [], [])[0]
            if conn.stdout in ready:
                if receive(conn.stdout) != {"deadline": True}:
                    raise ValueError("Unexpected SSH worker response")
                return True
            if proc.stdout in ready:
                chunk = os.read(proc.stdout.fileno(), 65536)
                if not chunk:
                    if proc.wait(timeout=10) or pending or not submitted:
                        raise RuntimeError(f"Agent failed or did not submit. See {trace}")
                    send(conn.stdin, finish=True)
                    return receive(conn.stdout)["deadline"]
                log.write(chunk)
                *lines, pending = (pending + chunk).split(b"\n")
                for line in lines:
                    event = json.loads(line)
                    evidence.observe(event, time.monotonic_ns())
                    submitted |= evidence.harness.submitted(event)
            if server in ready:
                with server.get_request()[0] as sock:
                    sock.settimeout(5)
                    with sock.makefile("rb") as request:
                        tool, args, sender = receive(request)
                    if submitted or sender.get("invalid_arguments") or tool not in evidence.tools:
                        raise ValueError("Unexpected MCP call")
                    rpc = sender["rpc_id"]
                    evidence.observe_rpc(sender["mcp_meta"], rpc, sender["sent_ns"])
                    send(conn.stdin, tool=tool, args=args, rpc=rpc)
                    answer = receive(conn.stdout)
                    if answer.get("deadline"):
                        return True
                    if "image" in answer:
                        raise ValueError("Remote images must be inline")
                    if "png" in answer:
                        # Never write to a path supplied by the GPU host.
                        image = f"obs/reply-{len(evidence.ingress)}.png"
                        (trace.parent / image).write_bytes(base64.b64decode(answer.pop("png"), validate=True))
                        answer["image"] = image
                    evidence.mark_returned(rpc)
                    sock.sendall(json.dumps(answer, allow_nan=False).encode() + b"\n")


def client(run, session, conn):
    trace = run / "trace"
    for sub in ("trace", "work", "obs"):
        (run / sub).mkdir(mode=0o700)
    with ExitStack() as stack:
        evidence = session.start(run, stack)
        evidence.serial_ssh = True
        harness = evidence.harness
        version = harness.version()
        hello = receive(conn.stdout)
        opening = Opening(**hello["opening"])
        for name, data in zip(opening.images, hello["images"], strict=True):
            path = Path(name)
            if path.parent != Path("../obs") or path.suffix != ".png":
                raise ValueError("Invalid opening image path")
            (run / "obs" / path.name).write_bytes(base64.b64decode(data, validate=True))
        write_json(trace / "robot_tools.json", hello["catalog"])
        launch = harness.instrument(evidence.prepare(opening))
        stdin = stack.enter_context(launch.stdin.open("rb")) if launch.stdin else subprocess.DEVNULL
        with host.control_server(run, None) as (server, _), (trace / "stderr.log").open("xb") as err:
            proc = host.launch_agent(
                launch.argv,
                stack,
                stdin=stdin,
                stdout=subprocess.PIPE,
                stderr=err,
                env=launch.env,
                cwd=run / "work",
            )
            try:
                timed_out = relay(proc, server, conn, evidence, trace)
            finally:
                if proc.poll() is None:
                    host.terminate_agent(proc, force=True)
                    proc.wait()
    report = evidence.audit(timed_out=timed_out)
    if report["failures"] or report["violations"] or not report["receipts"]:
        raise ValueError(f"Incomplete model evidence. See {trace}")
    send(
        conn.stdin,
        version=version,
        fixture=harness.test_url is not None,
        argv=launch.argv,
        permissions=report,
        events=(trace / "adapter-events.jsonl").read_text(),
    )


def evaluate(args, run):
    print(f"Starting SSH contributor run on {args.remote}. Use the Linux run ID for submission.", flush=True)
    with subprocess.Popen(command(args), stdin=subprocess.PIPE, stdout=subprocess.PIPE) as conn:
        try:
            client(run, args.session, conn)
            conn.stdin.close()
            if conn.wait():
                raise RuntimeError(f"GPU worker exited with status {conn.returncode}")
        finally:
            if conn.poll() is None:
                conn.terminate()
