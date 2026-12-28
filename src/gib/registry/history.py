"""Read committed task inputs without checking out or executing historical code."""

import re
import subprocess
import tomllib

from gib.registry import input_file, task_digest


def git(task, *args):
    result = subprocess.run(["git", "--no-replace-objects", *args], cwd=task.path, capture_output=True)
    if result.returncode:
        raise ValueError(f"Cannot read task Git history. {result.stderr.decode().strip()}")
    return result.stdout


def committed(task, sha, *, head="HEAD"):
    if not re.fullmatch(r"(?:[0-9a-f]{40}|[0-9a-f]{64})", sha):
        raise ValueError("Expected a full Git commit ID")
    if git(task, "cat-file", "-t", sha).strip() != b"commit":
        raise ValueError("Expected a Git commit")
    if sha != head:
        try:
            git(task, "merge-base", "--is-ancestor", sha, head)
        except ValueError as e:
            raise ValueError("Keep the evaluated commit in the PR history and fetch the full history") from e
    files = {}
    for record in git(task, "ls-tree", "-rz", sha, "--", ".").split(b"\0"):
        if not record:
            continue
        info, path = record.split(b"\t", 1)
        mode, _, oid = info.split()
        if mode not in (b"100644", b"100755"):
            raise ValueError("Only regular files are allowed in a task")
        if input_file(path.decode()):
            files[path.decode()] = oid.decode()
    if "task.toml" not in files:
        raise ValueError("Commit the task before gib eval")

    def read(name):
        return git(task, "cat-file", "blob", files[name])

    raw = tomllib.loads(read("task.toml").decode())
    cfg = raw["task"]
    required = {"scene.py", "score.py", "reference.py", "images/initial.png"}
    required.update(f"images/{label}.png" for label in raw["images"]["goals"])
    if missing := required - files.keys():
        raise ValueError(f"Commit all task inputs before gib eval. Missing {sorted(missing)}")
    if cfg["id"] != task.id:
        raise ValueError("Evaluated commit belongs to another task")
    return dict(
        task=task.id,
        version=cfg["version"],
        station=cfg["station"],
        goals=raw["images"]["goals"],
        time_limit_s=cfg["time_limit_s"],
        task_sha256=task_digest(files, read),
        patch_sha256=raw.get("simulator", {}).get("patch_sha256"),
    )


def snapshot(task):
    sha = git(task, "rev-parse", "--verify", "HEAD").decode().strip()
    if committed(task, sha, head=sha)["task_sha256"] != task.digest():
        raise ValueError("Commit all task inputs before gib eval, including assets, images and local changes")
    return sha
