import json
import os
import shutil
import sys
import tempfile
from datetime import datetime
from pathlib import Path


def check_agent():
    """Exercise the same command boundary and CPU affinity used by model runs."""
    from PIL import Image

    from gib.evaluator.audit import _preflight

    folder = Path("output")
    folder.mkdir(exist_ok=True)
    prefix = datetime.now().strftime("%y%m%d-%H%M%S-doctor-")
    with tempfile.TemporaryDirectory(dir=folder, prefix=prefix) as name:
        root = Path(name).resolve()
        for sub in ("work", "obs", "trace"):
            (root / sub).mkdir()
        Image.new("RGB", (16, 16)).save(root / "obs/goal.png")
        result = prepare_sandbox(root, None)
        _preflight(root)
        print("Model sandbox and script audit OK", result.strip())


def prepare_sandbox(out, robot):
    from simple_rua.tools import sandbox

    target = out / "work/.local/lib/python3.12"
    target.mkdir(parents=True)
    site = Path(sys.prefix) / "agent-site"
    if not site.is_dir():
        raise RuntimeError("Install the script sandbox dependencies with scripts/setup-agent.sh")
    shutil.copytree(site, out / "obs/.python", copy_function=os.link)
    if robot is not None:
        from gib.embodiments.queries import sandbox_module
        from gib.stations.calibration import camera_module

        with (out / "obs/.python/camera.py").open("x") as module:
            module.write(camera_module(robot["camera"]))
        with (out / "obs/.python/kinematics.py").open("x") as module:
            module.write(sandbox_module(robot))
    (target / "site-packages").symlink_to("../../../../obs/.python", target_is_directory=True)
    sandbox.check(out)
    check = sandbox.run(
        out,
        """set -e
python3 - <<'PY'
from PIL import Image
import numpy as np
import scipy
from scipy.optimize import linear_sum_assignment
import errno, os, socket, sys
from pathlib import Path
if sys.version_info[:2] != (3, 12):
    raise RuntimeError(f'Expected Python 3.12 in the script sandbox, found {sys.version}')
obs = Path(os.environ['OBS'])
for module in (np, scipy, Image):
    if not Path(module.__file__).parent.parent.samefile(obs / '.python'):
        raise RuntimeError(f'Unexpected package source: {module.__file__}')
if scipy.__version__ != '1.17.1' or linear_sum_assignment([[9, 1], [2, 5]])[1].tolist() != [1, 0]:
    raise RuntimeError('SciPy preflight failed')
img = Image.open(obs/'goal.png')
img.crop((0,0,16,16)).save('probe.png')
Path('probe.png').unlink()
for op in (lambda: (obs/'probe').touch(), lambda: Path('../trace').stat() and os.listdir('../trace'), socket.socket):
    try:
        op()
    except OSError as exc:
        if exc.errno not in (errno.EACCES, errno.EPERM, errno.EOPNOTSUPP):
            raise
        continue
    raise RuntimeError('Unexpected sandbox access')
print('Python', sys.version.split()[0], 'numpy', np.__version__, 'scipy', scipy.__version__,
      'Pillow', Image.__version__, 'goal', img.size)
PY""",
    )
    (out / "sandbox.json").write_text(json.dumps(check, indent=2))
    if check["exit_code"]:
        raise RuntimeError(check["output"])
    return check["output"]
