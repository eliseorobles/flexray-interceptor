#!/usr/bin/env python3
"""Render the assembled board (docs/images/board_3d.png) from v1.2.kicad_pcb. Illustration only.

Needs the KiCad 9 3D models (package kicad-packages3d). Set KICAD9_3DMODEL_DIR if they are not in
/usr/share/kicad/3dmodels, and Pillow. KiCad has no model for the four Micro-Fit headers
and the USB-C connector, so simple placeholder boxes are made here; their heights are approximate.
Usage: python3 render_3d.py [output.png]
"""
import os
import pathlib
import re
import subprocess
import sys
import tempfile

from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parent.parent
MODELS = os.environ.get("KICAD9_3DMODEL_DIR", "/usr/share/kicad/3dmodels")
BLACK, METAL = (0.06, 0.06, 0.06), (0.78, 0.79, 0.8)


def box(x0, x1, y0, y1, z0, z1, col, spec=0.15, shin=0.2):
    """A box in footprint coordinates (mm, y down) as VRML (units of 2.54 mm, y up)."""
    a, b = -y1, -y0
    v = [(x0, a, z0), (x1, a, z0), (x1, b, z0), (x0, b, z0), (x0, a, z1), (x1, a, z1), (x1, b, z1), (x0, b, z1)]
    pts = ", ".join(" ".join(f"{c / 2.54:.4f}" for c in p) for p in v)
    faces = "0,3,2,1,-1, 4,5,6,7,-1, 0,1,5,4,-1, 1,2,6,5,-1, 2,3,7,6,-1, 3,0,4,7,-1"
    return (f"Shape {{ appearance Appearance {{ material Material {{ diffuseColor {col[0]} {col[1]} {col[2]} "
            f"specularColor {spec} {spec} {spec} shininess {shin} }} }} geometry IndexedFaceSet {{ coord Coordinate "
            f"{{ point [ {pts} ] }} coordIndex [ {faces} ] }} }}\n")


def microfit(x0, x1, y0, y1, h, cols, rows):
    """Housing over the footprint's F.Fab outline; the mating face looks towards -y."""
    xc = (x0 + x1) / 2
    s = [box(x0, x1, y0, y1, 0, h, BLACK), box(xc - 1.6, xc + 1.6, y0 + 0.6, y0 + 4.5, h, h + 0.8, BLACK)]
    for i in range(cols):
        x = xc + (i - (cols - 1) / 2) * 3.0
        for z in ([h / 2] if rows == 1 else [h * 0.3, h * 0.72]):
            s.append(box(x - 1.1, x + 1.1, y0 - 0.02, y0 + 0.6, z - 1.1, z + 1.1, (0.01, 0.01, 0.01)))
    return s


PLACEHOLDERS = {
    "Molex_Micro-Fit_3.0_43045-0400_2x02_P3.00mm_Horizontal": microfit(-3.58, 6.58, -8.92, 0.99, 9.0, 2, 2),
    "Molex_Micro-Fit_3.0_43045-0600_2x03_P3.00mm_Horizontal": microfit(-3.58, 9.57, -8.92, 0.99, 9.0, 3, 2),
    "Molex_Micro-Fit_3.0_43650-0400_1x04_P3.00mm_Horizontal": microfit(-3.33, 12.32, -8.92, 0.98, 5.57, 4, 1),
    "Molex_Micro-Fit_3.0_43650-0300_1x03_P3.00mm_Horizontal": microfit(-3.33, 9.32, -8.92, 0.98, 5.57, 3, 1),
    "USB_C_Receptacle_Molex_105450-0101": [box(-4.47, 4.47, -3.96, 4.5, 0, 3.2, METAL, 0.9, 0.8),
                                           box(-3.9, 3.9, 4.48, 4.52, 0.5, 2.7, (0.02, 0.02, 0.02))],
}


def show_pico(text):
    """Pico 2 WH on its 8.5 mm sockets instead of a plain Pico H lying on the board."""
    for name, show, z in (("RaspberryPi_Pico_PinSockets_H8.50mm.step", True, None), ("RaspberryPi_Pico_H.step", False, None),
                          ("RaspberryPi_Pico_WH.step", True, 8.5)):
        i = text.index(name)
        j = text.index("\n\t\t)\n", i) + 5
        b = text[i:j].replace("\t\t\t(hide yes)\n", "")
        if not show:
            b = b.replace('"\n', '"\n\t\t\t(hide yes)\n', 1)
        if z:
            b = b.replace("(xyz 8.89 -24.13 0)", f"(xyz 8.89 -24.13 {z})")
        text = text[:i] + b + text[j:]
    return text


def drop_user_layers(text):
    """Editor-only drawings (for example the Pico's antenna note) are not printed on the board."""
    lines, out, i = text.split("\n"), [], 0
    while i < len(lines):
        m = re.match(r"^(\t+)\((fp_\w+|gr_\w+)\b", lines[i])
        if not m:
            out.append(lines[i])
            i += 1
            continue
        blk = [lines[i]]
        if lines[i].count("(") != lines[i].count(")"):
            while blk[-1] != m.group(1) + ")":
                i += 1
                blk.append(lines[i])
        i += 1
        if not re.search(r'\(layer "(Dwgs|Cmts|Eco1|Eco2)\.User"\)', "\n".join(blk)):
            out += blk
    return "\n".join(out)


def main():
    out = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "docs/images/board_3d.png"
    with tempfile.TemporaryDirectory() as t:
        t = pathlib.Path(t)
        text = drop_user_layers(show_pico((ROOT / "hardware/v1.2.kicad_pcb").read_text()))
        for name, shapes in PLACEHOLDERS.items():
            (t / f"{name}.wrl").write_text("#VRML V2.0 utf8\n" + "".join(shapes))
            text = re.sub(r'"\$\{KICAD9_3DMODEL_DIR\}/[^"]*' + re.escape(name) + r'\.step"', f'"{t}/{name}.wrl"', text)
        (t / "b.kicad_pcb").write_text(text)
        # kicad-cli leaves out a part without a model and says nothing: stop instead of drawing an empty board
        used = set(re.findall(r'"\$\{KICAD9_3DMODEL_DIR\}/([^"]+)"', text))
        missing = sorted(m for m in used if not (pathlib.Path(MODELS) / m).exists())
        if missing:
            sys.exit(f"3D models missing in {MODELS}: " + ", ".join(missing))
        r = subprocess.run(["kicad-cli", "pcb", "render", str(t / "b.kicad_pcb"), "-D", f"KICAD9_3DMODEL_DIR={MODELS}", "-o", str(out),
                            "-w", "3200", "-h", "2100", "--quality", "high", "--floor", "--perspective", "--rotate", "-40,0,-30",
                            "--zoom", "0.66", "--background", "opaque", "--preset", "follow_pcb_editor"], capture_output=True, text=True)
        if r.returncode:
            sys.exit(r.stdout + r.stderr)
    image = Image.open(out).convert("RGB")  # cut the empty margins
    w, h = image.size
    image.crop((int(w * 0.15), int(h * 0.15), int(w * 0.83), int(h * 0.985))).save(out, optimize=True)


if __name__ == "__main__":
    main()
