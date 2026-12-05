"""Simplified 3D models (CadQuery) for the Flix frame renders."""
import sys
import cadquery as cq

out = sys.argv[1]
box = lambda x, y, z, cx=0, cy=0, cz=0: cq.Workplane("XY").box(x, y, z, centered=(True, True, False)).translate((cx, cy, cz))


def save(parts, name):
    a = cq.Assembly()
    for i, (shape, color) in enumerate(parts):
        a.add(shape, name=f"p{i}", color=cq.Color(*color))
    a.save(f"{out}/{name}.step")


BLACK, GOLD, PCB_BLUE, METAL, DARK = (0.08, 0.08, 0.09), (0.85, 0.68, 0.25), (0.1, 0.25, 0.55), (0.75, 0.76, 0.78), (0.2, 0.2, 0.22)

# ---- ESP32 D1 mini on headers (footprint origin = pad 1; columns at x=0 and 22.86, pins along model -y)
pins_y = [-2.54 * k for k in range(8)]
hdr = cq.Workplane("XY")
pins = cq.Workplane("XY")
for x in (0, 22.86):
    hdr = hdr.union(box(2.5, 20.3, 2.5, x, -8.89, 0))
    for y in pins_y:
        pins = pins.union(box(0.64, 0.64, 11.5, x, y, -3.0))
cx, cy = 11.43, -8.89
pcb = box(31, 39, 1.0, cx, cy - 0.5, 2.5)
wroom_pcb = box(18, 25.5, 0.8, cx, cy + 6.0, 3.5)
shield = box(15.8, 17.6, 2.4, cx, cy + 2.2, 4.3)
usb = box(7.5, 5.5, 2.6, cx, cy - 17.5, 3.5)
save([(hdr, BLACK), (pins, GOLD), (pcb, PCB_BLUE), (wroom_pcb, DARK), (shield, METAL), (usb, METAL)], "ESP32_D1_mini_on_headers")

# ---- GY-521 on header (header footprint: pins along model -y from 0, body along +x)
g_hdr = box(2.5, 20.3, 2.5, 0, -8.89, 0)
g_pins = cq.Workplane("XY")
for y in pins_y:
    g_pins = g_pins.union(box(0.64, 0.64, 8.5, 0, y, -3.0))
g_pcb = box(16, 21, 1.6, 6.7, -8.89, 2.5)
mpu = box(4, 4, 0.9, 8.5, -8.89, 4.1)
ldo = box(2.9, 1.6, 1.1, 12.0, -5.0, 4.1)
save([(g_hdr, BLACK), (g_pins, GOLD), (g_pcb, PCB_BLUE), (mpu, BLACK), (ldo, BLACK)], "GY-521_on_header")

# ---- 8520 motor pushed through the frame + 55 mm 2-blade prop
motor = cq.Workplane("XY").circle(4.25).extrude(20).translate((0, 0, -6))
cap = cq.Workplane("XY").circle(2.5).extrude(1.0).translate((0, 0, 14))
shaft = cq.Workplane("XY").circle(0.5).extrude(5).translate((0, 0, 14))
hub = cq.Workplane("XY").circle(2.2).extrude(4).translate((0, 0, 15))
blade = (cq.Workplane("XY").box(55, 5.5, 0.7).edges("|Z").fillet(2.5)
         .rotate((0, 0, 0), (1, 0, 0), 12).translate((0, 0, 17.5)))
save([(motor, METAL), (cap, DARK), (shaft, METAL), (hub, BLACK), (blade, BLACK)], "Motor_8520_prop55")
print("models saved")
