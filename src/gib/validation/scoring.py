"""Task-defined progress over a replayable window of the privileged state log."""

import json
import math
from itertools import islice
from pathlib import Path

from gib.registry import write_json


class Record:
    def __init__(self, folder, stop=None):
        self.file = Path(folder) / "frames.jsonl"
        self.stop = stop
        self.first = self.last = None
        self.count = 0
        for frame in self:
            if self.first is None:
                self.first = frame
            self.last = frame
            self.count += 1
        if self.first is None or self.first["tick"] != 0:
            raise ValueError("Expected a record starting at tick zero")

    @property
    def events(self):
        """Exclude evidence later than the requested trajectory prefix."""
        end = round(self.last["seconds"] * 10**9)
        with self.file.with_name("events.jsonl").open() as stream:
            return tuple(e for e in map(json.loads, stream) if e["time_ns"] <= end)

    def __iter__(self):
        with self.file.open() as stream:
            for line in islice(stream, self.stop):
                yield json.loads(line)


def value(result):
    if not isinstance(result, dict):
        raise TypeError("score(record, goals) must return a dict containing progress")
    x = result["progress"]
    if type(x) not in (float, int) or not math.isfinite(x) or not 0 <= x <= 1:
        raise ValueError("progress must be a number in [0,1], never a boolean")
    return x


def grade(score, out):
    def evaluate(record):
        result = score(record, json.loads((out / "goals.json").read_text()))
        value(result)
        return result

    record = Record(out)
    result = evaluate(record)
    if (out / "check_progress").exists():
        if evaluate(Record(out)) != result:
            raise ValueError("Inconsistent scores on identical input")
        start = value(evaluate(Record(out, 1)))
        if start == 1:
            raise ValueError("Initial state already receives full credit")
        if (out / "check_progress").read_text() == "partial":
            if not start < value(result) < 1:
                raise ValueError("Expected a genuine partial solution")
            write_json(
                out / "partial.json", dict(initial=start, progress=value(result), tick=record.last["tick"])
            )
            return result
        # Try progressively finer temporal grids, stopping at the first real partial solution.
        for parts in (2, 4, 8, 16, 32):
            for i in range(1, parts, 2):
                prefix = Record(out, max(1, record.count * i // parts))
                v = value(evaluate(prefix))
                if start < v < 1:
                    write_json(
                        out / "partial.json", dict(initial=start, progress=v, tick=prefix.last["tick"])
                    )
                    return result
        raise ValueError(
            "No partial credit on the reference. Include an intermediate pause using delay_s, "
            "or supply partial_actions() in reference.py."
        )
    return result


def check_reference(results):
    if not results or any(value(x) != 1.0 for x in results):
        raise ValueError("Reference did not consistently reach full progress")


def difficulty(result):
    return value(result) < 0.4
