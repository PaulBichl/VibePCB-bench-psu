# bench-psu v2: changes to make

The current revision is ordered as is; these are for the next one.

## Buck layout: inductors and input caps on the wrong side (U3, U11, U21)

All three LMR33630 bucks sit on the bottom side, where x is mirrored: the +x pin row is PGND / VIN / EN / PG,
the -x row SW / BOOT / VCC / FB. The layout puts the inductor on the +x (VIN) side, with its SW pad as the far
one, and the 10 uF input cap on the SW side.

| Buck | Chip | SW pin x | Inductor | Its SW pad x | SW pin to pad | SW track |
|---|---|---|---|---|---|---|
| U3 (5 V logic) | (6, 3) | 3.3 | L1 (13, 3) | 15.05 | 11.8 mm | 18.4 mm |
| U11 (CH1) | (-35.5, 18.5) | -38.2 | L11 (-23.5, 18.5) | -18.5 | 19.7 mm | 21.9 mm |
| U21 (CH2) | (-35.5, -4.5) | -38.2 | L21 (-23.5, -4.5) | -18.5 | 19.7 mm | 19.9 mm |

Effect: the switch node runs ~20 mm instead of ~2 mm, and the input loop (C9 -> VIN -> PGND -> C9) goes around
the chip. More EMI and SW ringing, noise into the encoder / op-amp tracks nearby. DRC cannot see it.

Fix: inductor on the -x side of each chip, SW pad facing the SW pin; input cap (C9 and the channels' 10 uF)
right at VIN / PGND on the +x side; BOOT cap stays at BOOT / SW. Mind the bottom-side mirroring (the USB cap
comment in `index.circuit.tsx` already says so). Check with VibePCB's `pcb place-check bench-psu`
(placement rules, issue PaulBichl/vibepcb#6), which flags these 13 regulator findings plus 12 decoupling ones.

## Mounting-hole keepouts in the TSX are redundant

VibePCB now passes `[keepout.*]` from `vibepcb.toml` to the router (PaulBichl/vibepcb#7). The TSX circle
keepouts at the mounting holes (`index.circuit.tsx` around lines 472-473) were a workaround; they also forbid
pour on F.Cu there. Remove them.

## LED silkscreen marks the anode

tscircuit's built-in LED footprint (KT-0603 LEDs) draws its closed bracket on pad 1, the anode; the usual
convention marks the cathode. The assembly drawing (`fab/bench-psu-assembly.pdf`) marks the cathode correctly;
for v2 fix the silkscreen (VibePCB fix or a footprint with the cathode mark) so the board itself is not misleading.
