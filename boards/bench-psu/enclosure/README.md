# bench-psu enclosure (rev C board)

A flat 3D-printed box, 107 x 66.8 mm, 28.9 mm tall with feet (33.3 mm with the socket OLED variant). The board
lies face up with its top side as the front panel. The housing has two shells: a **base** (a tray under the board)
and a **bezel** (the plate over it). Four screws join them. The board is screwed to the base separately.

![assembled](enclosure-assembled.png)
![exploded](enclosure-exploded.png)

| Front (terminal, vents) | Back (USB-C) |
|---|---|
| ![front](enclosure-front.png) | ![back](enclosure-back.png) |

## Files

| File | What | Print orientation |
|------|------|-------------------|
| `bench-psu-base.stl` | base: floor + walls with vent slots, 4 PCB standoffs, 4 lid columns, USB-C opening, BOOT / RST poke holes | floor down |
| `bench-psu-bezel-soldered.stl` | bezel for an OLED module soldered straight onto J3 (default) | top face down (as exported) |
| `bench-psu-bezel-socket.stl` | bezel for an OLED module plugged onto J3 with a female header (4.4 mm higher, pocket for the glass) | top face down |
| `bench-psu-button-cap-<variant>.stl` | ON/OFF button cap, **print 2**, same variant as the bezel | flange down |
| `bench-psu-enclosure-<variant>.step` | all parts assembled, for CAD | - |
| `enclosure.py` | the parametric model (build123d) | - |
| `fit_check.py` | checks the housing for collisions with the assembled board's STEP | - |

None of the parts need supports. The vent and wall slots are vertical with round ends, the USB-C opening bridges
8.5 mm, and the bezel's light tubes and columns grow up from the plate.

**Material: PETG or ASA/ABS, not PLA.** Each converter dissipates 2-2.5 W at 3 A. The air inside reaches 45 C or more,
and the board is warmer still where it touches the standoffs. PLA starts creeping at about 55 C. Suggested settings:
0.2 mm layers, 3 perimeters, 20 % infill. The labels on the bezel are engraved 0.6 mm into the face that prints on
the bed. Keep elephant-foot compensation on, or the small text fills in.

## Hardware

| Qty | Part | Where |
|----:|------|-------|
| 8 | M3 heat-set insert, M3 x 5.7 (hole 4.0 mm; change `INSERT_D` if yours differ) | 4 PCB standoffs, 4 lid columns |
| 4 | M3 x 6 button head, ISO 7380 (head 1.65 mm) | PCB -> standoffs |
| 4 | M3 x 10 button head, ISO 7380 (**M3 x 14** with the socket bezel) | bezel -> base, counterbored |
| 2 | knob for a 6 mm D shaft (13.8 mm of shaft above the bezel; 9.4 mm with the socket bezel) | encoders |
| 4 | optional: rubber feet (stick-on, up to 10 mm) | under the printed feet |

## Assembly

1. Press the 8 inserts into the base with a soldering iron.
2. Screw the board onto the standoffs (M3 x 6 button heads). **The OLED module overhangs the back-left screw.** Its
   edge sits about 0.2 mm inside that hole's centre. If the module is soldered straight onto J3, it ends 2.5 mm above
   the board and the button head needs 1.65 mm. You can't get a driver to that screw once the module is on, so screw
   the board down first and solder the module after. A pan head (2.4 mm) also fits, but with only 0.1 mm to spare.
3. Put the two button caps on the switch stems (a square pocket centres each cap on the B3F's stem).
4. Lower the bezel over them. Its flange holds each cap captive, and each cap can lift 0.8 mm. Fit the 4 M3 x 10
   screws.
5. Fit the knobs. Leave about 1 mm under each knob, because the encoder's push switch (V / I) needs travel and the
   M7 bushing sticks out 0.8 mm above the bezel.

## What the housing does for the board

- **Ventilation (passive, chimney):** there are 14 floor slots under the two LMR33630 + inductor + shunt blocks
  (x -42..-4) and under the 5 V buck. Feet lift the floor 3.5 mm, so cool air gets in from below. Warm air collects
  under the board and leaves through vertical slots in all four walls, which sit just under the PCB. Some of it also
  rises past the board ends, which have 6 mm gaps, and out through the two grilles in the bezel. There are 11 mm of
  air under the board; C6, the tallest part on the bottom (7.8 mm), leaves 3.2 mm to the floor. Bring-up step 4.5 (3 A for 10 minutes, NTC and
  thermocouple below ~85 C) is the test that shows whether this is enough. Run it in this enclosure.
- **Output terminal:** open to the top (screwdriver) and to the front (wires leave forward above the base wall).
  Labelled `1+ 1- 2+ 2-` on the bezel.
- **Buttons:** printed caps that stand 2.5 mm proud. **Encoders:** the bushing passes through a 7.8 mm hole.
- **LEDs:** a light tube per LED (3 mm hole, 5 mm tube ending 1.6 mm above the board), so ON and CC don't bleed
  into each other. Labelled `ON` / `CC`.
- **USB-C:** a 13.5 x 8 mm opening in the back wall, centred on J1. Most cable overmolds fit. The receptacle's mouth
  is 3 mm inside the outer face of the wall.
- **BOOT / RST:** 3 mm holes in the floor under SW1 / SW2, labelled `B` / `R` underneath. You can flash with a paper
  clip (11 mm reach) without opening the case.
- **ESP32 antenna:** it sticks 2.3 mm past the +x board edge into the 6 mm gap at that end. Only plastic surrounds
  it: keep metal (tape, shielding) off the +x end.

## Not verified / check on your parts

- **OLED window position:** 0.96" modules vary (26-28 mm boards). The window is 25 x 14 mm, centred 10.5 mm in
  front of J3's pin row (`OLED_WIN`). It is sized for the standard 21.7 x 10.9 mm active area with ~1.5 mm margin.
  Before printing, measure your module from the pin row to the centre of the active area and adjust `OLED_WIN` if it
  is off by more than ~1 mm. The model of the module used by the fit check is approximate.
- **Soldered variant:** the display sits about 5 mm below the top surface of the bezel. The window has a 45 deg
  chamfer for viewing angle. If you want the display flush, use the socket variant (female header on the module).
- **Inserts:** hole sizes vary by brand (`INSERT_D`, `INSERT_DEPTH`).

## Regenerate / modify

```
cd boards/bench-psu/enclosure
uv run --no-project --with build123d python enclosure.py soldered   # or: socket
```

Every dimension is a named constant at the top of `enclosure.py`, in board coordinates: origin at the board centre,
Z = 0 on the top copper, y+ toward the USB-C edge. The part positions and heights come from the KiCad board and the
parts' STEP models.

**Fit check.** `fit_check.py` intersects every housing part with every part of the assembled board. Both variants
currently pass with no overlaps. The tscircuit model CDN does not have the small generic passives, so those were
checked against their pads instead: the closest is NTC TH11, 0.23 mm from a standoff. To re-run it, export the
board STEP with the part models:

```
# copy boards/bench-psu/hardware/kicad somewhere, download every stepUrl in boards/bench-psu/imports/*.tsx into
# <copy>/3dmodels/tscircuit_builtin.3dshapes/, then:
kicad-cli pcb export step --subst-models -o bench-psu.step <copy>/bench-psu.kicad_pcb
uv run --no-project --with build123d python fit_check.py bench-psu.step soldered
```
