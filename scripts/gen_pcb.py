"""Flix micro-drone PCB frame: placement, routing, zones (runs inside the KiCad 9 chroot).

usage: python3 gen_pcb.py net.json frame.json out.kicad_pcb
Top copper = +BATT pour, bottom copper = GND pour; gate signals run on the bottom from the THT header pads.
"""
import json
import math
import sys

import pcbnew

net_data, frame, OUT = json.load(open(sys.argv[1])), json.load(open(sys.argv[2])), sys.argv[3]
LIBS = {"Drone": "/work/drone/hw/Drone.pretty"}
mm = pcbnew.FromMM
P = lambda x, y: pcbnew.VECTOR2I(mm(x), mm(y))
F, B = pcbnew.F_Cu, pcbnew.B_Cu
b = pcbnew.BOARD()
C = frame["center"]

nets = {}
for name in sorted(set(net_data["pads"].values())):
    n = pcbnew.NETINFO_ITEM(b, name); b.Add(n); nets[name] = n
pad_net = {tuple(k.split(".")): v for k, v in net_data["pads"].items()}
NET = lambda short: nets[short if short in nets else "/" + short]

# ---------------------------------------------------------------- outline
pts = frame["outline"]
for a, c in zip(pts, pts[1:]):
    s = pcbnew.PCB_SHAPE(b, pcbnew.SHAPE_T_SEGMENT)
    s.SetStart(P(*a)); s.SetEnd(P(*c)); s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(mm(0.1)); b.Add(s)

# ---------------------------------------------------------------- footprints
fps = {}
for ref, value, fpid in net_data["comps"]:
    lib, name = fpid.split(":")
    fp = pcbnew.FootprintLoad(LIBS.get(lib, f"/usr/share/kicad/footprints/{lib}.pretty"), name)
    fp.SetFPID(pcbnew.LIB_ID(lib, name))
    fp.SetReference(ref); fp.SetValue(value); fp.Value().SetVisible(False)
    for pad in fp.Pads():
        key = (ref, pad.GetNumber())
        if key in pad_net:
            pad.SetNet(nets[pad_net[key]])
    b.Add(fp); fps[ref] = fp


def padxy(ref, num):
    for p in fps[ref].Pads():
        if p.GetNumber() == num:
            q = p.GetPosition(); return (q.x / 1e6, q.y / 1e6)
    raise KeyError((ref, num))


def place(ref, x, y, cond=None, rot=None, model=None, ref_visible=False):
    fp = fps[ref]
    fp.SetPosition(P(x, y))
    for ang in ([rot] if rot is not None else range(0, 360, 45)):
        fp.SetOrientationDegrees(ang)
        if cond is None or cond(fp):
            break
    else:
        raise RuntimeError(f"no orientation for {ref}")
    if model:
        fp.Models().clear(); m = pcbnew.FP_3DMODEL(); m.m_Filename = model; fp.Models().append(m)
    fp.Reference().SetVisible(ref_visible)
    fp.Reference().SetTextSize(pcbnew.VECTOR2I(mm(1.0), mm(1.0))); fp.Reference().SetTextThickness(mm(0.15))


def track(net, w, layer, *pts):
    for a, c in zip(pts, pts[1:]):
        t = pcbnew.PCB_TRACK(b); t.SetStart(P(*a)); t.SetEnd(P(*c))
        t.SetWidth(mm(w)); t.SetLayer(layer); t.SetNet(NET(net)); b.Add(t)


def via(net, x, y, d=0.7, drill=0.35):
    v = pcbnew.PCB_VIA(b); v.SetPosition(P(x, y)); v.SetWidth(F, mm(d)); v.SetDrill(mm(drill))
    v.SetNet(NET(net)); b.Add(v)


M3D = "${KIPRJMOD}/3d/"
# ESP32 D1 mini: pad 1 (RST) at front-left, antenna to the front (-Y)
place("U1", 138.57, 128.0, rot=0, model=M3D + "ESP32_D1_mini_on_headers.step", ref_visible=False)
# GY-521 header: pins left->right along +X at the rear, module body towards the front
place("J1", 141.11, 181.0, cond=lambda f: padxy("J1", "8")[0] > padxy("J1", "1")[0] + 10 and abs(padxy("J1", "8")[1] - padxy("J1", "1")[1]) < 0.01,
      model=M3D + "GY-521_on_header.step")
place("J2", 152.3, 186.5, cond=lambda f: padxy("J2", "1")[0] > padxy("J2", "2")[0] + 4 and abs(padxy("J2", "1")[1] - padxy("J2", "2")[1]) < 0.01)
fps["J2"].SetExcludedFromBOM(False)
place("C1", 158.6, 186.5, cond=lambda f: padxy("C1", "1")[0] < padxy("C1", "2")[0] - 2 and abs(padxy("C1", "1")[1] - padxy("C1", "2")[1]) < 0.01)
place("C2", 167.2, 148.0, cond=lambda f: padxy("C2", "1")[1] < padxy("C2", "2")[1] - 1 and abs(padxy("C2", "1")[0] - padxy("C2", "2")[0]) < 0.01)

# ---------------------------------------------------------------- motor arms
ARMS = {"FL": (1, "M_FL", "CW  A"), "FR": (2, "M_FR", "CCW B"), "RL": (3, "M_RL", "CCW B"), "RR": (4, "M_RR", "CW  A")}
for pos, (n, gate, label) in ARMS.items():
    mx, my = frame["motors"][pos]
    L = math.hypot(mx - C[0], my - C[1])
    u = ((mx - C[0]) / L, (my - C[1]) / L)
    nv = (-u[1], u[0])
    pt = lambda s, t: (round(C[0] + s * u[0] + t * nv[0], 4), round(C[1] + s * u[1] + t * nv[1], 4))
    st = lambda p: ((p[0] - C[0]) * u[0] + (p[1] - C[1]) * u[1], (p[0] - C[0]) * nv[0] + (p[1] - C[1]) * nv[1])
    R, Qr, Dr, Mr = f"R{n}", f"Q{n}", f"D{n}", f"M{n}"
    place(R, *pt(33.6, 0), cond=lambda f: st(padxy(R, "1"))[1] < -0.5 and abs(st(padxy(R, "1"))[0] - 33.6) < 0.05)
    place(Qr, *pt(36.8, 0), cond=lambda f: st(padxy(Qr, "3"))[0] > 37.3 and abs(st(padxy(Qr, "3"))[1]) < 0.05 and st(padxy(Qr, "1"))[1] < -0.5)
    place(Dr, *pt(46.0, 0), cond=lambda f: st(padxy(Dr, "1"))[1] > 1 and abs(st(padxy(Dr, "1"))[0] - 46.0) < 0.05)
    place(Mr, mx, my, cond=lambda f: st(padxy(Mr, "1"))[1] > 1 and abs(st(padxy(Mr, "1"))[0] - (L - 7.4)) < 0.05)
    neg = f"MOT_{pos}_N"
    vg, vs = pt(31.0, -1.5), pt(31.0, 1.8)
    via(gate, *vg)
    track(gate, 0.3, F, vg, padxy(R, "1"), padxy(Qr, "1"))
    via("GND", *vs, d=0.8, drill=0.4)
    track("GND", 0.4, F, vs, padxy(R, "2"), padxy(Qr, "2"))
    track(neg, 0.8, F, padxy(Qr, "3"), pt(40.2, -2.2), padxy(Dr, "2"), padxy(Mr, "2"))
    # label on the arm
    tx = pcbnew.PCB_TEXT(b); tx.SetText(f"{pos} {label}")
    tx.SetPosition(P(*pt(41.0, 4.0 if pos in ("FL", "RR") else -4.0)))
    ang = math.degrees(math.atan2(-u[1], u[0]))
    if ang > 90: ang -= 180
    if ang < -90: ang += 180
    tx.SetTextAngleDegrees(ang); tx.SetTextSize(pcbnew.VECTOR2I(mm(0.9), mm(0.9))); tx.SetTextThickness(mm(0.14))
    tx.SetLayer(pcbnew.F_SilkS); b.Add(tx)

# gate signals on the bottom layer from the THT header pads
gv = lambda pos: None
for pos, pad, jog in (("FL", "3", 134.0), ("RL", "6", 134.0), ("FR", "12", 166.0), ("RR", "11", 166.0)):
    n, gate, _ = ARMS[pos]
    mx, my = frame["motors"][pos]
    L = math.hypot(mx - C[0], my - C[1]); u = ((mx - C[0]) / L, (my - C[1]) / L); nv = (-u[1], u[0])
    vg = (round(C[0] + 31 * u[0] - 1.5 * nv[0], 4), round(C[1] + 31 * u[1] - 1.5 * nv[1], 4))
    px, py = padxy("U1", pad)
    track(gate, 0.3, B, (px, py), (jog, py), vg)

# ---------------------------------------------------------------- centre wiring (top)
x_scl, x_sda = padxy("J1", "3")[0], padxy("J1", "4")[0]
y_j1 = padxy("J1", "1")[1]
track("SCL", 0.25, F, padxy("U1", "14"), (x_scl, padxy("U1", "14")[1]), padxy("J1", "3"))
track("SDA", 0.25, F, padxy("U1", "13"), (x_sda, padxy("U1", "13")[1]), padxy("J1", "4"))
p8 = padxy("U1", "8")
track("+3V3", 0.4, F, p8, (140.5, p8[1] + 1.93), (140.5, y_j1 - 1.6), padxy("J1", "1"))
g10 = padxy("U1", "10")
via("GND", g10[0] - 2.8, g10[1], d=0.8, drill=0.4); track("GND", 0.5, F, g10, (g10[0] - 2.8, g10[1]))
j2 = padxy("J1", "2")
via("GND", j2[0], j2[1] - 2.8, d=0.8, drill=0.4); track("GND", 0.5, F, j2, (j2[0], j2[1] - 2.8))
c1 = padxy("C1", "2")
via("GND", c1[0] + 2.0, c1[1], d=0.8, drill=0.4); track("GND", 0.6, F, c1, (c1[0] + 2.0, c1[1]))
c2 = padxy("C2", "2")
via("GND", c2[0], c2[1] + 2.2, d=0.8, drill=0.4); track("GND", 0.6, F, c2, (c2[0], c2[1] + 2.2))
for x, y in ((150, 160), (133, 150), (167, 160), (150, 120.5 + 4.5)):
    pass  # (stitching vias are not needed: the top is +BATT, not GND)

# ---------------------------------------------------------------- zones and antenna keep-out
outline = frame["outline"]
for layer, net, prio in ((F, "+BATT", 0), (B, "GND", 0)):
    z = pcbnew.ZONE(b); z.SetLayer(layer); z.SetNet(NET(net)); z.SetAssignedPriority(prio)
    z.SetLocalClearance(mm(0.3)); z.SetMinThickness(mm(0.25))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
    z.SetThermalReliefGap(mm(0.3)); z.SetThermalReliefSpokeWidth(mm(0.5))
    o = z.Outline(); o.NewOutline()
    for x, y in ((99, 99), (201, 99), (201, 201), (99, 201)):
        o.Append(mm(x), mm(y))
    b.Add(z)
ka = pcbnew.ZONE(b); ka.SetIsRuleArea(True); ka.SetLayerSet(pcbnew.LSET.AllCuMask())
ka.SetDoNotAllowCopperPour(True); ka.SetDoNotAllowTracks(True); ka.SetDoNotAllowVias(True)
ka.SetDoNotAllowPads(False); ka.SetDoNotAllowFootprints(False)
o = ka.Outline(); o.NewOutline()
for x, y in ((133, 112), (167, 112), (167, 124.5), (133, 124.5)):
    o.Append(mm(x), mm(y))
b.Add(ka)

# ---------------------------------------------------------------- silkscreen
def silk(t, x, y, size=1.0, layer=pcbnew.F_SilkS, ang=0):
    tx = pcbnew.PCB_TEXT(b); tx.SetText(t); tx.SetPosition(P(x, y)); tx.SetTextAngleDegrees(ang)
    tx.SetTextSize(pcbnew.VECTOR2I(mm(size), mm(size))); tx.SetTextThickness(mm(size * 0.15))
    tx.SetLayer(layer); tx.SetMirrored(layer == pcbnew.B_SilkS); b.Add(tx)


def rect(x0, y0, x1, y1, layer=pcbnew.F_SilkS):
    for a, c in (((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))):
        s = pcbnew.PCB_SHAPE(b, pcbnew.SHAPE_T_SEGMENT); s.SetStart(P(*a)); s.SetEnd(P(*c))
        s.SetLayer(layer); s.SetWidth(mm(0.15)); b.Add(s)


rect(134.5, 118.6, 165.5, 156.9)
silk("ESP32 D1 mini", 150.0, 159.0, 1.0)
silk("^ FRONT (antenna) ^", 150.0, 117.2, 0.9)
rect(139.5, 166.3, 160.5, 179.2)
silk("GY-521 (chips up)", 150.0, 164.6, 0.9)
silk("BAT+", padxy("J2", "1")[0] + 0.2, 189.0, 0.8)
silk("BAT-", padxy("J2", "2")[0] - 0.2, 189.0, 0.8)
silk("FLIX FRAME v1.0", 150.0, 157.5, 2.0, pcbnew.B_SilkS)
silk("O. Pokryshchuk  2026", 150.0, 161.5, 1.2, pcbnew.B_SilkS)
silk("1S LiPo  |  8520 + 55mm props", 150.0, 165.0, 1.0, pcbnew.B_SilkS)

# zones are filled by kicad-cli (drc --refill-zones)
b.SetCopperLayerCount(2)
b.GetDesignSettings().SetBoardThickness(mm(1.6))
tb = b.GetTitleBlock(); tb.SetTitle("Flix micro-drone PCB frame"); tb.SetRevision("1.0"); tb.SetCompany("Oleksandr Pokryshchuk")
pcbnew.SaveBoard(OUT, b)
print("saved", OUT)
