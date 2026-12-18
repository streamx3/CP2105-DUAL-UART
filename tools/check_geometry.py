"""Copper geometry checks that KiCad's DRC does not make (acid traps).

  KPY=/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3
  $KPY tools/check_geometry.py <board>.kicad_pcb

1. Acute junctions: wherever two copper arms of one net meet on one layer, at a free track junction or inside the same
   pad or via, the angle between them must be >= 90 deg. A 45-deg bend in one track is an inside angle of 135 deg (fine);
   a branch leaving at 45 deg, or two traces entering one pad from directions 45 deg apart, is an acid trap.
2. Pad entry: a track entering an SMD pad must cross the pad's outline at >= 80 deg (straight in along the pad axis,
   square to the side it enters, or along a radius of a round edge), so track and pad edge form no narrow wedge.
3. Bends: a free bend in a track (a point outside any pad or via where exactly two arms meet) turns by at most 45 deg;
   right-angle corners are chamfered. Junctions of three or more arms (tees) are not bends.
4. Bends next to a pad: where a track that enters an SMD pad bends by 45 deg just outside it, the inner corner of
   the bend (where the two arms' inner edges meet) must be >= 0.15 mm from that pad; closer, the slanted edge and the
   pad edge make a narrow notch. Not checked when the pad is at most 0.1 mm wider than the track across the entry
   (no pad edge runs beside the track).
Pads are taken at their real outline (round ends, rounded corners), not their bounding box.
Exit status 1 if anything is found.
"""
import sys, math
import pcbnew

b = pcbnew.LoadBoard(sys.argv[1])
MIN_JUNCTION = 90.0 - 0.5
MIN_ENTRY = 80.0
MIN_BEND = 135.0 - 0.5                 # inside angle of a 45-deg bend
NOTCH = 0.15                           # rule 4
NOTCH_WIDTH = 0.1


def mm(v):
    return pcbnew.ToMM(v)


def pt(v):
    return (round(mm(v.x), 4), round(mm(v.y), 4))


tracks = [t for t in b.GetTracks() if t.Type() == pcbnew.PCB_TRACE_T]
vias = [t for t in b.GetTracks() if t.Type() == pcbnew.PCB_VIA_T]
pads = [p for fp in b.GetFootprints() for p in fp.Pads()]
OUTLINE = {}


def outline(p, layer):
    """the pad's outline on this layer as a closed list of (x, y) mm points"""
    key = (id(p), layer)
    if key not in OUTLINE:
        o = p.GetEffectivePolygon(layer, pcbnew.ERROR_INSIDE).Outline(0)
        OUTLINE[key] = [(mm(o.CPoint(i).x), mm(o.CPoint(i).y)) for i in range(o.PointCount())]
    return OUTLINE[key]


def inside(poly, q, eps=1e-4):
    """q inside or on the polygon"""
    n, hit = len(poly), False
    for i in range(n):
        (x1, y1), (x2, y2) = poly[i], poly[(i + 1) % n]
        if seg_dist(q, q, (x1, y1), (x2, y2)) <= eps:
            return True
        if (y1 > q[1]) != (y2 > q[1]) and q[0] < x1 + (q[1] - y1) * (x2 - x1) / (y2 - y1):
            hit = not hit
    return hit


def pt_seg(q, a, c):
    dx, dy = c[0] - a[0], c[1] - a[1]
    L2 = dx * dx + dy * dy
    u = 0.0 if L2 == 0 else max(0.0, min(1.0, ((q[0] - a[0]) * dx + (q[1] - a[1]) * dy) / L2))
    return math.hypot(q[0] - a[0] - u * dx, q[1] - a[1] - u * dy)


def crossing(a, c, p, q):
    """parameter t along a->c where it crosses segment p-q, or None"""
    r, s = (c[0] - a[0], c[1] - a[1]), (q[0] - p[0], q[1] - p[1])
    den = r[0] * s[1] - r[1] * s[0]
    if abs(den) < 1e-12:
        return None
    t = ((p[0] - a[0]) * s[1] - (p[1] - a[1]) * s[0]) / den
    u = ((p[0] - a[0]) * r[1] - (p[1] - a[1]) * r[0]) / den
    return t if -1e-9 <= t <= 1 + 1e-9 and -1e-9 <= u <= 1 + 1e-9 else None


def seg_dist(a, c, p, q):
    if a != c and p != q and crossing(a, c, p, q) is not None:
        return 0.0
    return min(pt_seg(a, p, q), pt_seg(c, p, q), pt_seg(p, a, c), pt_seg(q, a, c))


def owner(layer, net, q):
    """the pad or via (on this layer, this net) that contains point q, as a hashable key, or None"""
    for v in vias:
        if v.GetNetCode() == net and math.hypot(*(a - c for a, c in zip(pt(v.GetPosition()), q))) <= mm(v.GetWidth(layer)) / 2 + 1e-4:
            return ("via", pt(v.GetPosition()))
    for p in pads:
        if p.GetNetCode() == net and p.IsOnLayer(layer) and inside(outline(p, layer), q):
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

# bends: two arms meeting at a free point must make an inside angle of >= 135 deg (a 45-deg bend at most)
for (layer, net, key), lst in arms.items():
    if key[0] != "node" or len(lst) != 2:
        continue
    (d1, t1, e1), (d2, t2, e2) = lst
    ang = math.degrees(math.acos(max(-1.0, min(1.0, d1[0] * d2[0] + d1[1] * d2[1]))))
    if MIN_JUNCTION <= ang < MIN_BEND:
        problems.append("corner %.0f deg  %s  %s at %s" % (ang, b.GetLayerName(layer), t1.GetNetname(), key[1]))

# pad entries (rule 2) and bends next to the pad (rule 4)
for t in tracks:
    a, c = pt(t.GetStart()), pt(t.GetEnd())
    L = math.hypot(c[0] - a[0], c[1] - a[1])
    if L < 1e-6:
        continue
    w = mm(t.GetWidth())
    for p in pads:
        if p.GetNetCode() != t.GetNetCode() or not p.IsOnLayer(t.GetLayer()) or p.GetAttribute() != pcbnew.PAD_ATTRIB_SMD:
            continue
        poly = outline(p, t.GetLayer())
        ia, ic = inside(poly, a), inside(poly, c)
        if ia == ic:
            continue
        pin, pout = (a, c) if ia else (c, a)
        u = ((pout[0] - pin[0]) / L, (pout[1] - pin[1]) / L)
        cut = None                               # last crossing of the outline on the way out
        for k in range(len(poly)):
            e0, e1 = poly[k], poly[(k + 1) % len(poly)]
            tt = crossing(pin, pout, e0, e1)
            if tt is not None and (cut is None or tt > cut[0]):
                cut = (tt, e0, e1)
        if cut is None:
            continue
        tt, e0, e1 = cut
        el = math.hypot(e1[0] - e0[0], e1[1] - e0[1])
        if el < 1e-9:
            continue
        ang = math.degrees(math.asin(min(1.0, abs(u[0] * (e1[1] - e0[1]) - u[1] * (e1[0] - e0[0])) / el)))
        name = "%s pad %s" % (p.GetParentFootprint().GetReference(), p.GetNumber())
        if ang < MIN_ENTRY:
            problems.append("entry %.0f deg  %s  %s into %s" % (ang, b.GetLayerName(t.GetLayer()), t.GetNetname(), name))
        # rule 4: a 45-deg bend at the outer end of this track, its other arm close to the pad
        across = [(-u[1]) * x + u[0] * y for x, y in poly]
        if max(across) - min(across) <= w + NOTCH_WIDTH:
            continue
        for d2, t2, e2 in arms.get((t.GetLayer(), t.GetNetCode(), ("node", pout)), []):
            if t2 is t:
                continue
            ang2 = math.degrees(math.acos(max(-1.0, min(1.0, -u[0] * d2[0] - u[1] * d2[1]))))
            if not (MIN_BEND <= ang2 < 180 - 0.5):
                continue                         # straight on, or a square tee: no slanted edge
            bx, by = -u[0] + d2[0], -u[1] + d2[1]             # bisector of the inside angle
            bl = math.hypot(bx, by)
            r = max(w, mm(t2.GetWidth())) / 2 / math.sin(math.radians(ang2) / 2)
            corner = (pout[0] + bx / bl * r, pout[1] + by / bl * r)
            gap = 0.0 if inside(poly, corner) else min(pt_seg(corner, poly[k], poly[(k + 1) % len(poly)])
                                                       for k in range(len(poly)))
            if gap < NOTCH:
                problems.append("notch %.3f mm  %s  %s bend at %s beside %s" % (max(gap, 0.0), b.GetLayerName(t.GetLayer()),
                                                                               t.GetNetname(), pout, name))

for s in sorted(set(problems)):
    print(s)
print("%d geometry problems" % len(set(problems)))
sys.exit(1 if problems else 0)
