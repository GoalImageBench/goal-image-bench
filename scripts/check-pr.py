"""Use the base revision of this file. Read only the task package from the PR."""

import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from gib.registry import check_task_size, load, task_id
from gib.registry.branch import resolve
from gib.registry.history import common_base, git
from gib.registry.release import check_packet

base, head = sys.argv[1:]
fork = common_base(".", base, head)
paths = git(".", "diff", "--no-renames", "--name-only", "-z", fork, head).decode().split("\0")
changed = [Path(p) for p in paths if p]
if any(len(p.parts) < 3 or p.parts[0] != "tasks" for p in changed):
    raise SystemExit("A task PR may change only its own task folder.")
folders = {task_id(p.parts[1]) for p in changed}
if len(folders) != 1:
    raise SystemExit("Submit one task per PR.")
folder = Path("tasks") / folders.pop()
# Every manifest must match its folder. Query the base tree, even on a stale PR branch.
if git(".", "ls-tree", "-z", base, "--", folder):
    raise SystemExit(f"Task ID already exists in the repository: {folder.name}")
if "PR_TITLE" in os.environ:
    prefix = f"Add task {folder.name}: "
    title = os.environ["PR_TITLE"]
    if not title.startswith(prefix) or not title[len(prefix) :].strip():
        print(f"::warning::Suggested PR title '{prefix}<brief>'.", file=sys.stderr)
# Use the submitted Git tree even if the checkout has filtered or omitted files.
sizes = {}
for record in git(".", "ls-tree", "-rlz", head, "--", folder).split(b"\0")[:-1]:
    info, path = record.split(b"\t", 1)
    mode, _, _, size = info.split()
    if mode not in (b"100644", b"100755"):
        raise SystemExit("Only regular files are allowed in a task.")
    sizes[path.decode().removeprefix(f"{folder}/")] = int(size)
check_task_size(sizes)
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
print(check_packet(task, head=head, upstream=base))
