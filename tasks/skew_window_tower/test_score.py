"""Synthetic end-state tests. Run with python tasks/skew_window_tower/test_score.py."""

import unittest
from math import cos, radians, sin

from layout import BEARINGS, GOAL, STOCK, pose
from score import score


class Frames(list):
    @property
    def last(self):
        return self[-1]


def evaluate(layout, *, count=11, aliases=None, missing=None, finger=False, slipping=False):
    """Build a half-second record. Contact magnitudes here are synthetic."""
    aliases = aliases or {}
    placed = set(list(GOAL)[:count])
    positions = {aliases.get(n, n): pose(layout[n] if n in placed else STOCK[n]) for n in GOAL}
    contacts = []
    for n in GOAL:
        parents = BEARINGS.get(n, ("world",)) if n in placed else ("world",)
        for p in parents:
            if (p, n) != missing:
                contacts.append({"bodies": [aliases.get(p, p), aliases.get(n, n)], "normal_N": 0.5})
    if finger:
        contacts.append({"bodies": ["panda_panda_leftfinger", "indigo"], "normal_N": 1.0})
    frames = Frames()
    for i in range(16):
        sample = {n: list(x) for n, x in positions.items()}
        if slipping:
            sample["indigo"][0] += 0.0002 * (i - 15)
        frames.append({"seconds": i / 30, "poses": sample, "contacts": contacts})
    return score(frames, {"tower": {n: pose(p) for n, p in GOAL.items()}})


class WindowTower(unittest.TestCase):
    def test_progress_with_released_layers(self):
        for count, expected in [(0, 0), (4, 0.1), (6, 0.3), (8, 0.5), (10, 0.6), (11, 1)]:
            with self.subTest(count=count):
                self.assertEqual(evaluate(GOAL, count=count)["progress"], expected)

    def test_one_rigid_motion_and_indistinguishable_pieces(self):
        angle = radians(37)
        layout = {
            n: (cos(angle) * x - sin(angle) * y + 60, sin(angle) * x + cos(angle) * y - 15, z, a + 37 + 180)
            for n, (x, y, z, a) in GOAL.items()
        }
        swap = {"sand_a": "sand_b", "sand_b": "sand_a", "cream_a": "cream_b", "cream_b": "cream_a"}
        self.assertEqual(evaluate(layout, aliases=swap)["progress"], 1)

    def test_wrong_diagonal_has_all_contacts(self):
        layout = GOAL.copy()
        for n in ("cream_a", "cream_b", "indigo"):
            x, y, z, a = layout[n]
            layout[n] = x, 90 - y, z, -a
        result = evaluate(layout)
        self.assertEqual(result["released_contact_pairs"], 12)
        self.assertEqual(result["bearings"], 8)
        self.assertEqual(result["progress"], 0.5)

    def test_roof_needs_release_and_both_bearings(self):
        for opts in [{"finger": True}, {"slipping": True}, {"missing": ("cream_b", "indigo")}]:
            with self.subTest(condition=opts):
                self.assertEqual(evaluate(GOAL, **opts)["progress"], 0.6)

    def test_missing_lower_contact_invalidates_dependants(self):
        self.assertEqual(evaluate(GOAL, missing=("ocean", "pine"))["progress"], 0.45)

    def test_reflection_and_wrong_colour(self):
        reflected = {n: (-60 - x, y, z, 180 - a) for n, (x, y, z, a) in GOAL.items()}
        wrong = dict(GOAL, ochre=GOAL["ocean"], ocean=GOAL["ochre"])
        self.assertLess(evaluate(reflected)["progress"], 1)
        self.assertLess(evaluate(wrong)["progress"], 1)


if __name__ == "__main__":
    unittest.main()
