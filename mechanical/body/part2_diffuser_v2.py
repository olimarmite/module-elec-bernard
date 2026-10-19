# Part 2 V2 - thin diffuser (white), EDITABLE in FreeCAD: part2_diffuser_v2.FCStd
#   Params (Spreadsheet)  every dimension with an alias - change a value, then Recompute
#   Body "DiffuserV2"     placed at z = Z_UNDER (cube frame)
#     SkinSketch -> Pad "Skin"   visible skin, outer rectangle (named dimensions bound to Params)
#     RimSketch  -> Pad "Rim"    rim under the skin (outer + inner rectangle), holds the wire plate edge
#     SlotSketch -> Pocket "CentreSlot"  centre slot along y (leaf / antenna)
#     CollarSketch -> Pad "SlotCollar"   collar all around the slot under the skin (leaf pivot, part7_leaf)
#     AxleSketch / ScrewClearSketch -> Pockets "AxlePilot", "AxleClear"   M2 pivot screw along x: clearance in the
#                                       -x collar side (head outside), pilot in the +x side (diamonds: horizontal in print)
# Sits in the LED tray rebate, skin flush with the tray top (z 160). Print skin (visible face) down, rim up, no support.
# Run: freecadcmd part2_diffuser_v2.py   (the FCStd is then the editable model)
import os
import sys

OUT_DIR = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.getcwd()
sys.path.insert(0, OUT_DIR)
import FreeCAD as App
from pdlib import V, Sketch, new_doc, params_sheet, editable_sketch, dim_rect, dim_slot_y, check_sketches
import Part
import frozen                   # printed: its FCStd / STEP / STL are never rewritten

# ---------------- parameters (mm) -> Spreadsheet "Params" ----------------
PARAMS = [
    ("SIZE", 160.0, "cube structure width (LED tray outer size)"),
    ("Z_UNDER", 158.0, "diffuser underside = wire plate top (cube frame)"),
    ("TOP", 2.0, "rebate depth: diffuser total thickness, skin flush with the tray top"),
    ("EDGE", 2.2, "diffuser edge from the outside: tray wall beside it (2) + 0.2 clearance"),
    ("SKIN", 0.6, "visible skin: thinner = brighter, less diffusion"),
    ("RIM_IN", 5.0, "rim inner edge from the outside (over the wire plate edge at 4.2)"),
    ("SLOT_L", 19.0, "centre slot (leaf / antenna), length along y"),
    ("SLOT_W", 5.0, "centre slot width (x)"),
    ("CENTER", 80.0, "slot centre (x and y)"),
    ("PIVOT_Y", 81.0, "leaf pivot axle (along x): y (= part7_leaf PIVOT_Y)"),
    ("PIVOT_DROP", 6.0, "leaf pivot axle: depth under the skin underside (= part7_leaf)"),
    ("COLLAR_T", 3.0, "slot collar side wall (x), holds the axle; inner face = slot edge"),
    ("COLLAR_L", 22.0, "slot collar outer length (y): 1.5 walls at the ends, the touch wire strands at y 68 / 92 pass 0.8 away"),
    ("COLLAR_H", 8.5, "slot collar height under the skin (axle 2.5 above its bottom)"),
    ("SCREW_PILOT", 1.6, "M2 pivot screw (x10 or x12) pilot in the +x collar side, diamond across flats"),
    ("SCREW_CLEAR", 2.2, "M2 pivot screw clearance in the -x collar side (head outside), diamond across flats"),
]
DERIVED = [
    ("SIDE", "=SIZE - 2 * EDGE", "diffuser outer size"),
    ("RIM_HOLE", "=SIZE - 2 * RIM_IN", "opening inside the rim"),
    ("RIM_H", "=TOP - SKIN", "rim height under the skin"),
    ("AXLE_Z", "=RIM_H - PIVOT_DROP", "axle height in the body frame (z from the diffuser underside)"),
    ("COLLAR_W", "=SLOT_W + 2 * COLLAR_T", "slot collar outer width (x)"),
]
# ---------------------------------------------------------------------------
P = {k: v for k, v, _ in PARAMS}
P.update(SIDE=P["SIZE"] - 2 * P["EDGE"], RIM_HOLE=P["SIZE"] - 2 * P["RIM_IN"], RIM_H=P["TOP"] - P["SKIN"])
P["AXLE_Z"] = P["RIM_H"] - P["PIVOT_DROP"]
P["COLLAR_W"] = P["SLOT_W"] + 2 * P["COLLAR_T"]

doc = new_doc("part2_diffuser_v2")
params_sheet(doc, PARAMS + DERIVED)
body = doc.addObject("PartDesign::Body", "DiffuserV2")
body.setExpression(".Placement.Base.z", "Params.Z_UNDER")

sk = editable_sketch(body, "SkinSketch", "Params.RIM_H")
dim_rect(sk, "outer", P["EDGE"], P["EDGE"], P["SIDE"], P["SIDE"], "Params.EDGE", "Params.EDGE", "Params.SIDE", "Params.SIDE")
skin = body.newObject("PartDesign::Pad", "Skin")
skin.Profile = sk
skin.setExpression("Length", "Params.SKIN")

sk = editable_sketch(body, "RimSketch")
dim_rect(sk, "outer", P["EDGE"], P["EDGE"], P["SIDE"], P["SIDE"], "Params.EDGE", "Params.EDGE", "Params.SIDE", "Params.SIDE")
dim_rect(sk, "inner", P["RIM_IN"], P["RIM_IN"], P["RIM_HOLE"], P["RIM_HOLE"],
         "Params.RIM_IN", "Params.RIM_IN", "Params.RIM_HOLE", "Params.RIM_HOLE")
rim = body.newObject("PartDesign::Pad", "Rim")
rim.Profile = sk
rim.setExpression("Length", "Params.RIM_H")

sk = editable_sketch(body, "SlotSketch")
dim_slot_y(sk, "slot", P["CENTER"], P["CENTER"], P["SLOT_L"], P["SLOT_W"],
           "Params.CENTER", "Params.CENTER", "Params.SLOT_L", "Params.SLOT_W")
slot = body.newObject("PartDesign::Pocket", "CentreSlot")
slot.Profile = sk
slot.Type = "ThroughAll"
slot.SideType = "Symmetric"

# leaf pivot: a collar all around the slot under the skin (printed standing on the skin, no overhang)
sk = editable_sketch(body, "CollarSketch", "Params.RIM_H - Params.COLLAR_H")
dim_slot_y(sk, "outer", P["CENTER"], P["CENTER"], P["COLLAR_L"], P["COLLAR_W"],
           "Params.CENTER", "Params.CENTER", "Params.COLLAR_L", "Params.COLLAR_W")
dim_slot_y(sk, "inner", P["CENTER"], P["CENTER"], P["SLOT_L"], P["SLOT_W"],
           "Params.CENTER", "Params.CENTER", "Params.SLOT_L", "Params.SLOT_W")
collar = body.newObject("PartDesign::Pad", "SlotCollar")
collar.Profile = sk
collar.setExpression("Length", "Params.COLLAR_H")
# axle hole along x through both ears: sketch in the y-z plane (sketch x = y, sketch y = z), diamond corners up / down
xy = [f for f in body.Origin.OriginFeatures if f.Role == "XY_Plane"][0]
pl = App.Placement(V(P["CENTER"], 0, 0), App.Rotation(V(0, 1, 0), V(0, 0, 1), V(1, 0, 0), "ZXY"))
obj = body.newObject("Sketcher::SketchObject", "AxleSketch")
obj.AttachmentSupport = [(xy, "")]
obj.MapMode = "FlatFace"
obj.AttachmentOffset = pl
obj.setExpression(".AttachmentOffset.Base.x", "Params.CENTER")
Sketch(obj, pl).diamond(V(P["CENTER"], P["PIVOT_Y"], P["AXLE_Z"]), P["SCREW_PILOT"], V(0, 0, 1))
for c, ex in (("q1_x", "Params.PIVOT_Y"), ("q1_y", "Params.AXLE_Z"), ("q1_d", "Params.SCREW_PILOT * sqrt(2)")):
    obj.setExpression(f".Constraints.{c}", ex)
axle = body.newObject("PartDesign::Pocket", "AxlePilot")
axle.Profile = obj
axle.Type = "ThroughAll"
axle.SideType = "Symmetric"
obj = body.newObject("Sketcher::SketchObject", "ScrewClearSketch")      # same plane (x = CENTER), cut toward -x only
obj.AttachmentSupport = [(xy, "")]
obj.MapMode = "FlatFace"
obj.AttachmentOffset = pl
obj.setExpression(".AttachmentOffset.Base.x", "Params.CENTER")
Sketch(obj, pl).diamond(V(P["CENTER"], P["PIVOT_Y"], P["AXLE_Z"]), P["SCREW_CLEAR"], V(0, 0, 1))
for c, ex in (("q1_x", "Params.PIVOT_Y"), ("q1_y", "Params.AXLE_Z"), ("q1_d", "Params.SCREW_CLEAR * sqrt(2)")):
    obj.setExpression(f".Constraints.{c}", ex)
clear = body.newObject("PartDesign::Pocket", "AxleClear")
clear.Profile = obj
clear.Type = "ThroughAll"

doc.recompute()
print("sketches not fully constrained / failing:", check_sketches(doc) or "none")
PRINTED = frozen.is_frozen("part2_diffuser_v2") and not os.environ.get("UNFREEZE")
if not PRINTED:
    doc.saveAs(os.path.join(OUT_DIR, "part2_diffuser_v2.FCStd"))
shape = body.Shape.copy()
print(f"diffuser V2: valid {shape.isValid()}, volume {shape.Volume:.0f} mm3, bbox {shape.BoundBox}")
if PRINTED:
    # printed part: keep its files; warn if a parameter changed its geometry
    printed = Part.read(os.path.join(OUT_DIR, "part2_diffuser_v2.step"))
    same = abs(printed.Volume - shape.Volume) < 1e-2 and abs(printed.common(shape).Volume - printed.Volume) < 0.1
    print("part2_diffuser_v2: PRINTED (frozen.json): files kept" + ("" if same else "  !! WARNING: the script's geometry now DIFFERS from the printed part"))
else:
    shape.exportStep(os.path.join(OUT_DIR, "part2_diffuser_v2.step"))
    import MeshPart
    MeshPart.meshFromShape(Shape=shape, LinearDeflection=0.02, AngularDeflection=0.2).write(os.path.join(OUT_DIR, "part2_diffuser_v2.stl"))
App.closeDocument(doc.Name)
