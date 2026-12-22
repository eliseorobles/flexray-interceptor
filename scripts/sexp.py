"""Minimal S-expression reader and writer for KiCad files, plus library-symbol helpers."""
import os
import pathlib
import re

KICAD_SYMBOLS = pathlib.Path(os.environ.get("KICAD9_SYMBOL_DIR", "/usr/share/kicad/symbols"))
_TOKEN = re.compile(r'\s*(?:(\()|(\))|"((?:[^"\\]|\\.)*)"|([^\s()"]+))')


class Sym(str):
    """An unquoted atom."""


def parse(text):
    stack, cur = [], []
    pos = 0
    while True:
        m = _TOKEN.match(text, pos)
        if not m or m.end() == pos:
            break
        pos = m.end()
        if m.group(1):
            stack.append(cur)
            cur = []
        elif m.group(2):
            done = cur
            cur = stack.pop()
            cur.append(done)
        elif m.group(3) is not None:
            cur.append(m.group(3).replace('\\"', '"').replace("\\\\", "\\"))
        else:
            cur.append(Sym(m.group(4)))
    return cur[0] if len(cur) == 1 else cur


def dump(node, indent=0):
    if isinstance(node, list):
        if not node:
            return "()"
        simple = all(not isinstance(x, list) for x in node)
        if simple:
            return "(" + " ".join(dump(x) for x in node) + ")"
        out = "(" + dump(node[0])
        for x in node[1:]:
            if isinstance(x, list):
                out += "\n" + "  " * (indent + 1) + dump(x, indent + 1)
            else:
                out += " " + dump(x)
        return out + ")"
    if isinstance(node, Sym):
        return str(node)
    if isinstance(node, bool):
        return "yes" if node else "no"
    if isinstance(node, (int, float)):
        s = f"{node:.4f}".rstrip("0").rstrip(".")
        return "0" if s in ("-0", "") else s
    return '"' + str(node).replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"'


def find(node, key):
    return [x for x in node if isinstance(x, list) and x and x[0] == key]


def first(node, key):
    r = find(node, key)
    return r[0] if r else None


_libs = {}


def lib(name):
    if name not in _libs:
        _libs[name] = parse((KICAD_SYMBOLS / f"{name}.kicad_sym").read_text())
    return _libs[name]


def lib_symbol(lib_id):
    """Return a flattened copy of a library symbol (resolves 'extends'), renamed to lib_id."""
    import copy
    libname, symname = lib_id.split(":")
    syms = {s[1]: s for s in find(lib(libname), "symbol")}
    s = copy.deepcopy(syms[symname])
    ext = first(s, "extends")
    if ext:
        parent = copy.deepcopy(syms[ext[1]])
        props = {p[1]: p for p in find(s, "property")}
        body = [x for x in parent if not (isinstance(x, list) and x and x[0] == "property")]
        body = [x for x in body if not (isinstance(x, list) and x and x[0] == "symbol")]
        merged = [Sym("symbol"), symname] + body[2:]
        pprops = {p[1]: p for p in find(parent, "property")}
        pprops.update(props)
        merged += list(pprops.values())
        for sub in find(parent, "symbol"):
            sub[1] = sub[1].replace(ext[1], symname, 1)
            merged.append(sub)
        s = merged
    s[1] = lib_id
    return s


def pins(sym):
    """[(unit, number, name, type, x, y, angle, length)] of a flattened library symbol."""
    out = []
    name = sym[1].split(":")[-1]
    for sub in find(sym, "symbol"):
        m = re.match(r".*_(\d+)_(\d+)$", sub[1])
        unit = int(m.group(1)) if m else 0
        if m and int(m.group(2)) > 1:
            continue  # alternate body style
        for p in find(sub, "pin"):
            at = first(p, "at")
            length = first(p, "length")
            out.append((unit, first(p, "number")[1], first(p, "name")[1], str(p[1]),
                        float(at[1]), float(at[2]), float(at[3]) if len(at) > 3 else 0.0,
                        float(length[1]) if length else 2.54))
    return out
