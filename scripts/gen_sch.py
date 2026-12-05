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
        elif fields == "corner":
            node.append(prop("Reference", ref, x + 11.43, y - 17.78, 0, "left"))
            node.append(prop("Value", value, x + 11.43, y + 17.78, 0, "left"))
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




# ------------------------------------------------------------------ parts ---
FP_R = "Resistor_SMD:R_0805_2012Metric"
MOT = "Drone:Motor_8520"


def mpn(m, mfr):
    return {"MPN": m, "Manufacturer": mfr}


# 1. Power
box(17.78, 20.32, 93.98, 96.52, "1. Battery 1S LiPo")
place("Connector_Generic:Conn_01x02", "J2", "BAT 1S", 27.94, 45.72, mirror=True,
      footprint="Connector_Wire:SolderWire-0.5sqmm_1x02_P4.6mm_D0.9mm_OD2.1mm", fields="conn",
      nets={"1": ("+BATT", [(R, 5.08), (U, 2.54)]), "2": ("GND", [(R, 7.62), (D, 2.54)])},
      extra=mpn("952540 1000mAh + MX2.0 pigtail", "-"))
flagpair("+BATT", 25.4, 66.04)
flagpair("GND", 43.18, 66.04)
place("Device:C", "C1", "47u 10V", 66.04, 48.26, footprint="Capacitor_SMD:C_1206_3216Metric",
      nets={"1": "+BATT", "2": "GND"}, extra=mpn("GRM31CR61A476ME15", "Murata"))
place("Device:C", "C2", "10u 10V", 80.01, 48.26, footprint="Capacitor_SMD:C_0805_2012Metric",
      nets={"1": "+BATT", "2": "GND"}, extra=mpn("C0805C106K8PAC", "KEMET"))
text("C2 next to U1 5V pin", 63.5, 72.39, 1.0)

# 2. MCU
box(99.06, 20.32, 200.66, 96.52, "2. ESP32 D1 mini (plug-in module)")
place("RF_Module:WEMOS_D1_mini", "U1", "ESP32 D1 mini", 144.78, 63.5,
      footprint="RF_Module:WEMOS_D1_mini_light", fields="corner",
      nets={"1": "NC", "15": "NC", "16": "NC", "2": "NC", "3": "M_FL", "14": "SCL", "13": "SDA",
            "12": "M_FR", "11": "M_RR", "4": "NC", "5": "NC", "6": "M_RL", "7": "NC",
            "9": ("+BATT", [(U, 2.54), (L, 5.08), (U, 2.54)]), "8": ("+3V3", [(U, 2.54), (R, 5.08), (U, 2.54)]), "10": "GND"},
      extra=mpn("ESP32 D1 mini (ESP32-WROOM-32)", "AZ-Delivery / MH-ET LIVE"))
text("Only the 16 D1-mini compatible pins are used:\nD0=IO26  D1=IO22(SCL)  D2=IO21(SDA)\nD3=IO17  D4=IO16  D7=IO23", 102.87, 88.9, 1.0)

# 3. IMU
box(205.74, 20.32, 279.4, 96.52, "3. IMU GY-521 (MPU-6050)")
place("Connector_Generic:Conn_01x08", "J1", "GY-521", 228.6, 50.8, mirror=True,
      footprint="Connector_PinHeader_2.54mm:PinHeader_1x08_P2.54mm_Vertical", fields="conn",
      nets={"1": ("+3V3", [(R, 2.54), (U, 2.54)]), "2": ("GND", [(R, 12.7), (D, 22.86)]), "3": "SCL", "4": "SDA", "5": "NC", "6": "NC", "7": "NC", "8": "NC"},
      extra=mpn("GY-521 MPU-6050 module", "-"))
text("1 VCC  2 GND  3 SCL  4 SDA\n5 XDA  6 XCL  7 AD0  8 INT\nI2C address 0x68 (AD0 low)", 236.22, 86.36, 1.0)

# 4. Motor channels
CH = [("FL", "M_FL", "front left, motor 3, CW, prop A, IO26", 1),
      ("FR", "M_FR", "front right, motor 2, CCW, prop B, IO17", 2),
      ("RL", "M_RL", "rear left, motor 0, CCW, prop B, IO23", 3),
      ("RR", "M_RR", "rear right, motor 1, CW, prop A, IO16", 4)]
for i, (pos, gate, title, n) in enumerate(CH):
    bx = 17.78 + i * 66.04
    by = 101.6
    box(bx, by, bx + 60.96, by + 60.96, f"4.{n} Motor {pos}")
    text(title, bx + 1.27, by + 5.6, 1.0)
    neg = f"MOT_{pos}_N"
    place("Motor:Motor_DC", f"M{n}", "8520 3.7V", bx + 30.48, by + 22.86, footprint=MOT,
          nets={"1": "+BATT", "2": None}, extra=mpn("8520 coreless 3.7V + 55mm prop", "-"))
    place("Device:D_Schottky", f"D{n}", "SS14", bx + 48.26, by + 22.86, footprint="Diode_SMD:D_SMA",
          fields="top", nets={"1": ("+BATT", [(U, 2.54)]), "2": ("" + neg, [(D, 2.54)])},
          extra=mpn("SS14", "-"))
    place("Transistor_FET:Q_NMOS_GSD", f"Q{n}", "AO3400A", bx + 27.94, by + 45.72,
          footprint="Package_TO_SOT_SMD:SOT-23", fields="fet",
          nets={"1": gate, "3": None, "2": "GND"}, extra=mpn("AO3400A", "AOS / UMW"))
    wire(bx + 30.48, by + 30.48, bx + 30.48, by + 40.64)
    items.append(["label", Q(neg), ["at", bx + 30.48, by + 35.56, 0], ["effects", ["font", ["size", 1.27, 1.27]], ["justify", "left", "bottom"]], ["uuid", Q(uid())]])
    place("Device:R", f"R{n}", "10k", bx + 10.16, by + 48.26, footprint=FP_R,
          nets={"1": gate, "2": "GND"}, extra=mpn("RC0805FR-0710KL", "Yageo"))

text("Firmware: Flix (github.com/okalachev/flix). Parameters for this board:\n"
     "IMU_MODEL=3  IMU_BUS=1  IMU_PIN_SDA=21  IMU_PIN_SCL=22\n"
     "MOT_PIN_FL=26  MOT_PIN_FR=17  MOT_PIN_RL=23  MOT_PIN_RR=16\n"
     "Motor wires: red/white = +, blue/black = -.  R1-R4 keep motors off during ESP32 boot.",
     17.78, 170.18, 1.27)

# ------------------------------------------------------------------ write ---
lib_syms = ["lib_symbols"] + [lib_symbol(l) for l in used_libs]
title = ["title_block", ["title", Q("Flix micro-drone PCB frame, ESP32 D1 mini + GY-521")], ["date", Q("2026-11-30")],
         ["rev", Q("1.0")], ["company", Q("Oleksandr Pokryshchuk")],
         ["comment", 1, Q("1S LiPo, 4x 8520 brushed motors, AO3400A low-side switches")],
         ["comment", 2, Q("Firmware: Flix (Arduino, MAVLink over Wi-Fi)")]]
doc = ["kicad_sch", ["version", 20250114], ["generator", Q("eeschema")], ["generator_version", Q("9.0")],
       ["uuid", Q(ROOT)], ["paper", Q("A4")], title, lib_syms] + items + \
      [["sheet_instances", ["path", Q("/"), ["page", Q("1")]]], ["embedded_fonts", "no"]]
open(sys.argv[1], "w").write(dump(doc) + "\n")
print("written", sys.argv[1], len(items), "items")
