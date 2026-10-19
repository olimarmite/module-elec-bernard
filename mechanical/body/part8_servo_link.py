# Part 8 - servo -> leaf drive (white): a short crank on the SG90 spline + a link up to the leaf foot (4-bar)
#   servo shaft along x at (y 80, z 131.9), shaft tip at x 80.9 (Ref_SG90 of assemble_cube_v2)
#   part8a_crank   : V1 (printed, frozen) had an integral Ø3 pin and the link ended in a C jaw (snap 0.08 only: it came off)
#   part8a_crank_v2: plate pressed on the spline (hex bore through, no screw), a blind hole at the crank radius for a 1.75
#                    filament pin (same as the leaf foot)
#   part8b_link_v3 : flat bar 1.4 thick at x 78.4 .. 79.8, up through the tray floor slot, a CLOSED ring at each end, both
#                    free on a 1.75 filament pin pressed in the part beyond (top: leaf foot, part7_leaf LINK_HOLE_Y;
#                    bottom: crank). No screw: the exposed end of each pin is flattened with a hot iron (rivet head).
# Assembly: servo + crank on the tray (crank at the neutral angle, arm toward the back, 13 deg up); leaf + link pinned on
# the diffuser, diffuser laid in the tray, leaf upright, tilted until the ring faces the crank hole; then from below, on the
# -x side (free space under the tray floor), the filament pin through the ring into the crank hole, end flattened.
# (A closed ring cannot be slid on an integral pin: the link has to stay at x >= 77.5 to pass the 5 mm floor slot.)
# Ratio: leaf angle ~ servo angle x CRANK_R / LEAF_ARM (0.75), opposite direction (crossed link).
# Print both flat: crank on the +x face (pin hole up), link flat, no support.
# Builds part8_servo_link.FCStd (Params + Bodies "Crank", "Link"), exports part8a_crank_v2 / part8b_link_v3 .step / .stl.
# Run: freecadcmd part8_servo_link.py
import os
import sys
import math
import FreeCAD as App

OUT_DIR = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.getcwd()
sys.path.insert(0, OUT_DIR)
from pdlib import V, new_doc, params_sheet, Body, check_sketches
import Part
import frozen                   # printed parts: their STEP / STL are never rewritten

# ---------------- parameters (mm) ----------------
SHAFT = (80.0, 131.9)   # servo axis (y, z)
SHAFT_TIP_X = 80.9      # SG90 spline tip (29.0 above the servo bottom); spline from x 83.2 (top boss)
SPLINE_AF = 4.6         # bore, hexagon across flats, pressed on the Ø4.8 spline (vertical in print)
CRANK_X = (80.1, 82.9)  # crank plate (x): on the spline (2 mm grip, tip at 80.9), 0.3 short of the top boss
CRANK_R = 4.5           # crank pin radius (the arm + pin must clear the tray floor, 6.1 above the axis)
CRANK_ANGLE = 13.0      # arm at the servo centre position: toward +y, 13 deg up (balances the travel: leaf ~ +/-37 deg)
HUB_D = 6.6            # hub around the spline bore
CRANK_W = 5.0           # arm width (rounded end: 1 mm around the pin; narrow so it clears the tray floor / mount notch to +/-50 deg)
PILOT_AF = 1.7          # hole for the 1.75 filament pin (hexagon across flats, vertical in print), blind, pressed
PILOT_DEPTH = 2.4       # from the crank -x face (x 80.1); 0.4 of wall left on the servo side
LEAF_PIVOT = (81.0, 153.4)   # leaf axle (part7_leaf)
LEAF_ARM = 6.0          # leaf link pin in front of the axle (part7_leaf LINK_HOLE_Y = 75)
LINK_X = (78.4, 79.8)   # link plane: near the middle (it passes the round end of the tray floor slot), beside the
                        # thinned foot / the crank (both from x 80.1)
LINK_W = 3.0            # bar width
TOP_BOSS_D = 4.0        # around the top hole
TOP_HOLE = 2.0          # round hole Ø, free on the 1.75 filament pin
RING_OUT = 4.5          # bottom ring outside
RING_HOLE = 2.0         # bottom hole, round Ø, free on the 1.75 filament pin (like the top)
# --------------------------------------------------
ca = math.radians(CRANK_ANGLE)
P0 = V(0, SHAFT[0] + CRANK_R * math.cos(ca), SHAFT[1] + CRANK_R * math.sin(ca))   # crank pin centre (y, z)
H0 = V(0, LEAF_PIVOT[0] - LEAF_ARM, LEAF_PIVOT[1])            # leaf pin centre
LINK_L = (H0 - P0).Length
d = (H0 - P0).normalize()                                     # link direction (up)
n = V(0, -d.z, d.y)                                           # in-plane normal
at = lambda x, p: V(x, p.y, p.z)

doc = new_doc("part8_servo_link")
params_sheet(doc, [
    ("CRANK_T", CRANK_X[1] - CRANK_X[0], "crank plate thickness (x)"),
    ("LINK_T", LINK_X[1] - LINK_X[0], "link thickness (x)"),
])

# crank: sketches on the plane x = CRANK_X[1] (servo side), normal -x
c = Body(doc, "Crank")
xs = CRANK_X[1]
sk = c.sketch("CrankSketch", V(xs, 0, 0), V(-1, 0, 0), V(0, 1, 0))
sk.stadium(at(xs, (V(0, SHAFT[0], SHAFT[1]) + P0) * 0.5), CRANK_R + CRANK_W, CRANK_W, V(0, math.cos(ca), math.sin(ca)))
c.pad("CrankArm", sk, CRANK_X[1] - CRANK_X[0], expr="Params.CRANK_T")
sk = c.sketch("HubSketch", V(xs, 0, 0), V(-1, 0, 0), V(0, 1, 0))
sk.circle(V(xs, SHAFT[0], SHAFT[1]), HUB_D / 2)
c.pad("CrankHub", sk, CRANK_X[1] - CRANK_X[0], expr="Params.CRANK_T")
sk = c.sketch("BoreSketch", V(xs, 0, 0), V(-1, 0, 0), V(0, 1, 0))
sk.hexagon(V(xs, SHAFT[0], SHAFT[1]), SPLINE_AF, V(0, 0, 1))
c.pocket("SplineBore", sk, along_normal=True, symmetric=True)   # through: a blind flat end needs supports
sk = c.sketch("PinHoleSketch", V(CRANK_X[0], 0, 0), V(-1, 0, 0), V(0, 1, 0))
sk.hexagon(at(CRANK_X[0], P0), PILOT_AF, V(0, 0, 1))
c.pocket("PinHole", sk, PILOT_DEPTH)       # blind, from the -x face into the plate (top face in print: no support)

# link: sketches on the plane x = LINK_X[0], normal +x
k = Body(doc, "Link")
x0 = LINK_X[0]
mid = (P0 + H0) * 0.5
sk = k.sketch("BarSketch", V(x0, 0, 0), V(1, 0, 0), V(0, 1, 0))
sk.stadium(at(x0, mid), LINK_L + LINK_W, LINK_W, at(0, d))
k.pad("Bar", sk, LINK_X[1] - x0, expr="Params.LINK_T")
sk = k.sketch("EndsSketch", V(x0, 0, 0), V(1, 0, 0), V(0, 1, 0))
sk.circle(at(x0, P0), RING_OUT / 2)
sk.circle(at(x0, H0), TOP_BOSS_D / 2)
k.pad("Ends", sk, LINK_X[1] - x0, expr="Params.LINK_T")
sk = k.sketch("HolesSketch", V(x0, 0, 0), V(1, 0, 0), V(0, 1, 0))
sk.circle(at(x0, H0), TOP_HOLE / 2)
sk.circle(at(x0, P0), RING_HOLE / 2)
k.pocket("Holes", sk, along_normal=True, symmetric=True)

doc.recompute()
print("sketches not fully constrained / failing:", check_sketches(doc) or "none")
PRINTED = {n for n in ("part8a_crank_v2", "part8b_link_v3") if frozen.is_frozen(n) and not os.environ.get("UNFREEZE")}
if len(PRINTED) < 2:
    doc.saveAs(os.path.join(OUT_DIR, "part8_servo_link.FCStd"))
import MeshPart
for name, body in (("part8a_crank_v2", c), ("part8b_link_v3", k)):
    shape = body.body.Shape.copy()
    bb = shape.BoundBox
    print(f"{name}: {bb.XLength:.1f} x {bb.YLength:.1f} x {bb.ZLength:.1f} mm, valid {shape.isValid()}, "
          f"solids {len(shape.Solids)}, volume {shape.Volume:.0f} mm3")
    if name in PRINTED:
        # printed part: keep its files; warn if a parameter changed its geometry
        printed = Part.read(os.path.join(OUT_DIR, name + ".step"))
        same = abs(printed.Volume - shape.Volume) < 1e-2 and abs(printed.common(shape).Volume - printed.Volume) < 0.1
        print(f"{name}: PRINTED (frozen.json): files kept" + ("" if same else "  !! WARNING: the script's geometry now DIFFERS from the printed part"))
        continue
    shape.exportStep(os.path.join(OUT_DIR, name + ".step"))
    MeshPart.meshFromShape(Shape=shape, LinearDeflection=0.02, AngularDeflection=0.2).write(
        os.path.join(OUT_DIR, name + ".stl"))
print(f"link length {LINK_L:.2f} mm (pin centres), ratio leaf / servo ~ {CRANK_R / LEAF_ARM:.2f}")
App.closeDocument(doc.Name)
