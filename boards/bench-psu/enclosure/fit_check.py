"""Fit check: housing parts against the assembled board (STEP from kicad-cli, see README.md).

    uv run --no-project --with build123d python fit_check.py path/to/bench-psu.step [soldered|socket]

Reports every part of the board model (plus a rough OLED module) that overlaps a housing part.
The board STEP has the PCB top at z = 1.51 (KiCad stack-up), moved here to Z = 0.
"""

from __future__ import annotations

import os
import sys

if len(sys.argv) > 2:
    os.environ["OLED_MOUNT"] = sys.argv[2]

from build123d import Pos, import_step

import enclosure as e


def main(step: str) -> int:
    print(f"OLED mount: {e.OLED_MOUNT}")
    board = import_step(step)
    comps = [(c.label, Pos(0, 0, -1.51) * c) for c in board.children]
    comps = [(lab, Pos(-100, 100, 0) * c) for lab, c in comps]  # KiCad mm -> board coordinates
    comps.append(("OLED module (rough)", e.oled_module()))
    housing = {
        "base": e.make_base(),
        "bezel": e.make_bezel(),
        "cap 1": e.make_cap(),
        "cap 2": Pos(e.BTN[1][0] - e.BTN[0][0], 0, 0) * e.make_cap(),
    }
    for name, part in housing.items():
        print(f"{name}: valid={part.is_valid}, solids={len(part.solids())}, volume={part.volume / 1000:.1f} cm3")
    bad = 0
    for name, part in housing.items():
        pb = part.bounding_box()
        for lab, c in comps:
            cb = c.bounding_box()
            if (cb.min.X > pb.max.X or cb.max.X < pb.min.X or cb.min.Y > pb.max.Y or cb.max.Y < pb.min.Y
                    or cb.min.Z > pb.max.Z or cb.max.Z < pb.min.Z):
                continue
            for s in c.solids():
                v = (part & s).volume
                if v > 0.01:
                    bb = s.bounding_box()
                    print(f"  OVERLAP {name} x {lab}: {v:.2f} mm3 at x {bb.center().X:.1f} y {bb.center().Y:.1f}")
                    bad += 1
    print("no overlaps" if not bad else f"{bad} overlaps")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
