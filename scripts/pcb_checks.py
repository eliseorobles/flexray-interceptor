"""PCB copper checks for check.py (run in a separate process, pcbnew is heavy).

Prints one JSON line: [narrow, foreign, gates, holes, screws, stale]
- narrow: {net: mm} of unlocked tracks longer than 1 mm that are narrower than their net class, except
  necks of at most 2 mm and at least 0.2 mm that end within 1 mm of a pad of their own net, and
  signal nets of the 0.2 mm default class, which may neck to 0.1 mm (JLCPCB minimum 0.09 mm).
  The router's neck-down fallback can lay 12V_SYS at 0.15 mm, and KiCad DRC
  does not treat a net-class width as a minimum. Locked hand routes are deliberate (0.2 mm SBU2 channel).
- gates: inputs of the relay gates that would float if one track or via of HWOK broke
- holes: pairs of drilled holes or slots closer than the project's hole-to-hole limit. KiCad's own rule skips slots
  (two ground vias cut into the shield slots of J5 and no report said so, 2026-12-22)
- screws: copper on the outer layers, other than ground, under the head or washer of a mounting screw (7 mm across).
  Only solder mask would lie between (a 5 V track ran under H2, draft 3)
- stale: layers whose stored copper pour differs from a fresh fill with the rules in the project file (a board loaded
  without its project file was filled with other rules, and every other check was green, draft 4)
- foreign: unlocked copper of other nets inside gen_pcb.ROUTER_KEEPOUTS (the buck area), counting the track width
  (tolerance 0.05 mm). On F.Cu, nets
  with a pad inside the area may run there; on In2.Cu and B.Cu only GND tracks; vias only of nets with a
  pad inside the area, or GND.
"""
import json
import sys

import pcbnew

import gen_pcb

M = pcbnew.ToMM
board = pcbnew.LoadBoard(sys.argv[1])
width = {n: w for _, (w, _c, _vd, _vr, nets) in gen_pcb.NETCLASSES.items() for n in nets}
LAYER = {"F.Cu": pcbnew.F_Cu, "In2.Cu": pcbnew.In2_Cu, "B.Cu": pcbnew.B_Cu}


def inside(r, x, y):
    return r[0] <= x <= r[2] and r[1] <= y <= r[3]


narrow = {}
foreign = set()
tracks = list(board.GetTracks())
pads_by_net = {}
for f in board.GetFootprints():
    for p in f.Pads():
        pads_by_net.setdefault(p.GetNetname(), []).append(p)


def near_own_pad(t, dist=1.0):
    """A neck that ends at a pad of its own net (fine-pitch pins force the router to narrow there)."""
    for pt in (t.GetStart(), t.GetEnd()):
        for p in pads_by_net.get(t.GetNetname(), []):
            if p.HitTest(pt, pcbnew.FromMM(dist)):
                return True
    return False


for t in tracks:
    if t.GetClass() == "PCB_TRACK" and not t.IsLocked() and M(t.GetLength()) > 1.0 \
            and M(t.GetWidth()) < width.get(t.GetNetname(), 0.2) - 0.001 \
            and not (M(t.GetLength()) <= 2.0 and M(t.GetWidth()) >= 0.2 and near_own_pad(t)) \
            and not (width.get(t.GetNetname(), 0.2) <= 0.2 and M(t.GetWidth()) >= 0.1):
        narrow[t.GetNetname()] = round(narrow.get(t.GetNetname(), 0) + M(t.GetLength()), 1)

for lay, r in gen_pcb.ROUTER_KEEPOUTS:
    own = {p.GetNetname() for f in board.GetFootprints() for p in f.Pads()
           if inside(r, M(p.GetPosition().x), M(p.GetPosition().y))}
    for t in tracks:
        net = t.GetNetname()
        if net == "GND" or t.IsLocked():
            continue
        if t.GetClass() == "PCB_VIA":
            if net not in own and inside(r, M(t.GetPosition().x), M(t.GetPosition().y)):
                foreign.add(f"{net} via {lay} area")
            continue
        if t.GetLayer() != LAYER[lay] or (lay == "F.Cu" and net in own):
            continue
        s, e = t.GetStart(), t.GetEnd()
        # Exact test: the track's copper (centreline sampled every 0.1 mm, widened by half the track width) against
        # the box, with a 0.05 mm tolerance for a pure graze.
        grow = M(t.GetWidth()) / 2 - 0.05
        box = (r[0] - grow, r[1] - grow, r[2] + grow, r[3] + grow)
        n = max(10, int(M(t.GetLength()) / 0.1))
        if any(inside(box, M(s.x + (e.x - s.x) * k / n), M(s.y + (e.y - s.y) * k / n)) for k in range(n + 1)):
            foreign.add(f"{net} {lay}")

# 5 V sense line of R4 (gen_pcb.SENSE_GUARD): no load may branch off it between the output via and R4
for t in tracks:
    if t.GetNetname() == "5V" and not t.IsLocked():
        for q in (t.GetStart(), t.GetEnd()):
            if any(inside(box, M(q.x), M(q.y)) for box in gen_pcb.SENSE_GUARD):
                foreign.add("5V load on the sense line")


def floating_gates(net, gates, holders):
    """Break every track and via of `net` in turn: which gate inputs lose both their driver and every pull-down?"""
    parts = [(t, None) for t in tracks if t.GetNetname() == net] + [
        (p, f.GetReference() + "." + p.GetNumber()) for f in board.GetFootprints() for p in f.Pads() if p.GetNetname() == net]
    layers = (pcbnew.F_Cu, pcbnew.In2_Cu, pcbnew.B_Cu)
    touch = [set() for _ in parts]
    for i, (a, _r) in enumerate(parts):
        for j in range(i + 1, len(parts)):
            b = parts[j][0]
            if any(a.IsOnLayer(la) and b.IsOnLayer(la) and a.GetEffectiveShape(la).Collide(b.GetEffectiveShape(la), 0) for la in layers):
                touch[i].add(j)
                touch[j].add(i)
    lost = set()
    for broken in [None] + [i for i, (_p, r) in enumerate(parts) if r is None]:
        todo = set(range(len(parts))) - {broken}
        while todo:
            stack, piece = [todo.pop()], set()
            while stack:
                k = stack.pop()
                piece.add(parts[k][1])
                new = touch[k] & todo
                todo -= new
                stack += new
            if piece & gates and not piece & holders:
                lost |= {f"{g} at {M(parts[broken][0].GetPosition().x):.1f},{M(parts[broken][0].GetPosition().y):.1f}" for g in piece & gates}
    return sorted(lost)


gates = floating_gates("HWOK", {"U11.1", "U12.2", "U13.2"}, {"U10.4", "R94.1", "R98.1", "R99.1"})


def close_holes(limit=pcbnew.FromMM(0.25)):
    """Every drilled hole and slot against every other one, plated or not."""
    holes = [(f"{f.GetReference()}.{p.GetNumber() or 'peg'}", p.GetEffectiveHoleShape())
             for f in board.GetFootprints() for p in f.Pads() if p.HasHole()]
    holes += [(f"{t.GetNetname()} via at {M(t.GetPosition().x):.2f},{M(t.GetPosition().y):.2f}", t.GetEffectiveHoleShape())
              for t in tracks if t.GetClass() == "PCB_VIA"]
    return len(holes), [f"{a} / {b}" for i, (a, sa) in enumerate(holes) for b, sb in holes[:i] if sa.Collide(sb, limit)]


def under_screws(radius=3.5):
    """M3 screw heads and washers: nothing but ground may lie under them."""
    out = set()
    for f in board.GetFootprints():
        if not f.GetReference().startswith("H"):
            continue
        disc = pcbnew.SHAPE_CIRCLE(f.GetPosition(), pcbnew.FromMM(radius))
        for item in [*tracks, *(p for g in board.GetFootprints() if g.GetReference() != f.GetReference() for p in g.Pads())]:
            if item.GetNetname() != "GND" and any(item.IsOnLayer(la) and item.GetEffectiveShape(la).Collide(disc, 0) for la in (pcbnew.F_Cu, pcbnew.B_Cu)):
                out.add(f"{item.GetNetname() or 'pad'} at {f.GetReference()}")
    return sorted(out)


def stale_fill():
    pour = [z for z in board.Zones() if not z.GetIsRuleArea()]
    area = lambda: [(board.GetLayerName(la), z.GetFilledPolysList(la).Area() / 1e12) for z in pour for la in z.GetLayerSet().Seq()]  # noqa: E731
    old = area()
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    return [f"{n}: {a:.1f} mm2 stored, {b:.1f} fresh" for (n, a), (_n, b) in zip(old, area()) if abs(a - b) > 0.5]


# stale_fill() refills the board in memory, so it comes last
print(json.dumps([narrow, sorted(foreign), gates, close_holes(), under_screws(), stale_fill()]))
