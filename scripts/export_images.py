#!/usr/bin/env python3
"""Export the schematic PDF and the pictures used in the documentation. Needs kicad-cli and pdftoppm (poppler-utils).

Usage: python3 scripts/export_images.py [--3d]   (--3d also runs render_3d.py, which needs the KiCad 3D models)
"""
import pathlib
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
HW, IMG = ROOT / "hardware", ROOT / "docs/images"
PCB, SCH, PDF = HW / "v1.2.kicad_pcb", HW / "v1.2.kicad_sch", HW / "v1.2_schematic.pdf"
SAFETY_PAGE = 4


def run(*cmd):
    r = subprocess.run([str(c) for c in cmd], capture_output=True, text=True)
    if r.returncode:
        sys.exit(f"failed: {cmd}\n{r.stdout}{r.stderr}")


def main():
    IMG.mkdir(parents=True, exist_ok=True)
    run("kicad-cli", "sch", "export", "pdf", "-o", PDF, SCH)
    run("pdftoppm", "-r", 130, "-f", SAFETY_PAGE, "-l", SAFETY_PAGE, "-singlefile", "-png", PDF, IMG / "schematic_safety")
    for side in ("top", "bottom"):
        run("kicad-cli", "pcb", "render", "--side", side, "-w", "1600", "--height", "1600", "-o", IMG / f"board_{side}.png", PCB)
    # top copper, pads and part outlines around the 5 V converter (x 22-52, y 62-92 mm)
    with tempfile.TemporaryDirectory() as t:
        pdf = pathlib.Path(t) / "buck.pdf"
        run("kicad-cli", "pcb", "export", "pdf", "--mode-single", "--drill-shape-opt", "2", "--exclude-value",
            "-l", "F.Cu,F.Mask,F.Fab", "-o", pdf, PCB)
        x0, y0, w, px = 22, 62, 30, 1200
        k = px / w
        run("pdftoppm", "-r", round(k * 25.4), "-x", int(x0 * k), "-y", int(y0 * k), "-W", px, "-H", px, "-singlefile", "-png",
            pdf, IMG / "buck_layout")
    if "--3d" in sys.argv[1:]:
        run(sys.executable, ROOT / "scripts/render_3d.py")


if __name__ == "__main__":
    main()
