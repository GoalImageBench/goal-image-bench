"""Deterministic 5-step bimanual reference trajectory for kinetic_mobile (public Dual YAM move_j only).

Zero-crossing, zero-collision bimanual choreography:
1. Right arm threads bar_top horizontally (+Y) onto the stand's brass knife-ridge pin.
2. Both arms simultaneously hook bar_left (-120) and bar_right (+80) onto bar_top (balanced Tier 1).
3. Both arms simultaneously hook crescent_ceramic (-192, left) and orb_brass (-72, right) onto bar_left
   and smoothly escort bar_left down onto bar_top's left brass balance-rest pad (zero impact shock).
4. Both arms simultaneously hook ring_slate (+20, left) and drop_copper (+140, right) onto bar_right
   at its raised Step-3 pose while bar_top rests steadily on the left balance-rest pad.
5. Right arm hooks prism_ivory (+110) onto bar_right and smoothly escorts bar_right back to 0 deg
   level equilibrium, lifting bar_top completely free of the balance-rest yoke.
"""

import layout as g
import mobile as mb
import numpy as np
from arms import Duo, R

CLEAR = 10.0        # mm clearance per side when opening jaws
SQUEEZE = 6.0       # mm commanded squeeze for firm grip
APPROACH_Y = -28.0  # mm in front of beam before +Y hook-over slide
HOOK_LIFT = 14.0    # mm above final notch seat during +Y hook-over slide
FRONT_Y = -95.0     # mm safe front transit corridor (>140 mm in front of the hanging mobile!)

# Per-piece grasp specification in the piece's own local frame:
# (default_arm, local_tcp_xyz_mm, jaw_width_mm, mass_kg, pitch_deg)
GRASP = {
    "bar_top": ("right", (0.0, -8.5, -15.0), 26.0, g.BEAMS["bar_top"]["mass"], 12.0),
    "bar_left": ("left", (0.0, -8.5, -14.0), 22.0, g.BEAMS["bar_left"]["mass"], 15.0),
    "bar_right": ("right", (0.0, -8.5, -14.0), 22.0, g.BEAMS["bar_right"]["mass"], 15.0),
    "crescent_ceramic": ("left", (-3.5, -7.5, 0.0), 16.0, g.ORNAMENTS["crescent_ceramic"]["mass"], 18.0),
    "orb_brass": ("right", (0.0, -5.5, 0.0), 32.4, g.ORNAMENTS["orb_brass"]["mass"], 18.0),
    "ring_slate": ("left", (0.0, -7.5, 0.0), 42.0, g.ORNAMENTS["ring_slate"]["mass"], 18.0),
    "prism_ivory": ("right", (0.0, -7.5, -1.0), 20.0, g.ORNAMENTS["prism_ivory"]["mass"], 18.0),
    "drop_copper": ("right", (0.0, -8.0, -6.0), 22.0, g.ORNAMENTS["drop_copper"]["mass"], 18.0),
}

BASE_TCP = R.from_matrix([[1.0, 0.0, 0.0], [0.0, 0.0, 1.0], [0.0, -1.0, 0.0]])


def tcp_in_part(name, pitch_override=None):
    pitch = GRASP[name][4] if pitch_override is None else pitch_override
    return R.from_euler("x", -pitch, degrees=True) * BASE_TCP


class MobileHands(Duo):
    def __init__(self):
        super().__init__()
        rest = {name: mb.flat_rest_pose(name) for name in g.MOVABLE}
        self.start = g.initial_poses(rest)
        self.goal = g.goal_poses()

    def _world_tcp(self, name, pose_map, arm=None, shift=(0.0, 0.0, 0.0), pitch_override=None):
        arm = arm or GRASP[name][0]
        p_xyz, p_rot = pose_map[name]
        _, local_p, w, _, _ = GRASP[name]
        xyz = np.asarray(p_xyz, float) + p_rot.apply(local_p) + np.asarray(shift, float)
        rot = p_rot * tcp_in_part(name, pitch_override=pitch_override)
        return xyz, rot, w

    def _set_load(self, arm, name, share, pitch_override=None):
        _, local_p, _, kg, _ = GRASP[name]
        arm_vec = tcp_in_part(name, pitch_override=pitch_override).inv().apply(-np.asarray(local_p, float))
        self.load[arm] = (kg * share, tuple(arm_vec))

    def pick(self, name, arm=None, lift_z=90.0, pitch_override=None):
        arm = arm or GRASP[name][0]
        xyz, rot, w = self._world_tcp(name, self.start, arm=arm, pitch_override=pitch_override)
        open_gap = min(93.0, w + 2.0 * CLEAR)
        close_gap = max(0.0, w - SQUEEZE)
        # Keep elbow low and out wide when reaching inward from HOME so link4 never grazes hanging bar_top!
        if arm == "right" and xyz[0] < 80.0 and xyz[1] > -180.0:
            self.to(right=(np.array([180.0, -170.0, xyz[2] + lift_z]), rot, open_gap))
        if xyz[1] > -40.0:
            self.to(**{arm: (np.array([xyz[0], FRONT_Y, xyz[2] + lift_z]), rot, open_gap)})
        self.to(**{arm: (xyz + [0.0, 0.0, lift_z], rot, open_gap)})
        self.to(**{arm: (xyz + [0.0, 0.0, 24.0], rot, open_gap)}).hold(1)
        self.to(**{arm: (xyz, rot, open_gap)}).hold(1)
        self.to(**{arm: (xyz, rot, close_gap)}).hold(2)
        self._set_load(arm, name, 1.0, pitch_override=pitch_override)
        self.to(**{arm: (xyz + [0.0, 0.0, 35.0], rot, close_gap)}).hold(1)
        self.to(**{arm: (xyz + [0.0, 0.0, lift_z], rot, close_gap)})
        if xyz[1] > -40.0:
            self.to(**{arm: (np.array([xyz[0], FRONT_Y, xyz[2] + lift_z]), rot, close_gap)})
        return arm

    def hang_top(self, name, arm):
        xyz, rot, w = self._world_tcp(name, self.goal, arm=arm)
        open_gap = min(93.0, w + 2.0 * CLEAR)
        close_gap = max(0.0, w - SQUEEZE)
        self.to(**{arm: (xyz + [0.0, -55.0, 11.0], rot, close_gap)}).hold(1)
        self.to(**{arm: (xyz + [0.0, -28.0, 11.0], rot, close_gap)}).hold(1)
        self.to(**{arm: (xyz + [0.0, 0.0, 11.0], rot, close_gap)}).hold(2)
        self.to(**{arm: (xyz + [0.0, 0.0, 3.0], rot, close_gap)}).hold(1)
        self.to(**{arm: (xyz + [0.0, 0.0, 0.5], rot, close_gap)}).hold(2)
        for share in (0.5, 0.0):
            self._set_load(arm, name, share)
            self.to(**{arm: (xyz, rot, close_gap)})
        self.to(**{arm: (xyz, rot, open_gap)}).hold(1)
        self.to(**{arm: (xyz + [0.0, -55.0, 0.0], rot, open_gap)})
        self.to(**{arm: (np.array([xyz[0], FRONT_Y, xyz[2]]), rot, open_gap)})

    def hook_over(self, name, arm, shift=(0.0, 0.0, 0.0), escort_dxyz=(0.0, 0.0, 0.0), pitch_override=None):
        xyz, rot, w = self._world_tcp(name, self.goal, arm=arm, shift=shift, pitch_override=pitch_override)
        open_gap = min(93.0, w + 2.0 * CLEAR)
        close_gap = max(0.0, w - SQUEEZE)
        esc = np.asarray(escort_dxyz, float)
        self.to(**{arm: (np.array([xyz[0], FRONT_Y, xyz[2] + HOOK_LIFT]), rot, close_gap)})
        self.to(**{arm: (xyz + [0.0, APPROACH_Y - 22.0, HOOK_LIFT], rot, close_gap)}).hold(1)
        self.to(**{arm: (xyz + [0.0, APPROACH_Y, HOOK_LIFT], rot, close_gap)}).hold(1)
        self.to(**{arm: (xyz + [0.0, 0.0, HOOK_LIFT], rot, close_gap)}).hold(2)
        self.to(**{arm: (xyz + [0.0, 0.0, 4.0], rot, close_gap)}).hold(1)
        self.to(**{arm: (xyz + [0.0, 0.0, 0.5], rot, close_gap)}).hold(2)
        if np.linalg.norm(esc) > 0.1:
            for frac in (0.25, 0.5, 0.75, 1.0):
                self.to(**{arm: (xyz + frac * esc, rot, close_gap)})
            self.hold(2)
        end = xyz + esc
        for share in (0.5, 0.0):
            self._set_load(arm, name, share, pitch_override=pitch_override)
            self.to(**{arm: (end, rot, close_gap)})
        self.to(**{arm: (end, rot, open_gap)}).hold(1)
        self.to(**{arm: (end + [0.0, -55.0, 0.0], rot, open_gap)})
        self.to(**{arm: (np.array([end[0], FRONT_Y, end[2]]), rot, open_gap)})

    def hook_pair_simultaneous(
        self,
        left_name,
        right_name,
        shift=(0.0, 0.0, 0.0),
        escort_dxyz=(0.0, 0.0, 0.0),
        right_first=False,
        stage_left_far=False,
        lp=None,
        rp=None,
    ):
        """Pick, hook, and optionally escort a balanced pair simultaneously with zero inter-arm collision."""
        xl, rl, wl = self._world_tcp(left_name, self.goal, arm="left", shift=shift, pitch_override=lp)
        xr, rr, wr = self._world_tcp(right_name, self.goal, arm="right", shift=shift, pitch_override=rp)
        ol, cl = min(93.0, wl + 2.0 * CLEAR), max(0.0, wl - SQUEEZE)
        or_, cr = min(93.0, wr + 2.0 * CLEAR), max(0.0, wr - SQUEEZE)
        esc = np.asarray(escort_dxyz, float)

        if right_first:
            # Stage right arm wide at x=+245 while left arm clears the front corridor to y=+5!
            self.pick(right_name, arm="right", pitch_override=rp)
            self.to(right=(np.array([245.0, -110.0, xr[2] + 25.0]), rr, cr))
            self.pick(left_name, arm="left", pitch_override=lp)
            self.to(left=(xl + [0.0, APPROACH_Y - 22.0, HOOK_LIFT], rl, cl)).hold(1)
            self.to(right=(xr + [0.0, APPROACH_Y - 22.0, HOOK_LIFT], rr, cr)).hold(1)
        elif stage_left_far:
            # Stage left arm wide at x=-245 while right arm clears the front corridor to y=+5!
            self.pick(left_name, arm="left", pitch_override=lp)
            self.to(left=(np.array([-245.0, -110.0, xl[2] + 25.0]), rl, cl))
            self.pick(right_name, arm="right", pitch_override=rp)
            self.to(right=(np.array([xr[0], APPROACH_Y - 22.0, xr[2] + HOOK_LIFT]), rr, cr)).hold(1)
            self.to(left=(xl + [0.0, APPROACH_Y - 22.0, HOOK_LIFT], rl, cl)).hold(1)
        else:
            self.pick(left_name, arm="left", pitch_override=lp)
            self.to(left=(np.array([min(xl[0], -140.0), FRONT_Y, xl[2] + HOOK_LIFT]), rl, cl))
            self.pick(right_name, arm="right", pitch_override=rp)
            self.to(right=(np.array([xr[0], FRONT_Y, xr[2] + HOOK_LIFT]), rr, cr))
            self.to(
                left=(xl + [0.0, APPROACH_Y - 22.0, HOOK_LIFT], rl, cl),
                right=(xr + [0.0, APPROACH_Y - 22.0, HOOK_LIFT], rr, cr),
            ).hold(1)

        self.to(
            left=(xl + [0.0, APPROACH_Y, HOOK_LIFT], rl, cl),
            right=(xr + [0.0, APPROACH_Y, HOOK_LIFT], rr, cr),
        ).hold(1)
        self.to(
            left=(xl + [0.0, 0.0, HOOK_LIFT], rl, cl),
            right=(xr + [0.0, 0.0, HOOK_LIFT], rr, cr),
        ).hold(2)
        self.to(
            left=(xl + [0.0, 0.0, 4.0], rl, cl),
            right=(xr + [0.0, 0.0, 4.0], rr, cr),
        ).hold(1)
        self.to(
            left=(xl + [0.0, 0.0, 0.5], rl, cl),
            right=(xr + [0.0, 0.0, 0.5], rr, cr),
        ).hold(2)

        if np.linalg.norm(esc) > 0.1:
            # Smoothly escort the loaded sub-beam down onto the tilt rest so bar_top never impacts hard!
            for frac in (0.25, 0.5, 0.75, 1.0):
                self.to(
                    left=(xl + frac * esc, rl, cl),
                    right=(xr + frac * esc, rr, cr),
                )
            self.hold(2)

        el, er = xl + esc, xr + esc
        for share in (0.5, 0.0):
            self._set_load("left", left_name, share, pitch_override=lp)
            self._set_load("right", right_name, share, pitch_override=rp)
            self.to(left=(el, rl, cl), right=(er, rr, cr))
        self.to(left=(el, rl, ol), right=(er, rr, or_)).hold(1)
        # Withdraw straight back -Y, then separate cleanly before returning HOME (zero link4 bump)!
        self.to(
            left=(el + [0.0, -55.0, 0.0], rl, ol),
            right=(er + [0.0, -55.0, 0.0], rr, or_),
        )
        if right_first:
            self.to(right=(np.array([245.0, -110.0, er[2]]), rr, or_))
            self.to(left=(np.array([min(el[0], -195.0), FRONT_Y, el[2]]), rl, ol))
        elif stage_left_far:
            self.to(left=(np.array([-245.0, -110.0, el[2]]), rl, ol))
            self.to(right=(np.array([max(er[0], 70.0), FRONT_Y, er[2]]), rr, or_))
        else:
            self.to(
                left=(np.array([min(el[0], -195.0), FRONT_Y, el[2]]), rl, ol),
                right=(np.array([max(er[0], 70.0), FRONT_Y, er[2]]), rr, or_),
            )
        self.to(left="home", right="home")


def actions():
    d = MobileHands()

    # 1. Hang bar_top onto the stand's brass knife-ridge pin
    d.pick("bar_top", arm="right")
    d.hang_top("bar_top", arm="right")
    d.to(right="home")
    yield d.flush()

    # 2. Simultaneously hook bar_left (-120) and bar_right (+80) onto bar_top (balanced Tier 1!)
    d.hook_pair_simultaneous("bar_left", "bar_right")
    yield d.flush()

    # 3. Simultaneously hook crescent_ceramic (-192) and orb_brass (-72) onto bar_left and gently escort
    #    bar_left down onto bar_top's left brass balance-rest pad (exact 4B equilibrium: dx=+6.6, dz=-25.7).
    d.hook_pair_simultaneous(
        "crescent_ceramic",
        "orb_brass",
        escort_dxyz=(6.6, 0.0, -25.7),
        stage_left_far=True,
        lp=18.0,
        rp=18.0,
    )
    yield d.flush()

    # 4. Simultaneously hook ring_slate (+20) and drop_copper (+140) onto bar_right at its exact Step-3 pose
    p_r3 = np.array([84.6, 56.5, 217.9])
    shift_r3 = p_r3 - d.goal["bar_right"][0]
    d.hook_pair_simultaneous(
        "ring_slate", "drop_copper", shift=shift_r3, right_first=True, lp=18.0, rp=18.0
    )
    yield d.flush()

    # 5. Hook prism_ivory (+110) onto bar_right at its exact Step-4 pose (+4.7 deg CCW -> +30 notch is +2.5 mm Z)
    #    and smoothly escort bar_right down past static pin friction to dead-level 0 deg equilibrium!
    shift_r4 = np.array([12.4, 1.9, 17.1])
    escort_r4 = np.array([-12.4, -1.9, -22.1])
    d.pick("prism_ivory", arm="right")
    d.hook_over("prism_ivory", arm="right", shift=shift_r4, escort_dxyz=escort_r4)
    d.to(right="home")
    yield d.flush()
