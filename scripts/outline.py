"""Frame outline: centre body + 4 diagonal arms + motor rings, filleted. Output: KiCad mm polygon."""
import json, math
from shapely.geometry import Point, Polygon, box
from shapely.ops import unary_union

C = (150.0, 150.0)
D = 41.5                       # motor offset from centre along X and Y
ARM_W, RING_R = 10.0, 7.8
body = box(128, 116, 172, 190)
shapes = [body]
motors = {}
for name, sx, sy in (("FL", -1, -1), ("FR", 1, -1), ("RL", -1, 1), ("RR", 1, 1)):
    m = (C[0] + sx * D, C[1] + sy * D)
    motors[name] = m
    ux, uy = sx / math.sqrt(2), sy / math.sqrt(2)
    nx, ny = -uy, ux
    h = ARM_W / 2
    arm = Polygon([(C[0] + nx * h, C[1] + ny * h), (m[0] + nx * h, m[1] + ny * h),
                   (m[0] - nx * h, m[1] - ny * h), (C[0] - nx * h, C[1] - ny * h)])
    shapes += [arm, Point(m).buffer(RING_R, 64)]
frame = unary_union(shapes).buffer(2.5, 32).buffer(-2.5, 32)      # concave fillets
frame = frame.buffer(-1.0, 32).buffer(1.0, 32)                     # round convex corners
frame = frame.simplify(0.02)
pts = [list(map(lambda v: round(v, 4), p)) for p in frame.exterior.coords]
minx, miny, maxx, maxy = frame.bounds
json.dump({"outline": pts, "motors": motors, "center": C}, open("frame.json", "w"))
print(f"bbox {maxx-minx:.2f} x {maxy-miny:.2f} mm, area {frame.area/100:.1f} cm2, points {len(pts)}")
