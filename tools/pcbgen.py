"""PCB building helpers on KiCad 10's pcbnew Python API, after adapter-pcbs/16607-lib/tools/gen_pcb.py.

Run with KiCad's bundled Python (macOS):
  /Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3
Coordinates in mm, Y down (board convention).
"""
import math, os, subprocess, tempfile
import pcbnew
from sexpr import parse, find, find1

KICAD_CLI = "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
FPDIR = "/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints"
F, B, IN1, IN2 = pcbnew.F_Cu, pcbnew.B_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu


def mm(v):
    return pcbnew.FromMM(v)


def P(x, y):
    return pcbnew.VECTOR2I(mm(x), mm(y))


def r4(v):
    return round(v, 4)


def read_netlist(sch):
    """kicad-cli netlist -> (comps {ref: {value, fp, tstamp, fields}}, pinnet {(ref, pin): net}, netnames)"""
    tmp = tempfile.mkdtemp()
    netf = os.path.join(tmp, "net.net")
    subprocess.run([KICAD_CLI, "sch", "export", "netlist", "-o", netf, sch], check=True, capture_output=True)
    nl = parse(open(netf).read())
    comps = {}
    for c in find(find1(nl, "components"), "comp"):
        ref = find1(c, "ref")[1]
        fields = {}
        for f in find(find1(c, "fields") or [], "field"):
            if len(f) > 2:
                fields[find1(f, "name")[1]] = f[2]
        props = {}
        for p in find(c, "property"):
            props[find1(p, "name")[1]] = find1(p, "value")[1] if find1(p, "value") else ""
        comps[ref] = dict(value=find1(c, "value")[1], fp=find1(c, "footprint")[1], tstamp=find1(c, "tstamps")[1],
                          fields=fields, props=props)
    pinnet, netnames = {}, []
    for n in find(find1(nl, "nets"), "net"):
        name = find1(n, "name")[1]
        netnames.append(name)
        for node in find(n, "node"):
            pinnet[(find1(node, "ref")[1], find1(node, "pin")[1])] = name
    return comps, pinnet, netnames


class Board:
    def __init__(self, out, sch, prj, libs, layers=4):
        self.out, self.sch, self.prj, self.libs = out, sch, prj, libs
        self.comps, self.pinnet, netnames = read_netlist(sch)
        if os.path.exists(out):
            os.remove(out)             # rebuilt from scratch; NewBoard keeps the .kicad_pro settings
        self.b = pcbnew.NewBoard(out)
        self.b.SetCopperLayerCount(layers)
        self.nets = {}
        for name in netnames:
            ni = pcbnew.NETINFO_ITEM(self.b, name)
            self.b.Add(ni)
            self.nets[name] = ni
            self.nets[name.lstrip("/")] = ni
        self.fps = {}
        self.vias = []

    # ---------------------------------------------------------------- footprints
    def load_fp(self, fpid):
        nick, name = fpid.split(":")
        path = self.libs.get(nick, os.path.join(FPDIR, nick + ".pretty"))
        fp = pcbnew.FootprintLoad(path, name)
        assert fp is not None, fpid
        fp.SetFPID(pcbnew.LIB_ID(nick, name))
        return fp

    def place(self, ref, x, y, rot=0, side=F, ref_silk=None, ref_size=0.8):
        c = self.comps[ref]
        fp = self.load_fp(c["fp"])
        # the part's body on the fab layer, measured before the footprint is placed (library orientation)
        fab0 = pcbnew.F_Fab
        body = None
        for g in fp.GraphicalItems():
            if g.GetLayer() == fab0 and g.GetClass() != "PCB_TEXT":
                bb = g.GetBoundingBox()
                e = (pcbnew.ToMM(bb.GetLeft()), pcbnew.ToMM(bb.GetTop()), pcbnew.ToMM(bb.GetRight()), pcbnew.ToMM(bb.GetBottom()))
                body = e if body is None else (min(body[0], e[0]), min(body[1], e[1]), max(body[2], e[2]), max(body[3], e[3]))
        fp.SetReference(ref)
        fp.SetValue(c["value"])
        fp.SetPath(pcbnew.KIID_PATH("/" + c["tstamp"]))
        fp.SetSheetname("/")
        fp.SetSheetfile(self.prj + ".kicad_sch")
        fp.SetPosition(P(x, y))
        if side == B:
            fp.Flip(P(x, y), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
        fp.SetOrientationDegrees(rot)
        fp.SetField("Description", c["fields"].get("Description", ""))   # the symbol's, even when empty
        fp.GetField("Description").SetVisible(False)
        for k, v in c["fields"].items():
            if k in ("Footprint", "Reference", "Value"):
                continue
            fp.SetField(k, v)
            fld = fp.GetField(k)
            if fld is not None:
                fld.SetVisible(False)
        attrs = fp.GetAttributes()
        if c["props"].get("exclude_from_bom") is not None:
            attrs |= pcbnew.FP_EXCLUDE_FROM_BOM
        if c["props"].get("exclude_from_pos_files") is not None:
            attrs |= pcbnew.FP_EXCLUDE_FROM_POS_FILES
        if c["props"].get("dnp") is not None:
            attrs |= pcbnew.FP_DNP
        fp.SetAttributes(attrs)
        for pad in fp.Pads():
            n = self.pinnet.get((ref, pad.GetNumber()))
            if n and n in self.nets:
                pad.SetNet(self.nets[n])
        r = fp.Reference()
        silk = pcbnew.F_SilkS if side == F else pcbnew.B_SilkS
        fab = pcbnew.F_Fab if side == F else pcbnew.B_Fab
        if ref_silk is not None:
            r.SetLayer(silk)
            r.SetTextSize(pcbnew.VECTOR2I(mm(ref_size), mm(ref_size)))
            r.SetTextThickness(mm(0.15 if ref_size >= 1.0 else 0.12))
            rx, ry, ra = ref_silk if len(ref_silk) == 3 else (ref_silk[0], ref_silk[1], 0)
            r.SetPosition(P(rx, ry))
            r.SetTextAngleDegrees(ra)
            r.SetVisible(True)
        else:
            r.SetLayer(fab)
            r.SetTextSize(pcbnew.VECTOR2I(mm(0.6), mm(0.6)))     # readable on the assembly drawing
            r.SetTextThickness(mm(0.1))
            r.SetPosition(P(x, y))
            # most footprints also carry their own "${REFERENCE}" text on the fab layer (0.26-1 mm), which would print a
            # second designator on top of this one. Then that text is the designator: sized like this one, and the
            # field is hidden. (KiCad 10 keeps no hide flag on footprint texts, and removing it would make the
            # footprint differ from its library; DRC does not compare text sizes.)
            own = [g for g in fp.GraphicalItems()
                   if g.GetClass() == "PCB_TEXT" and g.GetText() == "${REFERENCE}" and g.GetLayer() == fab]
            # as large as fits inside the body outline: 0.6 mm at most, 0.6x the body's short side, and the whole
            # designator within 0.85 of the long side (about 0.84 x height per character); an 0402 gets 0.3 mm
            h = 0.6
            if body is not None:
                w_, l_ = sorted((body[2] - body[0], body[3] - body[1]))
                h = min(0.6, 0.6 * w_, 0.85 * l_ / (0.84 * len(ref)))
            for g in own:
                g.SetTextSize(pcbnew.VECTOR2I(mm(h), mm(h)))
                g.SetTextThickness(mm(max(0.05, round(0.15 * h, 3))))
            if own:
                r.SetVisible(False)
        fp.Value().SetVisible(False)
        self.b.Add(fp)
        self.fps[ref] = fp
        return fp

    def hole(self, ref, fpid, x, y):
        h = self.load_fp(fpid)
        h.SetReference(ref)
        h.SetValue(fpid.split(":")[1])
        h.SetBoardOnly(True)
        h.SetAttributes(h.GetAttributes() | pcbnew.FP_EXCLUDE_FROM_BOM | pcbnew.FP_EXCLUDE_FROM_POS_FILES)
        h.SetPosition(P(x, y))
        h.Reference().SetLayer(pcbnew.F_Fab)
        h.Reference().SetTextSize(pcbnew.VECTOR2I(mm(0.5), mm(0.5)))
        h.Reference().SetTextThickness(mm(0.08))
        h.Reference().SetPosition(P(x, y))
        h.Value().SetVisible(False)
        self.b.Add(h)
        self.fps[ref] = h
        return h

    def pad(self, ref, num):
        for p in self.fps[ref].Pads():
            if p.GetNumber() == num:
                v = p.GetPosition()
                return (r4(pcbnew.ToMM(v.x)), r4(pcbnew.ToMM(v.y)))
        raise KeyError((ref, num))

    def pads(self, ref, num):
        out = []
        for p in self.fps[ref].Pads():
            if p.GetNumber() == num:
                v = p.GetPosition()
                out.append((r4(pcbnew.ToMM(v.x)), r4(pcbnew.ToMM(v.y))))
        return out

    def pad_bbox(self, ref, num, at=None):
        """(x0, y0, x1, y1) of the pad `num` of `ref` (the one centred on `at` when several share the number)"""
        for p in self.fps[ref].Pads():
            v = p.GetPosition()
            if p.GetNumber() == num and (at is None or (abs(pcbnew.ToMM(v.x) - at[0]) < 1e-3 and abs(pcbnew.ToMM(v.y) - at[1]) < 1e-3)):
                bb = p.GetBoundingBox()
                return tuple(r4(pcbnew.ToMM(c)) for c in (bb.GetLeft(), bb.GetTop(), bb.GetRight(), bb.GetBottom()))
        raise KeyError((ref, num, at))

    def net_of(self, ref, num):
        return self.pinnet.get((ref, num))

    # ---------------------------------------------------------------- copper
    def T(self, net, pts, w=0.2, layer=F):
        for a, b in zip(pts, pts[1:]):
            if abs(a[0] - b[0]) < 1e-6 and abs(a[1] - b[1]) < 1e-6:
                continue
            t = pcbnew.PCB_TRACK(self.b)
            t.SetStart(P(*a)); t.SetEnd(P(*b))
            t.SetWidth(mm(w)); t.SetLayer(layer); t.SetNet(self.nets[net])
            self.b.Add(t)

    def V(self, net, x, y, drill=0.3, dia=0.6):
        v = pcbnew.PCB_VIA(self.b)
        v.SetPosition(P(x, y)); v.SetDrill(mm(drill)); v.SetWidth(mm(dia))
        v.SetViaType(pcbnew.VIATYPE_THROUGH); v.SetNet(self.nets[net])
        v.SetFrontTentingMode(pcbnew.TENTING_MODE_TENTED)
        v.SetBackTentingMode(pcbnew.TENTING_MODE_TENTED)
        self.b.Add(v)
        self.vias.append((x, y, dia))
        return v

    def Z(self, net, layer, pts, prio=0, clearance=0.2, minw=0.2, name="", thermal=False, spoke=0.3, gap=0.25):
        z = pcbnew.ZONE(self.b)
        z.SetLayer(layer)
        z.SetNet(self.nets[net])
        o = z.Outline(); o.NewOutline()
        for x, y in pts:
            o.Append(mm(x), mm(y))
        z.SetAssignedPriority(prio)
        z.SetLocalClearance(mm(clearance))
        z.SetMinThickness(mm(minw))
        if thermal:
            z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
            z.SetThermalReliefSpokeWidth(mm(spoke))
            z.SetThermalReliefGap(mm(gap))
        else:
            z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
        if name:
            z.SetZoneName(name)
        self.b.Add(z)
        return z

    def keepout(self, pts, layers, name, tracks=True, vias=True, fills=True, pads=False, fps=False):
        k = pcbnew.ZONE(self.b)
        k.SetIsRuleArea(True)
        k.SetDoNotAllowTracks(tracks); k.SetDoNotAllowVias(vias); k.SetDoNotAllowZoneFills(fills)
        k.SetDoNotAllowPads(pads); k.SetDoNotAllowFootprints(fps)
        ls = pcbnew.LSET()
        for l in layers:
            ls.AddLayer(l)
        k.SetLayerSet(ls)
        o = k.Outline(); o.NewOutline()
        for x, y in pts:
            o.Append(mm(x), mm(y))
        k.SetZoneName(name)
        self.b.Add(k)
        return k

    @staticmethod
    def circle_pts(cx, cy, r, n=48):
        return [(cx + r * math.cos(2 * math.pi * i / n), cy + r * math.sin(2 * math.pi * i / n)) for i in range(n)]

    # ---------------------------------------------------------------- graphics
    def seg(self, layer, a, b, w=0.1):
        s = pcbnew.PCB_SHAPE(self.b)
        s.SetShape(pcbnew.SHAPE_T_SEGMENT); s.SetLayer(layer)
        s.SetStart(P(*a)); s.SetEnd(P(*b)); s.SetWidth(mm(w))
        self.b.Add(s)
        return s

    def arc(self, layer, start, mid, end, w=0.1):
        s = pcbnew.PCB_SHAPE(self.b)
        s.SetShape(pcbnew.SHAPE_T_ARC); s.SetLayer(layer)
        s.SetArcGeometry(P(*start), P(*mid), P(*end)); s.SetWidth(mm(w))
        self.b.Add(s)
        return s

    def circ(self, layer, c, r, w, fill=False):
        s = pcbnew.PCB_SHAPE(self.b)
        s.SetShape(pcbnew.SHAPE_T_CIRCLE); s.SetLayer(layer)
        s.SetCenter(P(*c)); s.SetEnd(P(c[0] + r, c[1])); s.SetWidth(mm(w)); s.SetFilled(fill)
        self.b.Add(s)
        return s

    def poly(self, layer, pts, w=0.0, fill=True):
        s = pcbnew.PCB_SHAPE(self.b)
        s.SetShape(pcbnew.SHAPE_T_POLY); s.SetLayer(layer)
        s.SetPolyPoints([P(x, y) for x, y in pts]); s.SetWidth(mm(w)); s.SetFilled(fill)
        self.b.Add(s)
        return s

    def text(self, layer, s_, x, y, size=0.8, th=0.15, angle=0, hj=None, vj=None, bold=False, mirror=False, width=None):
        t = pcbnew.PCB_TEXT(self.b)
        t.SetText(s_); t.SetLayer(layer); t.SetPosition(P(x, y))
        t.SetTextSize(pcbnew.VECTOR2I(mm(width or size), mm(size))); t.SetTextThickness(mm(th))
        t.SetTextAngleDegrees(angle)
        if bold:
            t.SetBold(True)
        if mirror:
            t.SetMirrored(True)
        if hj:
            t.SetHorizJustify({"left": pcbnew.GR_TEXT_H_ALIGN_LEFT, "right": pcbnew.GR_TEXT_H_ALIGN_RIGHT,
                               "center": pcbnew.GR_TEXT_H_ALIGN_CENTER}[hj])
        if vj:
            t.SetVertJustify({"top": pcbnew.GR_TEXT_V_ALIGN_TOP, "bottom": pcbnew.GR_TEXT_V_ALIGN_BOTTOM,
                              "center": pcbnew.GR_TEXT_V_ALIGN_CENTER}[vj])
        self.b.Add(t)
        return t

    def rect_outline(self, x0, y0, x1, y1, r=0.0):
        E = pcbnew.Edge_Cuts
        if r <= 0:
            for a, b in (((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))):
                self.seg(E, a, b, 0.05)
            return
        k = r * (1 - math.sqrt(0.5))
        self.seg(E, (x0 + r, y0), (x1 - r, y0), 0.05)
        self.seg(E, (x1, y0 + r), (x1, y1 - r), 0.05)
        self.seg(E, (x1 - r, y1), (x0 + r, y1), 0.05)
        self.seg(E, (x0, y1 - r), (x0, y0 + r), 0.05)
        self.arc(E, (x1 - r, y0), (x1 - k, y0 + k), (x1, y0 + r), 0.05)
        self.arc(E, (x1, y1 - r), (x1 - k, y1 - k), (x1 - r, y1), 0.05)
        self.arc(E, (x0 + r, y1), (x0 + k, y1 - k), (x0, y1 - r), 0.05)
        self.arc(E, (x0, y0 + r), (x0 + k, y0 + k), (x0 + r, y0), 0.05)

    # ---------------------------------------------------------------- save
    def save_and_fill(self):
        pcbnew.SaveBoard(self.out, self.b)
        b = pcbnew.LoadBoard(self.out)      # a fresh load builds the caches the zone filler needs
        b.BuildConnectivity()
        filler = pcbnew.ZONE_FILLER(b)
        filler.Fill(b.Zones())
        pcbnew.SaveBoard(self.out, b)
        return b
