"""Load symbols from KiCad .kicad_sym libraries, flattened for a schematic's (lib_symbols) block.

A schematic embeds each library symbol under the name "<nick>:<name>", with derived symbols ("extends")
flattened onto their parent: the parent's units and pins, the child's properties.
"""
import os
from sexpr import parse, find, find1, Q

STOCK = "/Applications/KiCad/KiCad.app/Contents/SharedSupport/symbols"
_cache = {}


def _lib(path):
    if path not in _cache:
        _cache[path] = {s[1]: s for s in find(parse(open(path).read()), "symbol")}
    return _cache[path]


def _rename_units(sym, old, new):
    out = []
    for x in sym:
        if isinstance(x, list) and x and x[0] == "symbol" and isinstance(x[1], str) and x[1].startswith(old + "_"):
            y = list(x)
            y[1] = Q(new + x[1][len(old):])
            out.append(y)
        else:
            out.append(x)
    return out


def load(nick, name, path=None):
    """Return the flattened symbol, named nick:name, as a parsed s-expression list."""
    path = path or os.path.join(STOCK, nick + ".kicad_sym")
    lib = _lib(path)
    sym = lib[name]
    ext = find1(sym, "extends")
    if ext:
        parent = load(nick, ext[1], path)
        pname = ext[1]
        props = {p[1]: p for p in find(sym, "property")}
        flat = [parent[0], Q(name)]
        for x in parent[2:]:
            if isinstance(x, list) and x and x[0] == "property" and x[1] in props:
                flat.append(props.pop(x[1]))
            elif isinstance(x, list) and x and x[0] == "symbol":
                y = list(x)
                sub = y[1]
                base = pname if ":" not in pname else pname.split(":", 1)[1]
                if sub.startswith(base + "_"):
                    y[1] = Q(name + sub[len(base):])
                flat.append(y)
            else:
                flat.append(x)
        # child-only properties go after the parent's properties
        idx = max(i for i, x in enumerate(flat) if isinstance(x, list) and x and x[0] == "property") + 1
        for p in props.values():
            flat.insert(idx, p)
            idx += 1
        sym = flat
    out = list(sym)
    out[1] = Q(nick + ":" + name)
    return out


def pins(sym):
    """pin number -> (x, y, angle, name, type) in symbol-local coordinates (Y up)."""
    res = {}
    for sub in find(sym, "symbol"):
        for p in find(sub, "pin"):
            at = find1(p, "at")
            res.setdefault(find1(p, "number")[1],
                           (float(at[1]), float(at[2]), float(at[3]) if len(at) > 3 else 0.0,
                            find1(p, "name")[1], p[1]))
    return res
