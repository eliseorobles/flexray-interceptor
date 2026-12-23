"""Order files for JLCPCB from v1.2.kicad_pcb: gerbers + drill (zipped), BOM and CPL in JLCPCB's CSV
format, and a STEP model for a 3D-printed case.

Run after check.py passes:  python3 scripts/gen_fab.py   ->  hardware/fab/

LCSC numbers come from circuit.py (LCSC table). Parts without one (U2, test points, holes, jumpers)
are left out of the BOM and CPL. U2 is the Pico: it plugs into two 1x20 female headers (C2905423),
which are listed as a separate line for JLCPCB to fit, see SOCKETS.

Rotation: JLCPCB's part library is not always oriented like KiCad's. ROTATION holds corrections
for the footprints on this board, taken from the community database used by kicad-jlcpcb-tools
(matthewlai/JLCKicadTools cpl_rotations_db.csv). Footprints not in that database
get 0. Every part's orientation still has to be checked in JLCPCB's placement preview before paying
(and "confirm parts placement" ordered): these corrections are not verified for this board.
"""
import csv
import re
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

import circuit

HW = Path(__file__).resolve().parent.parent / "hardware"
PCB = HW / "v1.2.kicad_pcb"
OUT = HW / "fab"

ROTATION = [  # (footprint regex, degrees added to KiCad's rotation), the first match counts
    # 74LVC1G38 (C2867613): the assembler's footprint has pin 1 top left, unlike its other SOT-23 parts. With 180 both chips
    # would have been soldered the wrong way round, across the 3.3 V supply (found 2026-12-23)
    (r"^SOT-23-5", 0),
    # SOT-23 (also SOT-23-6): with -90 JLCPCB's 3D preview shows every SOT-23 model turned 90 degrees against its
    # pads (pin-1 dot bottom-left, single lead up). 180 puts pin 1 top-left as in KiCad
    # and matches the common JLCPCB rotation database. Verify again in the preview.
    (r"^T?SOT-23", 180),  # TSOT-23-6: same package family, not yet seen in the preview
    (r"^TSSOP-", 270),
    (r"^SOIC-", 270),
    # CP_Elec_10x10: the database says 180, but JLCPCB's preview of C242073 then shows the minus stripe on the
    # + pad. JLCPCB's model of this part already matches KiCad: no correction.
    (r"^CP_Elec_10x10", 0),
    (r"^Relay_DPDT_Omron_G6K-2F-Y", 270),
    # VSON-10 (TPS3430): with 270 the preview's pin-1 dot sits top-right; 0 brings it top-left.
    (r"^VSON-10", 0),
    # Connectors: fitted pad by pad to the supplier's EasyEDA footprints of C122413, C277684, C127367
    # and C49257 (J6, C503478, is the 3-way version of C277684 and follows the same rule, not fitted itself); the Micro-Fit pegs then land in their holes too. Not yet seen in JLCPCB's preview.
    (r"^Molex_Micro-Fit_3\.0_", 180),
    (r"^PinHeader_1x0[23]_", 270),  # 1x02 (JP2): by analogy with the 1x3 header of drafts 1-5; both ways round are electrically the same
]
THT_CENTRE = ("J1", "J2", "J3", "J6", "JP2")  # through-hole parts: CPL point at the centre of the numbered pads,
# not pin 1 and without the pegs
CPL_SHIFT = {"J5": (0.0, 0.35)}  # mm, y up: supplier footprint C134092 has its origin 0.35 mm nearer the top edge

# The Pico socket: two female headers on the Pico footprint's pin rows. Positions are the row centres
# relative to the footprint origin (pin 1 at 0,0; rows 17.78 mm apart; 20 pins at 2.54 mm).
SOCKETS = {"U2": ("C2905423", "1x20 female header 2.54 mm, 8.5 mm (Pico 2 W socket)",
                  [(0.0, 9.5 * 2.54), (17.78, 9.5 * 2.54)], 90)}


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        sys.exit(f"failed: {' '.join(cmd)}\n{r.stdout}{r.stderr}")


def rotation_fix(fp_name):
    for pat, deg in ROTATION:
        if re.search(pat, fp_name):
            return deg
    return 0


def main(OUT=OUT, step=True):
    OUT.mkdir(exist_ok=True)
    tmp = tempfile.TemporaryDirectory()
    gdir = Path(tmp.name)
    layers = "F.Cu,In1.Cu,In2.Cu,B.Cu,F.Paste,B.Paste,F.Silkscreen,B.Silkscreen,F.Mask,B.Mask,Edge.Cuts"
    run(["kicad-cli", "pcb", "export", "gerbers", "-l", layers, "--subtract-soldermask", "-o", str(gdir) + "/", str(PCB)])
    run(["kicad-cli", "pcb", "export", "drill", "--format", "excellon", "--excellon-separate-th",
         "--generate-map", "--map-format", "gerberx2", "-o", str(gdir) + "/", str(PCB)])
    with zipfile.ZipFile(OUT / "v1.2_gerbers.zip", "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(gdir.iterdir()):
            # JLCPCB may read extra .gbr files as a layer; the job file states KiCad's default stackup, not
            # the JLC04161H-7628 this board is meant for
            if "drl_map" not in f.name and f.suffix != ".gbrjob":
                z.write(f, f.name)

    import pcbnew
    board = pcbnew.LoadBoard(str(PCB))
    centre = {}
    for ref in THT_CENTRE:
        pads = [p for p in board.FindFootprintByReference(ref).Pads() if p.GetNumber()]
        xs = [pcbnew.ToMM(p.GetPosition().x) for p in pads]
        ys = [pcbnew.ToMM(p.GetPosition().y) for p in pads]
        centre[ref] = ((min(xs) + max(xs)) / 2, -(min(ys) + max(ys)) / 2)  # position file: y up
    pos = OUT / "pos.csv"
    run(["kicad-cli", "pcb", "export", "pos", "--format", "csv", "--units", "mm", "--side", "both", "-o", str(pos), str(PCB)])
    parts = {p["ref"]: p for p in circuit.PARTS}
    bom, cpl = {}, []
    with pos.open() as f:
        for row in csv.DictReader(f):
            ref, fp = row["Ref"], row["Package"]
            x, y, rot, side = float(row["PosX"]), float(row["PosY"]), float(row["Rot"]), row["Side"]
            if ref in SOCKETS:
                code, comment, rows, srot = SOCKETS[ref]
                import math
                a = math.radians(rot)
                for i, (dx, dy) in enumerate(rows):
                    # KiCad's position file has y up; the footprint offsets are in footprint coordinates (y down)
                    sx = x + dx * math.cos(a) + dy * math.sin(a)
                    sy = y + dx * math.sin(a) - dy * math.cos(a)
                    sref = f"{ref}S{i + 1}"
                    cpl.append([sref, f"{sx:.3f}mm", f"{sy:.3f}mm", "Top", f"{(rot + srot) % 360:.0f}"])
                    bom.setdefault((comment, "PinSocket_1x20_P2.54mm_Vertical", code), []).append(sref)
                continue
            p = parts.get(ref)
            if not p or not p["lcsc"]:
                continue
            fpname = p["footprint"].split(":")[-1]
            bom.setdefault((p["value"], fpname, p["lcsc"]), []).append(ref)  # merged per part below
            r = (rot + rotation_fix(fpname)) % 360
            if ref in centre:
                x, y = centre[ref]
            dx, dy = CPL_SHIFT.get(ref, (0.0, 0.0))
            x, y = x + dx, y + dy
            cpl.append([ref, f"{x:.3f}mm", f"{y:.3f}mm", "Top" if side == "top" else "Bottom", f"{r:.0f}"])
    pos.unlink()

    def refkey(r):
        m = re.match(r"([A-Z]+)(\d+)(.*)", r)
        return (m.group(1), int(m.group(2)), m.group(3)) if m else (r, 0, "")

    merged = {}  # one line per LCSC part and footprint ("100nF" and "100nF 50V" are both C14663)
    for (value, fpname, code), refs in bom.items():
        m = merged.setdefault((fpname, code), [[], []])
        m[0].append(value)
        m[1] += refs
    bom = {(" / ".join(sorted(set(v))), fp, code): refs for (fp, code), (v, refs) in merged.items()}
    with (OUT / "v1.2_bom_jlcpcb.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Comment", "Designator", "Footprint", "LCSC Part #"])
        for (value, fpname, code), refs in sorted(bom.items(), key=lambda kv: refkey(sorted(kv[1], key=refkey)[0])):
            w.writerow([value, ",".join(sorted(refs, key=refkey)), fpname, code])
    with (OUT / "v1.2_cpl_jlcpcb.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
        for row in sorted(cpl, key=lambda r: refkey(r[0])):
            w.writerow(row)

    if step:
        run(["kicad-cli", "pcb", "export", "step", "--subst-models", "--force", "-o", str(OUT / "v1.2.step"), str(PCB)])
    n = sum(len(v) for v in bom.values())
    print(f"BOM lines {len(bom)}, placed parts {n}, CPL rows {len(cpl)}")


if __name__ == "__main__":
    main()
