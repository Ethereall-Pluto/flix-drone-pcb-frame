import json, sys
p = sys.argv[1]; d = json.load(open(p))
ns = d.setdefault("net_settings", {})
base = dict(bus_width=12, diff_pair_gap=0.25, diff_pair_via_gap=0.25, diff_pair_width=0.2,
            line_style=0, microvia_diameter=0.3, microvia_drill=0.1, pcb_color="rgba(0, 0, 0, 0.000)",
            schematic_color="rgba(0, 0, 0, 0.000)", wire_width=6, priority=2147483647)
ns["classes"] = [dict(base, name="Default", clearance=0.2, track_width=0.3, via_diameter=0.7, via_drill=0.35),
                 dict(base, name="Power", clearance=0.25, track_width=0.8, via_diameter=0.9, via_drill=0.45, priority=0)]
ns["netclass_patterns"] = [{"netclass": "Power", "pattern": n} for n in ("+BATT", "GND", "/MOT_*")]
ns["meta"] = {"version": 4}
r = d["board"]["design_settings"]["rules"]
r.update(min_clearance=0.2, min_track_width=0.2, min_via_diameter=0.6, min_through_hole_diameter=0.3,
         min_copper_edge_clearance=0.3, min_hole_clearance=0.25, min_silk_clearance=0.0)
json.dump(d, open(p, "w"), indent=2)
