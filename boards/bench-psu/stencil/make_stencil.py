#!/usr/bin/env python3
"""Laser-cut solder-paste stencils for bench-psu (top and bottom), from the KiCad board.

Run with the system Python that has KiCad's `pcbnew` module (KiCad 10):

    python3 boards/bench-psu/stencil/make_stencil.py            # nominal apertures (kerf 0)
    python3 boards/bench-psu/stencil/make_stencil.py --kerf 0.04  # after measuring the coupon

Output, per side (`top`, `bottom`) in this directory:
  bench-psu-stencil-<side>.dxf  R12 DXF, mm, layers below (POLYLINE + CIRCLE only: any laser software reads it)
  bench-psu-stencil-<side>.svg  same geometry, one stroke colour per layer (LightBurn: colour = layer)
  bench-psu-stencil-<side>.png  filled preview, for a visual check only
plus bench-psu-stencil-coupon.dxf/.svg, a kerf / minimum-aperture test strip.

Layers (cut order: APERTURES, HOLES, then SHEET last so the sheet does not move while cutting):
  APERTURES  red     cut   paste openings, inset by kerf/2 so the burned opening ends up nominal
  HOLES      blue    cut   the four 3.2 mm mounting holes: M3 screws / pins through stencil and PCB align it
  OUTLINE    green   score board outline (low power, optional): visual alignment check
  SHEET      black   cut   outer edge of the stencil sheet
  LABEL      magenta score side name / orientation text (SVG and DXF TEXT; optional)

Orientation: top is the top view. Bottom is mirrored, i.e. drawn as seen looking at the board's bottom
side; the LABEL text reads correctly when the stencil lies the right way round on the bottom side.

Aperture rules (IPC-7525 style, kept deliberately simple):
  * all apertures 1:1 with the copper pad (the footprints have paste margin 0), then inset by kerf/2;
  * exposed thermal pads (EP) larger than EP_AREA_MM2 are split into a window pane (2 x 2 openings,
    0.4 mm webs) covering EP_COVERAGE of the pad, so the part does not float or void-blow;
  * the area ratio (opening area / wall area) is reported for the smallest openings: below 0.66 paste
    release gets unreliable, so pick the sheet thickness accordingly.
"""

from __future__ import annotations

import argparse
import math
import subprocess
from dataclasses import dataclass
from pathlib import Path

import pcbnew

HERE = Path(__file__).resolve().parent
BOARD = HERE.parent / "hardware" / "kicad" / "bench-psu.kicad_pcb"
NAME = "bench-psu"

SHEET_MARGIN = 25.0  # mm of stencil sheet around the board on every side
EP_AREA_MM2 = 4.0  # pads larger than this (and square-ish, centre of a part) get a window pane
EP_COVERAGE = 0.60  # paste coverage of a window-paned EP
EP_WEB = 0.4  # mm web between panes
ARC_SEGMENTS = 8  # polyline segments per 90 degree corner arc

COLOURS = {"APERTURES": "#ff0000", "HOLES": "#0000ff", "OUTLINE": "#00a000", "SHEET": "#000000", "LABEL": "#ff00ff"}
DXF_COLOUR = {"APERTURES": 1, "HOLES": 5, "OUTLINE": 3, "SHEET": 7, "LABEL": 6}  # ACI


@dataclass
class Shape:
    layer: str
    points: list[tuple[float, float]] | None = None  # closed polygon (board mm, KiCad y-down)
    circle: tuple[float, float, float] | None = None  # cx, cy, r
    ref: str = ""


def mm(v: int) -> float:
    return pcbnew.ToMM(v)


def roundrect(cx: float, cy: float, w: float, h: float, r: float) -> list[tuple[float, float]]:
    """Closed polygon of an axis-aligned rounded rectangle (r = 0 gives a plain rectangle)."""
    r = max(0.0, min(r, w / 2, h / 2))
    if r < 1e-4:
        return [(cx - w / 2, cy - h / 2), (cx + w / 2, cy - h / 2), (cx + w / 2, cy + h / 2), (cx - w / 2, cy + h / 2)]
    pts = []
    corners = [(cx + w / 2 - r, cy - h / 2 + r, -90), (cx + w / 2 - r, cy + h / 2 - r, 0),
               (cx - w / 2 + r, cy + h / 2 - r, 90), (cx - w / 2 + r, cy - h / 2 + r, 180)]
    for ccx, ccy, a0 in corners:
        for i in range(ARC_SEGMENTS + 1):
            a = math.radians(a0 + 90 * i / ARC_SEGMENTS)
            pts.append((ccx + r * math.cos(a), ccy + r * math.sin(a)))
    return pts


def window_pane(w: float, h: float) -> tuple[int, int, float, float]:
    """2 x 2 panes covering EP_COVERAGE of a w x h pad: returns (nx, ny, pane_w, pane_h)."""
    nx = ny = 2
    lo, hi = 0.0, min(w, h) / 2  # inset from the pad edge
    for _ in range(60):
        inset = (lo + hi) / 2
        pw = (w - 2 * inset - (nx - 1) * EP_WEB) / nx
        ph = (h - 2 * inset - (ny - 1) * EP_WEB) / ny
        if pw * ph * nx * ny > EP_COVERAGE * w * h:
            lo = inset
        else:
            hi = inset
    return nx, ny, pw, ph


def area_ratio(w: float, h: float, t: float) -> float:
    return (w * h) / (2 * (w + h) * t)


def collect(board: pcbnew.BOARD, side: str, kerf: float, thickness: float, report: list[str]) -> list[Shape]:
    paste = pcbnew.F_Paste if side == "top" else pcbnew.B_Paste
    cu = pcbnew.F_Cu if side == "top" else pcbnew.B_Cu
    k = kerf / 2
    shapes: list[Shape] = []
    smallest: list[tuple[float, str, float, float]] = []
    for fp in board.GetFootprints():
        ref = fp.GetReference()
        pads = [p for p in fp.Pads() if p.IsOnLayer(paste)]
        for p in pads:
            margin = p.GetSolderPasteMargin(cu)
            if margin.x or margin.y:
                raise SystemExit(f"{ref}.{p.GetNumber()}: paste margin {margin.x},{margin.y} nm not handled")
            rot = round(p.GetOrientationDegrees()) % 180
            if rot not in (0, 90):
                raise SystemExit(f"{ref}.{p.GetNumber()}: pad rotation {p.GetOrientationDegrees()} not handled")
            size = p.GetSize(cu)
            w, h = mm(size.x), mm(size.y)
            if rot == 90:
                w, h = h, w
            pos = p.GetPosition()
            cx, cy = mm(pos.x), mm(pos.y)
            shape = p.GetShape(cu)
            if shape == pcbnew.PAD_SHAPE_CIRCLE:
                shapes.append(Shape("APERTURES", circle=(cx, cy, w / 2 - k), ref=ref))
                smallest.append((area_ratio(w, w, thickness), f"{ref}.{p.GetNumber()}", w, w))  # d / 4t, as a square
                continue
            if shape == pcbnew.PAD_SHAPE_RECTANGLE:
                r = 0.0
            elif shape == pcbnew.PAD_SHAPE_ROUNDRECT:
                r = p.GetRoundRectRadiusRatio(cu) * min(w, h)
            else:
                raise SystemExit(f"{ref}.{p.GetNumber()}: pad shape {shape} not handled")
            # exposed pad: big, and not one of only two pads (big passives / inductors keep 1:1)
            if w * h > EP_AREA_MM2 and len(pads) > 3:
                nx, ny, pw, ph = window_pane(w, h)
                x0 = cx - (nx * pw + (nx - 1) * EP_WEB) / 2 + pw / 2
                y0 = cy - (ny * ph + (ny - 1) * EP_WEB) / 2 + ph / 2
                for i in range(nx):
                    for j in range(ny):
                        shapes.append(Shape("APERTURES", roundrect(x0 + i * (pw + EP_WEB), y0 + j * (ph + EP_WEB),
                                                                   pw - 2 * k, ph - 2 * k, 0.0), ref=ref))
                report.append(f"  {ref}.{p.GetNumber()}: EP {w:.2f} x {h:.2f} mm -> {nx}x{ny} panes "
                              f"{pw:.2f} x {ph:.2f} mm ({EP_COVERAGE:.0%} coverage)")
                continue
            if w - 2 * k < 0.1 or h - 2 * k < 0.1:
                raise SystemExit(f"{ref}.{p.GetNumber()}: aperture {w:.2f} x {h:.2f} mm vanishes with kerf {kerf}")
            shapes.append(Shape("APERTURES", roundrect(cx, cy, w - 2 * k, h - 2 * k, max(0.0, r - k) if r else 0.0), ref=ref))
            smallest.append((area_ratio(w, h, thickness), f"{ref}.{p.GetNumber()}", w, h))
    smallest.sort()
    seen = set()
    for ar, name, w, h in smallest:
        key = (round(w, 2), round(h, 2))
        if key in seen:
            continue
        seen.add(key)
        flag = "  <-- below 0.66, use a thinner sheet" if ar < 0.66 else ""
        report.append(f"  smallest openings: {name} {w:.2f} x {h:.2f} mm, area ratio {ar:.2f} at {thickness} mm{flag}")
        if len(seen) == 3:
            break
    return shapes


def board_geometry(board: pcbnew.BOARD) -> list[Shape]:
    """Board outline (Edge.Cuts) and the mounting holes (NPTH / plated holes >= 3 mm) as shapes."""
    out: list[Shape] = []
    for d in board.GetDrawings():
        if d.GetLayer() != pcbnew.Edge_Cuts:
            continue
        st = d.GetShape()
        if st == pcbnew.SHAPE_T_RECT:
            s, e = d.GetStart(), d.GetEnd()
            x0, y0, x1, y1 = mm(s.x), mm(s.y), mm(e.x), mm(e.y)
            out.append(Shape("OUTLINE", [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]))
        elif st == pcbnew.SHAPE_T_CIRCLE:
            c = d.GetCenter()
            out.append(Shape("OUTLINE", circle=(mm(c.x), mm(c.y), mm(d.GetRadius()))))
        else:  # segments and arcs: open polylines
            if st == pcbnew.SHAPE_T_SEGMENT:
                s, e = d.GetStart(), d.GetEnd()
                out.append(Shape("OUTLINE", [(mm(s.x), mm(s.y)), (mm(e.x), mm(e.y))]))
            elif st == pcbnew.SHAPE_T_ARC:
                c, r = d.GetCenter(), mm(d.GetRadius())
                a0 = d.GetArcAngleStart().AsRadians()
                sweep = d.GetArcAngle().AsRadians()
                n = max(4, int(abs(sweep) / (math.pi / 2) * ARC_SEGMENTS))
                out.append(Shape("OUTLINE", [(mm(c.x) + r * math.cos(a0 + sweep * i / n),
                                              mm(c.y) + r * math.sin(a0 + sweep * i / n)) for i in range(n + 1)]))
            else:
                raise SystemExit(f"Edge.Cuts shape {st} not handled")
    for fp in board.GetFootprints():
        for p in fp.Pads():
            drill = mm(p.GetDrillSize().x)
            if p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH and drill >= 3.1:  # the M3 mounting holes only
                pos = p.GetPosition()
                out.append(Shape("HOLES", circle=(mm(pos.x), mm(pos.y), drill / 2), ref=fp.GetReference()))
    return out


class Frame:
    """Board mm (KiCad, y-down) -> sheet mm with the origin at the sheet's top-left (y-down)."""

    def __init__(self, bbox: tuple[float, float, float, float], mirror: bool):
        self.x0, self.y0, self.x1, self.y1 = bbox
        self.mirror = mirror
        self.w = self.x1 - self.x0 + 2 * SHEET_MARGIN
        self.h = self.y1 - self.y0 + 2 * SHEET_MARGIN

    def __call__(self, x: float, y: float) -> tuple[float, float]:
        sx = (self.x1 - x) if self.mirror else (x - self.x0)
        return sx + SHEET_MARGIN, y - self.y0 + SHEET_MARGIN


def write_svg(path: Path, shapes: list[Shape], f: Frame, labels: list[tuple[float, float, float, str]],
              filled: bool = False) -> None:
    lines = [f'<?xml version="1.0" encoding="UTF-8"?>',
             f'<svg xmlns="http://www.w3.org/2000/svg" width="{f.w:.3f}mm" height="{f.h:.3f}mm" '
             f'viewBox="0 0 {f.w:.3f} {f.h:.3f}">']
    if filled:
        lines.append(f'<rect x="0" y="0" width="{f.w:.3f}" height="{f.h:.3f}" fill="#d8c27a"/>')
    for layer in ("APERTURES", "HOLES", "OUTLINE", "SHEET"):
        col = COLOURS[layer]
        fill = "#ffffff" if filled and layer in ("APERTURES", "HOLES") else "none"
        lines.append(f'<g id="{layer}" stroke="{col}" stroke-width="{0.02 if not filled else 0.05}" fill="{fill}">')
        for s in shapes:
            if s.layer != layer:
                continue
            if s.circle:
                cx, cy = f(s.circle[0], s.circle[1])
                lines.append(f'<circle cx="{cx:.4f}" cy="{cy:.4f}" r="{s.circle[2]:.4f}"/>')
            else:
                pts = " ".join(f"{a:.4f},{b:.4f}" for a, b in (f(x, y) for x, y in s.points))
                tag = "polyline" if s.layer == "OUTLINE" else "polygon"
                lines.append(f'<{tag} points="{pts}"/>')
        lines.append("</g>")
    lines.append(f'<g id="LABEL" fill="{COLOURS["LABEL"]}" font-family="sans-serif">')
    for x, y, size, text in labels:
        lines.append(f'<text x="{x:.3f}" y="{y:.3f}" font-size="{size}">{text}</text>')
    lines.append("</g></svg>")
    path.write_text("\n".join(lines) + "\n")


def write_dxf(path: Path, shapes: list[Shape], f: Frame, labels: list[tuple[float, float, float, str]]) -> None:
    """Minimal AutoCAD R12 ASCII DXF in mm (DXF y-up: y_dxf = sheet height - y)."""
    o: list[str] = []

    def g(code: int, val: object) -> None:
        o.append(str(code))
        o.append(f"{val:.4f}" if isinstance(val, float) else str(val))

    g(0, "SECTION"); g(2, "HEADER")
    g(9, "$ACADVER"); g(1, "AC1009")
    g(9, "$INSUNITS"); g(70, 4)
    g(9, "$MEASUREMENT"); g(70, 1)
    g(0, "ENDSEC")
    g(0, "SECTION"); g(2, "TABLES")
    g(0, "TABLE"); g(2, "LAYER"); g(70, len(DXF_COLOUR))
    for name, col in DXF_COLOUR.items():
        g(0, "LAYER"); g(2, name); g(70, 0); g(62, col); g(6, "CONTINUOUS")
    g(0, "ENDTAB")
    g(0, "ENDSEC")
    g(0, "SECTION"); g(2, "ENTITIES")
    for s in shapes:
        if s.circle:
            cx, cy = f(s.circle[0], s.circle[1])
            g(0, "CIRCLE"); g(8, s.layer); g(10, cx); g(20, f.h - cy); g(30, 0.0); g(40, s.circle[2])
        else:
            is_closed = s.layer != "OUTLINE"
            g(0, "POLYLINE"); g(8, s.layer); g(66, 1); g(10, 0.0); g(20, 0.0); g(30, 0.0); g(70, 1 if is_closed else 0)
            for x, y in s.points:
                sx, sy = f(x, y)
                g(0, "VERTEX"); g(8, s.layer); g(10, sx); g(20, f.h - sy); g(30, 0.0)
            g(0, "SEQEND"); g(8, s.layer)
    for x, y, size, text in labels:
        g(0, "TEXT"); g(8, "LABEL"); g(10, x); g(20, f.h - y); g(30, 0.0); g(40, float(size)); g(1, text)
    g(0, "ENDSEC")
    g(0, "EOF")
    path.write_text("\n".join(o) + "\n")


def sheet(f: Frame) -> Shape:
    return Shape("SHEET", [(0.0, 0.0), (f.w, 0.0), (f.w, f.h), (0.0, f.h)])


def to_board(f: Frame, sx: float, sy: float) -> tuple[float, float]:
    """Inverse of Frame for sheet-space shapes (the sheet edge), so they can go through the same writers."""
    x = (f.x1 - (sx - SHEET_MARGIN)) if f.mirror else (sx - SHEET_MARGIN + f.x0)
    return x, sy - SHEET_MARGIN + f.y0


def coupon(kerf: float) -> None:
    """Test strip: square openings 0.15 .. 1.0 mm and pairs with 0.15 .. 0.30 mm webs (all inset by kerf/2)."""
    k = kerf / 2
    shapes: list[Shape] = []
    labels = []
    x = 5.0
    for a in (0.15, 0.20, 0.25, 0.30, 0.40, 0.50, 1.00):
        shapes.append(Shape("APERTURES", roundrect(x, 6.0, a - 2 * k, a - 2 * k, 0)))
        labels.append((x - 1.0, 9.5, 1.0, f"{a:.2f}"))
        x += 4.5
    x = 5.0
    for web in (0.15, 0.20, 0.25, 0.30):  # two 0.28 x 0.7 mm openings (QFN pins) with this web between them
        for dx in (-(web + 0.28) / 2, (web + 0.28) / 2):
            shapes.append(Shape("APERTURES", roundrect(x + dx, 14.0, 0.28 - 2 * k, 0.7 - 2 * k, 0)))
        labels.append((x - 1.5, 17.5, 1.0, f"web {web:.2f}"))
        x += 8.0
    w, h = 38.0, 21.0
    shapes.append(Shape("SHEET", [(0.0, 0.0), (w, 0.0), (w, h), (0.0, h)]))
    labels.append((2.0, 20.0, 1.2, f"{NAME} kerf coupon, kerf={kerf} mm"))

    class Ident(Frame):
        def __init__(self):
            self.w, self.h, self.mirror = w, h, False

        def __call__(self, x, y):
            return x, y

    f = Ident()
    write_dxf(HERE / f"{NAME}-stencil-coupon.dxf", shapes, f, labels)
    write_svg(HERE / f"{NAME}-stencil-coupon.svg", shapes, f, labels)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--kerf", type=float, default=0.0, help="laser kerf (full width) in mm; apertures are inset by kerf/2")
    ap.add_argument("--thickness", type=float, default=0.125, help="stencil sheet thickness in mm (area-ratio report)")
    ap.add_argument("--board", type=Path, default=BOARD)
    args = ap.parse_args()

    board = pcbnew.LoadBoard(str(args.board))
    bb = board.GetBoardEdgesBoundingBox()
    bbox = (mm(bb.GetX()), mm(bb.GetY()), mm(bb.GetRight()), mm(bb.GetBottom()))
    geo = board_geometry(board)
    print(f"{args.board.name}: board {bbox[2] - bbox[0]:.2f} x {bbox[3] - bbox[1]:.2f} mm, "
          f"kerf {args.kerf} mm, sheet {args.thickness} mm")
    for side in ("top", "bottom"):
        report: list[str] = []
        shapes = collect(board, side, args.kerf, args.thickness, report)
        f = Frame(bbox, mirror=(side == "bottom"))
        sh = sheet(f)
        sh.points = [to_board(f, x, y) for x, y in sh.points]
        allshapes = shapes + geo + [sh]
        view = "TOP view" if side == "top" else "BOTTOM view (mirrored)"
        labels = [(5.0, 8.0, 3.5, f"{NAME} rev C  {side.upper()} paste  - {view}"),
                  (5.0, f.h - 5.0, 2.5, f"kerf {args.kerf} mm  - text readable = right way up on the {side} side")]
        base = HERE / f"{NAME}-stencil-{side}"
        write_dxf(base.with_suffix(".dxf"), allshapes, f, labels)
        write_svg(base.with_suffix(".svg"), allshapes, f, labels)
        preview = HERE / f".{NAME}-{side}-preview.svg"
        write_svg(preview, allshapes, f, labels, filled=True)
        subprocess.run(["rsvg-convert", "-d", "300", "-p", "300", "-o", str(base.with_suffix(".png")), str(preview)],
                       check=False)
        preview.unlink()
        n = len([s for s in shapes if s.layer == "APERTURES"])
        parts = len({s.ref for s in shapes})
        print(f"{side}: {n} apertures on {parts} parts, sheet {f.w:.1f} x {f.h:.1f} mm -> {base.name}.dxf/.svg/.png")
        print("\n".join(report))
    coupon(args.kerf)
    print(f"coupon -> {NAME}-stencil-coupon.dxf/.svg")


if __name__ == "__main__":
    main()
