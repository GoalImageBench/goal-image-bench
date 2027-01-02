"""All reference images must be reproducible from a named Newton layout."""

import shutil
from contextlib import closing, contextmanager
from dataclasses import dataclass, field
from hashlib import sha256
from pathlib import Path

import numpy as np
from PIL import Image

from gib.registry import write_json
from gib.registry.evidence import RENDERER


def pixels(path):
    with Image.open(path, formats=["PNG"]) as image:
        if image.mode != "RGB" or image.n_frames != 1:
            raise ValueError(f"Not a single RGB image: {path}")
        return np.asarray(image)


def compare(expected, actual, *, rtx=False):
    if expected.shape != actual.shape:
        return dict(match=False, expected=list(expected.shape), actual=list(actual.shape))
    diff = np.abs(expected.astype(np.int16) - actual)
    mae = float(diff.mean())
    exact = not bool(diff.any())
    # Bound both the whole image and local changes. A small moved part can
    # disappear in a full-frame average. RTX lighting is stochastic across runs.
    local = 0.0
    if rtx and not exact:
        from scipy.ndimage import uniform_filter

        local = float(uniform_filter(diff.mean(axis=-1), size=24, mode="reflect").max())
    return dict(
        match=exact or (rtx and mae <= 1.5 and local <= 8.0),
        exact=exact,
        max_local_mae=local if rtx else None,
        changed_pixels=int((diff.max(axis=-1) > 0).sum()),
        max_error=int(diff.max()),
        mae=mae,
    )


@dataclass
class Prepared:
    task: object
    folder: Path
    layouts: dict
    cameras: dict
    sensor: object
    images: dict
    digest: str
    wrist_images: dict = field(default_factory=dict)

    def render(self, label):
        w = self.sensor.world
        w.place(w.meta["home"], self.layouts[label])
        rgb, wrist = self.sensor.capture(self.cameras[label], settle=True)
        if wrist is not None:
            self.wrist_images[label] = wrist
        return rgb


@contextmanager
def prepare(task, out, *, verify=False, save=False, replace=False):
    from gib.registry.author import invoke
    from gib.runtime.build import renderer
    from gib.sdk import Camera
    from gib.stations.camera import external

    before = task.check() if verify else task.digest()
    spec = invoke(task, "scene", out)
    cameras = {
        label: external(task.station, Camera(**params) if params else None)
        for label, params in spec["cameras"].items()
    }
    if tuple(cameras) != task.labels or tuple(spec["layouts"]) != task.labels:
        raise ValueError("Scene setup did not provide each declared label in order")
    with closing(renderer(out / "world", task.station)) as sensor:
        prepared = Prepared(task, out / "world", spec["layouts"], cameras, sensor, {}, before)
        render_images(prepared, out, verify, save, replace)
        yield prepared


def render_images(prepared, out, verify, save, replace):
    task = prepared.task
    photos = out / "images"
    photos.mkdir()
    report = {}
    for label in task.labels:
        actual = prepared.render(label)
        prepared.images[label] = actual
        Image.fromarray(actual).save(photos / (label + ".png"))
        row = dict(
            renderer=RENDERER, camera=prepared.cameras[label], rgb_sha256=sha256(actual.tobytes()).hexdigest()
        )
        if label in prepared.wrist_images:
            wrist = prepared.wrist_images[label]
            (photos / "wrist").mkdir(exist_ok=True)
            Image.fromarray(wrist).save(photos / "wrist" / (label + ".png"))
            row["wrist_sha256"] = sha256(wrist.tobytes()).hexdigest()
        if verify:
            row.update(compare(pixels(task.picture(label)), actual, rtx=True))
        report[label] = row
    write_json(out / "images.json", report)
    if failed := [k for k, v in report.items() if not v.get("match", True)]:
        raise ValueError(f"Image mismatch at {failed}, inspect {out / 'images.json'}")
    if prepared.digest != task.digest():
        raise ValueError("Task changed during rendering")
    if save:
        if not task.goals:
            raise ValueError("Declare at least one goal before saving submission images")
        if not replace and any(task.picture(k).exists() for k in task.labels):
            raise FileExistsError("Image already exists, use --replace to overwrite it")
        for label in task.labels:
            shutil.copyfile(photos / (label + ".png"), task.picture(label))
