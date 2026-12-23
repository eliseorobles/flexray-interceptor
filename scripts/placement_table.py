#!/usr/bin/env python3
"""Print a markdown table of every polarised or pin-1 part on the board, from v1.2.kicad_pcb:
where its pin 1 / cathode pad is, as seen from the top (board top edge = USB end of the Pico), and
what that pad connects to. For the check in JLCPCB's placement preview (docs/manufacturing.md).
Usage: python3 scripts/placement_table.py > table.md   (read-only)"""
import pathlib
import re

import pcbnew

import circuit

M = pcbnew.ToMM
board = pcbnew.LoadBoard(str(pathlib.Path(__file__).resolve().parent.parent / "hardware/v1.2.kicad_pcb"))
P = {p["ref"]: p for p in circuit.PARTS}


def direction(dx, dy):
    """Screen direction of a pad from the part centre (y grows downward in KiCad)."""
    h = "left" if dx < -0.4 else "right" if dx > 0.4 else ""
    v = "top" if dy < -0.4 else "bottom" if dy > 0.4 else ""
    return (v + "-" + h if v and h else v or h) or "centre"


# ref prefix -> (pad to look at, meaning)
KINDS = [
    (r"^D23$", "1", "TVS: cathode (band)"), (r"^D(2|4|6)$", "1", "Schottky: cathode (band)"),
    (r"^D(15|17|20|24|25|26|27|28)$", "1", "diode: cathode (band)"), (r"^D(16|18|22)$", "1", "zener: cathode (band)"),
    (r"^D(11|12)$", "1", "BAT54W: cathode"), (r"^D(7|8|9|10)$", "3", "ESD2CAN24: ground pin 3"),
    (r"^D21$", "3", "BAT54S: pin 3 (centre tap)"), (r"^LED\d$", "1", "LED: cathode"),
    (r"^C1$", "2", "electrolytic: minus (marked side)"),
    (r"^U(1|3|4|5|6|7|8|10|11|12|13|14|15)$", "1", "IC: pin 1 (dot)"), (r"^U9$", "1", "LM4040: pin 1 (cathode)"),
    (r"^Q\d$", "1", "transistor: pin 1"), (r"^K\d$", "1", "relay: pin 1 (coil +)"),
]
print("| Ref | Part (LCSC) | Look for | Pad is on the | Net on that pad | x, y mm |")
print("| --- | --- | --- | --- | --- | --- |")
for fp in sorted(board.GetFootprints(), key=lambda f: (re.sub(r"\d", "", f.GetReference()), int(re.sub(r"\D", "", f.GetReference()) or 0))):
    ref = fp.GetReference()
    for pat, padno, what in KINDS:
        if re.match(pat, ref):
            pad = next((p for p in fp.Pads() if p.GetNumber() == padno), None)
            if pad is None:
                print(f"| {ref} | | {what} | PAD {padno} MISSING | | |")
                break
            c = fp.GetPosition()
            pc = pad.GetPosition()
            part = P.get(ref, {})
            print(f"| {ref} | {part.get('value', '')} ({part.get('lcsc', '')}) | {what} | "
                  f"{direction(M(pc.x - c.x), M(pc.y - c.y))} | {pad.GetNetname()} | {M(c.x):.1f}, {M(c.y):.1f} |")
            break
