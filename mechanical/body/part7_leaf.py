# Part 7 - leaf lever (white): an L-shaped bell crank that pivots in the centre slot of the diffuser V2
#   - the upright is a thin square rod (ROD x ROD) that comes out of the slot LEAF_ABOVE above the cube top (z 160):
#     chamfered tip + a V notch on both y faces, for a clip-on part (leaf / decoration, made later)
#   - the pivot is at the corner: an M2 screw (x10 / x12) along x through the leaf and the 2 sides of the slot
#     collar under the diffuser skin (part2_diffuser_v2 PIVOT_Y / PIVOT_DROP / COLLAR_*): the leaf tilts front / back
#   - the foot stays inside the slot footprint (it may rise through the slot); its tip is thinned on the -x side
#     for the servo link (part8_servo_link) pinned by a 1.75 filament pin (pressed in the foot, trapped by the collar)
# Assembly: axle through collar side - leaf - collar side from below, before the diffuser goes into the tray.
# Print lying on its side, +x face on the bed (the thinned foot then stands on the bed): both holes vertical =
# hexagons, no support.
# Builds part7_leaf.FCStd (Params + Body "Leaf") and exports part7_leaf.step / .stl (cube frame).
# Run: freecadcmd part7_leaf.py
import os
import sys
import FreeCAD as App

OUT_DIR = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.getcwd()
sys.path.insert(0, OUT_DIR)
from pdlib import V, new_doc, params_sheet, Body, check_sketches
import Part
import frozen                   # printed: its FCStd / STEP / STL are never rewritten

# ---------------- parameters (mm) - keep in sync with part2_diffuser_v2 ----------------
CENTER = 80.0           # slot centre (x, y)
TOP_Z = 160.0           # cube top = diffuser skin top
SKIN_UNDER = 159.4      # diffuser skin underside
PIVOT_Y = 81.0          # axle (= diffuser PIVOT_Y): room behind the upright to tilt back as far as to the front
PIVOT_DROP = 6.0        # axle under the skin underside (= diffuser PIVOT_DROP): deep, so the foot never comes out of the slot
LEAF_T = 4.4            # thickness along x (slot / collar 5: 0.3 clearance each side)
ROD = 3.0               # upright rod section: along y and along x (flush with the +x face = print bed face)
LEAF_ABOVE = 20.0       # rod tip above the cube top
TIP_CHAMFER = 0.6       # tip lead-in for the clip-on part (on the y faces)
CLIP_FROM_TOP = 4.0     # clip notch centre below the tip
CLIP_DEPTH = 0.4        # V notch (45 deg) depth on each y face: the clip-on part snaps in it (2.2 of rod left)
BOSS_D = 5.5            # round boss around the axle
AXLE_HOLE = 2.2         # hexagon across flats, vertical in print: the leaf turns freely on the M2 pivot screw
FOOT_W = 3.0            # foot thickness along z
FOOT_TIP_Y = 73.5       # foot end: 1.5 beyond the link pin (stays under the skin when tilted back)
LINK_HOLE_Y = 75.0      # link pin (along x), 6 mm in front of the axle (= part8_servo_link LEAF_ARM)
LINK_PIN_HOLE = 1.7     # hexagon across flats: 1.75 filament pin pressed in
THIN_X = 80.1           # foot thinned for x < THIN_X (the link runs at x 78.4 .. 79.8)
THIN_Y = 79.7           # ... up to y THIN_Y: also the front of the pivot boss (the link swings under it when the
                        # leaf tilts back); the axle hole starts at 80.05
# ---------------------------------------------------------------------------------------
PZ = SKIN_UNDER - PIVOT_DROP                # axle height (156.4)
X0 = CENTER - LEAF_T / 2

doc = new_doc("part7_leaf")
params_sheet(doc, [
    ("LEAF_T", LEAF_T, "leaf thickness along x (pad length)"),
    ("PIVOT_Y", PIVOT_Y, "axle y (= part2_diffuser_v2)"),
    ("AXLE_Z", PZ, "axle z (cube frame)"),
    ("LEAF_ABOVE", LEAF_ABOVE, "upright top above the cube top"),
])
b = Body(doc, "Leaf")
# profile in the y-z plane at x = X0, padded along +x; sketch x = y, sketch y = z
sk = b.sketch("UprightSketch", V(X0, 0, 0), V(1, 0, 0), V(0, 1, 0))
top = TOP_Z + LEAF_ABOVE
y0, y1, zn, d, c = PIVOT_Y - ROD / 2, PIVOT_Y + ROD / 2, top - CLIP_FROM_TOP, CLIP_DEPTH, TIP_CHAMFER
sk.poly([V(X0, y, z) for y, z in ((y0, PZ), (y1, PZ), (y1, zn - d), (y1 - d, zn), (y1, zn + d), (y1, top - c), (y1 - c, top),
                                  (y0 + c, top), (y0, top - c), (y0, zn + d), (y0 + d, zn), (y0, zn - d))])
b.pad("Upright", sk, LEAF_T, expr="Params.LEAF_T")
sk = b.sketch("FootSketch", V(X0, 0, 0), V(1, 0, 0), V(0, 1, 0))
sk.stadium(V(X0, (PIVOT_Y + FOOT_TIP_Y) / 2, PZ), PIVOT_Y - FOOT_TIP_Y, FOOT_W, V(0, 1, 0))   # its back end hides in the boss
b.pad("Foot", sk, LEAF_T, expr="Params.LEAF_T")
sk = b.sketch("BossSketch", V(X0, 0, 0), V(1, 0, 0), V(0, 1, 0))
sk.circle(V(X0, PIVOT_Y, PZ), BOSS_D / 2)
b.pad("PivotBoss", sk, LEAF_T, expr="Params.LEAF_T")
sk = b.sketch("AxleSketch", V(X0, 0, 0), V(1, 0, 0), V(0, 1, 0))
sk.hexagon(V(X0, PIVOT_Y, PZ), AXLE_HOLE, V(0, 0, 1))
b.pocket("AxleHole", sk, along_normal=True, symmetric=True)
sk = b.sketch("LinkPinSketch", V(X0, 0, 0), V(1, 0, 0), V(0, 1, 0))
sk.hexagon(V(X0, LINK_HOLE_Y, PZ), LINK_PIN_HOLE, V(0, 0, 1))
b.pocket("LinkPinHole", sk, along_normal=True, symmetric=True)
sk = b.sketch("ThinSketch", V(X0, 0, 0), V(1, 0, 0), V(0, 1, 0))
sk.rect(V(X0, FOOT_TIP_Y - 1, PZ - 3), V(X0, THIN_Y, PZ - 3), V(X0, THIN_Y, PZ + BOSS_D / 2), V(X0, FOOT_TIP_Y - 1, PZ + BOSS_D / 2))
b.pocket("FootThin", sk, THIN_X - X0, along_normal=True)
sk = b.sketch("RodThinSketch", V(X0, 0, 0), V(1, 0, 0), V(0, 1, 0))
sk.rect(V(X0, y0 - 0.5, PZ + BOSS_D / 2), V(X0, y1 + 0.5, PZ + BOSS_D / 2), V(X0, y1 + 0.5, top + 1), V(X0, y0 - 0.5, top + 1))
b.pocket("RodThin", sk, LEAF_T - ROD, along_normal=True)
# ... and under the axle (the link swings below the boss when the leaf tilts back); the axle hole bottom corner is at
# PZ - 1.27: 0.43 of wall left
sk = b.sketch("BossUnderSketch", V(X0, 0, 0), V(1, 0, 0), V(0, 1, 0))
sk.rect(V(X0, THIN_Y - 0.5, PZ - 3), V(X0, PIVOT_Y + 3, PZ - 3), V(X0, PIVOT_Y + 3, PZ - 1.7), V(X0, THIN_Y - 0.5, PZ - 1.7))
b.pocket("BossUnder", sk, THIN_X - X0, along_normal=True)

doc.recompute()
print("sketches not fully constrained / failing:", check_sketches(doc) or "none")
PRINTED = frozen.is_frozen("part7_leaf") and not os.environ.get("UNFREEZE")
if not PRINTED:
    doc.saveAs(os.path.join(OUT_DIR, "part7_leaf.FCStd"))
shape = b.body.Shape.copy()
bb = shape.BoundBox
print(f"leaf: {bb.XLength:.1f} x {bb.YLength:.1f} x {bb.ZLength:.1f} mm, valid {shape.isValid()}, "
      f"solids {len(shape.Solids)}, volume {shape.Volume:.0f} mm3, axle at y {PIVOT_Y} z {PZ:.1f}, top z {bb.ZMax:.1f}")
if PRINTED:
    # printed part: keep its files; warn if a parameter changed its geometry
    printed = Part.read(os.path.join(OUT_DIR, "part7_leaf.step"))
    same = abs(printed.Volume - shape.Volume) < 1e-2 and abs(printed.common(shape).Volume - printed.Volume) < 0.1
    print("part7_leaf: PRINTED (frozen.json): files kept" + ("" if same else "  !! WARNING: the script's geometry now DIFFERS from the printed part"))
else:
    shape.exportStep(os.path.join(OUT_DIR, "part7_leaf.step"))
    import MeshPart
    MeshPart.meshFromShape(Shape=shape, LinearDeflection=0.02, AngularDeflection=0.2).write(os.path.join(OUT_DIR, "part7_leaf.stl"))
App.closeDocument(doc.Name)
print("saved to", OUT_DIR)
