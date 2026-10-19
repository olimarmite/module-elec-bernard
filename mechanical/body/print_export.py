# Print-ready export -> print/*.stl and print/*.3mf, each part already in its print
# orientation (sitting on z = 0), plus an overhang report for a support-free check.
# Run after the part scripts: freecadcmd print_export.py
import os
import math
import FreeCAD as App
import Part
import Mesh
import MeshPart

OUT_DIR = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.getcwd()
import sys
sys.path.insert(0, OUT_DIR)
import frozen                         # printed parts: their print files are never rewritten
PRINT_DIR = os.path.join(OUT_DIR, "print")
os.makedirs(PRINT_DIR, exist_ok=True)
V, R = App.Vector, App.Rotation
BED = 256.0             # Bambu Lab X1/P1 build plate (H2D is larger)

# (step file, rotation to print orientation, qty, material, why this way up)
PARTS = [
    ("part1_base", R(), 1, "PLA black", "floor on the bed"),
    ("part2_diffuser", R(V(1, 0, 0), 180), 1, "PLA white", "skin (visible face) on the bed, rim up"),
    ("part3_wire_plate", R(), 1, "PLA white", "flat, grooves up"),
    ("part4a_front", R(V(1, 0, 0), 90), 1, "PLA white", "outer face on the bed"),
    ("part4b_back", R(V(1, 0, 0), -90), 1, "PLA white", "outer face on the bed"),
    ("part4c_left", R(V(0, 1, 0), -90), 1, "PLA white", "outer face on the bed"),
    ("part4d_right", R(V(0, 1, 0), 90), 1, "PLA white", "outer face on the bed"),
    ("part4e_top", R(), 1, "PLA white", "flat, top face up (pins up)"),
    ("part4g_rib", R(V(1, 0, 0), 90), 1, "PLA white", "lying on its front face"),
    ("part5_side_panel", R(V(1, 0, 0), 90), 3, "PLA any colour", "outer face on the bed"),
    ("part5_front_panel", R(V(1, 0, 0), 90), 1, "PLA white", "outer face on the bed (eyes glow through a 0.6 skin)"),
    # V2 (servo turned 90 deg, LED tray screwed from below, counterbores, 0.6 mm wire plate)
    ("part1_base_v2", R(), 1, "PLA white", "floor on the bed (white: reflects the light; it is also the top frame)"),
    ("part2_diffuser_v2", R(V(1, 0, 0), 180), 1, "PLA white", "skin (visible face) on the bed, rim up"),
    ("part3_wire_frame_v2", R(), 1, "PLA white", "flat, teeth up"),
    ("part3_wire_cover_v2", R(V(1, 0, 0), 180), 1, "PLA white", "top face down (flat ring)"),
    ("part4a_front_v2", R(V(1, 0, 0), 90), 1, "PLA white", "outer face on the bed"),
    ("part4b_back_v2", R(V(1, 0, 0), -90), 1, "PLA white", "outer face on the bed"),
    ("part4c_left_v2", R(V(0, 1, 0), -90), 1, "PLA white", "outer face on the bed"),
    ("part4d_right_v2", R(V(0, 1, 0), 90), 1, "PLA white", "outer face on the bed"),
    ("part4g_rib_v2", R(V(0, 1, 0), 90), 1, "PLA white", "lying on its servo face"),
    ("part7_leaf", R(V(0, 1, 0), 90), 1, "PLA white", "lying on its side, +x face down (both holes vertical, thinned foot on the bed)"),
    ("part8a_crank", R(V(0, 1, 0), 90), 1, "PLA white", "spline bore on the bed, crank pin up"),
    ("part8b_link", R(V(0, 1, 0), 90), 1, "PLA white", "flat"),
    ("part8a_crank_v2", R(V(0, 1, 0), 90), 1, "PLA white", "spline bore through, pin hole up, 100 % infill"),
    ("part8b_link_v3", R(V(0, 1, 0), 90), 1, "PLA white", "flat, closed rings, 100 % infill"),
    # base (socle)
    ("part6a_base_top", R(V(1, 0, 0), 180), 1, "PLA white", "top face down (clean top, teardrop holes)"),
    ("part6b_base_box", R(), 1, "PLA white", "bottom down"),
    ("part6c_button_cap", R(V(1, 0, 0), -60), 3, "PLA white", "flange down, stem up"),   # -(90 - FACE_TILT)
    ("part6d_pot_knob", R(V(1, 0, 0), 120), 1, "PLA white", "head down, bore up"),
]
MAX_OVERHANG = 45.0     # deg from vertical, beyond that a face needs support or must bridge

for name, rot, qty, mat, how in PARTS:
    if frozen.is_frozen(name):
        print(f"{name:18s} PRINTED (frozen.json) - print files kept as printed")
        continue
    shape = Part.read(os.path.join(OUT_DIR, name + ".step"))
    shape.rotate(V(0, 0, 0), rot.Axis, math.degrees(rot.Angle))
    bb = shape.BoundBox                                  # centred on the plate (clear of the
    shape.translate(V(BED / 2 - bb.Center.x, BED / 2 - bb.Center.y, -bb.ZMin))   # front-left exclusion zone)
    bb = shape.BoundBox
    mesh = MeshPart.meshFromShape(Shape=shape, LinearDeflection=0.02, AngularDeflection=0.2)
    mesh.write(os.path.join(PRINT_DIR, name + ".stl"))
    try:
        mesh.write(os.path.join(PRINT_DIR, name + ".3mf"))
    except Exception as ex:
        print("  (3mf export not available:", ex, ")")

    # downward faces steeper than the limit, not on the bed: flat ones are bridges
    lim = math.cos(math.radians(90 - MAX_OVERHANG)) + 0.01   # exact 45 deg faces are fine
    flat, slanted, spots, sspots = 0.0, 0.0, {}, {}
    for f in mesh.Facets:
        n = f.Normal
        zmin = min(p[2] for p in f.Points)
        if zmin < 0.05 or n.z > -lim:
            continue
        if n.z < -0.999:
            flat += f.Area
            key = round(zmin, 1)
            spots[key] = spots.get(key, 0) + f.Area
        else:
            slanted += f.Area
            key = round(zmin, 0)
            sspots[key] = sspots.get(key, 0) + f.Area
    fits = bb.XLength <= BED and bb.YLength <= BED and bb.ZLength <= BED
    print(f"{name:18s} x{qty}  {mat:9s} {bb.XLength:6.1f} x {bb.YLength:6.1f} x {bb.ZLength:6.1f} mm "
          f"{'fits' if fits else '!! TOO BIG'}  | {how}")
    print(f"{'':22s}flat downward (bridges) {flat:7.0f} mm2, steeper than {MAX_OVERHANG:.0f} deg {slanted:6.0f} mm2")
    if spots:
        top = sorted(spots.items(), key=lambda kv: -kv[1])[:6]
        print(f"{'':22s}bridge heights (z: mm2): " + ", ".join(f"{z}: {a:.0f}" for z, a in top))
    if sspots:
        top = sorted(sspots.items(), key=lambda kv: -kv[1])[:6]
        print(f"{'':22s}steep overhang heights (z: mm2): " + ", ".join(f"{z}: {a:.0f}" for z, a in top))
print("saved to", PRINT_DIR)
