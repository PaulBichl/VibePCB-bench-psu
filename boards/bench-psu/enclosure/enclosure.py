"""3D-printed housing for bench-psu rev C (build123d, parametric).

    uv run --no-project --with build123d python enclosure.py [soldered|socket]   # STL + STEP next to this file

Two printed shells and two button caps:

  base   tray under the board: floor with vent slots and feet, walls with vent slots, the USB-C cut-out in the back
         wall, 4 standoffs for the PCB (M3 heat-set inserts) and 4 corner columns for the lid (M3 heat-set inserts).
  bezel  front plate over the board: OLED window, encoder bushing holes, button-cap holes, light tubes over the 4 LEDs,
         the output terminal left open to the top and to the front, engraved labels, a vent grille over each board end.
  cap    button cap for the B3F-4055 (print 2): captive under the bezel by its flange, sits on the switch stem.

Coordinates are the board's (`index.circuit.tsx`): x right, y up (y+ = back edge with USB-C, y- = front edge with the
terminal), origin at the board centre; Z = 0 is the top copper surface, the PCB bottom is at Z = -1.6. Part positions
and heights come from the KiCad board and the parts' STEP models (kicad-cli export, see README.md).
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

from build123d import (
    Align,
    Axis,
    Box,
    Cylinder,
    Part,
    Plane,
    Pos,
    RectangleRounded,
    Rot,
    SlotCenterToCenter,
    Text,
    export_step,
    export_stl,
    extrude,
)

# ---------------------------------------------------------------- choices
# How the 0.96" OLED module sits on J3 (a male 2.54 mm header, 2.5 mm plastic spacer):
#   "soldered": the module is soldered straight onto J3's pins, resting on the spacer (module PCB bottom 2.5 mm above
#               the board): lowest housing.
#   "socket":   a female header on the module plugs onto J3 (module PCB bottom ~11 mm above the board): the bezel
#               moves up so the display stays just under the top surface.
OLED_MOUNT = sys.argv[1] if __name__ == "__main__" and len(sys.argv) > 1 else os.environ.get("OLED_MOUNT", "soldered")
assert OLED_MOUNT in ("soldered", "socket"), OLED_MOUNT
INSERT_D = 4.0  # hole for M3 x 5.7 heat-set inserts (Ruthex-type: 4.0; check your inserts' spec)
INSERT_DEPTH = 7.0

# ---------------------------------------------------------------- board (rev C)
PCB_T = 1.6
HOLES = [(sx * 41.5, sy * 26.5) for sx in (-1, 1) for sy in (-1, 1)]  # M3, 3.2 mm
ENC = [(7.0, 16.25), (33.0, 16.25)]  # EC11 shaft axis; M7 bushing Z 4.6..11.6, 6 mm D shaft to Z 24.6
BTN = [(7.0, -17.0), (33.0, -17.0)]  # B3F-4055: 3.8 mm square stem, top at Z 8.6
LEDS = [(4.0, -7.0, "ON"), (10.0, -7.0, "CC"), (30.0, -7.0, "ON"), (36.0, -7.0, "CC")]  # 0603, Z <= 0.6
TERM = (-38.61, -18.01, -30.0, -22.40, 10.2)  # J2 DG301 body: x0, x1, y0 (front edge), y1, top Z; wires enter at y0
TERM_PINS = [(-35.5, "1+"), (-30.5, "1-"), (-25.5, "2+"), (-20.5, "2-")]
J3 = (-28.0, 27.0)  # OLED header, pin row along x
USB = (20.0, 30.41)  # J1 (bottom side) receptacle axis x, mouth at y; shell Z -4.95..-1.6
BOOT_RST = [(20.0, -24.5, "B"), (28.2, -24.5, "R")]  # bottom-side tact switches (TS-1187A, 1.5 mm)
Z_BOTTOM_PARTS = -1.6 - 7.8  # tallest bottom part: C6 electrolytic 7.8 mm (ESP32 antenna sticks out 2.3 mm at x+)

# 0.96" module (vendors vary 26-28 mm): PCB ~27.3 x 27.8, pin row ~1.6 mm from its top edge, glass 26.7 x 19.3,
# active area 21.7 x 10.9 mm in the upper part of the glass.
OLED_PCB_T = 1.6
OLED_GLASS_T = 1.5
OLED_PCB_Z0 = 2.5 if OLED_MOUNT == "soldered" else 11.0
OLED_PCB_Z1 = OLED_PCB_Z0 + OLED_PCB_T
OLED_GLASS_Z1 = OLED_PCB_Z1 + OLED_GLASS_T
OLED_WIN = (-28.0, 16.5, 25.0, 14.0)  # window centre x, y, width, height: active area + ~1.5 mm per side

# ---------------------------------------------------------------- housing
WALL = 2.4
CAV_X, CAV_Y = 51.1, 31.0  # cavity half sizes: 6 mm beside the board ends (lid columns, airflow), 1 mm front / back
OUT_X, OUT_Y = CAV_X + WALL, CAV_Y + WALL  # 107 x 66.8 mm outside
R_OUT = 4.0
FLOOR_T = 2.0
Z_FLOOR = Z_BOTTOM_PARTS - 3.2  # floor top: 3.2 mm under C6, ~11 mm of air under the board
Z_BASE0 = Z_FLOOR - FLOOR_T
FOOT_H, FOOT_D = 3.5, 10.0  # air gap under the floor vents
Z_SPLIT = 3.0  # base walls end 3 mm above the board top (the USB-C cut-out stays inside the base)
PLATE_T = 2.2
Z_PLATE0 = max(8.6, OLED_PCB_Z1 + 0.4)  # above the button stems (8.6) / the OLED module PCB (socket mount)
Z_TOP = Z_PLATE0 + PLATE_T
LID_COLS = [(sx * 49.5, sy * 27.0) for sx in (-1, 1) for sy in (-1, 1)]  # beside the board ends
LID_COL_R = 3.8
STANDOFF_R = 3.4
SCREW_CLEAR_D = 3.4
CBORE_D, CBORE_DEPTH = 6.4, 2.0  # ISO 7380 M3 button head (5.7 x 1.65)
ENC_HOLE_D = 7.8
BTN_HOLE_D = 10.6
CAP_D, CAP_FLANGE_D, CAP_FLANGE_T, CAP_PROUD = 10.0, 13.0, 1.0, 2.5
CAP_SOCKET, CAP_SOCKET_DEPTH = 4.1, 1.8
LED_HOLE_D, LED_TUBE_OD, Z_LED_TUBE0 = 3.0, 5.0, 1.6  # tube ends 1.6 mm above the board (0603 / SOT-23 <= 1.3 mm)
ENGRAVE = 0.6
TERM_MARGIN = 0.8

HERE = Path(__file__).resolve().parent


def rounded_prism(hx: float, hy: float, r: float, z0: float, z1: float) -> Part:
    return extrude(Plane.XY.offset(z0) * RectangleRounded(2 * hx, 2 * hy, r), amount=z1 - z0)


def cyl(x: float, y: float, r: float, z0: float, z1: float) -> Part:
    return Pos(x, y, z0) * Cylinder(r, z1 - z0, align=(Align.CENTER, Align.CENTER, Align.MIN))


def box(x0: float, x1: float, y0: float, y1: float, z0: float, z1: float) -> Part:
    return Pos(x0, y0, z0) * Box(x1 - x0, y1 - y0, z1 - z0, align=(Align.MIN, Align.MIN, Align.MIN))


def slot(x: float, y: float, length: float, width: float, z0: float, z1: float, along: str = "x") -> Part:
    s = SlotCenterToCenter(max(length - width, 0.01), width, rotation=0 if along == "x" else 90)
    return extrude(Plane.XY.offset(z0) * Pos(x, y) * s, amount=z1 - z0)


def wall_plane(nx: float, ny: float, offset: float) -> Plane:
    """Plane on an outer wall face, normal (nx, ny) pointing out; local x runs along the wall, local y is +Z."""
    return Plane(origin=(nx * offset, ny * offset, 0), x_dir=(-ny, nx, 0), z_dir=(nx, ny, 0))


def wall_slot(plane: Plane, u: float, z0: float, z1: float, width: float) -> Part:
    """Vertical slot through the wall at `plane`, centred at u along the wall, from Z z0 to z1."""
    s = Pos(u, (z0 + z1) / 2) * SlotCenterToCenter(z1 - z0 - width, width, rotation=90)
    return extrude(plane * s, amount=WALL + 2, both=True)


def text_cut(txt: str, x: float, y: float, size: float, z_face: float, from_below: bool = False) -> Part:
    """Engraving tool: `txt` cut ENGRAVE deep into the face at z_face (read from above, or from below)."""
    t = Text(txt, size)
    if from_below:
        t = t.mirror(Plane.YZ)  # read correctly when the part is turned over
        return extrude(Plane.XY.offset(z_face - 0.1) * Pos(x, y) * t, amount=ENGRAVE + 0.1)
    return extrude(Plane.XY.offset(z_face - ENGRAVE) * Pos(x, y) * t, amount=ENGRAVE + 0.1)


# ---------------------------------------------------------------- base
def make_base() -> Part:
    body = rounded_prism(OUT_X, OUT_Y, R_OUT, Z_BASE0, Z_SPLIT)
    body -= rounded_prism(CAV_X, CAV_Y, R_OUT - WALL, Z_FLOOR, Z_SPLIT + 1)

    # feet
    for sx in (-1, 1):
        for sy in (-1, 1):
            body += cyl(sx * (OUT_X - 7), sy * (OUT_Y - 6.5), FOOT_D / 2, Z_BASE0 - FOOT_H, Z_BASE0 + 0.01)

    # PCB standoffs with inserts
    for x, y in HOLES:
        body += cyl(x, y, STANDOFF_R, Z_FLOOR - 0.01, -PCB_T)
        body -= cyl(x, y, INSERT_D / 2, -PCB_T - INSERT_DEPTH, -PCB_T + 0.1)

    # lid columns with inserts (merge into the end walls)
    for x, y in LID_COLS:
        body += cyl(x, y, LID_COL_R, Z_FLOOR - 0.01, Z_SPLIT)
        body -= cyl(x, y, INSERT_D / 2, Z_SPLIT - INSERT_DEPTH - 1.0, Z_SPLIT + 0.1)

    # floor vents: under both converters / inductors / shunts (x -44..-2) and under the 5 V buck (x 3..15)
    for i in range(10):
        body -= slot(-42.0 + i * 4.2, 0.0, 42.0, 2.0, Z_BASE0 - 1, Z_FLOOR + 1, along="y")
    for i in range(4):
        body -= slot(3.0 + i * 4.2, 0.0, 22.0, 2.0, Z_BASE0 - 1, Z_FLOOR + 1, along="y")

    # BOOT / RST poke holes (paper clip, ~11 mm reach), labels on the underside
    for x, y, lab in BOOT_RST:
        body -= cyl(x, y, 1.5, Z_BASE0 - 1, Z_FLOOR + 1)
        body -= text_cut(lab, x, y - 4.0, 3.0, Z_BASE0, from_below=True)

    # wall vents just under the board (warm air leaves under the PCB), vertical slots print without supports
    zv0, zv1 = Z_FLOOR + 2.0, -PCB_T - 1.0
    left, right = wall_plane(-1, 0, OUT_X), wall_plane(1, 0, OUT_X)  # local x: -y / +y
    front, back = wall_plane(0, -1, OUT_Y), wall_plane(0, 1, OUT_Y)  # local x: +x / -x
    for i in range(11):  # end walls, between the lid columns
        y = -20.0 + i * 4.0
        body -= wall_slot(left, -y, zv0, zv1, 2.0)
        body -= wall_slot(right, y, zv0, zv1, 2.0)
    for i in range(11):  # front / back along the hot half
        x = -42.0 + i * 4.0
        body -= wall_slot(front, x, zv0, zv1, 2.0)
        body -= wall_slot(back, -x, zv0, zv1, 2.0)

    # USB-C plug opening (13.5 x 8 mm: fits most overmolds), centred on the receptacle
    usb_zc = -PCB_T - 1.63
    body -= extrude(back * Pos(-USB[0], usb_zc) * RectangleRounded(13.5, 8.0, 2.5), amount=WALL + 3, both=True)

    # front notch over the output terminal: wires leave forward above the board
    t = TERM
    body -= box(t[0] - TERM_MARGIN, t[1] + TERM_MARGIN, -OUT_Y - 1, -CAV_Y + 0.1, 0.0, Z_SPLIT + 1)
    return body


# ---------------------------------------------------------------- bezel
def make_bezel() -> Part:
    body = rounded_prism(OUT_X, OUT_Y, R_OUT, Z_SPLIT, Z_TOP)
    body -= rounded_prism(CAV_X, CAV_Y, R_OUT - WALL, Z_SPLIT - 1, Z_PLATE0)

    # lid columns: clearance hole + counterbore from the top
    for x, y in LID_COLS:
        body += cyl(x, y, LID_COL_R, Z_SPLIT, Z_PLATE0 + 0.01)
        body -= cyl(x, y, SCREW_CLEAR_D / 2, Z_SPLIT - 1, Z_TOP + 1)
        body -= cyl(x, y, CBORE_D / 2, Z_TOP - CBORE_DEPTH, Z_TOP + 1)

    # light tubes over the LEDs (keep ON and CC apart, no light bleeding into the case)
    for x, y, _ in LEDS:
        body += cyl(x, y, LED_TUBE_OD / 2, Z_LED_TUBE0, Z_PLATE0 + 0.01)
        body -= cyl(x, y, LED_HOLE_D / 2, Z_LED_TUBE0 - 1, Z_TOP + 1)

    # OLED window, 45 deg chamfer on the top edge
    cx, cy, w, h = OLED_WIN
    body -= extrude(Plane.XY.offset(Z_PLATE0 - 0.5) * Pos(cx, cy) * RectangleRounded(w, h, 1.0), amount=PLATE_T + 1)
    ch = PLATE_T - 1.0
    body -= extrude(
        Plane.XY.offset(Z_TOP - ch) * Pos(cx, cy) * RectangleRounded(w, h, 1.0), amount=ch + 0.01, taper=-45
    )

    # socket mount: the module glass reaches into the plate, pocket for it from below
    if OLED_GLASS_Z1 + 0.3 > Z_PLATE0:
        gx0, gx1, gy0, gy1 = oled_glass_xy()
        body -= box(gx0 - 0.8, gx1 + 0.8, gy0 - 0.8, gy1 + 0.8, Z_PLATE0 - 1, OLED_GLASS_Z1 + 0.3)

    # encoders, buttons
    for x, y in ENC:
        body -= cyl(x, y, ENC_HOLE_D / 2, Z_PLATE0 - 1, Z_TOP + 1)
    for x, y in BTN:
        body -= cyl(x, y, BTN_HOLE_D / 2, Z_PLATE0 - 1, Z_TOP + 1)

    # output terminal: open to the top (screws) and to the front (wires)
    t = TERM
    body -= box(t[0] - TERM_MARGIN, t[1] + TERM_MARGIN, -OUT_Y - 1, t[3] + TERM_MARGIN, Z_SPLIT - 1, Z_TOP + 1)

    # vent grilles over the board ends (warm air rising past the board edges)
    for sx in (-1, 1):
        for i in range(11):
            body -= slot(sx * 48.4, -20.0 + i * 4.0, 4.5, 1.8, Z_PLATE0 - 1, Z_TOP + 1, along="x")

    # labels
    for x, y in ENC:
        body -= text_cut("CH1" if x < 20 else "CH2", x, 26.0, 4.5, Z_TOP)
        body -= text_cut("V / I", x, y - 6.6, 2.6, Z_TOP)
    for x, y, lab in LEDS:
        body -= text_cut(lab, x, y + 3.6, 2.4, Z_TOP)
    for x, y in BTN:
        body -= text_cut("ON/OFF", x, y - 8.6, 2.6, Z_TOP)
    for x, lab in TERM_PINS:
        body -= text_cut(lab, x, t[3] + TERM_MARGIN + 2.6, 3.0, Z_TOP)
    return body


# ---------------------------------------------------------------- button cap
def make_cap() -> Part:
    """In place over BTN[0]: bottom = socket mouth, rests on the stem top (Z 8.6)."""
    x, y = BTN[0]
    z0 = 8.65 - CAP_SOCKET_DEPTH
    cap = cyl(x, y, CAP_FLANGE_D / 2, z0, z0 + CAP_FLANGE_T)
    cap += cyl(x, y, CAP_D / 2, z0, Z_TOP + CAP_PROUD)
    cap -= Pos(x, y, z0 - 0.01) * Box(CAP_SOCKET, CAP_SOCKET, CAP_SOCKET_DEPTH + 0.01, align=(Align.CENTER,) * 2 + (Align.MIN,))
    top = cap.edges().group_by(Axis.Z)[-1]
    return cap.chamfer(0.8, None, top)


def oled_glass_xy() -> tuple[float, float, float, float]:
    x, y = J3
    top = y + 1.6 - 4.0  # glass top edge ~4 mm below the module edge
    return x - 13.35, x + 13.35, top - 19.3, top


def oled_module() -> Part:
    """Rough OLED module (for the fit check only)."""
    x, y = J3
    top = y + 1.6
    m = box(x - 13.65, x + 13.65, top - 27.8, top, OLED_PCB_Z0, OLED_PCB_Z1)
    m += box(*oled_glass_xy(), OLED_PCB_Z1, OLED_GLASS_Z1)
    return m


def main() -> None:
    base, bezel, cap = make_base(), make_bezel(), make_cap()
    out = HERE
    # print orientation: base floor down; bezel top face down; cap flange down
    export_stl(base, str(out / "bench-psu-base.stl"), tolerance=0.01, angular_tolerance=0.1)
    export_stl(Rot(180, 0, 0) * bezel, str(out / f"bench-psu-bezel-{OLED_MOUNT}.stl"), tolerance=0.01, angular_tolerance=0.1)
    export_stl(cap, str(out / f"bench-psu-button-cap-{OLED_MOUNT}.stl"), tolerance=0.01, angular_tolerance=0.1)
    cap2 = Pos(BTN[1][0] - BTN[0][0], 0, 0) * cap
    export_step(Part(children=[base, bezel, cap, cap2]), str(out / f"bench-psu-enclosure-{OLED_MOUNT}.step"))
    bb = (base + bezel).bounding_box()
    print(f"OLED mount {OLED_MOUNT}: outside {bb.size.X:.1f} x {bb.size.Y:.1f} x {bb.size.Z:.1f} mm incl. feet, "
          f"bezel top Z {Z_TOP:.1f}, encoder shaft above the bezel {24.6 - Z_TOP:.1f} mm")


if __name__ == "__main__":
    sys.exit(main())
