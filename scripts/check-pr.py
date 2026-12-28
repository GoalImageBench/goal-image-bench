"""Use the base revision of this file. Read only the task package from the PR."""

import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from gib.registry import load, name
from gib.registry.branch import resolve
from gib.registry.release import check_packet

base, head = sys.argv[1:]
paths = (
    subprocess.check_output(["git", "diff", "--no-renames", "--name-only", "-z", base + "..." + head])
    .decode()
    .split("\0")
)
changed = [Path(p) for p in paths if p]
if any(len(p.parts) < 3 or p.parts[0] != "tasks" for p in changed):
    raise SystemExit("A task PR may change only its own task folder.")
folders = {name(p.parts[1]) for p in changed}
if len(folders) != 1:
    raise SystemExit("Submit one task per PR.")
folder = Path("tasks") / folders.pop()
if folder.is_symlink() or any(p.is_symlink() for p in folder.rglob("*")):
    raise SystemExit("No symlinks in task submissions.")
if not (folder / "README.md").is_file():
    raise SystemExit("Include the task README with scoring notes, tests and asset credits.")
task = load(folder)
if task.branch and not (folder / "sim/reason.md").is_file():
    raise SystemExit("Explain why the task needs a physics change in sim/reason.md.")
if task.branch:
    with tempfile.TemporaryDirectory() as d:
        resolve(task, Path(d))
print(check_packet(task, head=head))
