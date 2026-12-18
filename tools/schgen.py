"""Minimal KiCad 10 schematic writer (one flat sheet), after adapter-pcbs/16607-lib/tools/gen_sch.py.

Coordinates in mm, Y down (schematic convention). Library symbols come from symlib.load() (stock KiCad
libraries or a project .kicad_sym) and are embedded flattened under "<nick>:<name>".
"""
import math, uuid
from collections import Counter
from sexpr import dump
import symlib


def fnum(v):
    s = ("%.4f" % v).rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def rnd(v):
    return round(v * 10000) / 10000


def xform(px, py, rot, mirror_x=False):
    """symbol-local pin offset (Y up) -> schematic offset (Y down) for a symbol at rotation rot (deg, CCW)."""
    vx, vy = px, -py
    if mirror_x:
        vy = -vy
    c = round(math.cos(math.radians(rot)))
    s = round(math.sin(math.radians(rot)))
    return (vx * c + vy * s, -vx * s + vy * c)


class Sheet:
    def __init__(self, ns, sheet_uuid, title, comments=(), date="", rev="", paper="A4"):
        self.ns = ns
        self.sheet_uuid = sheet_uuid
        self.title, self.comments, self.date, self.rev, self.paper = title, comments, date, rev, paper
        self.libs = {}
        self.symbols, self.wires, self.labels, self.noconn, self.texts, self.pin_points = [], [], [], [], [], []
        self.pwr_n = 0

    def uid(self, seed):
        return str(uuid.uuid5(uuid.NAMESPACE_URL, self.ns + "/" + seed))

    def lib(self, lib_id, path=None):
        if lib_id not in self.libs:
            nick, name = lib_id.split(":", 1)
            self.libs[lib_id] = symlib.load(nick, name, path)
        return self.libs[lib_id]

    def add(self, lib_id, ref, value, x, y, rot=0, fp="", props=None, ref_at=None, val_at=None, hide_val=False,
            in_bom=True, on_board=True, dnp=False, in_pos=None, just=None, hide_ref=False, libpath=None, alts=None, mirror=None):
        sym = self.lib(lib_id, libpath)
        d = dict(lib_id=lib_id, ref=ref, value=value, x=x, y=y, rot=rot, fp=fp, props=props or {},
                 uuid=self.uid("sym/" + ref), ref_at=ref_at, val_at=val_at, hide_val=hide_val, in_bom=in_bom,
                 on_board=on_board, dnp=dnp, in_pos=on_board if in_pos is None else in_pos, just=just,
                 hide_ref=hide_ref, alts=alts or {}, mirror=mirror)
        assert mirror in (None, "y") and (mirror is None or rot == 0), "only (mirror y) at rot 0 is supported"
        d["pins"] = {}
        for no, (px, py, _a, _n, _t) in symlib.pins(sym).items():
            dx, dy = xform(-px if mirror == "y" else px, py, rot)
            d["pins"][no] = (rnd(x + dx), rnd(y + dy))
        for pt in set(d["pins"].values()):            # stacked pins (USB-C GND/VBUS) count once
            self.pin_points.append(pt)
        self.symbols.append(d)
        return d

    def W(self, *pts):
        for a, b in zip(pts, pts[1:]):
            assert a[0] == b[0] or a[1] == b[1], ("wire not orthogonal", a, b)
            self.wires.append((rnd(a[0]), rnd(a[1]), rnd(b[0]), rnd(b[1])))

    def L(self, name, x, y, angle=0):
        self.labels.append((name, rnd(x), rnd(y), angle))

    def NC(self, p):
        self.noconn.append(p)

    def T(self, x, y, text, size=1.27):
        self.texts.append((x, y, size, text))

    def PWR(self, kind, x, y, net=None, rot=0, hide_val=False):
        """power symbol; kind GND | +5V | +3V3 | VBUS | FLAG. net renames the value (= the net name)."""
        self.pwr_n += 1
        lib = {"GND": "power:GND", "+5V": "power:+5V", "+3V3": "power:+3V3", "VBUS": "power:VBUS",
               "FLAG": "power:PWR_FLAG"}[kind]
        ref = ("#FLG%02d" if kind == "FLAG" else "#PWR%02d") % self.pwr_n
        val = net or {"GND": "GND", "FLAG": "PWR_FLAG"}.get(kind, kind)
        if kind == "GND":
            va = (x, y + 3.81)
        elif kind == "FLAG":
            va = (x, y + 4.445) if rot == 180 else (x, y - 4.445)
        else:
            va = (x, y - 3.81)
        return self.add(lib, ref, val, x, y, rot, in_bom=False, on_board=False, ref_at=(x, y), val_at=va,
                        hide_val=hide_val)

    # ---------------------------------------------------------------- output
    def _prop(self, name, value, x, y, hide=False, justify=None, angle=0, size=1.27):
        j = f"\n\t\t\t\t(justify {justify})" if justify else ""
        h = "\n\t\t\t(hide yes)" if hide else ""
        v = value.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")
        return (f'\t\t(property "{name}" "{v}"\n\t\t\t(at {fnum(x)} {fnum(y)} {angle}){h}\n'
                f"\t\t\t(show_name no)\n\t\t\t(do_not_autoplace no)\n\t\t\t(effects\n\t\t\t\t(font\n"
                f"\t\t\t\t\t(size {size} {size})\n\t\t\t\t){j}\n\t\t\t)\n\t\t)\n")

    def _emit_symbol(self, d, project):
        s = "\t(symbol\n"
        s += (f'\t\t(lib_id "{d["lib_id"]}")\n\t\t(at {fnum(d["x"])} {fnum(d["y"])} {d["rot"]})\n'
              + ("\t\t(mirror y)\n" if d["mirror"] == "y" else "") +
              f"\t\t(unit 1)\n\t\t(body_style 1)\n\t\t(exclude_from_sim no)\n")
        s += f'\t\t(in_bom {"yes" if d["in_bom"] else "no"})\n\t\t(on_board {"yes" if d["on_board"] else "no"})\n'
        s += f'\t\t(in_pos_files {"yes" if d["in_pos"] else "no"})\n\t\t(dnp {"yes" if d["dnp"] else "no"})\n'
        s += f'\t\t(uuid "{d["uuid"]}")\n'
        ra = d["ref_at"] or (d["x"], d["y"] - 5)
        va = d["val_at"] or (d["x"], d["y"] + 5)
        is_pwr = d["ref"].startswith("#")
        fang = d["rot"] if d["rot"] in (90, 270) else 0
        s += self._prop("Reference", d["ref"], ra[0], ra[1], hide=is_pwr or d["hide_ref"], justify=d["just"], angle=fang)
        s += self._prop("Value", d["value"], va[0], va[1], hide=d["hide_val"], justify=d["just"], angle=fang)
        s += self._prop("Footprint", d["fp"], d["x"], d["y"], hide=True)
        s += self._prop("Datasheet", d["props"].get("Datasheet", "" if is_pwr else "~"), d["x"], d["y"], hide=True)
        s += self._prop("Description", d["props"].get("Description", ""), d["x"], d["y"], hide=True)
        for k, v in d["props"].items():
            if k not in ("Datasheet", "Description"):
                s += self._prop(k, v, d["x"], d["y"], hide=True)
        for no in d["pins"]:
            alt = f'\n\t\t\t(alternate "{d["alts"][no]}")' if no in d["alts"] else ""
            s += f'\t\t(pin "{no}"\n\t\t\t(uuid "{self.uid("pin/" + d["ref"] + "/" + no)}"){alt}\n\t\t)\n'
        s += (f'\t\t(instances\n\t\t\t(project "{project}"\n\t\t\t\t(path "/{self.sheet_uuid}"\n'
              f'\t\t\t\t\t(reference "{d["ref"]}")\n\t\t\t\t\t(unit 1)\n\t\t\t\t)\n\t\t\t)\n\t\t)\n\t)\n')
        return s

    def _junctions(self):
        cnt = Counter()
        for x1, y1, x2, y2 in self.wires:
            cnt[(x1, y1)] += 1
            cnt[(x2, y2)] += 1
        for p in self.pin_points:
            cnt[p] += 1

        def inside(p, w):
            x1, y1, x2, y2 = w
            if p in ((x1, y1), (x2, y2)):
                return False
            if x1 == x2 == p[0] and min(y1, y2) < p[1] < max(y1, y2):
                return True
            return y1 == y2 == p[1] and min(x1, x2) < p[0] < max(x1, x2)

        for p in cnt:
            for w in self.wires:
                if inside(p, w):
                    raise SystemExit(f"point {p} lies inside wire {w}: split the wire")
        return sorted(p for p, n in cnt.items() if n >= 3)

    def emit(self, project):
        used = []
        for d in self.symbols:
            if d["lib_id"] not in used:
                used.append(d["lib_id"])
        o = [f'(kicad_sch\n\t(version 20260306)\n\t(generator "eeschema")\n\t(generator_version "10.0")\n'
             f'\t(uuid "{self.sheet_uuid}")\n\t(paper "{self.paper}")\n']
        tb = f'\t(title_block\n\t\t(title "{self.title}")\n\t\t(date "{self.date}")\n\t\t(rev "{self.rev}")\n'
        for i, c in enumerate(self.comments):
            tb += f'\t\t(comment {i + 1} "{c}")\n'
        o.append(tb + "\t)\n")
        o.append("\t(lib_symbols\n")
        for lid in used:
            o.append("\t\t" + dump(self.libs[lid], 2) + "\n")
        o.append("\t)\n")
        for p in self._junctions():
            o.append(f'\t(junction\n\t\t(at {fnum(p[0])} {fnum(p[1])})\n\t\t(diameter 0)\n\t\t(color 0 0 0 0)\n'
                     f'\t\t(uuid "{self.uid("junc/%s/%s" % p)}")\n\t)\n')
        for p in self.noconn:
            o.append(f'\t(no_connect\n\t\t(at {fnum(p[0])} {fnum(p[1])})\n\t\t(uuid "{self.uid("nc/%s/%s" % p)}")\n\t)\n')
        for i, (x1, y1, x2, y2) in enumerate(self.wires):
            o.append(f'\t(wire\n\t\t(pts\n\t\t\t(xy {fnum(x1)} {fnum(y1)}) (xy {fnum(x2)} {fnum(y2)})\n\t\t)\n'
                     f'\t\t(stroke\n\t\t\t(width 0)\n\t\t\t(type default)\n\t\t)\n\t\t(uuid "{self.uid("wire/%d" % i)}")\n\t)\n')
        for i, (name, x, y, ang) in enumerate(self.labels):
            j = "left bottom" if ang in (0, 90) else "right bottom"
            o.append(f'\t(label "{name}"\n\t\t(at {fnum(x)} {fnum(y)} {ang})\n\t\t(effects\n\t\t\t(font\n'
                     f'\t\t\t\t(size 1.27 1.27)\n\t\t\t)\n\t\t\t(justify {j})\n\t\t)\n\t\t(uuid "{self.uid("label/%d" % i)}")\n\t)\n')
        for i, (x, y, size, t) in enumerate(self.texts):
            t = t.replace('"', '\\"').replace("\n", "\\n")
            o.append(f'\t(text "{t}"\n\t\t(exclude_from_sim no)\n\t\t(at {fnum(x)} {fnum(y)} 0)\n\t\t(effects\n'
                     f'\t\t\t(font\n\t\t\t\t(size {size} {size})\n\t\t\t)\n\t\t\t(justify left top)\n\t\t)\n'
                     f'\t\t(uuid "{self.uid("text/%d" % i)}")\n\t)\n')
        for d in self.symbols:
            o.append(self._emit_symbol(d, project))
        o.append('\t(sheet_instances\n\t\t(path "/"\n\t\t\t(page "1")\n\t\t)\n\t)\n\t(embedded_fonts no)\n)\n')
        return "".join(o)
