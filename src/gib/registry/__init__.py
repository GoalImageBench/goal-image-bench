"""Pure metadata checks. Never import task Python here, including in pull request CI."""

import json
import re
import tomllib
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path

from gib.embodiments import OFFICIAL

STATIONS = tuple(OFFICIAL)
REVIEW_FRAME = "assets/rollout-final.png"
DESKTOP_FILES = {".DS_Store", "Thumbs.db", "desktop.ini"}
MAX_TASK_BYTES = 25 * 1024 * 1024


def check_task_size(sizes):
    """Count uncompressed bytes once per path, including review and submission files."""
    total = sum(sizes.values())
    if total > MAX_TASK_BYTES:
        excess = total - MAX_TASK_BYTES
        largest = sorted(sizes.items(), key=lambda item: (-item[1], item[0]))[:5]
        details = "\n".join(f"  {size} bytes  {path!r}" for path, size in largest)
        raise ValueError(
            f"Task size {total} bytes exceeds the 25 MiB limit ({MAX_TASK_BYTES} bytes) "
            f"by {excess} byte{'s' if excess != 1 else ''}. Largest files:\n{details}"
        )


def name(s):
    if not isinstance(s, str) or not re.fullmatch(r"[a-z][a-z0-9_]{0,63}", s):
        raise ValueError(f"Invalid identifier {s!r}")
    return s


def task_id(s):
    if not isinstance(s, str) or len(s) > 64 or not re.fullmatch(r"[a-z][a-z0-9]*(?:_[a-z0-9]+)*", s):
        raise ValueError(f"Expected a lowercase snake_case task ID of at most 64 characters, got {s!r}")
    return s


def task_name(s):
    if (
        not isinstance(s, str)
        or not any(c.isalpha() for c in s)
        or s != s.strip()
        or not s.isprintable()
        or "_" in s
    ):
        raise ValueError("Set task.name to a readable, single-line title with spaces between words")
    return s


def create(path, station, title=None):
    path = Path(path)
    slug = task_id(path.name)
    title = task_name(slug.replace("_", " ").capitalize() if title is None else title)
    if station not in STATIONS:
        raise ValueError(f"Choose one of {STATIONS}")
    path.mkdir(parents=True, exist_ok=False)
    (path / "images").mkdir()
    (path / "task.toml").write_text(
        f'[task]\nid = "{slug}"\nname = {json.dumps(title, ensure_ascii=False)}\n'
        f'version = "0.1.0"\nstation = "{station}"\n'
        "# Set time_limit_s before verification.\n\n[images]\ngoals = []\n"
    )
    (path / "scene.py").write_text(
        "from gib.sdk import Scene\n\n\ndef setup(label: str) -> Scene:\n    return Scene()\n"
    )
    return path


def run_id(s):
    if not isinstance(s, str) or not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,140}", s):
        raise ValueError("Expected an evaluation folder ID")
    return s


def input_file(path):
    parts = path.split("/")
    return "__pycache__" not in parts and path not in ("submission.json", "README.md")


def task_digest(names, read, *, legacy=False):
    """Hash simulation inputs. Older evaluations included the ID and review frame."""
    h = sha256()
    for name in sorted(names):
        if not legacy and name == REVIEW_FRAME:
            continue
        data = read(name)
        if name == "task.toml":
            raw = tomllib.loads(data.decode())
            raw.pop("submission", None)
            if not legacy:
                raw["task"].pop("id")
                raw["task"].pop("name", None)
            data = json.dumps(raw, sort_keys=True, allow_nan=False).encode()
        h.update(name.encode() + b"\0" + sha256(data).digest())
    return h.hexdigest()


@dataclass(frozen=True)
class Task:
    path: Path
    id: str
    name: str
    version: str
    station: str
    time_limit_s: int | None
    goals: tuple[str, ...]
    branch: dict | None
    evaluation: str | None = None

    @property
    def labels(self):
        return ("initial", *self.goals)

    @property
    def budget_ns(self):
        if self.time_limit_s is None:
            raise ValueError("Missing task.time_limit_s")
        return self.time_limit_s * 20_000_000

    def picture(self, label):
        return self.path / "images" / (label + ".png")

    def _files(self):
        tracked = None
        for f in self.path.rglob("*"):
            rel = f.relative_to(self.path).as_posix()
            if f.is_symlink():
                raise ValueError(f"Symlink in task: {rel}")
            if not f.is_file():
                continue
            if f.name in DESKTOP_FILES or "__pycache__" in rel.split("/")[:-1]:
                # Keep the exact contents of old Git trees, including tracked metadata.
                if tracked is None:
                    from gib.registry.history import git

                    tracked = set()
                    if any((p / ".git").exists() for p in (self.path, *self.path.parents)):
                        tracked = set(git(self.path, "ls-files", "-z").decode().split("\0"))
                if rel not in tracked:
                    continue
            yield rel, f

    def check_size(self, updates=None):
        sizes = {name: f.stat().st_size for name, f in self._files()}
        if updates:
            sizes.update({name: len(data) for name, data in updates.items()})
        check_task_size(sizes)

    def digest(self):
        files = {name: f for name, f in self._files() if input_file(name)}
        return task_digest(files, lambda name: files[name].read_bytes())

    def check(self):
        from PIL import Image

        self.check_size()
        if not self.goals or self.time_limit_s is None:
            raise ValueError("Set task.time_limit_s and at least one label in images.goals")
        for f in ("scene.py", "score.py", "reference.py"):
            if not (self.path / f).is_file():
                raise ValueError(f"Missing {f}")
            compile((self.path / f).read_bytes(), f, "exec")
        expected = {self.picture(k) for k in self.labels}
        images = {p for p in (self.path / "images").iterdir() if p.name not in DESKTOP_FILES}
        if images != expected:
            raise ValueError(f"Expected exactly these images: {sorted(f.name for f in expected)}")
        review = self.path / REVIEW_FRAME
        if review.is_file():
            expected.add(review)
        sizes = {}
        for file in expected:
            with Image.open(file, formats=["PNG"]) as im:
                if im.mode != "RGB" or getattr(im, "n_frames", 1) != 1:
                    raise ValueError(f"Expected a single RGB PNG: {file}")
                sizes[file] = im.size
                im.verify()
        if review in sizes and sizes[review] != sizes[self.picture("initial")]:
            raise ValueError("Keep the full initial observation resolution in the rollout frame")
        return self.digest()


def load(path):
    path = Path(path).resolve(strict=True)
    raw = tomllib.loads((path / "task.toml").read_text())
    data = raw["task"]
    selected = raw.get("submission", {})
    if not isinstance(selected, dict) or ("submission" in raw and set(selected) != {"evaluation"}):
        raise ValueError("Use only submission.evaluation to select a run")
    evaluation = run_id(selected["evaluation"]) if selected else None
    for section, keys in [
        (raw, {"task", "images", "simulator", "submission"}),
        (data, {"id", "name", "version", "station", "time_limit_s"}),
        (raw["images"], {"goals"}),
    ]:
        if unknown := section.keys() - keys:
            raise ValueError(f"Unsupported setting(s): {sorted(unknown)}")
    if task_id(data["id"]) != path.name or data["station"] not in STATIONS:
        raise ValueError(f"Task ID must match folder and station must be one of {STATIONS}")
    title = task_name(data.get("name"))
    if not re.fullmatch(r"\d+\.\d+\.\d+", data["version"]):
        raise ValueError("Use a numeric x.y.z version")
    limit = data.get("time_limit_s")
    if limit is not None and (type(limit) is not int or limit <= 0):
        raise ValueError("time_limit_s must be a positive integer")
    labels = raw["images"]["goals"]
    if not isinstance(labels, list) or len(set(map(name, labels))) != len(labels) or "initial" in labels:
        raise ValueError("Use unique goal labels distinct from initial")
    branch = raw.get("simulator")
    if branch is not None:
        if type(branch.get("rewindable", False)) is not bool:
            raise ValueError("simulator.rewindable must be a boolean")
        digests = {"base_sha256", "patch_sha256"}
        if set(branch) - {"rewindable"} != digests or not all(
            re.fullmatch("[a-f0-9]{64}", branch[k]) for k in digests
        ):
            raise ValueError("Declare the official base and patch SHA-256")
        if sha256((path / "sim/changes.patch").read_bytes()).hexdigest() != branch["patch_sha256"]:
            raise ValueError("Simulation patch digest mismatch")
    elif (path / "sim/changes.patch").exists():
        raise ValueError("Undeclared simulation patch")
    return Task(
        path, data["id"], title, data["version"], data["station"], limit, tuple(labels), branch, evaluation
    )


def selected_manifest(task, evaluation):
    """Edit the selection only. Preserve the author's formatting and comments."""
    path = task.path / "task.toml"
    text = path.read_text()
    if task.evaluation:
        pattern = rf"""(?m)^(\s*evaluation\s*=\s*["']){re.escape(task.evaluation)}(["'])"""
        text = re.sub(pattern, lambda m: m[1] + evaluation + m[2], text)
    else:
        text += f'\n[submission]\nevaluation = "{evaluation}"\n'
    expected = tomllib.loads(path.read_text())
    expected["submission"] = {"evaluation": evaluation}
    if tomllib.loads(text) != expected:
        raise ValueError("Set [submission] evaluation in task.toml manually")
    return text


def select(task, evaluation, *, packet=None, frame=None):
    """Check the size of the complete submission before writing any files."""
    updates = {}
    if frame is not None:
        updates[REVIEW_FRAME] = frame
    if task.evaluation != run_id(evaluation):
        updates["task.toml"] = selected_manifest(task, evaluation).encode()
    if packet is not None:
        updates["submission.json"] = json_text(packet).encode()
    task.check_size(updates)
    for name, data in updates.items():
        path = task.path / name
        path.parent.mkdir(exist_ok=True)
        path.write_bytes(data)


def json_text(row):
    return json.dumps(row, indent=2, ensure_ascii=False, allow_nan=False) + "\n"


def write_json(path, row):
    path.write_text(json_text(row))
