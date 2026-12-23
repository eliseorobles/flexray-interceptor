#!/usr/bin/env python3
"""Generate the PCB of board v1.2 from circuit.py (placement, outline, rules, nets).

Step 1 (this script): footprints from the KiCad 9 libraries, nets from circuit.py, fixed
positions for connectors, Pico and holes, shelf-packed groups for everything else.
Routing is done afterwards by route.py (Freerouting). Output: hardware/v1.2.kicad_pcb.
"""
import math
import os
import pathlib
import sys

import pcbnew

import circuit

HW = pathlib.Path(__file__).resolve().parent.parent / "hardware"
OUT = HW / "v1.2.kicad_pcb"
FPDIR = os.environ.get("KICAD9_FOOTPRINT_DIR", "/usr/share/kicad/footprints")
W, H = 100.0, 100.0
GAP = 0.5  # mm between courtyards when packing

# Fixed parts: ref -> (x, y, rotation). Coordinates of the footprint origin, mm, board top-left = (0, 0).
# Micro-Fit horizontal footprints mate towards -y; rotated 90 they face the left board edge.
# J5 offset. 0.425 mm would put the footprint's "PCB Edge" mark on the board edge, but then the shell pads S1
# break the copper-to-edge clearance: kept at 0. The copper tied to J5
# moves with it if this ever changes.
J5DY = 0.0
FIXED = {
    "J1": (9.5, 16.0, 90), "J3": (9.5, 37.0, 90), "J2": (9.5, 60.0, 90), "J6": (9.5, 82.0, 90),
    "U2": (78.6, 4.5, 0),          # Pico, USB end at the top edge
    "C13": (92.5, 14.7, 0),        # 3V3 bulk under the socketed Pico, next to its 3V3 pin 36
    # comma port at the bottom edge, near the power input, see J5DY
    "J5": (60.0, 95.7 + J5DY, 0),
    "F3": (52.5, 94.5, 90),        # comma fuse right next to J5
    "H1": (4.0, 4.0, 0), "H2": (70.0, 4.0, 0), "H3": (4.0, 96.0, 0), "H4": (96.0, 96.0, 0),
    # inputs: fuse and TVS right at their connector, then the OR diode (no long unfused copper)
    # TVS on the ground side of the fuse, its GND pad straight across from the connector's GND pin
    "F1": (16.2, 57.0, 0), "D1": (16.2, 60.6, 180), "D2": (28.4, 57.0, 180), "R1": (16.2, 54.5, 180),
    "F2": (16.2, 79.0, 0), "D3": (16.2, 82.6, 180), "D4": (19.5, 88.4, 180), "R2": (16.2, 76.5, 180),
    # Buck, arranged like figure 8-9 of the LMR51635 datasheet (SLUSF64B), turned 90 degrees: VIN and GND
    # face the input capacitors on the right (C8 nearest), SW faces the inductor above, the output capacitors stand
    # beside it with their ground pads against those of the input capacitors, FB and its divider lie bottom left.
    "U1": (33.0, 77.6, 90), "C8": (35.55, 77.6, 90), "C7": (37.55, 77.6, 90), "C6": (39.97, 77.6, 90),
    "C9": (30.45, 76.4, 90), "L1": (33.0, 71.3, 90),
    "C11": (37.55, 72.85, 270), "C12": (39.97, 72.85, 270), "C14": (42.3, 72.85, 270),
    "C15": (28.5, 71.0, 270), "C16": (37.55, 68.1, 90),
    "R5": (29.6, 78.95, 180), "R4": (29.6, 80.55, 0),
    "C1": (30.4, 91.0, 270), "LED3": (48.7, 60.0, 0), "R6": (48.7, 61.8, 0),
    # decoupling and filter capacitors right at the pin they serve
    "C32": (48.95, 69.26, 180), "D22": (48.05, 67.0, 180), "R33": (48.6, 64.5, 0),  # LM2901 supply, U8 pin 3
    "C35": (48.95, 71.80, 180), "C36": (48.95, 74.34, 180),      # sense inputs U8 pins 5 and 7
    "C37": (59.55, 70.53, 0), "C38": (59.55, 73.07, 0),          # sense inputs U8 pins 11 and 9
    "C30": (48.9, 51.7, 180),                                    # watchdog timing, U7 pin 2
    "TP11": (44.9, 63.4, 0),       # 5 V test point at the buck output, away from the 3V3 one
    # enable filter at U1 pin 2; over-voltage comparator below the buck, outside its hot loop
    "C40": (30.3, 82.35, 180), "U14": (44.5, 86.7, 0), "C41": (48.9, 85.38, 270), "C44": (50.0, 85.38, 270), "C45": (43.25, 90.55, 270), "C42": (39.25, 86.07, 180),
    "R90": (50.0, 87.2, 180), "R91": (50.0, 88.9, 0), "R92": (54.3, 87.2, 180),
    "D27": (54.3, 85.0, 0), "D28": (53.85, 89.6, 0),           # its supply
    "R94": (63.7, 49.2, 0),        # HWOK pull-down at U11 pin 2
    "R95": (72.36, 53.5, 180), "R100": (70.41, 52.5, 90), "C34": (72.005, 50.62, 0), "R96": (72.3, 55.2, 180), "R97": (72.3, 56.9, 180),  # requests, right of U11
    "R93": (39.0, 88.2, 180), "D26": (39.0, 90.6, 0), "R89": (39.0, 92.55, 0), "R88": (39.0, 94.15, 180),
    "D23": (47.45, 92.6, 180),      # comma surge clamp right behind F3
    "TP20": (54.5, 9.0, 0), "TP21": (54.25, 30.25, 0),  # ground for the scope, beside the bus test points
    "FID1": (8.0, 45.5, 0), "FID2": (45.0, 5.25, 0), "FID3": (90.0, 92.0, 0),
    "JP2": (95.5, 67.0, 0),        # LISTEN header at the board edge, easy to reach
    # CAN link to the comma (draft 6), where the UART header was; the jumpers stand beside J5
    "U15": (91.5, 75.2, 270), "C62": (91.4, 70.3, 0), "C63": (87.3, 75.9, 180), "C64": (91.9, 66.4, 0),
    "R101": (95.72, 72.5, 0), "R102": (95.6, 79.3, 270), "JP3": (68.6, 88.4, 180), "JP4": (68.6, 91.2, 180),
}

# Transceivers: supply capacitors at their pins. VCC is pin 14 (top right), VIO pin 1 (top left).
for _u, _x, _y, _c, _r in (("U3", 51.9, 13.3, 50, "R20"), ("U4", 66.73, 13.3, 53, "R21"),
                           ("U5", 51.9, 34.3, 56, "R22"), ("U6", 66.73, 34.3, 59, "R23")):
    FIXED.update({_u: (_x, _y, 0), f"C{_c}": (_x + 5.9, _y - 1.95, 0), f"C{_c + 1}": (_x + 5.9, _y - 3.65, 0),
                  f"C{_c + 2}": (_x - 5.45, _y - 2.55, 180), _r: (_x - 2.0, _y + 4.1, 0)})

# Hand-routed copper, locked, exported to the router as fixed wiring.
# (net, width mm, [(ref, pad) or (x, y), ...]) on F.Cu, or a fourth item "B" for B.Cu, "I" for In2.Cu.
PREROUTE = [
    # SW copper: a polygon (BUCK_ZONES) covers it after routing; these tracks hold the place for the router
    ("BUCK_SW", 0.6, [("U1", "5"), ("L1", "1")]),
    ("BUCK_SW", 0.4, [("C9", "2"), (31.4, 74.4), ("L1", "1")]),
    ("BUCK_BOOT", 0.4, [("U1", "6"), ("C9", "1")]),
    # input: trunk from the OR diode D2 down the left side to C1, from there to the input capacitors and VIN
    ("12V_SYS", 1.5, [("D2", "1"), (31.8, 61.6), (24.8, 65.6), (24.8, 81.0), (27.2, 83.4), (27.2, 86.8), ("C1", "1")]),
    ("12V_SYS", 1.5, [("C1", "1"), (34.5, 82.2), ("C7", "1"), ("C6", "1")]),
    ("12V_SYS", 0.6, [("C7", "1"), ("C8", "1"), ("U1", "3")]),
    # enable: out of the buck area on the bottom layer, under the input feed, to the over-voltage comparator
    ("BUCK_EN", 0.2, [("U1", "2"), (33.0, 80.6), (32.3, 81.3), (32.3, 81.7)]),
    ("BUCK_EN", 0.2, [("C40", "1"), (31.65, 82.35), (32.3, 81.7)]),
    ("BUCK_EN", 0.2, [(32.3, 81.7), (32.3, 84.4), (32.5, 84.6), (36.9, 84.6)], "B"),
    # over the top of U14 and between its pad rows to pin 7; RAIL_OK leaves pin 1 through a via
    ("BUCK_EN", 0.2, [(36.9, 84.6), (37.6, 83.9), (43.6, 83.9), (44.4, 84.7), (44.4, 85.6), (44.87, 86.07), ("U14", "7")]),
    ("RAIL_OK", 0.2, [("U14", "1"), (40.2, 84.8)]),
    ("SNS_OV", 0.2, [("U14", "2"), (43.3, 86.1), (44.5, 87.34), ("U14", "6")]),
    ("OV_REF", 0.2, [("U14", "3"), (43.3, 87.36), (44.5, 88.6), ("U14", "5")]),
    ("HWOK", 0.2, [("U11", "1"), (62.88, 50.81), ("R94", "1")]),
    ("BUCK_EN", 0.2, [(36.9, 84.6), (36.5, 85.0), (36.5, 92.475), ("R88", "2")]),
    ("BUCK_EN", 0.2, [(36.5, 90.6), ("D26", "1")]), ("BUCK_EN", 0.2, [(36.5, 92.475), (36.575, 92.55), ("R89", "1")]),
    ("OV_HOLD", 0.2, [("R93", "2"), ("D26", "2")]), ("OV_REF", 0.2, [("R93", "1"), ("U14", "3")]),
    ("SNS_OV", 0.2, [("U14", "6"), ("R90", "2"), ("R91", "1")]),
    # 12 V to the comma fuse on the top layer all the way, no vias; R88 taps it
    ("12V_SYS", 1.5, [("C1", "1"), (31.0, 88.6), (33.0, 90.6), (36.2, 96.6), (51.4, 96.6), ("F3", "1")]),
    ("12V_SYS", 0.4, [("R88", "1"), (39.825, 96.6)]),
    ("SNS_OV", 0.2, [("U14", "2"), ("C42", "1")]),
    ("OV_VCC", 0.3, [("U14", "8"), (48.27, 84.87), ("C41", "1"), (49.3, 84.2), (51.9, 84.2), ("D27", "1")]),
    ("OV_VCC", 0.2, [(49.95, 87.58), (49.95, 86.6), (49.78, 86.43), (48.44, 86.43), (48.27, 86.26), (48.27, 84.87)]),
    ("OV_MID", 0.2, [("C41", "2"), ("C44", "1")]),  # no bridge between neighbouring pads shorts both,
    ("12V_SYS", 1.5, [("D4", "1"), (24.8, 87.6), (27.2, 86.8)]),
    # inputs: connector - fuse - TVS - OR diode, and the TVS ground straight to the ground pin
    ("VIN_A_RAW", 1.5, [("J2", "2"), ("F1", "1")]), ("VIN_B_RAW", 1.5, [("J6", "2"), ("F2", "1")]),
    ("GND", 1.5, [("J2", "1"), ("D1", "2")]), ("GND", 1.5, [("J6", "1"), ("D3", "2")]),
    ("VIN_A", 1.2, [("F1", "2"), ("D1", "1")]), ("VIN_A", 1.2, [("F1", "2"), ("D2", "2")]),
    ("VIN_A", 0.8, [("F1", "2"), ("R1", "1")]), ("VIN_B", 0.8, [("F2", "2"), ("R2", "1")]),
    ("VIN_B", 1.2, [("F2", "2"), ("D3", "1"), ("D4", "2")]),
    # output: L1 to the output capacitors on both sides, then out of the buck area to the right
    ("5V", 1.5, [("C15", "1"), ("L1", "2"), (36.0, 70.0), ("C11", "1"), ("C12", "1"), ("C14", "1"), (44.4, 70.6), (44.9, 69.0),
                 ("TP11", "1")]),
    ("5V", 1.0, [("C16", "1"), ("C11", "1")]),
    # top-side ground: GND pin - input capacitors - output capacitors in one piece
    ("GND", 0.6, [("U1", "4"), ("C8", "2"), ("C7", "2")]),
    ("GND", 1.5, [("C7", "2"), ("C6", "2")]), ("GND", 1.5, [("C11", "2"), ("C12", "2"), ("C14", "2")]),
    ("GND", 1.5, [("C7", "2"), ("C11", "2")]), ("GND", 1.5, [("C6", "2"), ("C12", "2")]),
    # U7 between its pins and C30: timing capacitor straight across, pin 3 (SET0) out through a via (the router
    # leaves pin 3 open otherwise)
    ("WD_CWD", 0.2, [("U7", "2"), ("C30", "1")]),
    ("3V3", 0.2, [("U7", "3"), (50.65, 52.2), (50.2, 52.75)]),
    ("CMP_VCC", 0.4, [("U8", "3"), ("C32", "1"), ("D22", "1"), ("R33", "2")]),
    ("BUCK_FB", 0.25, [("U1", "1"), ("R5", "1"), ("R4", "2")]),
    # output voltage sense: from output capacitor C15, on the bottom layer (In1 ground shields it), away from SW
    ("5V", 0.3, [("C15", "1"), (26.9, 69.52)]),
    ("5V", 0.3, [(26.9, 69.52), (26.9, 80.55)], "B"),
    ("5V", 0.3, [(26.9, 80.55), ("R4", "1")]),
    # comma supply: VBUS on A4 and A9 only (B4/B9 open, see circuit.py); A4 fed through two vias above the
    # unused A5-A7 pads from a 1.2 mm bus on B.Cu to F3 (0.25 mm and one via
    # would be too little). A9 is left to the router. The area below the pads is the connector's own keepout.
    ("COMMA_12V", 0.3, [("J5", "A4"), (58.5, 91.75 + J5DY), (59.5, 91.2 + J5DY)]),
    # SBU2 (ignition to the comma) leaves the B row through the 0.6 mm channel between the pad rows,
    # past A1 and up between A1 and the shell tab (the router does not find this path)
    ("SBU2", 0.2, [("J5", "B8"), (59.25, 93.135 + J5DY), (56.54, 93.135 + J5DY), (56.54, 89.4)]),
    ("COMMA_12V", 0.5, [(59.5, 91.2 + J5DY), (60.3, 91.2 + J5DY)]),
    ("COMMA_12V", 1.0, [("F3", "2"), (52.5, 91.6), (53.5, 91.6)]), ("COMMA_12V", 1.0, [("D23", "1"), ("F3", "2")]),
    ("COMMA_12V", 1.2, [(53.5, 91.6), (52.5, 91.6), (52.5, 90.6), (60.3, 90.6), (60.3, 91.2 + J5DY)], "B"),
]
OTHER_VIAS = [("3V3", 50.2, 52.75, 0.6, 0.3), ("BUCK_EN", 32.3, 81.7, 0.6, 0.3), ("BUCK_EN", 36.9, 84.6, 0.6, 0.3), ("RAIL_OK", 40.2, 84.8, 0.6, 0.3),
              ("5V", 26.9, 69.52, 0.6, 0.3), ("5V", 26.9, 80.55, 0.6, 0.3),
              ("COMMA_12V", 52.5, 91.6, 0.8, 0.4), ("COMMA_12V", 53.5, 91.6, 0.8, 0.4),
              ("COMMA_12V", 59.5, 91.2 + J5DY, 0.7, 0.35), ("COMMA_12V", 60.3, 91.2 + J5DY, 0.7, 0.35)]
# Areas the autorouter must not use (written into the DSN by route.py; KiCad DRC does not see them).
BUCK = (25.7, 65.2, 43.6, 84.2)
ROUTER_KEEPOUTS = [("F.Cu", BUCK), ("In2.Cu", BUCK), ("B.Cu", BUCK)]
# KiCad rule areas (no tracks on In2 and B.Cu), which Freerouting obeys, unlike DSN keepouts on those layers
#. The boxes leave a strip on the left for the 5 V sense line and a slot at the bottom for
# BUCK_EN; pours and ground vias are allowed.
RULE_AREAS = [(27.3, 65.2, 43.6, 81.1), (25.7, 65.2, 27.3, 69.0), (25.7, 81.1, 31.7, 84.2), (32.9, 81.1, 43.6, 84.2)]
# No tracks on In2 above the MOD pairs (B.Cu), so that their ground reference stays whole. The relay's own
# crossings lie left of these boxes; everything else goes round the right end.
PAIR_AREAS = [(38.2, y0 + dy, 58.4, y1 + dy) for dy in (0.0, 21.0) for y0, y1 in ((7.2, 10.0),)]
# Only while routing (route.py removes it): nobody may join the 5 V sense line of R4 along the way or at R4's own pad,
# otherwise load current runs through it (the router tries both).
SENSE_GUARD = [(25.6, 69.0, 27.3, 81.1), (27.3, 79.9, 29.3, 81.2)]
# Copper areas on F.Cu, added by route.py after routing: (net, polygon).
BUCK_ZONES = [
    ("BUCK_SW", [(30.2, 72.2), (35.7, 72.2), (35.7, 74.9), (33.4, 74.95), (33.35, 76.6), (32.65, 76.6), (32.6, 75.2),
                 (31.1, 75.2), (31.1, 76.1), (29.95, 76.1), (29.95, 74.9), (30.2, 74.8)]),
    ("5V", [(27.5, 68.1), (36.6, 68.1), (36.6, 68.9), (45.3, 68.9), (45.3, 72.3), (36.6, 72.3), (36.6, 70.75), (27.5, 70.75)]),
    ("12V_SYS", [(33.5, 78.1), (34.6, 78.1), (34.8, 77.9), (41.0, 77.9), (41.0, 80.6), (38.5, 82.6), (33.4, 84.6),
                 (31.7, 89.0), (25.6, 90.0), (23.0, 90.0), (23.0, 83.6), (24.0, 81.0), (25.6, 81.0), (29.0, 84.3),
                 (31.9, 83.5), (33.3, 82.3), (33.5, 80.0)]),
]
# Ground vias where the hot loop meets the plane, tied to the top-side ground copper by GND_VIA_TRACKS.
GND_VIA_TRACKS = [(("U1", "4"), (35.1, 75.5)), (("C8", "2"), (36.0, 75.5)),
                  (("C7", "2"), (38.76, 75.2)), (("C6", "2"), (41.2, 75.2)), (("C6", "2"), (41.6, 76.2)),
                  (("C14", "2"), (43.0, 75.7)), (("C15", "2"), (28.5, 73.9)), (("C15", "2"), (27.65, 73.9)),
                  (("C16", "2"), (36.2, 66.5)), (("C16", "2"), (38.9, 66.5)),
                  (("C40", "2"), (28.5, 82.1)), (("C42", "2"), (38.475, 87.1)), (("D23", "2"), (43.3, 92.0)), (("D23", "2"), (43.3, 93.2)),
                  # TVS ground also straight into the plane
                  (("D1", "2"), (13.2, 62.6)), (("D1", "2"), (14.1, 62.6)), (("D1", "2"), (15.0, 62.6)),
                  (("D3", "2"), (13.2, 84.6)), (("D3", "2"), (14.1, 84.6)), (("D3", "2"), (15.0, 84.6))]


def pair(centre, pitch=0.55):
    """The two lines of a differential pair along a centre line: (left, right) of the travel direction."""
    out = []
    for side in (1, -1):
        d, pts = side * pitch / 2, []
        for i, (x, y) in enumerate(centre):
            dirs = []
            for (ax, ay), (bx, by) in ([(centre[i - 1], (x, y))] if i else []) + (
                    [((x, y), centre[i + 1])] if i + 1 < len(centre) else []):
                n = math.hypot(bx - ax, by - ay)
                dirs.append(((bx - ax) / n, (by - ay) / n))
            nx, ny = sum(u[1] for u in dirs), -sum(u[0] for u in dirs)  # y points down: left of (dx, dy) is (dy, -dx)
            k = d / (nx * dirs[0][1] - ny * dirs[0][0])
            pts.append((round(x + nx * k, 4), round(y + ny * k, 4)))
        out.append(pts)
    return out


def link(n, dyc, dyr):
    """Placement and copper of one FlexRay link. dyc: offset of the connector, dyr: of the relay side.

    Each pair runs unbroken from its ESD diode to its transceiver, straight through under the relay: CAR on F.Cu,
    MOD on B.Cu. The relay contacts are short taps on it. The relay is turned so that P contacts are on top, M
    contacts below, the coil to the right. The coil diodes and the switch sit at the coil pins.
    """
    j, k, car_u, mod_u = (("J1", "K1", "U3", "U4"), ("J3", "K2", "U5", "U6"))[n - 1]
    jp = {"MM": "1", "MP": "2", "CM": "3", "CP": "4"} if n == 1 else {"MM": "2", "MP": "3", "CM": "5", "CP": "6"}
    dcar, dmod = ("D7", "D8") if n == 1 else ("D9", "D10")
    q, rs, rpd, dc, dz, rt1, rt2 = (("Q1", "R72", "R73", "D15", "D16", "R70", "R71"),
                                    ("Q2", "R76", "R77", "D17", "D18", "R74", "R75"))[n - 1]
    qh, rg, uh, ch, ds, rh = ("Q4", "R78", "U12", "C39", "D24", "R98") if n == 1 else ("Q5", "R79", "U13", "C43", "D25", "R99")
    tp = 30 if n == 1 else 34
    CP, CM, MP, MM = f"CAR{n}_P", f"CAR{n}_M", f"MOD{n}_P", f"MOD{n}_M"
    T1, T2, COIL, CLAMP, G = f"K{n}_T1", f"K{n}_T2", f"K{n}_COIL", f"K{n}_CLAMP", f"Q{n}_G"
    HI, GH = f"K{n}_HI", f"{qh}_G"

    def c(x, y):
        return x, round(y + dyc, 4)

    def r(x, y):
        return x, round(y + dyr, 4)

    for ref, (x, y), rot in (
            (dmod, c(15.9, 10.95), 0), (dcar, c(15.9, 14.5), 0), (k, r(28.0, 8.6), 270),
            (rt1, r(26.9, 15.0), 0), (rt2, r(26.9, 2.7), 0), (dc, r(36.1, 12.1), 180), (dz, r(36.1, 14.65), 180),
            (q, r(31.8, 15.3), 90), (rpd, r(28.5, 17.0), 180), (rs, r(28.5, 18.7), 0),
            (qh, r(36.9, 5.1), 180), (rg, r(40.3, 3.9), 90), (ds, r(37.0, 2.2), 180), (uh, r(41.5, 18.0), 180),
            (ch, r(40.9, 20.6), 0), (rh, r(45.6, 18.0), 0),
            (f"TP{tp}", r(40.5, 7.3), 0), (f"TP{tp + 1}", r(40.5, 9.9), 0),
            (f"TP{tp + 2}", r(61.2, 6.1), 0), (f"TP{tp + 3}", r(61.2, 8.7), 0)):
        FIXED[ref] = (x, y, rot)

    P = PREROUTE.append
    # connector to ESD diode; MOD_M passes between the two pin columns
    P((CP, 0.3, [(j, jp["CP"]), c(13.05, 13.55), (dcar, "1")]))
    P((CM, 0.3, [(j, jp["CM"]), c(13.05, 15.45), (dcar, "2")]))
    P((MP, 0.3, [(j, jp["MP"]), c(9.5, 12.0), c(11.5, 10.0), (dmod, "1")]))
    P((MM, 0.3, [(j, jp["MM"]), c(11.0, 14.5), c(11.0, 12.9), c(12.05, 11.85), (dmod, "2")]))
    # CAR pair on F.Cu: past the diode's ground pad, under the relay, over the top end of the transceiver
    y0, y1 = c(0, 14.5)[1], r(0, 8.6)[1]
    left, right = pair([(19.1, y0), (19.4, y0), (round(19.4 + y0 - y1, 4), y1), r(49.71, 8.6), r(53.0, 11.89)])
    P((CP, 0.3, [(dcar, "1"), c(18.35, 13.55), *left, r(53.5, 12.0), (car_u, "13")]))
    P((CM, 0.3, [(dcar, "2"), c(18.35, 15.45), *right, r(53.37, 12.65), (car_u, "12")]))
    # MOD pair: to B.Cu behind the diode, under the relay and the CAR transceiver, up again before its own
    P((MP, 0.3, [(dmod, "1"), c(18.35, 10.0), c(18.85, 10.5), c(19.5, 10.5)]))
    P((MM, 0.3, [(dmod, "2"), c(18.35, 11.9), c(18.85, 11.4), c(19.5, 11.4)]))
    y0 = c(0, 10.95)[1]
    x1 = round(20.3 + abs(y1 - y0), 4)
    left, right = pair([(20.0, y0), (20.3, y0), (x1, y1), r(55.0, 8.6), r(56.2, 7.4), r(58.5, 7.4)])
    P((MP, 0.3, [c(19.5, 10.5), *left, r(59.2, 6.95)], "B"))
    P((MM, 0.3, [c(19.5, 11.4), *right, r(59.2, 7.85)], "B"))
    left, right = pair([r(59.9, 7.4), r(63.34, 7.4), r(67.83, 11.89)])
    P((MP, 0.3, [r(59.2, 6.95), *left, r(68.33, 12.0), (mod_u, "13")]))
    P((MM, 0.3, [r(59.2, 7.85), *right, r(68.2, 12.65), (mod_u, "12")]))
    for net, x, y in ((MP, *c(19.5, 10.5)), (MM, *c(19.5, 11.4)), (MP, *r(59.2, 6.95)), (MM, *r(59.2, 7.85)),
                      (MP, *r(28.6, 7.0)), (MM, *r(26.4, 10.2)),
                      (T1, *r(22.9, 5.1)), (T1, *r(24.9, 15.0)), (T2, *r(24.2, 13.9)), (T2, *r(24.9, 2.7)),
                      (HI, *r(31.8, 7.0)), (HI, *r(34.45, 16.2)),
                      (GH, *r(37.84, 7.15)), (GH, *r(38.9, 16.9)), ("COIL_OR", *r(37.0, 2.2))):
        OTHER_VIAS.append((net, x, y, 0.6, 0.3))
    # taps to the relay contacts
    P((CP, 0.3, [r(26.4, 8.325), (k, "3")]))
    P((CM, 0.3, [r(28.6, 8.875), (k, "7")]))
    P((MP, 0.3, [r(28.6, 8.325), r(28.6, 7.0)], "B"))
    P((MP, 0.3, [r(28.6, 7.0), (k, "2")]))
    P((MM, 0.3, [r(26.4, 8.875), r(26.4, 10.2)], "B"))
    P((MM, 0.3, [r(26.4, 10.2), (k, "6")]))
    # terminations: right outside the contact rows, crossing the pairs on In2
    P((T1, 0.3, [(k, "4"), r(22.9, 5.1)]))
    P((T1, 0.3, [r(22.9, 5.1), r(22.9, 14.6), r(23.3, 15.0), r(24.9, 15.0)], "I"))
    P((T1, 0.3, [r(24.9, 15.0), (rt1, "1")]))
    P((CM, 0.3, [(k, "7"), r(28.6, 14.12), (rt1, "2")]))
    P((T2, 0.3, [(k, "5"), r(24.2, 13.9)]))
    P((T2, 0.3, [r(24.2, 13.9), r(24.2, 3.4), r(24.9, 2.7)], "I"))
    P((T2, 0.3, [r(24.9, 2.7), (rt2, "1")]))
    P((MP, 0.3, [(k, "2"), r(28.6, 3.58), (rt2, "2")]))
    # test points on the pair
    for t, net, y in ((tp, CP, 8.325), (tp + 1, CM, 8.875)):
        P((net, 0.3, [r(40.5, y), (f"TP{t}", "1")]))
    for t, net, y in ((tp + 2, MP, 7.125), (tp + 3, MM, 7.675)):
        P((net, 0.3, [r(61.2, y), (f"TP{t}", "1")]))
    # coil: diode, zener and lower switch at pin 8, upper switch at pin 1; pin 1 also crosses under the pairs on In2
    P((COIL, 0.4, [(k, "8"), (dc, "2")]))
    P((COIL, 0.4, [(k, "8"), (q, "3")]))
    P((CLAMP, 0.4, [(dc, "1"), (dz, "1")]))
    P((HI, 0.4, [(k, "1"), r(31.8, 7.0)]))
    P((HI, 0.4, [r(31.8, 7.0), r(33.4, 8.6), r(33.4, 15.15), r(34.45, 16.2)], "I"))
    P((HI, 0.4, [r(34.45, 16.2), (dz, "2")]))
    P((HI, 0.4, [(k, "1"), (qh, "3")]))
    P((HI, 0.3, [(qh, "3"), r(35.35, 4.4), (ds, "2")]))
    P(("5V", 0.4, [(qh, "2"), r(38.9, 3.45), r(39.9, 3.075), (rg, "2")]))
    # the gate chip sits below the pairs: only its output and the read-back cross them, side by side on In2
    P((GH, 0.2, [(qh, "1"), r(37.84, 7.15)]))
    P((GH, 0.2, [r(37.84, 7.15), r(37.84, 7.4), r(37.4, 7.84), r(37.4, 15.4), r(38.9, 16.9)], "I"))
    P((GH, 0.2, [r(38.9, 16.9), (uh, "4")]))
    P(("HWOK", 0.2, [(uh, "2"), (rh, "1")]))
    P(("COIL_OR", 0.2, [(ds, "1"), r(37.0, 2.2)]))
    P(("COIL_OR", 0.2, [r(37.0, 2.2), r(37.0, 23.2 if n == 1 else 17.5)], "I"))
    P((GH, 0.2, [(rg, "1"), r(39.3, 4.725), (qh, "1")]))
    P(("3V3", 0.3, [(uh, "5"), (ch, "1")]))
    P((G, 0.2, [(q, "1"), (rpd, "1"), (rs, "2")]))
    GND_VIA_TRACKS.append(((q, "2"), r(32.75, 17.9)))
    GND_VIA_TRACKS.extend([((dcar, "3"), c(18.15, 14.5)), ((dmod, "3"), c(18.15, 10.95))])


link(1, 0.0, 0.0)
link(2, 18.0, 21.0)
GND_VIA_TRACKS += [(("D22", "2"), (47.95, 67.0))]
# CAN to the comma port as two pairs on In2, around the buck area
_kl, _kh = pair([(11.0, 55.075), (11.5, 55.075), (20.975, 64.55), (45.19, 64.55), (46.1, 65.46), (46.1, 74.65),
                 (58.25, 86.8), (58.25, 88.7)], 0.45)
_ah, _al = pair([(13.2, 40.382), (36.218, 63.4), (45.6, 63.4), (47.0, 64.8), (47.0, 73.8), (61.5, 88.3)], 0.45)
PREROUTE += [
    ("KCAN_L", 0.2, [("J2", "3"), (10.35, 54.85), *_kl, (58.78, 89.4)], "I"),
    ("KCAN_H", 0.2, [("J2", "4"), (8.0, 52.5), (8.0, 54.7), (8.6, 55.3), *_kh, (57.95, 89.4)], "I"),
    ("AUX_L", 0.2, [("J3", "1"), *_al, (61.3, 89.3)], "I"),
    ("AUX_H", 0.2, [("J3", "4"), (12.5, 39.364), *_ah, (63.0, 88.97)], "I"),
    ("KCAN_L", 0.2, [(58.78, 89.4), (58.78, 89.7), (58.0, 90.9), ("J5", "A3")]),
    ("KCAN_H", 0.2, [(57.95, 89.4), (57.5, 90.2), ("J5", "A2")]),
    # A12, B1 and B12 to the shell tabs: plated slots into every ground layer (a via here cut into the slot, 2026-12-22)
    ("GND", 0.3, [("J5", "A12"), (64.0, 92.485)]), ("GND", 0.4, [("J5", "B12"), (56.0, 93.785)]),
    ("GND", 0.3, [("J5", "B1"), (64.0, 93.785)]),
    ("GND", 0.3, [("J5", "A1"), (57.0, 89.7), (57.12, 89.5)]),  # A1 between SBU2 and KCAN_H
    ("CAN1_L", 0.2, [(61.85, 90.8), (62.0, 91.2), ("J5", "A10")]),
    ("CAN1_H", 0.2, [(62.68, 90.8), (62.5, 91.2), ("J5", "A11")]),
]
OTHER_VIAS += [("KCAN_L", 58.78, 89.4, 0.6, 0.3), ("KCAN_H", 57.95, 89.4, 0.6, 0.3), ("GND", 57.12, 89.5, 0.6, 0.3),
               ("CAN1_L", 61.85, 90.8, 0.6, 0.3), ("CAN1_H", 62.68, 90.8, 0.6, 0.3),
               ("AUX_L", 61.3, 89.3, 0.6, 0.3), ("AUX_H", 63.0, 88.97, 0.6, 0.3)]
# ground at the scope pads TP20 and TP21, and in the pour between the link 2 parts
OTHER_VIAS += [("GND", 54.5, 10.25, 0.6, 0.3), ("GND", 53.0, 30.75, 0.6, 0.3), ("GND", 45.0, 28.25, 0.6, 0.3),
               ("GND", 35.75, 88.75, 0.6, 0.3)]  # the last one: the strip left of BUCK_EN
GND_VIAS = [v for _p, v in GND_VIA_TRACKS]
# No automatic ground via inside the other nets' copper areas (they are filled only after routing).
NO_VIA = [(29.9, 72.4, 35.8, 76.2), (27.4, 68.4, 45.4, 72.4), (32.6, 77.9, 41.1, 84.7), (23.0, 81.0, 32.6, 90.2)]
CONVERTER = (23.0, 66.0, 47.0, 90.2)  # no thermal reliefs here
NO_FANOUT = {"U1", "J5"}  # U1: ground vias placed by hand. J5: no room for a via beside the shield slots, the pins use the shell
UNDER_PICO = {"C13"}  # placed under the socketed Pico (8.5 mm headers): no courtyard
EP_VIA_IN_PAD = {"U7"}  # TPS3430 exposed pad: the only place a via may sit in a pad


def _seq(prefix, a, b):
    return [f"{prefix}{i}" for i in range(a, b + 1)]


# Regions (x0, y0, x1, y1) holding clusters. A cluster is (width limit mm, [anchor, satellites...]):
# the satellites are packed right next to their anchor, so connected parts stay together.
REGIONS = [
    ("input", (34, 48, 49.5, 67), [(15, ["C2", "C3", "C4", "C5"]), (6, ["TP10"])]),
    ("superv", (50.5, 50, 75.5, 90), [
        (12, ["U7", "C31", "R30", "R31", "R35", "R64", "R32", "JP1"]),
        (13, ["U11", "R61", "R62", "R63", "LED4", "R65", "LED5", "R66", "LED6", "R67"]),
        (25, ["U8", "U9", "R34"] + _seq("R", 40, 59) + _seq("D", 11, 14))]),
    ("ign", (76, 61, 99.5, 91.5), [(8, ["U10", "C33", "R60"]), (12, ["D6", "LED2", "R8", "R86", "R87"]),
                                   (14, ["Q3", "R81", "R82", "R83", "R80"]), (14, ["D20", "D21", "R84", "R85"]),
                                   # 12 V test point is elsewhere; GND sits between 3V3 and HWOK
                                   (22, ["TP12", "TP19", "TP13", "TP14", "TP15", "TP16", "TP17", "TP18"])]),
]


def load_fp(spec):
    lib, name = spec.split(":")
    fp = pcbnew.FootprintLoad(f"{FPDIR}/{lib}.pretty", name)
    if fp is None:
        sys.exit(f"footprint not found: {spec}")
    return fp


def courtyard_box(fp):
    cy = fp.GetCourtyard(pcbnew.F_CrtYd)
    return cy.BBox() if cy.OutlineCount() else fp.GetBoundingBox(False)


def mm(v):
    return pcbnew.FromMM(v)


def add_buck_zones(board):
    """Copper areas of the buck (called by route.py after routing; the router does not handle them well)."""
    for name, pts in BUCK_ZONES:
        z = pcbnew.ZONE(board)
        z.SetLayer(pcbnew.F_Cu)
        z.SetNet(board.FindNet(name))
        z.SetAssignedPriority(5)
        z.SetMinThickness(mm(0.25))
        z.SetLocalClearance(mm(0.25))
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
        ol = z.Outline()
        ol.NewOutline()
        for x, y in pts:
            ol.Append(mm(x), mm(y))
        board.Add(z)


def add_zone(board, netinfo, layer, priority, inset=0.3):
    z = pcbnew.ZONE(board)
    z.SetLayer(layer)
    z.SetNet(netinfo)
    z.SetAssignedPriority(priority)
    z.SetMinThickness(mm(0.2))
    z.SetLocalClearance(mm(0.3))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)  # solid; THT pads get thermal reliefs per pad
    ol = z.Outline()
    ol.NewOutline()
    for x, y in ((inset, inset), (W - inset, inset), (W - inset, H - inset), (inset, H - inset)):
        ol.Append(mm(x), mm(y))
    board.Add(z)
    return z


NETCLASSES = {  # name: (track mm, clearance mm, via diameter, via drill, nets)
    "Power": (1.0, 0.2, 0.8, 0.4, ["12V_SYS", "VIN_A", "VIN_B", "VIN_A_RAW", "VIN_B_RAW", "BUCK_SW",
                                   "CMID1", "CMID2"]),
    # 5 V carries at most about 0.6 A (Pico, relays, transceivers, LEDs): 0.6 mm is enough and lets it
    # reach small pull-up pads without a clearance error (1.0 mm hits R53 pad 2)
    "Supply5V": (0.6, 0.2, 0.6, 0.3, ["5V", "VSYS"]),
    "Ground": (0.3, 0.15, 0.6, 0.3, ["GND"]),  # 0.15: USB-C GND pads sit 0.2 mm from their neighbours
    "Bus": (0.3, 0.2, 0.6, 0.3, ["CAR1_P", "CAR1_M", "MOD1_P", "MOD1_M", "CAR2_P", "CAR2_M", "MOD2_P",
                                 "MOD2_M", "K1_T1", "K1_T2", "K2_T1", "K2_T2"]),
    "Comma": (0.25, 0.15, 0.6, 0.3, ["COMMA_12V"]),  # short stub from F3 into the 0.5 mm pitch USB-C pads
    "Supply3V3": (0.4, 0.2, 0.6, 0.3, ["3V3", "CMP_VCC", "K1_COIL", "K2_COIL", "K1_CLAMP", "K2_CLAMP", "K1_HI", "K2_HI"]),
}


def write_project(margin=0.0):
    """Net classes into the project. route.py uses margin=0.01 while routing (Freerouting rounds),
    and margin=0 afterwards so DRC checks the real rules."""
    import json
    pro = HW / "v1.2.kicad_pro"
    d = json.loads(pro.read_text()) if pro.exists() else {}
    base = dict(bus_width=12, diff_pair_gap=0.25, diff_pair_via_gap=0.25, diff_pair_width=0.2, line_style=0,
                microvia_diameter=0.3, microvia_drill=0.1, pcb_color="rgba(0, 0, 0, 0.000)",
                schematic_color="rgba(0, 0, 0, 0.000)", wire_width=6)
    classes = [dict(base, name="Default", clearance=0.15 + margin, track_width=0.2, via_diameter=0.6, via_drill=0.3,
                    priority=2147483647)]
    patterns = []
    for i, (name, (tw, cl, vd, vdr, members)) in enumerate(NETCLASSES.items()):
        classes.append(dict(base, name=name, clearance=cl + margin, track_width=tw, via_diameter=vd, via_drill=vdr, priority=i))
        patterns += [{"netclass": name, "pattern": n} for n in members]
    d["net_settings"] = {"classes": classes, "meta": {"version": 4}, "net_colors": None,
                         "netclass_assignments": None, "netclass_patterns": patterns}
    d.setdefault("meta", {"filename": "v1.2.kicad_pro", "version": 1})
    rules = d.setdefault("board", {}).setdefault("design_settings", {}).setdefault("rules", {})
    rules["min_track_width"] = 0.1  # JLCPCB 4-layer minimum is 0.09 mm; the router necks down at 0.5 mm pitch
    pro.write_text(json.dumps(d, indent=2) + "\n")


def pad_xy(fps, ref, num):
    for p in fps[ref].Pads():
        if p.GetNumber() == num:
            c = p.GetPosition()
            return pcbnew.ToMM(c.x), pcbnew.ToMM(c.y)
    sys.exit(f"no pad {ref}.{num}")


def track(board, netinfo, a, b, width, layer=pcbnew.F_Cu):
    t = pcbnew.PCB_TRACK(board)
    t.SetStart(pcbnew.VECTOR2I(mm(a[0]), mm(a[1])))
    t.SetEnd(pcbnew.VECTOR2I(mm(b[0]), mm(b[1])))
    t.SetWidth(mm(width))
    t.SetLayer(layer)
    t.SetNet(netinfo)
    t.SetLocked(True)
    board.Add(t)


def via(board, netinfo, x, y, size=0.6, drill=0.3):
    v = pcbnew.PCB_VIA(board)
    v.SetPosition(pcbnew.VECTOR2I(mm(x), mm(y)))
    v.SetWidth(mm(size))
    v.SetDrill(mm(drill))
    v.SetNet(netinfo)
    v.SetLocked(True)
    board.Add(v)
    return v


def rule_area(board, box, layers, name=""):
    """No tracks inside the box on the given layers; copper pours and vias stay allowed."""
    x0, y0, x1, y1 = box
    z = pcbnew.ZONE(board)
    z.SetIsRuleArea(True)
    z.SetZoneName(name)
    z.SetDoNotAllowTracks(True)
    z.SetDoNotAllowVias(bool(name))
    z.SetDoNotAllowPads(False)
    z.SetDoNotAllowFootprints(False)
    z.SetDoNotAllowCopperPour(False)
    ls = pcbnew.LSET()
    for layer in layers:
        ls.AddLayer(layer)
    z.SetLayerSet(ls)
    ol = z.Outline()
    ol.NewOutline()
    for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
        ol.Append(mm(x), mm(y))
    board.Add(z)


def add_copper(board, fps, nets):
    def pt(p):
        return pad_xy(fps, *p) if isinstance(p[0], str) else p

    segs = []
    for entry in PREROUTE:
        netname, width, pts = entry[:3]
        layer = {"F": pcbnew.F_Cu, "B": pcbnew.B_Cu, "I": pcbnew.In2_Cu}[entry[3] if len(entry) > 3 else "F"]
        pts = [pt(p) for p in pts]
        segs += [(netname, width, layer, a, b) for a, b in zip(pts, pts[1:])]
    ends = {(n, la, p) for n, _w, la, a, b in segs for p in (a, b)}
    for netname, width, layer, a, b in segs:
        # split at every end of the same net on the way: a T-joint needs a node, otherwise finish.py trims the branch
        n = math.dist(a, b)
        on = [p for net, la, p in ends if net == netname and la == layer and math.dist(a, p) > 0.01
              and math.dist(b, p) > 0.01 and abs(math.dist(a, p) + math.dist(p, b) - n) < 1e-4]
        pts = [a, *sorted(on, key=lambda p: math.dist(a, p)), b]
        for u, v in zip(pts, pts[1:]):
            track(board, nets[netname], u, v, width, layer)
    for netname, x, y, size, drill in OTHER_VIAS:
        via(board, nets[netname], x, y, size, drill)
    gnd = nets["GND"]
    vias = [(x, y) for x, y in GND_VIAS]
    for x, y in GND_VIAS:
        via(board, gnd, x, y)
    for p, v in GND_VIA_TRACKS:
        track(board, gnd, pt(p), v, 0.5)
    vias += fanout_gnd(board, fps, gnd, vias)
    # no foreign tracks under the buck on In2 and B.Cu (ground pour and ground vias are allowed)
    for box in RULE_AREAS:
        rule_area(board, box, (pcbnew.In2_Cu, pcbnew.B_Cu))
    for box in PAIR_AREAS:
        rule_area(board, box, (pcbnew.In2_Cu,))
    for box in SENSE_GUARD:
        rule_area(board, box, (pcbnew.F_Cu, pcbnew.In2_Cu, pcbnew.B_Cu), "SENSE_GUARD")
    # through-hole ground pins of connectors and the Pico keep thermal reliefs (hand soldering, rework);
    # the plated holes in U1's exposed pad are thermal vias and stay solid
    for fp in fps.values():
        if not (fp.GetReference().startswith("J") or fp.GetReference() == "U2"):
            continue
        for p in fp.Pads():
            if p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH and p.GetNetname() == "GND":
                p.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_THERMAL)
    small_part_reliefs(fps.values())


def small_part_reliefs(footprints):
    """Ground pads of 0402 and 0603 parts get spokes instead of solid copper, so that both ends melt together and no part
    stands up. Not in the converter area, where the loops count. Each such pad also has its own track and via."""
    x0, y0, x1, y1 = CONVERTER
    for fp in footprints:
        c = fp.GetPosition()
        if not any(k in str(fp.GetFPID().GetLibItemName()) for k in ("_0402_", "_0603_")) or \
                x0 <= pcbnew.ToMM(c.x) <= x1 and y0 <= pcbnew.ToMM(c.y) <= y1:
            continue
        for p in fp.Pads():
            if p.GetNetname() == "GND":
                p.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_THERMAL)


def fanout_gnd(board, fps, gnd, existing):
    """One via within about 1.5 mm of every SMD ground pad, with a short track. Returns new via positions."""
    obstacles = []  # (x0, y0, x1, y1) of pads on other nets, inflated later
    lines = []  # (x0, y0, x1, y1, half width) of tracks and vias on other nets
    for fp in fps.values():
        for p in fp.Pads():
            if p.GetNetname() != "GND":
                bb = p.GetBoundingBox()
                obstacles.append((pcbnew.ToMM(bb.GetX()), pcbnew.ToMM(bb.GetY()),
                                  pcbnew.ToMM(bb.GetRight()), pcbnew.ToMM(bb.GetBottom())))
    for t in board.GetTracks():
        if t.GetNetname() != "GND":
            s, e = t.GetStart(), t.GetEnd()
            lines.append((pcbnew.ToMM(s.x), pcbnew.ToMM(s.y), pcbnew.ToMM(e.x), pcbnew.ToMM(e.y),
                          pcbnew.ToMM(t.GetWidth(pcbnew.F_Cu) if isinstance(t, pcbnew.PCB_VIA) else t.GetWidth()) / 2))
    obstacles += NO_VIA
    holes = []
    for fp in fps.values():
        if fp.GetReference().startswith("H"):
            c = fp.GetPosition()
            holes.append((pcbnew.ToMM(c.x), pcbnew.ToMM(c.y)))
    vias = list(existing)
    new = []

    def rect_dist(x, y, r):
        dx = max(r[0] - x, 0, x - r[2])
        dy = max(r[1] - y, 0, y - r[3])
        return (dx * dx + dy * dy) ** 0.5

    def line_dist(x, y, ln):
        ax, ay, bx, by, half = ln
        n2 = (bx - ax) ** 2 + (by - ay) ** 2
        u = max(0.0, min(1.0, ((x - ax) * (bx - ax) + (y - ay) * (by - ay)) / n2)) if n2 else 0.0
        return math.hypot(x - ax - u * (bx - ax), y - ay - u * (by - ay)) - half

    def free(x, y, rad, clearance):
        if not (0.8 < x < W - 0.8 and 0.8 < y < H - 0.8):
            return False
        if any(((x - hx) ** 2 + (y - hy) ** 2) ** 0.5 < 4.2 for hx, hy in holes):
            return False
        if any(rect_dist(x, y, r) < rad + clearance for r in obstacles):
            return False
        if any(line_dist(x, y, ln) < rad + clearance for ln in lines):
            return False
        if any(((x - vx) ** 2 + (y - vy) ** 2) ** 0.5 < 0.6 + 0.3 for vx, vy in vias):
            return False
        return True

    def seg_free(a, b, half):
        n = max(2, int(((b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2) ** 0.5 / 0.1))
        return all(free(a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n, half, 0.2)
                   for i in range(1, n + 1))

    missing = []
    for fp in fps.values():
        fc = fp.GetPosition()
        fcx, fcy = pcbnew.ToMM(fc.x), pcbnew.ToMM(fc.y)
        for p in fp.Pads():
            if p.GetNetname() != "GND" or p.GetAttribute() != pcbnew.PAD_ATTRIB_SMD:
                continue
            if fp.GetReference() in NO_FANOUT:
                continue
            c = p.GetPosition()
            px, py = pcbnew.ToMM(c.x), pcbnew.ToMM(c.y)
            if any(((px - vx) ** 2 + (py - vy) ** 2) ** 0.5 < 1.6 for vx, vy in vias):
                continue
            bb = p.GetBoundingBox()
            hw, hh = pcbnew.ToMM(bb.GetWidth()) / 2, pcbnew.ToMM(bb.GetHeight()) / 2
            ox, oy = px - fcx, py - fcy
            dirs = []
            if abs(ox) >= abs(oy):
                dirs = [(1 if ox >= 0 else -1, 0), (0, 1), (0, -1), (-1 if ox >= 0 else 1, 0)]
            else:
                dirs = [(0, 1 if oy >= 0 else -1), (1, 0), (-1, 0), (0, -1 if oy >= 0 else 1)]
            placed = False
            for extra in (0.55, 0.9, 1.3):
                for dx, dy in dirs:
                    vx = px + dx * (hw + extra)
                    vy = py + dy * (hh + extra)
                    edge = (px + dx * hw, py + dy * hh)
                    if free(vx, vy, 0.3, 0.2) and seg_free(edge, (vx, vy), 0.2):
                        via(board, gnd, vx, vy)
                        track(board, gnd, (px, py), (vx, vy), min(0.4, 2 * min(hw, hh)))
                        vias.append((vx, vy))
                        new.append((vx, vy))
                        placed = True
                        break
                if placed:
                    break
            if not placed and fp.GetReference() in EP_VIA_IN_PAD and not any(
                    ((px - vx) ** 2 + (py - vy) ** 2) ** 0.5 < 1.0 for vx, vy in vias):
                via(board, gnd, px, py)  # exposed pad: via in the pad centre
                vias.append((px, py))
                new.append((px, py))
                placed = True
            if not placed:
                missing.append(f"{fp.GetReference()}.{p.GetNumber()}")
    if missing:
        print("no fan-out via for:", " ".join(missing))
    print(f"ground fan-out: {len(new)} vias")
    return new


def build():
    board = pcbnew.BOARD()
    board.SetCopperLayerCount(4)
    ds = board.GetDesignSettings()
    ds.SetBoardThickness(mm(1.6))
    # JLCPCB 4-layer standard process with margin
    ds.m_TrackMinWidth = mm(0.1)  # JLCPCB 4-layer allows 0.09 mm; the router necks down at 0.5 mm pitch pads
    ds.m_MinClearance = mm(0.15)
    ds.m_ViasMinSize = mm(0.6)
    ds.m_MinThroughDrill = mm(0.3)
    ds.m_CopperEdgeClearance = mm(0.3)
    ds.m_HoleClearance = mm(0.25)

    nets = {}

    def net(name):
        if name not in nets:
            n = pcbnew.NETINFO_ITEM(board, name)
            board.Add(n)
            nets[name] = n
        return nets[name]

    fps = {}
    for p in circuit.PARTS:
        if p["ref"].startswith("#"):
            continue
        fp = load_fp(p["footprint"])
        fp.SetReference(p["ref"])
        fp.SetValue(p["value"])
        if p["lcsc"]:
            f = pcbnew.PCB_FIELD(fp, fp.GetNextFieldId(), "LCSC")
            f.SetText(p["lcsc"])
            f.SetVisible(False)
            fp.AddField(f)
        for pad in fp.Pads():
            num = pad.GetNumber()
            if num == "" or num not in p["pins"]:
                continue  # mechanical pads, or pads the symbol does not have
            name = p["pins"][num]
            if not name.startswith("NC_"):
                pad.SetNet(net(name))
        board.Add(fp)
        fps[p["ref"]] = fp

    # pads with the same number on a footprint (USB-C GND, Pico GND) are already covered by number
    # unconnected pads with numbers not in circuit.py are reported
    for ref, fp in fps.items():
        part = next(p for p in circuit.PARTS if p["ref"] == ref)
        for pad in fp.Pads():
            num = pad.GetNumber()
            if num and num not in part["pins"] and pad.GetAttribute() != pcbnew.PAD_ATTRIB_NPTH:
                print(f"note: {ref} pad {num} not in circuit.py (left unconnected)")

    for ref in UNDER_PICO:
        fp = fps[ref]
        for item in list(fp.GraphicalItems()):
            if item.GetLayer() in (pcbnew.F_CrtYd, pcbnew.B_CrtYd):
                fp.Remove(item)
        fp.SetAttributes(fp.GetAttributes() | pcbnew.FP_ALLOW_MISSING_COURTYARD)

    # fixed parts
    for ref, (x, y, rot) in FIXED.items():
        fp = fps[ref]
        fp.SetOrientationDegrees(rot)
        fp.SetPosition(pcbnew.VECTOR2I(mm(x), mm(y)))

    # clusters packed into regions
    listed = {r for _, _, cl in REGIONS for _, refs in cl for r in refs} | set(FIXED)
    missing = [r for r in fps if r not in listed]
    if missing:
        sys.exit(f"parts without a place: {missing}")
    placed_ok = True

    def size(ref):
        fp = fps[ref]
        fp.SetOrientationDegrees(0)
        bb = courtyard_box(fp)
        return pcbnew.ToMM(bb.GetWidth()), pcbnew.ToMM(bb.GetHeight())

    def put(ref, x, y):  # courtyard top-left at (x, y)
        fp = fps[ref]
        bb = courtyard_box(fp)
        pos = fp.GetPosition()
        fp.SetPosition(pcbnew.VECTOR2I(pos.x + mm(x) - bb.GetX(), pos.y + mm(y) - bb.GetY()))

    def shelf(items, width):
        """items: [(key, w, h)] -> {key: (dx, dy)}, total w, total h."""
        out, x, y, row_h, tw = {}, 0.0, 0.0, 0.0, 0.0
        for key, w, h in items:
            if x > 0 and x + w > width:
                x, y, row_h = 0.0, y + row_h + GAP, 0.0
            out[key] = (x, y)
            x += w + GAP
            row_h = max(row_h, h)
            tw = max(tw, x - GAP)
        return out, tw, y + row_h

    for name, (x0, y0, x1, y1), clusters in REGIONS:
        boxes = []
        for i, (limit, refs) in enumerate(clusters):
            refs = [r for r in refs if r in fps]
            sizes = [(r,) + size(r) for r in refs]
            limit = max(limit, sizes[0][1])
            pos, cw, ch = shelf(sizes, limit)
            boxes.append((i, cw, ch, pos))
        cpos, tw, th = shelf([(i, cw, ch) for i, cw, ch, _ in boxes], x1 - x0)
        if tw > x1 - x0 + 0.01 or th > y1 - y0 + 0.01:
            print(f"OVERFLOW: region {name} needs {tw:.1f} x {th:.1f} mm, has {x1 - x0} x {y1 - y0}")
            placed_ok = False
        for i, cw, ch, pos in boxes:
            cx, cy = cpos[i]
            for ref, (dx, dy) in pos.items():
                put(ref, x0 + cx + dx, y0 + cy + dy)

    add_copper(board, fps, nets)

    # inner layer 1: solid ground plane (power-type layer, so the router keeps signals off it)
    board.SetLayerType(pcbnew.In1_Cu, pcbnew.LT_POWER)
    add_zone(board, nets["GND"], pcbnew.In1_Cu, 0)

    # outline
    for (ax, ay), (bx, by) in (((0, 0), (W, 0)), ((W, 0), (W, H)), ((W, H), (0, H)), ((0, H), (0, 0))):
        seg = pcbnew.PCB_SHAPE(board)
        seg.SetShape(pcbnew.SHAPE_T_SEGMENT)
        seg.SetStart(pcbnew.VECTOR2I(mm(ax), mm(ay)))
        seg.SetEnd(pcbnew.VECTOR2I(mm(bx), mm(by)))
        seg.SetLayer(pcbnew.Edge_Cuts)
        seg.SetWidth(mm(0.1))
        board.Add(seg)

    return board, placed_ok


if __name__ == "__main__":
    board, ok = build()
    pcbnew.SaveBoard(str(OUT), board)
    write_project(0.01)  # after SaveBoard, which rewrites the project file; routing margin
    print("wrote", OUT, "" if ok else "(with overflow)")
