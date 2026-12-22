#!/usr/bin/env python3
"""Checks for board v1.2. Exit code 1 on any failure.

1. KiCad ERC: only known, explained violations allowed.
2. The netlist KiCad exports from the schematic equals circuit.py exactly.
3. Board: pad nets, vias in pads, track widths, copper in the buck area, KiCad DRC.
4. Design rules from docs/design.md, checked on the circuit (relays, gating, pull-ups, cable, firmware pins).
"""
import json
import os
import pathlib
import re
import subprocess
import sys
import tempfile

import circuit
import sexp

SCRIPTS = pathlib.Path(__file__).resolve().parent
HW = SCRIPTS.parent / "hardware"
SCH = HW / "v1.2.kicad_sch"
PCB = HW / "v1.2.kicad_pcb"
FIRMWARE = pathlib.Path(os.environ.get("PICO_FLEXRAY_DIR", SCRIPTS.parent / "external/pico-flexray"))
ALLOWED_ERC = {
    # The Pico symbol marks GND and AGND as power outputs; on the module both are ground.
    ("pin_to_pin", "U2 Pin 3", "U2 Pin 33"),
}

failures = []


def fail(msg):
    failures.append(msg)
    print("FAIL", msg)


def ok(msg):
    print("ok  ", msg)


def run(cmd):
    return subprocess.run(cmd, capture_output=True, text=True, timeout=600)


# ------------------------------------------------------------------ 1. ERC
def check_erc(tmp):
    rpt = tmp / "erc.txt"
    run(["kicad-cli", "sch", "erc", "--severity-all", "-o", str(rpt), str(SCH)])
    text = rpt.read_text()
    blocks = re.split(r"\n(?=\[)", text)
    bad = 0
    for b in blocks:
        m = re.match(r"\[(\w+)\]", b)
        if not m:
            continue
        kind = m.group(1)
        syms = tuple(re.findall(r"Symbol (\S+ Pin \S+)", b))
        if (kind,) + syms in ALLOWED_ERC:
            continue
        bad += 1
        fail("ERC: " + " ".join(b.split())[:200])
    if not bad:
        ok("ERC: no violations except the known Pico GND/AGND one")


# ------------------------------------------------------------------ 2. netlist
def check_netlist(tmp):
    net = tmp / "v1.2.net"
    r = run(["kicad-cli", "sch", "export", "netlist", "--format", "kicadsexpr", "-o", str(net), str(SCH)])
    if r.returncode:
        fail("netlist export: " + r.stderr[:300])
        return
    tree = sexp.parse(net.read_text())
    sch_groups = set()
    for n in sexp.find(sexp.first(tree, "nets"), "net"):
        name = sexp.first(n, "name")[1]
        nodes = frozenset((sexp.first(nd, "ref")[1], sexp.first(nd, "pin")[1]) for nd in sexp.find(n, "node")
                          if not sexp.first(nd, "ref")[1].startswith("#"))
        if name.startswith("unconnected-") or len(nodes) < 1:
            continue
        # a net local to one page is called "/<page>/<net>"; two pages with the same local name would show up here
        sch_groups.add((name.split("/")[-1], nodes))
    want = set()
    for name, members in circuit.nets().items():
        if name.startswith("NC_"):
            continue
        nodes = frozenset(m for m in members if not m[0].startswith("#"))
        if nodes:
            want.add((name, nodes))
    if sch_groups == want:
        ok(f"netlist: schematic equals circuit.py ({len(want)} nets)")
    else:
        for x in sorted(want - sch_groups)[:10]:
            fail(f"netlist: in circuit.py but not schematic: {x[0]} {sorted(x[1])[:6]}")
        for x in sorted(sch_groups - want)[:10]:
            fail(f"netlist: in schematic but not circuit.py: {x[0]} {sorted(x[1])[:6]}")


def check_drawing():
    """Readable drawing: the parts of a circuit are joined by wires, not only by labels."""
    wired = labels = 0
    pages = sorted(HW.glob("v1.2-*.kicad_sch"))
    for f in pages:
        tree = sexp.parse(f.read_text())
        labels += len(sexp.find(tree, "label")) + len(sexp.find(tree, "global_label"))
        wired += len(sexp.find(tree, "junction"))
    if wired > 100 and labels < 200:
        ok(f"drawing: {wired} wire junctions, {labels} labels on {len(pages)} pages")
    else:
        fail(f"drawing: {wired} junctions and {labels} labels: parts are not joined by wires")


# ------------------------------------------------------------------ 3. design rules
P = {p["ref"]: p for p in circuit.PARTS}
NETS = circuit.nets()


def pin(ref, num):
    return P[ref]["pins"][str(num)]


def resistors_between(a, b):
    out = []
    for p in circuit.PARTS:
        if p["symbol"] == "Device:R" and {p["pins"]["1"], p["pins"]["2"]} == {a, b}:
            out.append(p)
    return out


# Every pin on the nets that decide whether a link is split, terminated or driven. One extra part here (a pull-up, a
# bridge around a gate, a resistor across a pair) could defeat the bypass, so the lists are exact.
SAFETY_NETS = {
    "HWOK": "U10.4 R60.1 U11.2 U11.12 U11.13 TP13.1",
    "WDO": "U7.8 R32.1 JP1.1 U10.1 TP15.1",
    "RAIL_OK": "U8.13 R52.1 R53.2 R54.1 JP2.1 U10.3",
    "V5_OK": "U8.14 R57.1 R58.2 R59.1 U10.6",
    "BGE_REQ": "U2.4 U11.1 R61.1", "BGE": "U11.3 U3.5 U4.5 U5.5 U6.5 U11.5 U11.10 R78.1 TP16.1",
    "RELAY_REQ_1": "U2.22 U11.4 R62.1", "RELAY_1": "U11.6 R72.1 LED5.2 TP17.1", "Q1_G": "Q1.1 R72.2 R73.1",
    "RELAY_REQ_2": "U2.24 U11.9 R63.1", "RELAY_2": "U11.8 R76.1 LED6.2 TP18.1", "Q2_G": "Q2.1 R76.2 R77.1",
    "K1_COIL": "K1.8 Q1.3 D15.2", "K2_COIL": "K2.8 Q2.3 D17.2", "COIL_RTN": "Q1.2 Q2.2 Q4.3", "Q4_G": "Q4.1 R78.2 R79.1",
    "CAR1_P": "J1.4 D7.1 K1.3 U3.13 TP30.1", "CAR1_M": "J1.3 D7.2 K1.7 U3.12 R70.2 TP31.1",
    "MOD1_P": "J1.2 D8.1 K1.2 U4.13 R71.2 TP32.1", "MOD1_M": "J1.1 D8.2 K1.6 U4.12 TP33.1",
    "CAR2_P": "J3.6 D9.1 K2.3 U5.13 TP34.1", "CAR2_M": "J3.5 D9.2 K2.7 U5.12 R74.2 TP35.1",
    "MOD2_P": "J3.3 D10.1 K2.2 U6.13 R75.2 TP36.1", "MOD2_M": "J3.2 D10.2 K2.6 U6.12 TP37.1",
    "K1_T1": "K1.4 R70.1", "K1_T2": "K1.5 R71.1", "K2_T1": "K2.4 R74.1", "K2_T2": "K2.5 R75.1",
}


def check_safety_nets():
    before = len(failures)
    for net, want in SAFETY_NETS.items():
        got, want = {".".join(m) for m in NETS.get(net, [])}, set(want.split())
        if got != want:
            fail(f"{net}: unexpected {sorted(got - want)}, missing {sorted(want - got)}")
    if len(failures) == before:
        ok(f"nothing else is connected to the {len(SAFETY_NETS)} gating, coil and bus nets")


def check_rules():
    check_safety_nets()
    # Relays: G6K-2 symbol: 3 COM1, 2 NC1, 4 NO1, 6 COM2, 7 NC2, 5 NO2, 1 coil +, 8 coil -
    for link, k in ((1, "K1"), (2, "K2")):
        car, mod = f"CAR{link}", f"MOD{link}"
        nc_pairs = {frozenset((pin(k, 3), pin(k, 2))), frozenset((pin(k, 6), pin(k, 7)))}
        if nc_pairs == {frozenset((f"{car}_P", f"{mod}_P")), frozenset((f"{car}_M", f"{mod}_M"))}:
            ok(f"{k}: unpowered contacts join {car} and {mod} P-P and M-M")
        else:
            fail(f"{k}: bypass contacts wrong: {nc_pairs}")
        t1 = resistors_between(pin(k, 4), f"{car}_M")
        t2 = resistors_between(pin(k, 5), f"{mod}_P")
        if pin(k, 3) == f"{car}_P" and pin(k, 6) == f"{mod}_M" and t1 and t2 and \
                t1[0]["value"].startswith("100 ") and t2[0]["value"].startswith("100 "):
            ok(f"{k}: powered, car side and module side each get 100 ohm through NO contacts")
        else:
            fail(f"{k}: termination wiring wrong")
        if pin(k, 1) != "5V":
            fail(f"{k}: coil + must be on 5V")

    # Gating: BGE and relay drives only from the AND gate with HWOK
    # BGE = BGE_REQ AND HWOK; each relay = its request AND BGE (so a link is never split with
    # transmitters disabled, and nothing moves without HWOK)
    gate = {"BGE": ("BGE_REQ", "HWOK", 3, 1, 2), "RELAY_1": ("RELAY_REQ_1", "BGE", 6, 4, 5),
            "RELAY_2": ("RELAY_REQ_2", "BGE", 8, 9, 10)}
    for out, (req, en, y, a, b) in gate.items():
        outputs = {"3", "6", "8", "11"}  # 74x08 gate outputs
        drivers = [m for m in NETS[out] if m[0] == "U11" and m[1] in outputs]
        if drivers == [("U11", str(y))] and {pin("U11", a), pin("U11", b)} == {req, en}:
            ok(f"{out} = {req} AND {en} (U11 pin {y})")
        else:
            fail(f"{out}: gating wrong")
    before = len(failures)
    for link in (1, 2):
        if pin(f"Q{link}", 1) != f"Q{link}_G" or not resistors_between(f"RELAY_{link}", f"Q{link}_G"):
            fail(f"Q{link} gate not driven from RELAY_{link}")
    if len(failures) == before:
        ok("relay MOSFETs driven only from the gated RELAY_n")
    # second switch in series with both coils
    if sorted(NETS["COIL_RTN"]) == [("Q1", "2"), ("Q2", "2"), ("Q4", "3")] and pin("Q4", 2) == "GND" \
            and {pin("Q1", 3), pin("Q2", 3)} == {"K1_COIL", "K2_COIL"} \
            and [r["value"] for r in resistors_between("BGE", pin("Q4", 1))] == ["100"] \
            and [r["value"] for r in resistors_between(pin("Q4", 1), "GND")] == ["100k"]:
        ok("both relay coils return to ground only through Q4, driven from BGE")
    else:
        fail("Q4: the common relay switch is wired wrong")
    # external pull-downs of Pico inputs stay below the 8.2k of RP2350 erratum E9 (IGN_SENSE with ignition off)
    r84, r85 = P["R84"], P["R85"]
    if r84["value"] == "10k" and r85["value"] == "4.7k" and r85["pins"] == {"1": "IGN_SENSE", "2": "GND"}:
        ok("IGN_SENSE pull-down 4.7k (erratum E9)")
    else:
        fail("IGN_SENSE pull-down")
    if {pin("U10", 1), pin("U10", 3), pin("U10", 6)} == {"WDO", "RAIL_OK", "V5_OK"} and pin("U10", 4) == "HWOK":
        ok("HWOK = WDO AND RAIL_OK AND V5_OK (U10)")
    else:
        fail("HWOK gate inputs wrong")
    before = len(failures)
    for ref, *_ in circuit.SIDES:
        if pin(ref, 5) != "BGE":
            fail(f"{ref} BGE not on gated BGE")
    if len(failures) == before:
        ok("all four transceivers take the gated BGE")

    # Pull-downs on requests, pull-ups on TXEN, RUN only via JP1
    for req in ("BGE_REQ", "RELAY_REQ_1", "RELAY_REQ_2"):
        rs = resistors_between(req, "GND")
        if rs and rs[0]["value"].startswith("4.7k"):
            ok(f"{req}: 4.7k pull-down")
        else:
            fail(f"{req}: missing 4.7k pull-down")
    before = len(failures)
    for ref, ch, *_ in circuit.SIDES:
        if not resistors_between(f"{ch}_TXEN", "3V3"):
            fail(f"{ch}_TXEN: no pull-up")
    if len(failures) == before:
        ok("TXEN pull-ups on all four transceivers")
    if sorted(NETS["RUN"]) == [("JP1", "2"), ("U2", "30")]:
        ok("RUN: only the Pico and JP1")
    else:
        fail(f"RUN net: {NETS['RUN']}")
    if pin("U2", 10) == "WD_SET1_RB" and resistors_between("WD_SET1", "WD_SET1_RB"):
        ok("GP7 reads SET1 back (detects a disabled watchdog)")
    else:
        fail("SET1 readback missing")
    if resistors_between("WDI", "GND"):
        ok("WDI has a pull-down")
    else:
        fail("WDI floats")
    before = len(failures)
    for sns in ("SNS_A", "SNS_B", "SNS_RAIL", "SNS_5V"):
        if not any(p["symbol"] == "Device:C" and {p["pins"]["1"], p["pins"]["2"]} == {sns, "GND"} for p in circuit.PARTS):
            fail(f"{sns}: no filter capacitor")
    if len(failures) == before:
        ok("comparator inputs filtered")
    if pin("U7", 3) == "3V3" and pin("U7", 6) == "WD_SET1" and resistors_between("5V", "WD_SET1"):
        ok("TPS3430: SET0 high, SET1 from 5 V (watchdog off without 5 V)")
    else:
        fail("TPS3430 SET pins")
    # Pull-ups of RAIL_OK / V5_OK come from 5 V, not 3.3 V
    for n in ("RAIL_OK", "V5_OK"):
        if resistors_between("5V", n) and not resistors_between("3V3", n):
            ok(f"{n}: pulled up from 5 V only")
        else:
            fail(f"{n}: pull-up must come from 5 V")
    # No fixed termination across pass-through CAN
    before = len(failures)
    for h, l in (("KCAN_H", "KCAN_L"), ("AUX_H", "AUX_L")):
        if resistors_between(h, l):
            fail(f"fixed termination across {h}/{l}")
    if len(failures) == before:
        ok("no fixed termination on pass-through CAN")
    # USB alone must not power 5 V: nothing connects VBUS of the Pico
    if pin("U2", 40).startswith("NC_") and pin("D6", 1) == "VSYS" and pin("D6", 2) == "5V":
        ok("Pico VBUS unused; 5 V feeds VSYS through D6 only")
    else:
        fail("Pico power path")

    # LM2901 supply (SMBJ24A clamps up to 38.9 V; LM2901 abs max 36 V): a zener on CMP_VCC
    zs = [p for p in circuit.PARTS if p["symbol"] == "Device:D_Zener" and p["pins"]["1"] == "CMP_VCC" and p["pins"]["2"] == "GND"]
    r33 = P["R33"]
    if len(zs) == 1 and zs[0]["value"] == "BZT52C27" and r33["pins"] == {"1": "12V_SYS", "2": "CMP_VCC"} and r33["value"] == "470":
        ok("LM2901 supply: 470 ohm + 27 V zener limit CMP_VCC below the 36 V abs max")
    else:
        fail("LM2901 supply is not limited by R33 470 ohm and a 27 V zener")

    check_cable()
    check_firmware_pins()


def check_cable():
    """hardware/cable.json (the car-side cable) against the connectors in circuit.py."""
    cab = json.loads((HW / "cable.json").read_text())
    bad = []
    for ref, c in cab["connectors"].items():
        for num, d in c["pins"].items():
            if pin(ref, num) != d["net"]:
                bad.append(f"{ref}.{num} is {pin(ref, num)} on the board, cable.json says {d['net']}")
    # FlexRay: plug A is the module side, plug B the car side; car pin 8 is minus, 9 is plus
    for num, d in cab["connectors"]["J1"]["pins"].items():
        side, car_pin = d["from"][0], d["from"][1:]
        if d["net"] != f"{'MOD1' if side == 'A' else 'CAR1'}_{'M' if car_pin == '8' else 'P'}":
            bad.append(f"J1.{num} net {d['net']} does not fit {d['from']}")
    # branches: the car pin each wire comes from must carry the signal the board expects
    for ref, num, car_pin, net in (("J2", "3", "7", "KCAN_L"), ("J2", "4", "20", "KCAN_H"), ("J6", "3", "3", "IGN_IN")):
        if cab["connectors"][ref]["pins"][num]["from"] != "A" + car_pin or pin(ref, num) != net:
            bad.append(f"{ref}.{num} must be {net} from car pin {car_pin}")
    for ref in ("J2", "J6"):
        if pin(ref, 1) != "GND":
            bad.append(f"{ref}.1 must be GND")
    # J2 and J6 are the same housing: a swapped plug must never put a CAN line on ground
    if pin("J6", 4) == "GND" or "KCAN_H" in (pin("J6", 3), pin("J6", 4)):
        bad.append("J6 pin 4 must not be GND (J2 plug swapped into J6)")
    for b in bad:
        fail("cable: " + b)
    if not bad:
        ok("cable.json agrees with circuit.py")


def check_firmware_pins():
    main_c = FIRMWARE / "src/main.c"
    if not main_c.exists():
        print("skip firmware pin check: set PICO_FLEXRAY_DIR to a clone of smnogar/pico-flexray")
        return
    r = run(["git", "-C", str(FIRMWARE), "show", "origin/fix-dropouts:src/main.c"])
    text = r.stdout if r.returncode == 0 else main_c.read_text()
    defines = dict(re.findall(r"#define\s+(\w+_PIN|RELAY_FR_\d_\d)\s+(\d+)", text))
    sym = sexp.lib_symbol("MCU_Module:RaspberryPi_Pico")
    gpio_of = {}
    for _u, num, name, *_ in sexp.pins(sym):
        m = re.match(r"GPIO(\d+)", name)
        if m:
            gpio_of[num] = int(m.group(1))
    net_gpio = {}
    for num, net in P["U2"]["pins"].items():
        if num in gpio_of:
            net_gpio[net] = gpio_of[num]
    expect = {"BGE_PIN": "BGE_REQ", "STBN_PIN": "STBN", "RELAY_FR_1_2": "RELAY_REQ_1", "RELAY_FR_3_4": "RELAY_REQ_2",
              "LED_PIN": "LED2_A"}
    for i in range(1, 5):
        for sig in ("TXD", "TXEN", "RXD"):
            expect[f"{sig}_FR_{i}_PIN"] = f"FR{i}_{sig}"
    bad = 0
    for d, net in expect.items():
        if d not in defines:
            print(f"     firmware has no {d}")
            continue
        if net_gpio.get(net) != int(defines[d]):
            bad += 1
            fail(f"firmware {d}={defines[d]} but board puts {net} on GPIO {net_gpio.get(net)}")
    if not bad:
        ok(f"Pico pins match smnogar/pico-flexray fix-dropouts ({len(expect)} signals)")


DRC_ALLOWED = {"silk_overlap", "silk_over_copper", "silk_edge_clearance", "starved_thermal"}


def check_pcb(tmp):
    if not PCB.exists():
        print("skip PCB checks: no v1.2.kicad_pcb")
        return
    # pad nets on the PCB equal circuit.py (run in a separate process: pcbnew is heavy)
    code = (
        "import pcbnew,json,sys;b=pcbnew.LoadBoard(sys.argv[1]);"
        "print(json.dumps([[f.GetReference(),p.GetNumber(),p.GetNetname()] for f in b.GetFootprints() for p in f.Pads()]))"
    )
    r = run([sys.executable, "-c", code, str(PCB)])
    pads = json.loads(r.stdout.strip().splitlines()[-1])
    got = {(ref, num): net for ref, num, net in pads if num}
    bad = 0
    for p in circuit.PARTS:
        if p["ref"].startswith("#"):
            continue
        for num, net in p["pins"].items():
            want = "" if net.startswith("NC_") else net
            have = got.get((p["ref"], num))
            if have is None:
                bad += 1
                fail(f"PCB: {p['ref']} pad {num} missing")
            elif have != want and not (want == "" and have.startswith("unconnected")):
                bad += 1
                fail(f"PCB: {p['ref']} pad {num} is on '{have}', circuit.py says '{want}'")
    if not bad:
        ok("PCB: every pad on the net circuit.py gives it")
    # no via may sit in an SMD pad (solder wicking), except the deliberate exposed-pad via of U7
    code2 = (
        "import pcbnew,sys;b=pcbnew.LoadBoard(sys.argv[1]);"
        "pads=[(f.GetReference(),p) for f in b.GetFootprints() for p in f.Pads() if p.GetAttribute()==pcbnew.PAD_ATTRIB_SMD];"
        "bad=[];"
        "[bad.append(r+'.'+p.GetNumber()) for v in b.GetTracks() if isinstance(v,pcbnew.PCB_VIA) "
        "for r,p in pads if p.IsOnLayer(pcbnew.F_Cu) and p.HitTest(v.GetPosition()) and r!='U7'];"
        "print(' '.join(sorted(set(bad))))"
    )
    r2 = run([sys.executable, "-c", code2, str(PCB)])
    inpad = r2.stdout.strip().splitlines()[-1] if r2.stdout.strip() else ""
    if inpad:
        fail(f"PCB: vias inside SMD pads: {inpad[:300]}")
    else:
        ok("PCB: no via inside an SMD pad (except U7's exposed-pad via)")
    # The router's neck-down fallback can lay a power net at 0.15 mm, and KiCad DRC does not treat a net-class width as a minimum. Any unlocked track longer than 1 mm that is narrower than its
    # net class fails. Locked hand routes are deliberate (for example the 0.2 mm SBU2 channel).
    # The router may also lay copper in the buck area: list foreign copper there.
    r3 = run([sys.executable, str(SCRIPTS / "pcb_checks.py"), str(PCB)])
    narrow, foreign = json.loads(r3.stdout.strip().splitlines()[-1])
    if narrow:
        fail(f"PCB: tracks narrower than their net class (net: mm): {narrow}")
    else:
        ok("PCB: every unlocked track over 1 mm is at least its net-class width")
    if foreign:
        fail(f"PCB: foreign copper in the buck keepout areas: {foreign}")
    else:
        ok("PCB: no foreign copper in the buck keepout areas")
    rpt = tmp / "drc.txt"
    run(["kicad-cli", "pcb", "drc", "-o", str(rpt), str(PCB)])
    text = rpt.read_text()
    kinds = re.findall(r"^\[(\w+)\]", text, re.M)
    unconnected = re.search(r"Found (\d+) unconnected", text)
    errors = sorted({k for k in kinds if k not in DRC_ALLOWED})
    if errors or (unconnected and unconnected.group(1) != "0"):
        fail(f"PCB DRC: {errors} unconnected={unconnected.group(1) if unconnected else '?'}")
    else:
        warn = {k: kinds.count(k) for k in sorted(set(kinds))}
        ok(f"PCB DRC: no electrical violations, 0 unconnected (cosmetic/warnings: {warn})")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as t:
        t = pathlib.Path(t)
        check_erc(t)
        check_netlist(t)
        check_drawing()
        check_pcb(t)
    check_rules()
    print()
    print(f"{len(failures)} failure(s)")
    sys.exit(1 if failures else 0)
