#!/usr/bin/env python3
"""Route board v1.2 with Freerouting, then add ground pours and run DRC.

Needs Docker (image eclipse-temurin:25-jre, Freerouting 2.6 needs Java 25) and freerouting-2.6.0.jar from
github.com/freerouting/freerouting in tools/freerouting/, or in the folder named by FREEROUTING_DIR. Run gen_pcb.py first. Writes v1.2.kicad_pcb in place.
Usage: python3 route.py [passes]
"""
import os
import pathlib
import subprocess
import sys

import pcbnew

import gen_pcb

ROOT = pathlib.Path(__file__).resolve().parent.parent
HW = ROOT / "hardware"
PCB = HW / "v1.2.kicad_pcb"
DSN = HW / "v1.2.dsn"
SES = HW / "v1.2.ses"
JAR = "freerouting-2.6.0.jar"
FRDIR = pathlib.Path(os.environ.get("FREEROUTING_DIR", ROOT / "tools/freerouting")).resolve()
W, H = 100.0, 100.0


def mm(v):
    return pcbnew.FromMM(v)


def pour(board, layer, priority=1):
    gnd = board.FindNet("GND")
    z = pcbnew.ZONE(board)
    z.SetLayer(layer)
    z.SetNet(gnd)
    z.SetAssignedPriority(priority)
    z.SetMinThickness(mm(0.2))
    z.SetLocalClearance(mm(0.3))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)  # THT ground pads carry their own thermal setting
    ol = z.Outline()
    ol.NewOutline()
    for x, y in ((0.3, 0.3), (W - 0.3, 0.3), (W - 0.3, H - 0.3), (0.3, H - 0.3)):
        ol.Append(mm(x), mm(y))
    board.Add(z)


def restrict_layers(path, classes):
    """Power and FlexRay nets only on the 1 oz outer layers."""
    text = path.read_text()
    for cls, layers in classes.items():
        i = text.index(f"(class {cls} ")
        j = text.index("(circuit", i)
        text = text[:j + len("(circuit")] + f"\n        (use_layer {' '.join(layers)})" + text[j + len("(circuit"):]
    path.write_text(text)


def add_structure_rules(path):
    """No vias in SMD pads; keep the router out of the buck area."""
    text = path.read_text()
    lines = []
    for layer, (x0, y0, x1, y1) in gen_pcb.ROUTER_KEEPOUTS:
        # DSN units are um with y pointing up. Same form and place as KiCad's own exported keepouts
        # (closed polygon, after the layers and the plane), which Freerouting obeys. Placed before the
        # layer definitions and not closed, they are ignored.
        pts = f"{x0 * 1000:.0f} {-y0 * 1000:.0f}  {x1 * 1000:.0f} {-y0 * 1000:.0f}  " \
              f"{x1 * 1000:.0f} {-y1 * 1000:.0f}  {x0 * 1000:.0f} {-y1 * 1000:.0f}  {x0 * 1000:.0f} {-y0 * 1000:.0f}"
        lines.append(f'    (keepout "" (polygon {layer} 0  {pts}))')
    i = text.index("\n    (via ", text.index("(structure"))
    text = text[:i] + "\n" + "\n".join(lines) + text[i:]
    path.write_text(text)


def main():
    passes = sys.argv[1] if len(sys.argv) > 1 else "40"
    gen_pcb.write_project(0.01)  # route with a small clearance margin
    board = pcbnew.LoadBoard(str(PCB))
    if not pcbnew.ExportSpecctraDSN(board, str(DSN)):
        sys.exit("DSN export failed")
    restrict_layers(DSN, {"Power": ("F.Cu", "B.Cu"), "Supply5V": ("F.Cu", "B.Cu"), "Bus": ("F.Cu", "B.Cu")})
    add_structure_rules(DSN)
    cmd = ["docker", "run", "--rm", "-v", f"{HW}:/work", "-v", f"{FRDIR}:/fr:ro", "eclipse-temurin:25-jre",
           "java", "-Djava.awt.headless=true", "-jar", f"/fr/{JAR}", "--gui.enabled=false",
           # Freerouting's own switches: the DSN "(control (via_at_smd off))" and "(attach off)" alone
           # do not stop vias in SMD pads. The keys are router.autorouter.*;
           # "--router.via_in_pad" is silently ignored. Fanout off: its vias land in pads.
           "--router.autorouter.via_in_pad=false", "--router.autorouter.via_touching_pad=false",
           "--router.fanout.enabled=false",
           # no neck-down fallback: "continue-auto-neck" routes whole power nets at 0.15 mm
           "--router.autorouter.fallback_strategies=direct-first,short-escape,open-escape,no-fanout,continue-no-neck",
           "-de", f"/work/{DSN.name}", "-do", f"/work/{SES.name}", "-mp", passes]
    print(" ".join(cmd))
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=3600)
    tail = "\n".join((r.stdout + r.stderr).splitlines()[-25:])
    print(tail)
    if not SES.exists():
        sys.exit("no session file from Freerouting")
    board = pcbnew.LoadBoard(str(PCB))
    if not pcbnew.ImportSpecctraSES(board, str(SES)):
        sys.exit("SES import failed")
    for layer in (pcbnew.F_Cu, pcbnew.B_Cu, pcbnew.In2_Cu):
        pour(board, layer)
    for z in [z for z in board.Zones() if z.GetZoneName() == "SENSE_GUARD"]:
        board.Delete(z)
    gen_pcb.add_buck_zones(board)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    pcbnew.SaveBoard(str(PCB), board)
    gen_pcb.write_project(0.0)  # real clearances for DRC (SaveBoard rewrote the project file)
    print("saved", PCB)


if __name__ == "__main__":
    main()
