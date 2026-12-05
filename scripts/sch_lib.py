"""Generate the fan-controller schematic (KiCad 9 .kicad_sch).

Netlist follows the diploma E3 (ФКІСІТ 171.005.026) with the fixes listed in README.
Every pin gets a short wire stub ending in a net label or power symbol.
"""
import copy
import sys
import uuid

from sexp import Q, dump, find, first, parse

SYM_DIR = "/opt/q/usr/share/kicad/symbols"
PROJECT = "flix_frame"
ROOT = str(uuid.uuid5(uuid.NAMESPACE_URL, "flix-frame-root"))
STUB = 2.54

_uid_n = 0


def uid():
    global _uid_n
    _uid_n += 1
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"flix-frame-{_uid_n}"))


# ---------------------------------------------------------------- library ---
_lib_cache = {}


def lib_symbol(lib_id):
    """Return a flattened symbol definition named 'Lib:Name'."""
    lib, name = lib_id.split(":")
    if lib not in _lib_cache:
        _lib_cache[lib] = parse(open(f"{SYM_DIR}/{lib}.kicad_sym").read())[0]
    syms = {s[1]: s for s in find(_lib_cache[lib], "symbol")}
    sym = copy.deepcopy(syms[name])
    ext = first(sym, "extends")
    if ext:
        parent = copy.deepcopy(syms[ext[1]])
        own_props = {p[1]: p for p in find(sym, "property")}
        flat = [parent[0], Q(name)]
        for item in parent[2:]:
            if isinstance(item, list) and item[0] == "property" and item[1] in own_props:
                flat.append(own_props[item[1]])
            elif isinstance(item, list) and item[0] == "symbol":
                item[1] = Q(item[1].replace(ext[1], name, 1))
                flat.append(item)
            else:
                flat.append(item)
        sym = flat
    sym[1] = Q(lib_id)
    return sym


def pins_of(lib_id, unit):
    sym = lib_symbol(lib_id)
    out = {}
    for sub in find(sym, "symbol"):
        parts = sub[1].rsplit("_", 2)
        u, style = int(parts[1]), int(parts[2])
        if u not in (0, unit) or style not in (0, 1):
            continue
        for p in find(sub, "pin"):
            x, y, a = (float(v) for v in first(p, "at")[1:4])
            out[first(p, "number")[1]] = (x, y, a)
    return out


# -------------------------------------------------------------- schematic ---
items = []
used_libs = []
pwr_n = 0


def eff(justify=None, hide=False, size=1.27):
    e = ["effects", ["font", ["size", size, size]]]
    if justify:
        e.append(["justify"] + justify.split())
    if hide:
        e.append(["hide", "yes"])
    return e


def prop(name, value, x, y, ang=0, justify=None, hide=False):
    return ["property", Q(name), Q(value), ["at", x, y, ang], eff(justify, hide)]


def place(lib_id, ref, value, x, y, unit=1, footprint="", mirror=False, nets=None,
          fields="right", extra=None, rot=0, value_at=None):
    """Place a symbol and attach a stub + label/power symbol to each pin."""
    if lib_id not in used_libs:
        used_libs.append(lib_id)
    is_power = ref.startswith("#")
    node = ["symbol", ["lib_id", Q(lib_id)], ["at", x, y, rot]]
    if mirror:
        node.append(["mirror", "y"])
    node += [["unit", unit], ["exclude_from_sim", "no"], ["in_bom", "no" if is_power or ref.startswith("H") else "yes"],
             ["on_board", "no" if is_power else "yes"], ["dnp", "no"], ["uuid", Q(uid())]]
    if is_power:
        vx, vy, vj = value_at or (x, y, None)
        node.append(prop("Reference", ref, x, y, 0, hide=True))
        node.append(prop("Value", value, vx, vy, 0, justify=vj, hide=value == "PWR_FLAG" and False))
    else:
        if fields == "right":
            node.append(prop("Reference", ref, x + 2.54, y - 1.27, 0, "left"))
            node.append(prop("Value", value, x + 2.54, y + 1.27, 0, "left"))
        elif fields == "far":
            node.append(prop("Reference", ref, x + 6.35, y - 3.3, 0, "left"))
            node.append(prop("Value", value, x + 6.35, y + 3.3, 0, "left"))
        elif fields == "top":
            node.append(prop("Reference", ref, x, y - 4.5, 0))
            node.append(prop("Value", value, x, y - 2.6, 0))
        elif fields == "opamp":
            node.append(prop("Reference", ref, x + 1.5, y - 6.0, 0))
            node.append(prop("Value", value, x + 1.5, y + 6.0, 0))
        elif fields == "fet":
            node.append(prop("Reference", ref, x + 5.08, y - 1.27, 0, "left"))
            node.append(prop("Value", value, x + 5.08, y + 1.27, 0, "left"))
        elif fields == "conn":
            dx = 2.0 if not mirror else -2.0
            node.append(prop("Reference", ref, x + dx, y - 4.8, 0))
            node.append(prop("Value", value, x + dx, y + 7.6, 0))
    node.append(prop("Footprint", footprint, x, y, 0, hide=True))
    node.append(prop("Datasheet", "~", x, y, 0, hide=True))
    for k, v in (extra or {}).items():
        node.append(prop(k, v, x, y, 0, hide=True))
    pins = pins_of(lib_id, unit)
    for num in pins:
        node.append(["pin", Q(num), ["uuid", Q(uid())]])
    node.append(["instances", ["project", Q(PROJECT), ["path", Q("/" + ROOT), ["reference", Q(ref)],
                                                         ["unit", unit]]]])
    items.append(node)
    for num, net in (nets or {}).items():
        px, py, ang = pins[num]
        sx, sy = (-px if mirror else px), -py
        # outward = opposite of pin direction (lib y-up -> sch y-down)
        d = {0: (-1, 0), 90: (0, 1), 180: (1, 0), 270: (0, -1)}[int(ang)]
        dx, dy = d
        if mirror:
            dx = -dx
        x0, y0 = round(x + sx, 3), round(y + sy, 3)
        if isinstance(net, tuple):
            net, segs = net
        else:
            segs = [((dx, dy), STUB)]
        if net is None:
            continue
        if net == "NC":
            items.append(["no_connect", ["at", x0, y0], ["uuid", Q(uid())]])
            continue
        for (ddx, ddy), ln in segs:
            x1, y1 = round(x0 + ddx * ln, 3), round(y0 + ddy * ln, 3)
            wire(x0, y0, x1, y1)
            x0, y0 = x1, y1
        attach(net, x0, y0, segs[-1][0])


L, R, U, D = (-1, 0), (1, 0), (0, -1), (0, 1)


def flagpair(net, x, y):
    place("power:PWR_FLAG", f"#FLG{len(items):03d}", "PWR_FLAG", x, y, value_at=(x, y - 5.2, None))
    wire(x, y, x + 5.08, y)
    attach(net, x + 5.08, y, R)


def wire(x0, y0, x1, y1):
    items.append(["wire", ["pts", ["xy", x0, y0], ["xy", x1, y1]],
                  ["stroke", ["width", 0], ["type", "default"]], ["uuid", Q(uid())]])


def attach(net, x, y, d):
    global pwr_n
    flag = net.endswith("!")
    net = net.rstrip("!")
    if net in ("VCC", "GND", "+BATT", "+3V3"):
        pwr_n += 1
        if net == "GND":
            rot = {(0, 1): 0, (0, -1): 180, (-1, 0): 270, (1, 0): 90}[d]
        else:
            rot = {(0, -1): 0, (0, 1): 180, (-1, 0): 90, (1, 0): 270}[d]
        off = 3.6
        vx, vy = x + d[0] * off, y + d[1] * off + (0.6 if d[1] > 0 else (-0.6 if d[1] < 0 else 0))
        vj = {(1, 0): "left", (-1, 0): "right"}.get(d)
        place(f"power:{net}", f"#PWR{pwr_n:02d}", net, x, y, rot=rot, value_at=(vx, vy, vj))
        if flag:
            # flag drawn on the opposite side of the stub end, perpendicular is not needed
            place("power:PWR_FLAG", f"#FLG{pwr_n:02d}", "PWR_FLAG", x, y, rot=0,
                  value_at=(x, y - 5.2, None))
        return
    ang, just = {(1, 0): (0, "left bottom"), (-1, 0): (180, "right bottom"),
                 (0, -1): (90, "left bottom"), (0, 1): (270, "right bottom")}[d]
    items.append(["label", Q(net), ["at", x, y, ang], ["effects", ["font", ["size", 1.27, 1.27]],
                                                        ["justify"] + just.split()], ["uuid", Q(uid())]])


def text(s, x, y, size=1.27, bold=False, justify="left"):
    e = ["effects", ["font", ["size", size, size]] + ([["bold", "yes"]] if bold else []),
         ["justify"] + justify.split()]
    items.append(["text", Q(s), ["exclude_from_sim", "no"], ["at", x, y, 0], e, ["uuid", Q(uid())]])


def box(x0, y0, x1, y1, title):
    items.append(["rectangle", ["start", x0, y0], ["end", x1, y1],
                  ["stroke", ["width", 0], ["type", "dash"]], ["fill", ["type", "none"]],
                  ["uuid", Q(uid())]])
    text(title, x0 + 1.27, y0 + 2.54, 1.5, bold=True)



#PARTS
# ------------------------------------------------------------------ write ---
lib_syms = ["lib_symbols"] + [lib_symbol(l) for l in used_libs]
title = ["title_block", ["title", Q("Fan controller (thermostat), LM358 + SI2302")], ["date", Q("2026-11-28")],
         ["rev", Q("1.1")], ["company", Q("Oleksandr Pokryshchuk")],
         ["comment", 1, Q("Based on diploma project FKISIT 171.005.026 (E3), redrawn in KiCad 9")],
         ["comment", 2, Q("Supply 5-12 V DC, fan up to 1 A, 2/3-pin DC fan")]]
doc = ["kicad_sch", ["version", 20250114], ["generator", Q("eeschema")], ["generator_version", Q("9.0")],
       ["uuid", Q(ROOT)], ["paper", Q("A4")], title, lib_syms] + items + \
      [["sheet_instances", ["path", Q("/"), ["page", Q("1")]]], ["embedded_fonts", "no"]]
open(sys.argv[1], "w").write(dump(doc) + "\n")
print("written", sys.argv[1], len(items), "items")
