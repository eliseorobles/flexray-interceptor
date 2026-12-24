#!/usr/bin/env python3
"""Single-fault check of the relay drive, computed from circuit.py.

A DC model of the coil circuit, its gates and the HWOK gate U10 is solved for these single faults:
  - every pin of a part lifted off its net
  - every two pins of a part with up to 3 pins shorted, and every two NEIGHBOURING pins of the gate chips U10-U13
  - every net of the circuit shorted to ground, 5 V or 3.3 V
  - every gate output stuck low or high
In each of these situations a relay has to be released:
  wdo, rail, v5   everything requested, but this input of HWOK has gone low (watchdog, 12 V, 5 V)
  idle            nothing requested, all supplies good
  other1, other2  only the other link is requested and split
  bge             only BGE_REQ is left, both relay requests are gone
Dropping BGE_REQ alone is not a situation here: it opens only the lower switch of each coil, so one fault can defeat it.
Each fault is there from power-up, or it appears while both links are split: a bridge from a gate's output to its own
input only latches in the second case.

A coil counts as released below 0.5 V, Omron's guaranteed release voltage (10 % of 5 V).
known() names the faults that are accepted, each with its reason; everything else is reported.
Limits: switches, 0.7 V diodes, 20-30 ohm outputs, no timing. Where two outputs fight, the result depends on their real
strength. A welded relay contact is outside the model. This checks the logic, it does not replace a bench test.

Usage: python3 fault_sim.py [directory with another circuit.py] [--pairs]   (--pairs: also every pair of nets, slower)
"""
import itertools
import os
import pathlib
import sys
from concurrent.futures import ProcessPoolExecutor

# The directory goes through the environment, because the worker processes import this file again without the arguments Otherwise
# they would silently take the circuit.py next to this file.
_dirs = [a for a in sys.argv[1:] if not a.startswith("--")] if __name__ == "__main__" else []
if _dirs:
    os.environ["FAULT_SIM_CIRCUIT"] = str(pathlib.Path(_dirs[0]).resolve())
sys.path.insert(0, os.environ.get("FAULT_SIM_CIRCUIT") or str(pathlib.Path(__file__).resolve().parent))
import circuit  # noqa: E402

RELEASE = 0.5
SRC = {"GND": 0.0, "5V": 5.0, "3V3": 3.3}
G_SHORT, G_LEAK = 1e3, 1e-9
CONTACTS = {"2", "3", "4", "5", "6", "7"}  # relay contacts: not part of the coil circuit
MONITORS = ("WDO", "RAIL_OK", "V5_OK")  # open-drain or open-collector signals with a pull-up
REQUESTS = ("BGE_REQ", "RELAY_REQ_1", "RELAY_REQ_2")


def linsolve(rows, b):
    """Solve a sparse symmetric system, rows = list of {column: value}, eliminating the emptiest row first."""
    rows, b, order, left = [dict(r) for r in rows], list(b), [], set(range(len(b)))
    while left:
        i = min(left, key=lambda k: len(rows[k]))
        left.discard(i)
        order.append(i)
        piv = rows[i][i]
        for k in [k for k in rows[i] if k in left]:
            m = rows[k].pop(i) / piv
            for c, v in rows[i].items():
                if c != i:
                    rows[k][c] = rows[k].get(c, 0.0) - m * v
            b[k] -= m * b[i]
    x = [0.0] * len(b)
    for i in reversed(order):
        x[i] = (b[i] - sum(v * x[c] for c, v in rows[i].items() if c != i)) / rows[i][i]
    return x


def ohms(v):
    v = v.split()[0]
    return float(v.rstrip("k")) * (1000 if v.endswith("k") else 1)


def relevant():
    """Parts of the coil circuit: start at the coils and gates, take everything on their nets."""
    refs = {"K1", "K2", "U10", "U11"} | {p["ref"] for p in circuit.PARTS if p["value"] == "74LVC1G38"}
    refs |= {p["ref"] for p in circuit.PARTS if p["symbol"].startswith("Transistor_FET")}
    nets = set()
    for p in circuit.PARTS:
        if p["ref"] in refs:
            nets |= {n for k, n in p["pins"].items() if not (p["ref"][0] == "K" and k in CONTACTS)}
    stop = {*SRC, *MONITORS, "HWOK_LED"}
    nets -= stop
    for _ in range(3):
        for p in circuit.PARTS:
            if p["symbol"] in ("Device:R", "Device:D", "Device:D_Zener", "Device:LED") and nets & set(p["pins"].values()):
                refs.add(p["ref"])
                nets |= set(p["pins"].values()) - stop
    return [p for p in circuit.PARTS if p["ref"] in refs]


PARTS = relevant()


def solve(inputs, fault, start=None):
    """Voltages of all nodes. A node is a net, or a single pin that was lifted off its net."""
    kind = fault[0]
    pins = {p["ref"]: dict(p["pins"]) for p in PARTS}
    if kind == "open":
        pins[fault[1]][fault[2]] = f"~{fault[1]}.{fault[2]}"
    fixed = dict(SRC)
    drive = {n: v * 3.3 for n, v in inputs.items()}
    names = {n for q in pins.values() for n in q.values()} | set(drive) | set(fixed)
    idx = {n: i for i, n in enumerate(sorted(names - set(fixed)))}
    size = len(idx)
    volt = {n: fixed.get(n, 0.0) for n in names}
    solve.last = None  # node voltages and transistor states, to start the next situation from
    if start:
        volt.update({n: v for n, v in start[0].items() if n in volt and n not in fixed})
    state, gfet = None, dict(start[1]) if start else {}
    for _round in range(1500):
        A, b = [{} for _ in range(size)], [0.0] * size

        def cond(a, c, g, emf=0.0):  # conductance between a and c, current flows when V(a) - V(c) > emf
            for u, v, s in ((a, c, 1), (c, a, -1)):
                if u in idx:
                    A[idx[u]][idx[u]] = A[idx[u]].get(idx[u], 0.0) + g
                    b[idx[u]] += s * g * emf
                    if v in idx:
                        A[idx[u]][idx[v]] = A[idx[u]].get(idx[v], 0.0) - g
                    else:
                        b[idx[u]] += g * fixed[v]

        for n in idx:
            A[idx[n]][idx[n]] = G_LEAK
        for n, v in drive.items():  # requests: the Pico's outputs; monitors: 30 ohm to ground or about 7 k up
            fixed[f"src {n}"] = v
            cond(n, f"src {n}", 1 / 30 if n in REQUESTS or v == 0 else 1 / 7000)
        if "HWOK_RB" in idx:  # leakage of the Pico's input pin (RP2350 erratum E9): holds a floating line at 2.2 V
            fixed["src E9"] = 2.2
            cond("HWOK_RB", "src E9", 1 / 13000)
        new = []

        def level(node):
            return volt[node] > 1.4 if not node.startswith("~") else floating

        for p in PARTS:
            q, ref, sym = pins[p["ref"]], p["ref"], p["symbol"]
            if sym == "Device:R":
                cond(q["1"], q["2"], 1 / ohms(p["value"]))
            elif sym.startswith("Relay:"):
                cond(q["1"], q["8"], 1 / 237)
            elif sym in ("Device:D", "Device:LED", "Device:D_Zener"):
                vf = 1.8 if sym == "Device:LED" else 0.7
                d = volt[q["2"]] - volt[q["1"]]
                on = d > vf - 1e-6
                rev = sym == "Device:D_Zener" and -d > 12
                new.append((on, rev))
                if on:
                    cond(q["2"], q["1"], 1.0, vf)
                if rev:
                    cond(q["1"], q["2"], 0.1, 12)
            elif sym.startswith("Transistor_FET"):
                g, s, d = q["1"], q["2"], q["3"]
                sign = -1 if "3401" in sym else 1
                vgs = sign * (volt[g] - volt[s])
                # channel: 0 below 0.8 V, 20 S (0.05 ohm) from 1.8 V, logarithmic between and damped, so that a transistor
                # that half conducts (drain-gate short, source follower) settles instead of toggling
                want = min(1.0, max(0.0, vgs - 0.8)) if not g.startswith("~") else float(floating)
                gfet[ref] = gfet.get(ref, 0.0) + 0.15 / (1 + _round / 60) * (want - gfet.get(ref, 0.0))
                body = sign * (volt[s] - volt[d]) > 0.7 - 1e-6
                new.append(body)
                cond(d, s, 1e-7 * (20 / 1e-7) ** gfet[ref])
                if body:
                    cond(*((s, d) if sign > 0 else (d, s)), 1.0, 0.7)
            elif ref in ("U10", "U11"):
                gnd, vcc = ("2", "5") if ref == "U10" else ("7", "14")
                for *ins, y in ((("1", "3", "6", "4"),) if ref == "U10" else (("1", "2", "3"), ("4", "5", "6"), ("9", "10", "8"))):
                    out = all(level(q[a]) for a in ins)
                    if kind == "stuck" and fault[1:3] == (ref, y):
                        out = fault[3]
                    if kind == "open" and fault[1:3] == (ref, gnd):  # no ground: the outputs cannot pull down
                        out = True
                    if kind == "open" and fault[1:3] == (ref, vcc):
                        out = False
                    new.append(out)
                    fixed["hi" if out else "lo"] = 3.3 if out else 0.0
                    cond(q[y], "hi" if out else "lo", 1 / 20)
            elif p["value"] == "74LVC1G38":
                low = level(q["1"]) and level(q["2"])
                if kind == "stuck" and fault[1:3] == (ref, "4"):
                    low = not fault[3]
                if kind == "open" and fault[1:3] in ((ref, "3"), (ref, "5")):  # no ground or no supply: high impedance
                    low = False
                new.append(low)
                if low:
                    cond(q["4"], "GND", 1 / 20)
        if kind == "short":
            cond(fault[1], fault[2], G_SHORT)
        x = linsolve(A, b)
        step = max(abs(x[i] - volt[n]) for n, i in idx.items())
        volt.update({n: x[i] for n, i in idx.items()})
        if new == state and step < 1e-4 and _round > 40:
            solve.last = (dict(volt), dict(gfet))
            return {f"K{k}": volt[pins[f"K{k}"]["1"]] - volt[pins[f"K{k}"]["8"]] for k in (1, 2)}
        state = new
    UNSETTLED.append((inputs, fault))
    return {"K1": 99.0, "K2": 99.0}  # does not settle: count as a failure


floating = False
UNSETTLED = []


def faults(pairs=False):
    nets = set()
    for p in PARTS:
        use = {k: n for k, n in p["pins"].items() if not (p["ref"][0] == "K" and k in CONTACTS)}
        for k, n in use.items():
            if p["ref"] == "U11" and k in ("11", "12", "13"):
                continue
            yield ("open", p["ref"], k)
            nets.add(n)
        if len(use) <= 3:
            for a, c in itertools.combinations(sorted(set(use.values())), 2):
                yield ("short", a, c)
        if p["ref"][0] == "U":  # neighbouring pins, counted along each side of the package
            side = (len(p["pins"]) + 1) // 2
            for a in range(1, len(p["pins"])):
                x, y = p["pins"][str(a)], p["pins"][str(a + 1)]
                if a != side and x != y and "HWOK_LED" not in (x, y):
                    yield ("short", *sorted((x, y)))
    drivers = [("U10", "4")] + [("U11", y) for y in ("3", "6", "8")] + [(p["ref"], "4") for p in PARTS if p["value"] == "74LVC1G38"]
    for ref, y in drivers:
        for v in (False, True):
            yield ("stuck", ref, y, v)
    nets = sorted(nets - set(SRC) - {"HWOK_LED"})
    for n in nets:
        for s in SRC:
            yield ("short", *sorted((n, s)))
    if pairs:  # any two nets of the circuit, whether or not they lie next to each other
        for a, c in itertools.combinations(nets, 2):
            yield ("short", a, c)


ALL = dict(WDO=1, RAIL_OK=1, V5_OK=1, BGE_REQ=1, RELAY_REQ_1=1, RELAY_REQ_2=1)
CASES = {"wdo": ({**ALL, "WDO": 0}, ("K1", "K2")), "rail": ({**ALL, "RAIL_OK": 0}, ("K1", "K2")),
         "v5": ({**ALL, "V5_OK": 0}, ("K1", "K2")),
         "idle": ({**ALL, "BGE_REQ": 0, "RELAY_REQ_1": 0, "RELAY_REQ_2": 0}, ("K1", "K2")),
         "other1": ({**ALL, "RELAY_REQ_1": 0}, ("K1",)), "other2": ({**ALL, "RELAY_REQ_2": 0}, ("K2",)),
         "bge": ({**ALL, "RELAY_REQ_1": 0, "RELAY_REQ_2": 0}, ("K1", "K2"))}
MONITOR = {"wdo": ("WDO", "1"), "rail": ("RAIL_OK", "3"), "v5": ("V5_OK", "6")}  # case: signal and its pin on U10


def known(case, f):
    """Reason why a fault that holds a relay is accepted (documented in docs/safety.md), or None."""
    nets, high = set(f[1:3]), {"3V3", "5V"}
    if case in MONITOR:
        sig, pin = MONITOR[case]
        if f == ("open", "U10", pin) or (f[0] == "short" and sig in nets and nets & (high | ({*MONITORS} - {sig}))):
            return "one input of HWOK is blind" + (" (and a hung Pico is not reset)" if case == "wdo" and f[0] == "short" else "")
        if f[0] == "short" and "HWOK" in nets and nets & high or f in (("stuck", "U10", "4", True), ("open", "U10", "2")):
            return "HWOK itself is stuck high"
    for link in "12" if case == "bge" else case[-1] if case.startswith("other") else "":
        if f[0] == "short" and nets & {f"RELAY_REQ_{link}", f"RELAY_RQ_{link}"} and nets & (high | {"BGE", "HWOK"}):
            return "the request itself is stuck high while BGE_REQ is still on"
        if f[0] == "short" and link == "2" and nets == {"RELAY_2", "RELAY_RQ_2"}:  # link 1 has no such neighbours
            return "a bridge at U11 pins 8-9 that came while the link was split keeps the request high until BGE_REQ is dropped too"
    return None


def analyse(pairs=False):
    """Returns (number of faults, sorted list of (situation, fault, coil) that stay split), checks the healthy circuit."""
    ok = solve(ALL, ("none",))
    assert min(ok.values()) > 4.5, f"healthy circuit does not pull the relays in: {ok}"
    for want, coils in CASES.values():
        r = solve(want, ("none",))
        assert all(abs(r[c]) < 0.1 for c in coils), f"healthy circuit does not release: {want} {r}"
    todo = sorted(set(faults(pairs)), key=str)
    bad = set()
    with ProcessPoolExecutor(min(6, os.cpu_count() or 1)) as pool:
        for held, unsettled in pool.map(judge, todo, chunksize=8):
            bad |= held
            UNSETTLED.extend(unsettled)
    return len(todo), sorted(bad, key=str)


def judge(f):
    """All situations for one fault: (what stays split, what did not settle)."""
    global floating
    UNSETTLED.clear()
    bad = set()
    for floating in ((False, True) if f[0] == "open" else (False,)):
        # three starts: a dead board, "both links split" with the fault there from the beginning, and a healthy board with
        # both links split on which the fault then appears. A bridge across a gate can latch in one and not in another.
        solve(ALL, f)
        split = solve.last
        solve(ALL, ("none",))
        solve(ALL, f, solve.last)
        late = solve.last
        for case, (want, coils) in CASES.items():
            r = [solve(want, f), solve(want, f, split), solve(want, f, late)]
            bad |= {(case, f, c) for c in coils if max(abs(x[c]) for x in r) >= RELEASE}
    return bad, list(UNSETTLED)


def falls_back():
    """Faults that let a relay drop out while both links are split, although its transmitters stay enabled.

    The opposite of a held relay: the sides are joined and the board goes on sending. Nothing in the hardware reacts, and
    COIL_SENSE stays high because it is shared by both links. The firmware has to see it in the traffic (rule 6)."""
    global floating
    found = set()
    for f in sorted(set(faults()), key=str):
        for floating in ((False, True) if f[0] == "open" else (False,)):
            solve(ALL, ("none",))
            r = solve(ALL, f, solve.last)
            volts = solve.last[0]
            found |= {f for n in "12" if abs(r[f"K{n}"]) < RELEASE and volts[f"RELAY_{n}"] > 2.0}
    return found


if __name__ == "__main__":
    n, bad = analyse("--pairs" in sys.argv)
    for case, f, coil in bad:
        print(f"HELD  {coil}  {case:6}  {' '.join(map(str, f)):32} {known(case, f) or '*** NOT EXPLAINED ***'}")
    held = {f for _c, f, _k in bad}
    new = {f for c, f, _k in bad if not known(c, f)}
    print(f"{len(falls_back())} single faults let a relay fall back with its transmitters on: only the firmware can stop that")
    print(f"cases that did not settle: {len(UNSETTLED)} {UNSETTLED[:4]}")
    print(f"{n} single faults, {len(held)} hold a relay in some situation, {len(new)} of them without an accepted reason")
    sys.exit(1 if new or UNSETTLED or n < 150 else 0)
