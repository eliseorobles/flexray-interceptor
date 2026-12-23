#!/usr/bin/env python3
"""Draw the KiCad schematic of board v1.2: one page per function, parts joined by drawn wires.

circuit.py stays the source of the connections. This script says where each part sits and which wires join the
pins (functions page_*). check.py then compares KiCad's netlist of the drawing with circuit.py, so a wrong or a
missing wire is caught.

Coordinates are in grid steps of 1.27 mm, y pointing down.
Output in hardware/: v1.2.kicad_sch (overview) and v1.2-<page>.kicad_sch. Run check.py afterwards.
"""
import copy
import pathlib
import uuid

import circuit
import sexp
from sexp import Sym

HW = pathlib.Path(__file__).resolve().parent.parent / "hardware"
PROJECT = "v1.2"
G = 1.27
GRID = 2.54
DATE = "2026-12-23"

# ------------------------------------------------------------------ custom symbols
# name: dict(left, right, top, bottom, half width in grid steps). left/right: list of (number, name, type) or None
# for a gap; top/bottom: list of (x in grid steps, number, name, type).
CUSTOM = {
    "NCV7383": dict(
        left=[None, None, None, (12, "BM", "bidirectional"), None, (13, "BP", "bidirectional")],
        right=[(2, "TxD", "input"), (3, "TxEN", "input"), (4, "RxD", "output"), (5, "BGE", "input"),
               (6, "STBN", "input"), (7, "SCK", "input"), (8, "SDO", "output"), (9, "CSN", "input"),
               (10, "ERRN", "output")],
        top=[(-4, 14, "VCC", "power_in"), (4, 1, "VIO", "power_in")], bottom=[(0, 11, "GND", "power_in")], w=9),
    "LMR51635": dict(
        left=[(3, "VIN", "power_in"), (2, "EN", "input"), None, None, None, None],
        right=[(6, "CB", "passive"), None, (5, "SW", "power_out"), None, None, (1, "FB", "input")],
        top=[], bottom=[(0, 4, "GND", "power_in")], w=11),
    "DESD1FLEX2SOQ": dict(left=[None, None], right=[], top=[(-2, 1, "L1", "passive"), (2, 2, "L2", "passive")],
                          bottom=[(0, 3, "GND", "passive")], w=4),
    # 24-pin USB-C with every pin separate (KiCad's USB_C_Receptacle stacks VBUS and GND pins), grouped by use
    "USB_C_24": dict(
        left=[("A2", "TX1+", "passive"), ("A3", "TX1-", "passive"), None, ("A11", "RX2+", "passive"),
              ("A10", "RX2-", "passive"), None, ("A4", "VBUS", "passive"), ("A9", "VBUS", "passive"), None,
              ("A8", "SBU1", "passive")],
        right=[("B8", "SBU2", "passive"), ("B4", "VBUS", "passive"), ("B9", "VBUS", "passive"),
               ("A5", "CC1", "passive"), ("B5", "CC2", "passive"), ("A6", "D+", "passive"), ("A7", "D-", "passive"),
               ("B6", "D+", "passive"), ("B7", "D-", "passive"), ("B2", "TX2+", "passive"), ("B3", "TX2-", "passive"),
               ("B11", "RX1+", "passive"), ("B10", "RX1-", "passive")],
        top=[], bottom=[(-9, "A1", "GND", "passive"), (-6, "A12", "GND", "passive"), (-3, "B1", "GND", "passive"),
                        (0, "B12", "GND", "passive"), (3, "S1", "SHIELD", "passive")], w=13),
}


def eff(size=1.27, hide=False, justify=None, bold=False):
    font = [Sym("font"), [Sym("size"), size, size]]
    if bold:
        font.append([Sym("bold"), Sym("yes")])
    e = [Sym("effects"), font]
    if justify:
        e.append([Sym("justify")] + [Sym(j) for j in justify.split()])
    if hide:
        e.append([Sym("hide"), Sym("yes")])
    return e


def custom_symbol(name):
    c = CUSTOM[name]
    rows = max(len(c["left"]), len(c["right"]))
    h, w, ln = (rows + 1) * G, c["w"] * G, 4 * G
    body = [Sym("symbol"), f"{name}_0_1",
            [Sym("rectangle"), [Sym("start"), -w, h], [Sym("end"), w, -h],
             [Sym("stroke"), [Sym("width"), 0.254], [Sym("type"), Sym("default")]],
             [Sym("fill"), [Sym("type"), Sym("background")]]]]
    pins = [Sym("symbol"), f"{name}_1_1"]

    def pin(num, pname, ptype, x, y, ang):
        pins.append([Sym("pin"), Sym(ptype), Sym("line"), [Sym("at"), x, y, ang], [Sym("length"), ln],
                     [Sym("name"), pname, eff()], [Sym("number"), str(num), eff()]])

    for side, lst in ((-1, c["left"]), (1, c["right"])):
        for i, e in enumerate(lst):
            if e:
                pin(*e, side * (w + ln), (rows - 1 - 2 * i) * G, 0 if side < 0 else 180)
    for x, *e in c["top"]:
        pin(*e, x * G, h + ln, 270)
    for x, *e in c["bottom"]:
        pin(*e, x * G, -h - ln, 90)
    return [Sym("symbol"), f"custom:{name}", [Sym("pin_names"), [Sym("offset"), 1.016]],
            [Sym("exclude_from_sim"), Sym("no")], [Sym("in_bom"), Sym("yes")], [Sym("on_board"), Sym("yes")],
            [Sym("property"), "Reference", "U", [Sym("at"), 0, h + 1.27, 0], eff()],
            [Sym("property"), "Value", name, [Sym("at"), 0, -h - 1.27, 0], eff()],
            [Sym("property"), "Footprint", "", [Sym("at"), 0, 0, 0], eff(hide=True)],
            [Sym("property"), "Datasheet", "", [Sym("at"), 0, 0, 0], eff(hide=True)],
            body, pins]


_symbols = {}


def lm4040_symbol():
    """KiCad's LM4040DBZ with pin 3 drawn as a normal pin: KiCad marks it "not connected", TI recommends ground."""
    s = sexp.lib_symbol("Reference_Voltage:LM4040DBZ-2.5")
    s[1] = "custom:LM4040_SOT23"
    for sub in sexp.find(s, "symbol"):
        sub[1] = sub[1].replace("LM4040DBZ-2.5", "LM4040_SOT23")
        for p in sexp.find(sub, "pin"):
            if sexp.first(p, "number")[1] == "3":
                p[1] = Sym("passive")
                sexp.first(p, "at")[1:3] = [-3.81, -2.54]
                p[:] = [x for x in p if not (isinstance(x, list) and x[0] == "hide")]
    return s


def get_symbol(lib_id):
    if lib_id == "custom:LM4040_SOT23" and lib_id not in _symbols:
        _symbols[lib_id] = lm4040_symbol()
    if lib_id not in _symbols:
        _symbols[lib_id] = custom_symbol(lib_id.split(":")[1]) if lib_id.startswith("custom:") else sexp.lib_symbol(lib_id)
    return _symbols[lib_id]


# ------------------------------------------------------------------ drawing helpers
def uid(*parts):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "flexray-v1.2/" + "/".join(map(str, parts))))


ROOT_UUID = str(uuid.uuid5(uuid.NAMESPACE_URL, "flexray-v1.2-root"))
PARTS = {p["ref"]: p for p in circuit.PARTS}
# Rails are drawn as power symbols; the symbol's value is the net name.
RAILS = {"GND": "power:GND", "5V": "power:+5V", "3V3": "power:+3V3", "12V_SYS": "power:+12V"}
_pwr = 0


class Page:
    def __init__(self, key, title, size="A3"):
        self.key, self.title, self.size = key, title, size
        self.pins = {}      # (ref, pin) -> (x, y) in grid steps
        self.placed = []    # (ref, unit, x, y, rot, mirror, field positions)
        self.segs = []      # ((x, y), (x, y))
        self.taps = []      # power symbols' connection points
        self.labels = []    # (net, x, y, direction)
        self.items = []     # finished nodes (power symbols, no-connects, texts)
        self.libs = set()

    # -- parts
    def p(self, ref, x, y, rot=0, mirror=False, unit=1, ref_at=None, val_at=None, value=None):
        """Place a part. ref_at/val_at: (dx, dy, justify) of its texts, in grid steps."""
        part = PARTS[ref]
        sym = get_symbol(part["symbol"])
        self.libs.add(part["symbol"])
        for u, num, _n, _t, px, py, _a, _l in sexp.pins(sym):
            if u not in (0, unit):
                continue
            px, py = px / G, py / G
            for _ in range(rot // 90):
                px, py = -py, px
            if mirror:
                px = -px
            self.pins[(ref, num)] = (round(x + px, 3), round(y - py, 3))
            if part["pins"][num].startswith("NC_"):
                cx, cy = self.pins[(ref, num)]
                self.items.append([Sym("no_connect"), [Sym("at"), cx * G, cy * G], [Sym("uuid"), uid("nc", ref, num)]])
        two = part["symbol"].split(":")[0] == "Device"
        if two and (ref_at is None):
            vertical = self.is_vertical(ref)
            ref_at, val_at = ((2, -1, "left"), (2, 1, "left")) if vertical else ((0, -4, None), (0, -2.2, None))
            if part["symbol"].startswith(("Device:D", "Device:LED")) and vertical:
                ref_at, val_at = (2.5, -1, "left"), (2.5, 1, "left")
        self.placed.append((ref, unit, x, y, rot, mirror, ref_at or (0, -2, None), val_at or (0, 2, None), value))

    def is_vertical(self, ref):
        a, b = self.pins[(ref, "1")], self.pins[(ref, "2")]
        return a[0] == b[0]

    def at(self, pt):
        return self.pins[pt] if isinstance(pt[0], str) else (pt[0], pt[1])

    # -- wires: points are (ref, pin) or (x, y); between points that share no coordinate the wire goes
    #    horizontally first, or vertically first after the marker "v"
    def w(self, *pts):
        cur, vert = None, False
        for q in pts:
            if q == "v":
                vert = True
                continue
            q = self.at(q)
            if cur is not None and q != cur:
                if q[0] != cur[0] and q[1] != cur[1]:
                    mid = (cur[0], q[1]) if vert else (q[0], cur[1])
                    self.segs += [(cur, mid), (mid, q)]
                else:
                    self.segs.append((cur, q))
            cur, vert = q, False

    # -- labels: d = direction the wire leaves the point; n = stub length
    def l(self, net, pt, d="r", n=0):
        x, y = self.at(pt)
        dx, dy = {"r": (1, 0), "l": (-1, 0), "u": (0, -1), "d": (0, 1)}[d]
        e = (x + dx * n, y + dy * n)
        if n:
            self.w((x, y), e)
        self.labels.append((net, e[0], e[1], d))

    # -- power symbols: ground hangs down, supplies stand up; d turns a supply sideways
    def pw(self, net, pt, n=0, d=None):
        global _pwr
        x, y = self.at(pt)
        d = d or ("d" if net == "GND" else "u")
        dx, dy = {"r": (1, 0), "l": (-1, 0), "u": (0, -1), "d": (0, 1)}[d]
        if n:
            self.w((x, y), (x + dx * n, y + dy * n))
        x, y = x + dx * n, y + dy * n
        _pwr += 1
        ref, lib = f"#PWR{_pwr:03d}", RAILS[net]
        self.libs.add(lib)
        self.taps.append((x, y))
        rot = {"u": 0, "l": 90, "r": 270, "d": 0}[d]
        tx, ty = {"u": (0, -2.8), "d": (0, 2.9), "l": (-2.6, 0), "r": (2.6, 0)}[d]
        just = {"l": "right", "r": "left"}.get(d)
        self.items.append(self.symbol(lib, ref, 1, x, y, rot, False,
                                      [("Reference", ref, (x, y), True, None), ("Value", net, (x + tx, y + ty), False, just),
                                       ("Footprint", "", (x, y), True, None), ("Datasheet", "", (x, y), True, None)], ["1"]))

    def gnd(self, *pts, n=0):
        for q in pts:
            self.pw("GND", q, n)

    def text(self, s, x, y, size=1.27, bold=False):
        self.items.append([Sym("text"), s, [Sym("exclude_from_sim"), Sym("no")], [Sym("at"), x * G, y * G, 0],
                           eff(size, justify="left bottom", bold=bold), [Sym("uuid"), uid("text", self.key, s, x, y)]])

    def box(self, x0, y0, x1, y1, title):
        pts = [(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)]
        self.items.append([Sym("polyline"), [Sym("pts")] + [[Sym("xy"), a * G, b * G] for a, b in pts],
                           [Sym("stroke"), [Sym("width"), 0.15], [Sym("type"), Sym("dash")]],
                           [Sym("fill"), [Sym("type"), Sym("none")]], [Sym("uuid"), uid("box", self.key, title)]])
        self.text(title, x0 + 1.5, y0 + 3, 2.0, True)

    # -- output
    def path(self):
        return "/" + ROOT_UUID + ("" if self.key == "root" else "/" + uid("sheet", self.key))

    def symbol(self, lib, ref, unit, x, y, rot, mirror, props, pinnums, bom=True, board=True):
        node = [Sym("symbol"), [Sym("lib_id"), lib], [Sym("at"), x * G, y * G, rot]]
        if mirror:
            node.append([Sym("mirror"), Sym("y")])
        node += [[Sym("unit"), unit], [Sym("exclude_from_sim"), Sym("no")], [Sym("in_bom"), Sym("yes") if bom else Sym("no")],
                 [Sym("on_board"), Sym("yes") if board else Sym("no")], [Sym("dnp"), Sym("no")],
                 [Sym("uuid"), uid("sym", ref, unit)]]
        for name, val, (px, py), hide, just in props:
            # field texts turn and flip with the symbol: undo that, so all texts read left to right
            if just and (rot in (90, 180)) != mirror:
                just = {"left": "right", "right": "left"}[just]
            node.append([Sym("property"), name, val, [Sym("at"), px * G, py * G, 90 if rot in (90, 270) else 0],
                         eff(hide=hide, justify=just)])
        for num in pinnums:
            node.append([Sym("pin"), num, [Sym("uuid"), uid("pin", ref, num)]])
        node.append([Sym("instances"), [Sym("project"), PROJECT,
                     [Sym("path"), self.path(), [Sym("reference"), ref], [Sym("unit"), unit]]]])
        return node

    def junctions(self):
        """A dot wherever three or more wire ends or pins meet, or a wire end touches another wire."""
        ends = {}
        for a, b in self.segs:
            for q in (a, b):
                ends[q] = ends.get(q, 0) + 1
        for q in list(self.pins.values()) + self.taps:
            if q in ends:
                ends[q] += 1
        out = []
        for q, n in ends.items():
            through = sum(1 for a, b in self.segs if q not in (a, b) and
                          ((a[0] == b[0] == q[0] and min(a[1], b[1]) < q[1] < max(a[1], b[1])) or
                           (a[1] == b[1] == q[1] and min(a[0], b[0]) < q[0] < max(a[0], b[0]))))
            if n + 2 * through >= 3:
                out.append(q)
        return out

    def split(self):
        """KiCad joins wires at their ends only: cut every wire where another wire, a pin or a label touches it."""
        pts = {q for seg in self.segs for q in seg} | set(self.pins.values()) | {(x, y) for _n, x, y, _d in self.labels} | set(self.taps)
        done = []
        for a, b in self.segs:
            i = 1 if a[0] == b[0] else 0
            on = sorted(q for q in pts if q[1 - i] == a[1 - i] and min(a[i], b[i]) < q[i] < max(a[i], b[i]))
            lo, hi = min(a, b), max(a, b)
            chain = [lo] + on + [hi]
            done += list(zip(chain, chain[1:]))
        self.segs = sorted(set(done))

    def render(self, page_no, extra=()):
        shared = shared_nets()
        self.split()
        out = [Sym("kicad_sch"), [Sym("version"), 20231120], [Sym("generator"), "flexray_gen_sch"],
               [Sym("generator_version"), "9.0"], [Sym("uuid"), ROOT_UUID if self.key == "root" else uid("file", self.key)],
               [Sym("paper"), self.size],
               [Sym("title_block"), [Sym("title"), f"FlexRay board v1.2 - {self.title}"], [Sym("date"), DATE], [Sym("rev"), "1.2"],
                [Sym("comment"), 1, "Research only, not a safety product. Generated by gen_sch.py."]]]
        body = []
        for ref, unit, x, y, rot, mirror, (rx, ry, rj), (vx, vy, vj), value in self.placed:
            part = PARTS[ref]
            flag = ref.startswith("#")
            tp = part["symbol"].startswith(("Connector:TestPoint", "Mechanical:"))
            nums = [q[1] for q in sexp.pins(get_symbol(part["symbol"])) if q[0] in (0, unit)]
            props = [("Reference", ref, (x + rx, y + ry), flag, rj),
                     ("Value", part["value"], (x + vx, y + vy), flag or part["symbol"].startswith("Connector:TestPoint"), vj),
                     ("Footprint", part["footprint"], (x, y), True, None), ("Datasheet", "", (x, y), True, None),
                     ("LCSC", part["lcsc"], (x, y), True, None), ("Note", part["note"], (x, y), True, None)]
            body.append(self.symbol(part["symbol"], ref, unit, x, y, rot, mirror, props, nums, bom=not (flag or tp), board=not flag))
        for i, (a, b) in enumerate(self.segs):
            body.append([Sym("wire"), [Sym("pts"), [Sym("xy"), a[0] * G, a[1] * G], [Sym("xy"), b[0] * G, b[1] * G]],
                         [Sym("stroke"), [Sym("width"), 0], [Sym("type"), Sym("default")]],
                         [Sym("uuid"), uid("wire", self.key, i)]])
        for x, y in self.junctions():
            body.append([Sym("junction"), [Sym("at"), x * G, y * G], [Sym("diameter"), 0],
                         [Sym("color"), 0, 0, 0, 0], [Sym("uuid"), uid("junction", self.key, x, y)]])
        for i, (net, x, y, d) in enumerate(self.labels):
            ang = {"r": 0, "l": 180, "u": 90, "d": 270}[d]
            if net in shared:
                body.append([Sym("global_label"), net, [Sym("shape"), Sym("bidirectional")], [Sym("at"), x * G, y * G, ang],
                             eff(justify="left" if d in "ru" else "right"), [Sym("uuid"), uid("glabel", self.key, i)],
                             [Sym("property"), "Intersheetrefs", "${INTERSHEET_REFS}", [Sym("at"), x * G, y * G, 0], eff(hide=True)]])
            else:
                body.append([Sym("label"), net, [Sym("at"), x * G, y * G, ang],
                             eff(justify="left bottom" if d in "ru" else "right bottom"), [Sym("uuid"), uid("label", self.key, i)]])
        libs = [Sym("lib_symbols")] + [get_symbol(s) for s in sorted(self.libs)]
        out += [libs] + self.items + body + list(extra)
        if self.key == "root":
            out.append([Sym("sheet_instances"), [Sym("path"), "/", [Sym("page"), "1"]]])
        return out


PAGES = []


def page(key, title, size="A3"):
    s = Page(key, title, size)
    PAGES.append(s)
    return s


_shared = None


def shared_nets():
    """Signal nets that appear on more than one page get global labels, the others local ones."""
    global _shared
    if _shared is None:
        where = {}
        for s in PAGES:
            for ref, num in s.pins:
                where.setdefault(PARTS[ref]["pins"][num], set()).add(s.key)
        _shared = {n for n, k in where.items() if len(k) > 1 and n not in RAILS}
    return _shared


# ------------------------------------------------------------------ pages
def page_power():
    s = page("power", "12 V inputs and 5 V supply")
    s.box(11, 12, 178, 100, "12 V inputs: two independent feeds, joined by diodes")
    for conn, y, f, tvs, d, bleed, side in (("J2", 40, "F1", "D1", "D2", "R1", "A"), ("J6", 76, "F2", "D3", "D4", "R2", "B")):
        s.p(conn, 20, y, 180, ref_at=(-7, -9, "left"), val_at=(-7, -7, "left"))
        s.p(f, 55, y, 90, ref_at=(0, 2.5, None), val_at=(0, 4.3, None))
        s.p(tvs, 70, y + 8, 270)
        s.p(bleed, 84, y + 8)
        s.p(d, 98, y, 180)
        s.w((conn, "2"), (f, "1"))
        s.l(f"VIN_{side}_RAW", (40, y))
        s.w((conn, "1"), (28, y + 2), (28, y + 4))
        s.gnd((28, y + 4))
        s.w((f, "2"), (d, "2"))
        s.w((70, y), (tvs, "1"))
        s.w((84, y), (bleed, "1"))
        s.gnd((tvs, "2"), (bleed, "2"))
        s.w((90, y), (90, y - 6))
        s.l(f"VIN_{side}", (90, y - 6))
    s.l("KCAN_L", ("J2", "3"), "r", 4)
    s.l("KCAN_H", ("J2", "4"), "r", 4)
    s.l("IGN_IN", ("J6", "3"), "r", 4)
    s.w(("D4", "1"), (108, 76), (108, 40))
    s.w(("D2", "1"), (168, 40))
    s.p("C1", 118, 48)
    s.w((118, 40), ("C1", "1"))
    s.gnd(("C1", "2"))
    for x, a, b, mid in ((134, "C2", "C3", "CMID1"), (148, "C4", "C5", "CMID2")):
        s.p(a, x, 48)
        s.p(b, x, 58)
        s.w((x, 40), (a, "1"))
        s.w((a, "2"), (b, "1"))
        s.l(mid, (x, 53))
        s.gnd((b, "2"))
    s.p("TP10", 160, 40, ref_at=(0, -5, None))
    s.p("#FLG01", 126, 40)
    s.pw("12V_SYS", (168, 40))
    s.text("F1/F2: 3 A slow blow. D1/D3: surge clamps, silent at 35 V and with reversed polarity. D2/D4: either feed can fail alone.\n"
           "R1/R2: bleed, so diode leakage does not look like a present input.\n"
           "C2+C3 and C4+C5: two in series, so one cracked capacitor cannot short the 12 V rail. C6-C8 are single: F1/F2 blow.", 13, 98)

    s.box(11, 106, 250, 182, "5 V supply: LMR51635XF synchronous step-down converter, 400 kHz, 5.03 V")
    s.p("U1", 103, 140, ref_at=(-11, -8.5, "left"), val_at=(-6, -8.5, "left"))
    s.w((30, 135), ("U1", "3"))
    s.pw("12V_SYS", (30, 135))
    for r, x in (("C6", 38), ("C7", 49), ("C8", 60)):
        s.p(r, x, 141)
        s.w((x, 135), (r, "1"))
        s.gnd((r, "2"))
    # enable: divider from 12 V, pulled low by the over-voltage comparator (page 3)
    s.p("R88", 72, 141)
    s.p("R89", 72, 151)
    s.p("C40", 82, 151)
    s.w((72, 135), ("R88", "1"))
    s.w(("R88", "2"), ("R89", "1"))
    s.w((72, 146), (82, 146), (82, 137), ("U1", "2"))
    s.w((82, 146), ("C40", "1"))
    s.l("BUCK_EN", (72, 146), "l", 1)
    s.gnd(("R89", "2"), ("C40", "2"))
    s.gnd(("U1", "4"))
    s.p("C9", 126, 134)
    s.w(("U1", "6"), (120, 135), (120, 129), (126, 129), ("C9", "1"))
    s.l("BUCK_BOOT", (120, 129), "l")
    s.w(("C9", "2"), (126, 139))
    s.p("L1", 146, 139, 90)
    s.w(("U1", "5"), ("L1", "1"))
    s.l("BUCK_SW", (127, 139))
    s.w(("L1", "2"), (243, 139))
    s.p("R4", 158, 146)
    s.p("R5", 158, 162)
    s.w((158, 139), ("R4", "1"))
    s.w(("R4", "2"), ("R5", "1"))
    s.w(("U1", "1"), (120, 145), (120, 156), (158, 156))
    s.l("BUCK_FB", (122, 156))
    s.gnd(("R5", "2"))
    for r, x in (("C11", 171), ("C12", 182), ("C14", 193), ("C15", 204), ("C16", 215)):
        s.p(r, x, 146)
        s.w((x, 139), (r, "1"))
        s.gnd((r, "2"))
    s.p("LED3", 227, 146, 90)
    s.p("R6", 227, 156)
    s.w((227, 139), ("LED3", "2"))
    s.w(("LED3", "1"), ("R6", "1"))
    s.l("LED3_K", (227, 151))
    s.gnd(("R6", "2"))
    s.p("TP11", 236, 139, ref_at=(0, -5, None))
    s.p("#FLG02", 209, 139)
    s.pw("5V", (243, 139))
    s.text("Layout follows figure 8-9 of the LMR51635 datasheet (SLUSF64B): C8, C7, C6 across VIN and GND; L1 right at SW;\n"
           "C11, C12, C14-C16 at the L1 output, grounded next to the GND pin; R4, R5 at FB; sense line on the bottom layer. BUCK_EN low (U14, page 3) stops the converter.", 13, 180)


def page_pico():
    s = page("pico", "Raspberry Pi Pico 2 W")
    s.p("U2", 150, 115, ref_at=(-16, -28, "left"), val_at=(9, -28, "left"))
    left = {"1": "CAN_TXD", "2": "CAN_RXD", "4": "BGE_REQ", "5": "STBN", "6": "FR2_TXD", "7": "FR2_TXEN", "9": "FR2_RXD", "10": "WD_SET1_RB",
            "11": "FR3_RXD", "12": "FR3_TXEN", "14": "FR3_TXD", "15": "A_OK", "16": "B_OK", "17": "HWOK_RB",
            "19": "IGN_SENSE", "20": "WDI", "30": "RUN"}
    for num, net in left.items():
        s.l(net, ("U2", num), "l", 4)
    for num, net in {"21": "FR4_TXD", "22": "RELAY_REQ_1", "24": "RELAY_REQ_2", "27": "FR4_RXD", "29": "FR4_TXEN",
                     "31": "FR1_RXD", "32": "FR1_TXEN", "34": "FR1_TXD"}.items():
        s.l(net, ("U2", num), "r", 4)
    # supplies
    s.p("D6", 130, 78, 180)
    s.w(("U2", "39"), "v", ("D6", "1"))
    s.l("VSYS", (135, 78))
    s.p("#FLG03", 142, 78)
    s.w(("D6", "2"), (120, 78))
    s.pw("5V", (120, 78))
    s.w(("U2", "36"), "v", (196, 78))
    s.pw("3V3", (160, 78))
    s.p("C13", 184, 85)
    s.w((184, 78), ("C13", "1"))
    s.gnd(("C13", "2"))
    s.p("TP12", 196, 78, ref_at=(0, -5, None))
    s.gnd(("U2", "3"))
    s.w(("U2", "33"), (172, 133), (172, 136))
    s.gnd((172, 136))
    # LEDs
    for led, r, num, y in (("LED2", "R8", "26", 121),):
        s.p(led, 212, y, 180)
        s.p(r, 228, y, 90)
        s.w((led, "1"), (r, "1"))
        s.l(f"{led}_K", (217, y))
        s.w((r, "2"), (236, y), (236, y + 2))
        s.gnd((236, y + 2))
    s.l("COIL_SENSE", ("U2", "25"), "r", 4)
    s.w(("U2", "26"), (194, 113), (194, 121), ("LED2", "2"))
    s.l("LED2_A", (198, 121))
    s.text("The Pico sits in two 1x20 sockets. GPIO numbers match smnogar/pico-flexray (branch fix-dropouts).\n"
           "D6 feeds the Pico from the board's 5 V. With only USB connected, D6 blocks, so the 5 V rail stays off\n"
           "and the relays stay in bypass.", 92, 165)


def page_link(n, conn, u_car, u_mod, k, q, esd_car, esd_mod, c0, r_txen, r0, d0, tp0, ch_car, ch_mod):
    s = page(f"link{n}", f"FlexRay link {n}")
    car, mod = f"CAR{n}", f"MOD{n}"
    yM, yP, zM, zP = 60, 64, 150, 154      # car pair on top, module pair below
    s.p(conn, 30, 107, 90, ref_at=(6, -1, "left"), val_at=(6, 1.5, "left"))
    car_m, car_p, mod_m, mod_p = ("3", "4", "1", "2") if conn == "J1" else ("5", "6", "2", "3")
    xb = 262                                 # transceivers' x
    s.p(u_car, xb, (yM + yP) // 2, ref_at=(-9, -11, "left"), val_at=(1, 12, "left"))
    s.p(u_mod, xb, (zM + zP) // 2, ref_at=(-9, -11, "left"), val_at=(1, 12, "left"))
    s.w((conn, car_m), "v", (u_car, "12"))
    s.w((conn, car_p), "v", (u_car, "13"))
    s.w((conn, mod_m), "v", (u_mod, "12"))
    s.w((conn, mod_p), "v", (u_mod, "13"))
    for net, y, d in ((f"{car}_M", yM, "u"), (f"{car}_P", yP, "d"), (f"{mod}_M", zM, "u"), (f"{mod}_P", zP, "d")):
        s.l(net, (216, y), "r")
    far = ("the car", "the module") if n == 1 else ("the car", "the module of the second link")
    s.text(f"Car side: towards {far[0]} (firmware channel {ch_car})", 40, 48, 1.8, True)
    s.text(f"Module side: towards {far[1]} (firmware channel {ch_mod})", 40, 138, 1.8, True)
    for i, (y, rot) in enumerate(((yP, 180), (yM, 0), (zP, 180), (zM, 0))):
        s.p(f"TP{tp0 + i}", 46, y, rot, ref_at=(0, 5 if rot else -5, None))
    for esd, y in ((esd_car, yP), (esd_mod, zP)):
        s.p(esd, 64, y + 14, ref_at=(6, -1, "left"), val_at=(6, 1, "left"))
        s.w((esd, "1"), (62, y))
        s.w((esd, "2"), (66, y - 4))
        s.gnd((esd, "3"))
    # relay
    x, y = 150, 107
    s.p(k, x, y, ref_at=(15, -1, "left"), val_at=(15, 1, "left"))
    s.w((k, "7"), (x + 6, yM))                                      # NC2 - car M
    s.p(f"R{r0}", x + 2, 82, 180, ref_at=(-2, -1, "right"), val_at=(-2, 1, "right"))                                    # NO1 - 100 ohm - car M
    s.w((k, "4"), (f"R{r0}", "1"))
    s.w((f"R{r0}", "2"), (x + 2, yM))
    s.l(f"{k}_T1", (x + 2, 90), "l")
    s.w((k, "3"), (x, 118), (x + 38, 118), (x + 38, yP))            # COM1 - car P
    s.w((k, "6"), (x + 8, zM))                                      # COM2 - module M
    s.p(f"R{r0 + 1}", x + 30, 130)                                   # NO2 - 100 ohm - module P
    s.w((k, "5"), (x + 10, 97), (x + 30, 97), (f"R{r0 + 1}", "1"))
    s.l(f"{k}_T2", (x + 12, 97))
    s.w((f"R{r0 + 1}", "2"), (x + 30, zP))
    s.w((k, "2"), (x - 2, 92), (86, 92), (86, zP))                  # NC1 - module P
    # coil: one switch above (Q4/Q5), one below (Q1/Q2), clamp across it
    qh, uh, rg, ch, ds = ("Q4", "U12", "R78", "C39", "D24") if n == 1 else ("Q5", "U13", "R79", "C43", "D25")
    kx, ky = s.pins[(k, "1")]
    s.p(qh, kx - 2, 82, 180, mirror=True, ref_at=(4, -9, "left"), val_at=(4, -7, "left"))
    s.pw("5V", (qh, "2"))
    s.w((k, "1"), (qh, "3"))
    s.l(f"{k}_HI", (kx, 97))
    s.p(rg, 130, 76, 180)
    s.pw("5V", (rg, "2"))
    s.p(uh, 114, 82, ref_at=(-13, -7, "left"), val_at=(-13, -5, "left"))
    s.w((uh, "4"), (qh, "1"))
    s.w((130, 82), (rg, "1"))
    s.l(f"{qh}_G", (131, 82))
    s.l(f"RELAY_RQ_{n}", (uh, "1"), "l", 1)
    s.w((uh, "2"), (100, 84), (100, 94))
    s.p("R98" if n == 1 else "R99", 100, 97, ref_at=(-2, -1, "right"), val_at=(-2, 1, "right"))
    s.l("HWOK", (100, 84), "l")
    s.gnd(("R98" if n == 1 else "R99", "2"))
    s.gnd((uh, "3"))
    s.p(ch, 123, 71, ref_at=(2, 0, "left"), val_at=(2, 2, "left"))
    s.w((uh, "5"), (114, 68), (ch, "1"))
    s.pw("3V3", (114, 68), 2, "l")
    s.gnd((ch, "2"))
    s.p(ds, 134, 88, ref_at=(0, -3.4, None), val_at=(0, -1.7, None))
    s.w((ds, "2"), (kx, 88))
    s.l("COIL_OR", (ds, "1"), "l", 1)
    s.p(q, x - 10, 126, ref_at=(4, -1, "left"), val_at=(4, 1, "left"))
    s.w((k, "8"), (q, "3"))
    s.gnd((q, "2"))
    dd, dz = f"D{d0}", f"D{d0 + 1}"
    s.p(dd, 122, 112, 270)
    s.p(dz, 122, 103, 90)
    s.w((142, 117), (122, 117), (dd, "2"))
    s.w((dd, "1"), (dz, "1"))
    s.l(f"{k}_CLAMP", (122, 107), "l")
    s.w((dz, "2"), (122, 95), (kx, 95))
    s.l(f"{k}_COIL", (126, 117))
    rg, rp = f"R{r0 + 2}", f"R{r0 + 3}"
    s.p(rg, 116, 126, 90)
    s.p(rp, 128, 133)
    s.w((rg, "2"), (q, "1"))
    s.w((128, 126), (rp, "1"))
    s.l(f"{q}_G", (129, 126))
    s.gnd((rp, "2"))
    s.l(f"RELAY_{n}", (rg, "1"), "l", 3)
    s.text(f"{k} without power (as drawn): car and module joined directly, no termination added.\n"
           f"{k} powered: the link is split; R{r0} terminates the car side, R{r0 + 1} the module side.\n"
           f"{dd}+{dz} let the coil current fall fast, so the relay drops out quickly.\n"
           f"Two switches in series: {qh} (RELAY_REQ_{n} AND HWOK, {uh}) above the coil and {q} (RELAY_{n}) below it. One\n"
           f"shorted part or coil wire cannot hold the link split. {ds} reads back whether {qh} is on (COIL_SENSE).", 88, 184)
    # transceiver supplies and logic
    for u, uy, ch, c, r in ((u_car, 62, ch_car, c0, r_txen), (u_mod, 152, ch_mod, c0 + 3, r_txen + 1)):
        top = uy - 20
        s.w((u, "14"), (xb - 4, top), (xb - 38, top))
        s.pw("5V", (xb - 38, top))
        s.p(f"C{c}", xb - 16, top + 4)
        s.p(f"C{c + 1}", xb - 28, top + 4)
        for cc, cx in ((f"C{c}", xb - 16), (f"C{c + 1}", xb - 28)):
            s.w((cx, top), (cc, "1"))
            s.gnd((cc, "2"))
        s.w((u, "1"), (xb + 4, top), (xb + 18, top))
        s.pw("3V3", (xb + 10, top))
        s.p(f"C{c + 2}", xb + 18, top + 4)
        s.w((xb + 18, top), (f"C{c + 2}", "1"))
        s.gnd((f"C{c + 2}", "2"))
        s.gnd((u, "11"))
        s.l(f"{ch}_TXD", (u, "2"), "r", 3)
        s.l(f"{ch}_RXD", (u, "4"), "r", 3)
        s.l(f"RELAY_{n}", (u, "5"), "r", 3)
        s.l("STBN", (u, "6"), "r", 3)
        s.p(f"R{r}", xb + 36, uy - 13, 180)
        s.pw("3V3", (f"R{r}", "2"))
        s.w((u, "3"), (xb + 40, uy - 6))
        s.w((f"R{r}", "1"), (xb + 36, uy - 6))
        s.l(f"{ch}_TXEN", (xb + 40, uy - 6))
    if n == 2:
        for num, net, dy, d in (("4", "AUX_H", -5, "u"), ("1", "AUX_L", 5, "d")):
            px, py = s.pins[(conn, num)]
            s.w((conn, num), (px, py + dy), (px - 4, py + dy))
            s.l(net, (px - 4, py + dy), "l")


def page_monitor():
    s = page("monitor", "Voltage monitor")
    s.box(11, 12, 206, 196, "Four comparators: input A, input B, 12 V rail, 5 V rail")
    for i, (unit, plus, minus, out_pin, src, sns, out, base, cap, dio) in enumerate((
            (1, "5", "4", "2", "VIN_A", "SNS_A", "A_OK", 40, "C35", "D11"),
            (2, "7", "6", "1", "VIN_B", "SNS_B", "B_OK", 45, "C36", "D12"),
            (3, "11", "10", "13", "12V_SYS", "SNS_RAIL", "RAIL_OK", 50, "C37", "D13"),
            (4, "9", "8", "14", "5V", "SNS_5V", "V5_OK", 55, "C38", "D14"))):
        y = 42 + 42 * i
        rt, rb, rh, rpu, rpd = (f"R{base + j}" for j in range(5))
        s.p("U8", 124, y, unit=unit, ref_at=(1, -5, "left"), val_at=(1, 5, "left"))
        s.p(rt, 38, y - 2, 90)
        s.w((rt, "2"), ("U8", plus))
        if src in RAILS:
            s.w((rt, "1"), (30, y - 2))
            s.pw(src, (30, y - 2))
        else:
            s.l(src, (rt, "1"), "l", 3)
        s.p(rb, 52, y + 6)
        s.p(cap, 66, y + 6)
        s.p(dio, 80, y + 6, 270)
        for r, x in ((rb, 52), (cap, 66), (dio, 80)):
            s.w((x, y - 2), (r, "1"))
            s.gnd((r, "2"))
        s.l(sns, (92, y - 2))
        s.w(("U8", minus), (112, y + 2))
        s.l("VREF", (112, y + 2), "l")
        s.p(rh, 124, y - 10, 270)
        s.w((110, y - 2), (110, y - 10), (rh, "2"))
        s.w((rh, "1"), (138, y - 10), (138, y))
        end = 176
        s.w(("U8", out_pin), (end, y))
        s.l(out, (end, y))
        if out in ("A_OK", "B_OK"):
            s.p(rpu, 150, y - 7, 180)
            s.w((rpu, "1"), (150, y))
            s.pw("3V3", (rpu, "2"))
        else:
            s.p(rpu, 150, y - 7)
            s.w((rpu, "2"), (150, y))
            s.pw("5V", (rpu, "1"))
            s.p(rpd, 150, y + 7)
            s.w((150, y), (rpd, "1"))
            s.gnd((rpd, "2"))
    s.p("JP2", 168, 133, ref_at=(3, 0, "left"), val_at=(3, 2, "left"))
    s.w((164, 126), ("JP2", "1"))
    s.gnd(("JP2", "2"))
    s.text("12 V channels switch at about 10.4 V rising / 9.9 V falling, the 5 V channel at 4.86 / 4.84 V. Outputs are open collector.\n"
           "RAIL_OK and V5_OK are pulled up from 5 V, so they are low whenever 5 V is missing.\n"
           "Cap on JP2 (LISTEN): the board can never transmit or open a relay.", 13, 194)
    s.box(212, 12, 319, 88, "Comparator supply and 2.5 V reference")
    y = 45
    s.p("R33", 230, y, 90)
    s.w((222, y), ("R33", "1"))
    s.pw("12V_SYS", (222, y))
    s.p("D22", 242, y + 8, 270)
    s.p("C32", 256, y + 8)
    s.p("U8", 274, y + 14, unit=5, ref_at=(1, -1, "left"), val_at=(1, 1, "left"))
    s.p("R34", 294, y + 8)
    s.p("U9", 294, y + 28, 90, ref_at=(4, -1, "left"), val_at=(4, 1, "left"))
    s.w(("R33", "2"), (294, y), ("R34", "1"))
    for r, x in (("D22", 242), ("C32", 256)):
        s.w((x, y), (r, "1"))
        s.gnd((r, "2"))
    s.w(("U8", "3"), (272, y))
    s.gnd(("U8", "12"))
    s.l("CMP_VCC", (260, y))
    s.p("#FLG04", 249, y)
    s.w(("R34", "2"), ("U9", "1"))
    s.w((294, y + 18), (302, y + 18))
    s.l("VREF", (302, y + 18))
    s.w(("U9", "2"), ("U9", "3"))
    s.gnd(("U9", "2"))
    s.text("R33 and D22 keep the LM2901 below its 36 V limit\nwhile D1/D3 clamp a surge on the 12 V input.", 214, 87)
    page_monitor_ov(s)


def page_monitor_ov(s):
    s.box(212, 92, 319, 197, "Over-voltage cut-off on 5 V")
    s.p("U14", 270, 121, unit=2, ref_at=(1, -5, "left"), val_at=(1, 5, "left"))
    s.p("U14", 270, 147, unit=1, ref_at=(1, -5, "left"), val_at=(1, 5, "left"))
    s.p("R90", 226, 118)
    s.p("R91", 226, 130)
    s.p("C42", 238, 130)
    s.pw("5V", ("R90", "1"))
    s.w(("R90", "2"), ("R91", "1"))
    s.w((226, 123), (250, 123), ("U14", "6"))
    s.w((238, 123), ("C42", "1"))
    s.w((250, 123), (250, 149), ("U14", "2"))
    s.l("SNS_OV", (227, 123))
    s.gnd(("R91", "2"), ("C42", "2"))
    s.p("R92", 244, 107, 90)
    s.l("VREF", ("R92", "1"), "l", 2)
    s.w(("R92", "2"), (256, 107), (256, 119), ("U14", "5"))
    s.w((256, 119), (256, 145), ("U14", "3"))
    s.l("OV_REF", (256, 113), "r")
    s.p("R93", 268, 107, 90)
    s.w((256, 107), ("R93", "1"))
    s.p("D26", 290, 107, 180)
    s.w(("R93", "2"), ("D26", "2"))
    s.l("OV_HOLD", (276, 107))
    s.w(("D26", "1"), (298, 107), (298, 121))
    s.w(("U14", "7"), (300, 121))
    s.l("BUCK_EN", (300, 121))
    s.w(("U14", "1"), (292, 147))
    s.l("RAIL_OK", (292, 147))
    s.p("U14", 296, 169, unit=3, ref_at=(1, -1, "left"), val_at=(1, 1, "left"))
    s.p("C41", 276, 168)
    s.p("D27", 252, 161, 180)
    s.p("D28", 252, 171, 180)
    s.w(("D27", "1"), (276, 161), (294, 161), ("U14", "8"))
    s.w(("D28", "1"), (264, 171), (264, 161))
    s.w((276, 161), ("C41", "1"))
    s.p("C44", 276, 180)
    s.w(("C41", "2"), ("C44", "1"))
    s.l("OV_MID", (276, 174), "l")
    s.l("CMP_VCC", ("D27", "2"), "l", 2)
    s.pw("5V", ("D28", "2"), 2, "l")
    s.l("OV_VCC", (279, 161))
    s.p("#FLG05", 289, 161)
    s.gnd(("U14", "4"), ("C44", "2"))
    s.p("C45", 262, 134)
    s.w((256, 129), (262, 129), ("C45", "1"))
    s.gnd(("C45", "2"))
    s.text("Trips at 5.32 V: stops the converter and forces bypass.\n"
           "R93 and D26 keep it off until 5 V has fallen to about 2.4 V.\n"
           "Supplied through D27 before 5 V rises. If CMP_VCC is lost, D28 keeps it alive and the lost VREF trips it.\n"
           "It cannot stop a shorted switch inside U1.", 214, 195)


def page_safety():
    s = page("safety", "Watchdog and hardware gating")
    s.box(11, 12, 124, 104, "Watchdog: stops the board when the firmware hangs")
    s.p("U7", 72, 48, ref_at=(7, -6, "left"), val_at=(7, 7, "left"))
    s.w(("U7", "1"), (72, 32))
    s.w(("U7", "10"), (74, 32))
    s.w((72, 32), (92, 32))
    s.pw("3V3", (82, 32))
    s.p("C31", 92, 37)
    s.w((92, 32), ("C31", "1"))
    s.gnd(("C31", "2"), ("U7", "5"))
    s.w(("U7", "7"), (24, 42))
    s.l("WDI", (24, 42), "l")
    s.p("TP14", 40, 42, ref_at=(0, -5, None))
    s.p("R64", 30, 49)
    s.w((30, 42), ("R64", "1"))
    s.gnd(("R64", "2"))
    s.p("C30", 46, 55)
    s.w(("U7", "2"), (46, 48), ("C30", "1"))
    s.l("WD_CWD", (47, 48))
    s.gnd(("C30", "2"))
    s.pw("3V3", ("U7", "3"), 2, "l")
    s.w(("U7", "6"), (62, 52), (62, 78), (34, 78))
    s.p("R30", 34, 73)
    s.p("R31", 34, 84)
    s.w(("R30", "2"), ("R31", "1"))
    s.pw("5V", ("R30", "1"))
    s.gnd(("R31", "2"))
    s.l("WD_SET1", (46, 78))
    s.p("R35", 76, 78, 90)
    s.w((62, 78), ("R35", "1"))
    s.l("WD_SET1_RB", ("R35", "2"), "r", 3)
    s.p("R32", 104, 40, 180)
    s.pw("3V3", ("R32", "2"))
    s.w(("R32", "1"), (104, 48))
    s.p("JP1", 106, 60, ref_at=(0, -4, None), val_at=(0, -2.5, None))
    s.w((98, 48), (98, 60), ("JP1", "1"))
    s.l("RUN", ("JP1", "2"), "r", 2)
    s.text("The Pico must toggle WDI inside the watchdog window. If not, WDO goes low:\n"
           "the relays fall back to bypass and, through JP1, the Pico restarts.\n"
           "Without 5 V (USB only), SET1 is low and the watchdog is off.", 13, 102)

    s.box(130, 12, 319, 104, "HWOK: everything healthy = watchdog AND 12 V rail AND 5 V rail")
    s.p("U10", 180, 48, ref_at=(3, -7, "left"), val_at=(3, 7, "left"))
    s.w(("U7", "8"), ("U10", "1"))
    s.l("WDO", (134, 48))
    s.p("TP15", 146, 48, ref_at=(0, -5, None))
    s.l("V5_OK", ("U10", "6"), "l", 3)
    s.l("RAIL_OK", ("U10", "3"), "l", 3)
    s.w(("U10", "5"), (180, 32), (200, 32))
    s.pw("3V3", (190, 32))
    s.p("C33", 200, 37)
    s.w((200, 32), ("C33", "1"))
    s.gnd(("C33", "2"), ("U10", "2"))
    s.w(("U10", "4"), (240, 48))
    s.l("HWOK", (212, 48))
    s.p("TP13", 206, 48, ref_at=(0, -5, None))
    s.p("R94", 224, 57)
    s.w((224, 48), ("R94", "1"))
    s.gnd(("R94", "2"))
    s.p("R60", 252, 48, 90)
    s.w((240, 48), ("R60", "1"))
    s.l("HWOK_RB", ("R60", "2"), "r", 3)
    s.p("U11", 266, 74, unit=4, ref_at=(-2, -5, "left"), val_at=(-2, 5, "left"))
    s.p("R100", 246, 76, 90)
    s.w((236, 48), (236, 76), ("R100", "1"))
    s.w(("R100", "2"), ("U11", "13"))
    s.w((253, 76), (253, 72), ("U11", "12"))
    s.l("HWOK_L", (253, 72), "u")
    s.p("LED4", 284, 81, 90)
    s.p("R65", 284, 91)
    s.w(("U11", "11"), (284, 74), ("LED4", "2"))
    s.l("HWOK_LED", (273, 74))
    s.w(("LED4", "1"), ("R65", "1"))
    s.l("LED4_K", (284, 86))
    s.gnd(("R65", "2"))

    s.box(11, 110, 210, 222, "Gating: the Pico only asks, the hardware decides")
    for unit, a, b, o, y, req, out, rpd, tp in ((1, "2", "1", "3", 134, "BGE_REQ", "BGE", "R61", "TP16"),
                                                (2, "4", "5", "6", 164, "RELAY_REQ_1", "RELAY_1", "R62", "TP17"),
                                                (3, "9", "10", "8", 194, "RELAY_REQ_2", "RELAY_2", "R63", "TP18")):
        s.p("U11", 92, y, unit=unit, ref_at=(-2, -5, "left"), val_at=(-2, 5, "left"))
        rs, gate = {"R61": ("R95", "BGE_RQ"), "R62": ("R96", "RELAY_RQ_1"), "R63": ("R97", "RELAY_RQ_2")}[rpd]
        s.p(rs, 36, y - 2, 90)
        s.l(req, (rs, "1"), "l", 1)
        if unit == 1:  # the request goes to pin 2, HWOK to pin 1, away from the output
            s.w((rs, "2"), (66, y - 2), (66, y + 2), ("U11", a))
        else:
            s.w((rs, "2"), ("U11", a))
        if unit == 1:
            s.l(gate, (56, y - 2))
        else:
            s.l(gate, (60, y - 2), "u", 2)
        s.p(rpd, 50, y + 5)
        s.w((50, y - 2), (rpd, "1"))
        s.gnd((rpd, "2"))
        s.w(("U11", o), (164, y))
        s.l(out, (164, y))
        s.p(tp, 108, y, ref_at=(0, -5, None))
    s.w(("U11", "1"), (76, 132))
    s.l("HWOK", (76, 132), "l")
    s.w((118, 134), (118, 150), (72, 150), (72, 196), ("U11", "10"))
    s.w((72, 166), ("U11", "5"))
    for led, r, y in (("LED5", "R66", 164), ("LED6", "R67", 194)):
        s.p(led, 134, y + 7, 90)
        s.p(r, 134, y + 16)
        s.w((134, y), (led, "2"))
        s.w((led, "1"), (r, "1"))
        s.l(f"{led}_K", (134, y + 12))
        s.gnd((r, "2"))
    s.text("BGE = BGE_REQ AND HWOK: general permission.\nRELAY_n = RELAY_REQ_n AND BGE: lower switch of relay n\nand the transmitters of link n only.\n"
           "R61-R63 hold the requests low while the Pico starts. R95-R97: if a\nsolder bridge joins HWOK to a request, U10 wins and HWOK still releases.", 136, 127)
    s.box(216, 110, 319, 160, "Supply of U11, ground test point")
    s.p("U11", 240, 137, unit=5, ref_at=(5, -1, "left"), val_at=(5, 1, "left"))
    s.w(("U11", "14"), (240, 122), (264, 122))
    s.pw("3V3", (252, 122))
    s.p("C34", 264, 128)
    s.w((264, 122), ("C34", "1"))
    s.gnd(("C34", "2"), ("U11", "7"))
    for t, x in (("TP19", 280), ("TP20", 294), ("TP21", 308)):
        s.p(t, x, 132, ref_at=(0, -5, None))
        s.gnd((t, "1"))
    s.box(216, 164, 319, 198, "Read-back of the upper coil switches (Q4, Q5)")
    s.p("R86", 246, 176, 90)
    s.p("R87", 258, 184)
    s.l("COIL_OR", ("R86", "1"), "l", 3)
    s.w(("R86", "2"), (264, 176))
    s.w((258, 176), ("R87", "1"))
    s.l("COIL_SENSE", (264, 176))
    s.gnd(("R87", "2"))
    s.text("High (about 3 V) while Q4 or Q5\nfeeds a relay coil. Must be low\nbefore any request.", 280, 190)


def page_comma():
    s = page("comma", "Comma connector and ignition")
    s.box(11, 12, 319, 112, "OBD-C connector to the comma device. It carries 12 V and is NOT a USB port")
    s.p("J5", 193, 60, ref_at=(-13, -15.5, "left"), val_at=(-7, -15.5, "left"))
    for num, net in (("A2", "KCAN_H"), ("A3", "KCAN_L"), ("A11", "CAN1_H"), ("A10", "CAN1_L")):
        s.l(net, ("J5", num), "l", 4)
    s.p("F3", 122, 60, 90)
    s.w((108, 60), ("F3", "1"))
    s.pw("12V_SYS", (108, 60))
    s.w(("F3", "2"), ("J5", "A4"))
    s.p("D23", 148, 68, 270)
    s.w((148, 60), ("D23", "1"))
    s.gnd(("D23", "2"))
    s.w(("J5", "A9"), (172, 62), (172, 60))
    s.l("COMMA_12V", (134, 60))
    s.p("R80", 164, 74)
    s.w(("J5", "A8"), (164, 66), ("R80", "1"))
    s.l("SBU1", (165, 66))
    s.gnd(("R80", "2"))
    y = s.pins[("J5", "A1")][1] + 2
    for num in ("A1", "A12", "B1", "B12", "S1"):
        s.w(("J5", num), (s.pins[("J5", num)][0], y))
    xs = sorted(s.pins[("J5", num)][0] for num in ("A1", "A12", "B1", "B12", "S1"))
    for a, b in zip(xs, xs[1:]):
        s.w((a, y), (b, y))
    s.gnd((190, y))
    s.text("CAN 0 of the comma = K-CAN (A2/A3). CAN 1 (A11/A10) = our link, below. CAN 2 stays open: the comma may forward it to K-CAN. F3 is the fuse of the comma cable, D23 clamps surges for the comma.\n"
           "VBUS uses A4 and A9 only: a plug joins its VBUS pins, so this works in both directions. B4/B9 are open.", 13, 110)
    s.box(11, 118, 245, 196, "Ignition: switched 12 V from the car, to the Pico and to the comma")
    s.p("D20", 48, 150, 180)
    s.l("IGN_IN", ("D20", "2"), "l", 3)
    s.p("R81", 118, 150, 90)
    s.w(("D20", "1"), ("R81", "1"))
    s.l("IGN", (56, 150))
    s.p("R84", 72, 160)
    s.w((72, 150), ("R84", "1"))
    s.p("R85", 72, 178)
    s.w(("R84", "2"), ("R85", "1"))
    s.l("IGN_SENSE", (62, 169), "l")
    s.p("D21", 94, 169, 90, mirror=True, ref_at=(3, -1, "left"), val_at=(3, 1, "left"))
    s.w((62, 169), (72, 169), ("D21", "3"))
    s.pw("3V3", ("D21", "2"))
    s.gnd(("D21", "1"), ("R85", "2"))
    s.p("Q3", 150, 150, ref_at=(4, -1, "left"), val_at=(4, 1, "left"))
    s.w(("R81", "2"), ("Q3", "1"))
    s.p("R82", 134, 157)
    s.w((134, 150), ("R82", "1"))
    s.l("Q3_B", (136, 150))
    s.gnd(("R82", "2"), ("Q3", "2"))
    s.p("R83", 152, 138, 180)
    s.w(("Q3", "3"), ("R83", "1"))
    s.l("Q3_C", (152, 143))
    s.w(("R83", "2"), (152, 126), (240, 126), (240, 48), ("J5", "B8"))
    s.l("SBU2", (212, 48))
    s.text("Ignition on: Q3 pulls SBU2 low, which the comma reads as ignition. R84/R85 divide 9-16 V to 2.7-4.9 V; D21 clamps it to 3.3 V.", 13, 194)
    s.box(248, 118, 319, 196, "CAN link to the comma (panda bus 1)")
    s.p("U15", 280, 147, ref_at=(2, -7.5, "left"), val_at=(1, 7, "left"))
    s.l("CAN_TXD", ("U15", "1"), "l", 6)
    s.l("CAN_RXD", ("U15", "4"), "l", 3)
    s.p("R101", 267, 138, 180)
    s.w(("R101", "1"), (267, s.pins[("U15", "1")][1]))
    s.pw("3V3", ("R101", "2"))
    s.pw("3V3", ("U15", "5"), 3, "l")
    s.w(("U15", "8"), (268, s.pins[("U15", "8")][1]), (268, 156), (280, 156))
    s.w(("U15", "2"), (280, 156))
    s.gnd((280, 156))
    top = s.pins[("U15", "3")][1] - 7
    s.w(("U15", "3"), (280, top), (307, top))
    s.pw("5V", (280, top))
    for ref, cx in (("C62", 290), ("C64", 307)):
        s.p(ref, cx, top + 4)
        s.w((cx, top), (ref, "1"))
        s.gnd((ref, "2"))
    s.p("C63", 256, 161)
    s.pw("3V3", ("C63", "1"))
    s.gnd((("C63", "2")))
    s.p("R102", 303, 151)
    hy, ly = s.pins[("U15", "7")][1], s.pins[("U15", "6")][1]
    s.w(("U15", "7"), (298, hy), (298, 147), (303, 147), ("R102", "1"))
    s.w(("U15", "6"), (298, ly), (298, 155), (303, 155), ("R102", "2"))
    s.l("CCAN_H", (303, 147), "r", 3)
    s.l("CCAN_L", (303, 155), "r", 3)
    for ref, y, k in (("JP4", 169, "H"), ("JP3", 181, "L")):
        s.p(ref, 284, y, ref_at=(-3, -3, "right"), val_at=(3, -3, "left"))
        s.l(f"CCAN_{k}", (ref, "1"), "l", 3)
        s.l(f"AUX_{k}", (ref, "3"), "r", 3)
        s.w((ref, "2"), (284, y + 5), (281, y + 5))
        s.l(f"CAN1_{k}", (281, y + 5), "l")
    s.text("JP3, JP4 are closed 1-2 in copper: J3's AUX pins lead nowhere.\nSecond car CAN bus: cut 1-2, solder 2-3, on both.", 250, 194)


def root_page():
    s = Page("root", "Overview", "A4")
    s.text("FlexRay board v1.2", 14, 22, 5, True)
    s.text("Sits between the car and a module on its FlexRay bus. Without power, or when the watchdog or a supply monitor trips, relays join the\n"
           "two sides directly. Only when the firmware runs and all supplies are good can the board split a link and transmit.", 14, 33, 1.6)
    boxes = {"power": (14, 48), "monitor": (84, 48), "safety": (154, 48), "pico": (14, 84), "link1": (84, 84),
             "link2": (154, 84), "comma": (14, 120)}
    notes = {
        "power": "J2, J6 -> fuses, diodes -> 12 V rail -> 5 V",
        "monitor": "Compares inputs and rails with a 2.5 V reference",
        "safety": "HWOK, then the gates for BGE and the relays",
        "pico": "Firmware: receives, changes and sends frames",
        "link1": "J1: first link. Channels FR1, FR2",
        "link2": "J3: second link and AUX CAN (to JP3, JP4). Channels FR3, FR4",
        "comma": "J5: K-CAN, CAN link, 12 V, ignition"}
    extra = []
    for i, pg in enumerate(PAGES):
        x, y = boxes[pg.key]
        w, h = 62, 24
        extra.append([Sym("sheet"), [Sym("at"), x * G, y * G], [Sym("size"), w * G, h * G], [Sym("exclude_from_sim"), Sym("no")],
                      [Sym("in_bom"), Sym("yes")], [Sym("on_board"), Sym("yes")], [Sym("dnp"), Sym("no")],
                      [Sym("stroke"), [Sym("width"), 0.1524], [Sym("type"), Sym("solid")]],
                      [Sym("fill"), [Sym("color"), 0, 0, 0, 0]], [Sym("uuid"), uid("sheet", pg.key)],
                      [Sym("property"), "Sheetname", pg.key, [Sym("at"), x * G, (y - 0.6) * G, 0], eff(1.27, justify="left bottom")],
                      [Sym("property"), "Sheetfile", f"{PROJECT}-{pg.key}.kicad_sch", [Sym("at"), x * G, (y + h + 0.6) * G, 0],
                       eff(1.27, justify="left top")],
                      [Sym("instances"), [Sym("project"), PROJECT, [Sym("path"), "/" + ROOT_UUID, [Sym("page"), str(i + 2)]]]]])
        s.text(f"Page {i + 2}: {pg.title}", x + 2, y + 10, 1.6, True)
        s.text(notes[pg.key], x + 2, y + 18, 1.27)
    for i in range(1, 5):
        s.p(f"H{i}", 78 + 12 * i, 134, ref_at=(0, -5, None), val_at=(0, 4, None))
    for i in range(1, 4):
        s.p(f"FID{i}", 78 + 12 * i, 148, ref_at=(0, -5, None), val_at=(0, 4, None))
    s.text("Mounting holes", 86, 126, 1.6, True)
    return s, extra


def draw():
    page_power()
    page_monitor()
    page_safety()
    page_pico()
    page_link(1, "J1", "U3", "U4", "K1", "Q1", "D7", "D8", 50, 20, 70, 15, 30, "FR1", "FR2")
    page_link(2, "J3", "U5", "U6", "K2", "Q2", "D9", "D10", 56, 22, 74, 17, 34, "FR3", "FR4")
    page_comma()


def check_pins_covered():
    """Every pin in circuit.py exists on its symbol and the other way round, and every part is drawn."""
    errors = []
    for p in circuit.PARTS:
        sym_pins = {q[1] for q in sexp.pins(get_symbol(p["symbol"]))}
        extra, missing = set(p["pins"]) - sym_pins, sym_pins - set(p["pins"])
        if extra:
            errors.append(f"{p['ref']}: pins not on symbol {sorted(extra)}")
        if missing:
            errors.append(f"{p['ref']}: symbol pins without a net {sorted(missing)}")
    return errors


def write_tables(outdir):
    libs = sorted({p["symbol"].split(":")[0] for p in circuit.PARTS} - {"custom"} | {"power"})
    rows = [f'  (lib (name "{n}")(type "KiCad")(uri "${{KICAD9_SYMBOL_DIR}}/{n}.kicad_sym")(options "")(descr ""))'
            for n in libs]
    rows.append('  (lib (name "custom")(type "KiCad")(uri "${KIPRJMOD}/custom.kicad_sym")(options "")(descr "v1.2 custom symbols"))')
    (outdir / "sym-lib-table").write_text("(sym_lib_table\n  (version 7)\n" + "\n".join(rows) + "\n)\n")
    lib = [Sym("kicad_symbol_lib"), [Sym("version"), 20231120], [Sym("generator"), "flexray_gen_sch"]]
    for name in [*CUSTOM, "LM4040_SOT23"]:
        s = copy.deepcopy(get_symbol(f"custom:{name}"))
        s[1] = name
        lib.append(s)
    (outdir / "custom.kicad_sym").write_text(sexp.dump(lib) + "\n")
    pro = outdir / f"{PROJECT}.kicad_pro"
    if not pro.exists():
        pro.write_text('{"meta": {"filename": "%s.kicad_pro", "version": 1}}\n' % PROJECT)


def main(outdir=HW):
    write_tables(outdir)
    errs = check_pins_covered()
    draw()
    root, extra = root_page()
    drawn = {(ref, num) for s in PAGES for ref, num in s.pins}
    errs += [f"not drawn: {p['ref']}.{num}" for p in circuit.PARTS for num in p["pins"] if (p["ref"], num) not in drawn]
    if errs:
        raise SystemExit("\n".join(errs))
    (outdir / f"{PROJECT}.kicad_sch").write_text(sexp.dump(root.render(1, extra)) + "\n")
    for i, s in enumerate(PAGES):
        (outdir / f"{PROJECT}-{s.key}.kicad_sch").write_text(sexp.dump(s.render(i + 2)) + "\n")
    print(f"wrote {len(PAGES) + 1} schematic pages to {outdir}")


if __name__ == "__main__":
    import sys
    main(pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else HW)
