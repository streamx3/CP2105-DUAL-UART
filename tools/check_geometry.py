"""Copper geometry checks that KiCad's DRC does not make (acid traps).

  KPY=/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3
  $KPY tools/check_geometry.py <board>.kicad_pcb

1. Acute junctions: wherever two copper arms of one net meet on one layer, at a free track junction or inside the same
   pad or via, the angle between them must be >= 90 deg. A 45-deg bend in one track is an inside angle of 135 deg (fine);
   a branch leaving at 45 deg, or two traces entering one pad from directions 45 deg apart, is an acid trap.
2. Pad entry: a track entering an SMD pad must cross the pad edge at >= 80 deg (straight in along the pad axis or
   square to the side it enters), so the track and the pad edge do not form a narrow wedge.
Exit status 1 if anything is found.
"""
import sys, math
import pcbnew

b = pcbnew.LoadBoard(sys.argv[1])
MIN_JUNCTION = 90.0 - 0.5
MIN_ENTRY = 80.0


def mm(v):
    return pcbnew.ToMM(v)


def pt(v):
    return (round(mm(v.x), 4), round(mm(v.y), 4))


tracks = [t for t in b.GetTracks() if t.Type() == pcbnew.PCB_TRACE_T]
vias = [t for t in b.GetTracks() if t.Type() == pcbnew.PCB_VIA_T]
pads = [p for fp in b.GetFootprints() for p in fp.Pads()]


def pad_box(p):
    bb = p.GetBoundingBox()
    return (mm(bb.GetLeft()), mm(bb.GetTop()), mm(bb.GetRight()), mm(bb.GetBottom()))


def inside(box, q, eps=1e-4):
    return box[0] - eps <= q[0] <= box[2] + eps and box[1] - eps <= q[1] <= box[3] + eps


def owner(layer, net, q):
    """the pad or via (on this layer, this net) that contains point q, as a hashable key, or None"""
    for v in vias:
        if v.GetNetCode() == net and math.hypot(*(a - c for a, c in zip(pt(v.GetPosition()), q))) <= mm(v.GetWidth(layer)) / 2 + 1e-4:
            return ("via", pt(v.GetPosition()))
    for p in pads:
        if p.GetNetCode() == net and p.IsOnLayer(layer) and inside(pad_box(p), q):
            return ("pad", p.GetParentFootprint().GetReference(), p.GetNumber(), pt(p.GetPosition()))
    return None


arms = {}          # node key -> list of (unit vector away from the node, track)
for t in tracks:
    a, c = pt(t.GetStart()), pt(t.GetEnd())
    L = math.hypot(c[0] - a[0], c[1] - a[1])
    if L < 1e-6:
        continue
    u = ((c[0] - a[0]) / L, (c[1] - a[1]) / L)
    ka = owner(t.GetLayer(), t.GetNetCode(), a) or ("node", a)
    kc = owner(t.GetLayer(), t.GetNetCode(), c) or ("node", c)
    if ka == kc:
        continue                                 # wholly inside one pad or via: no arm
    for end, d, key in ((a, u, ka), (c, (-u[0], -u[1]), kc)):
        arms.setdefault((t.GetLayer(), t.GetNetCode(), key), []).append((d, t, end))

problems = []
for (layer, net, key), lst in arms.items():
    for i in range(len(lst)):
        for j in range(i + 1, len(lst)):
            (d1, t1, e1), (d2, t2, e2) = lst[i], lst[j]
            dot = max(-1.0, min(1.0, d1[0] * d2[0] + d1[1] * d2[1]))
            ang = math.degrees(math.acos(dot))
            if ang < MIN_JUNCTION:
                where = key[1] if key[0] == "node" else key
                problems.append("acute %.0f deg  %s  %s at %s" % (ang, b.GetLayerName(layer), t1.GetNetname(), where))

# pad entry angles
for t in tracks:
    a, c = pt(t.GetStart()), pt(t.GetEnd())
    for p in pads:
        if p.GetNetCode() != t.GetNetCode() or not p.IsOnLayer(t.GetLayer()) or p.GetAttribute() != pcbnew.PAD_ATTRIB_SMD:
            continue
        box = pad_box(p)
        ia, ic = inside(box, a), inside(box, c)
        if ia == ic:
            continue
        pin, pout = (a, c) if ia else (c, a)
        dx, dy = pout[0] - pin[0], pout[1] - pin[1]
        L = math.hypot(dx, dy)
        # find which side is crossed first
        ts = []
        if dx:
            ts += [((box[0] - pin[0]) / dx, "v"), ((box[2] - pin[0]) / dx, "v")]
        if dy:
            ts += [((box[1] - pin[1]) / dy, "h"), ((box[3] - pin[1]) / dy, "h")]
        ts = [(tt, s) for tt, s in ts if tt > 1e-9]
        if not ts:
            continue
        tt, side = min(ts)
        if tt > 1:
            continue
        ux, uy = dx / L, dy / L
        ang = math.degrees(math.asin(abs(uy) if side == "h" else abs(ux)))   # angle between track and the side
        if ang < MIN_ENTRY:
            problems.append("entry %.0f deg  %s  %s into %s pad %s" % (ang, b.GetLayerName(t.GetLayer()), t.GetNetname(),
                                                                        p.GetParentFootprint().GetReference(), p.GetNumber()))

for s in sorted(set(problems)):
    print(s)
print("%d geometry problems" % len(set(problems)))
sys.exit(1 if problems else 0)
