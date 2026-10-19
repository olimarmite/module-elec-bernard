# Part 3 V2 - capacitive wire plate, 0.6 mm, TRANSPARENT, EDITABLE in FreeCAD: part3_wire_plate_v2.FCStd
#   Params (Spreadsheet)  every dimension with an alias - change a value, then Recompute
#   Body "WirePlateV2"    placed at z = Z_BOTTOM (cube frame: sits on the LED tray V2 ledge)
#     PlateSketch -> Pad "Plate"
#     RungSketch  -> Pocket "Rungs"   5 grooves over the gaps between the 6 strip rows
#     RailSketch  -> Pocket "Rails"   2 grooves near the left / right walls joining the rungs
#     DetourSketch -> Pocket "SlotDetour"  groove ring around the centre slot (the centre rung ends in it)
#     ExitSketch  -> Pocket "ExitGroove"  to the front edge at x = 80 (touch wire out)
#     SlotSketch  -> Pocket "CentreSlot"  centre slot along y (leaf / antenna)
#   Every groove rectangle has named dimensions bound to Params (rung positions RUNG_1_Y ...).
# The enamelled wire (0.4 mm) zig-zags in the grooves (flush, dots of CA glue); the diffuser rim
# pinches it at the plate edge. Print flat, grooves up (3 layers at 0.2), no support.
# Run: freecadcmd part3_wire_plate_v2.py   (the FCStd is then the editable model)
import os
import sys

OUT_DIR = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.getcwd()
sys.path.insert(0, OUT_DIR)
import FreeCAD as App
from pdlib import new_doc, params_sheet, editable_sketch, dim_rect, dim_slot_y, check_sketches

# ---------------- parameters (mm) -> Spreadsheet "Params" - keep in sync with part1_base_v2 ----------------
GAPS_Y = [29.55, 55.05, 80.0, 104.95, 130.45]   # gaps between the 6 strip rows (part1_base_v2)
PARAMS = [
    ("SIZE", 160.0, "LED tray outer size"),
    ("Z_BOTTOM", 157.4, "plate underside = tray V2 ledge top (cube frame)"),
    ("PLATE_T", 0.6, "plate thickness (top = diffuser underside, z 158)"),
    ("EDGE", 4.2, "plate edge from the outside: tray wall 4 + 0.2 clearance"),
    ("GROOVE_W", 0.8, "wire groove width"),
    ("GROOVE_D", 0.4, "wire groove depth (0.4 mm wire flush, 0.2 mm left under it)"),
    ("SIDE_X", 7.0, "side rails: groove centre from the left / right outer faces"),
    ("EXIT_X", 80.0, "exit groove to the front edge: x of its centre"),
    ("CENTER", 80.0, "centre slot centre (x and y)"),
    ("SLOT_L", 18.0, "centre slot (leaf / antenna), length along y"),
    ("SLOT_W", 5.0, "centre slot width (x)"),
    ("SLOT_RING", 1.2, "plastic between the slot and the wire detour groove"),
] + [(f"RUNG_{i + 1}_Y", y, f"rung {i + 1}: y of the gap between strip rows {i + 1} and {i + 2}") for i, y in enumerate(GAPS_Y)]
DERIVED = [
    ("SIDE", "=SIZE - 2 * EDGE", "plate size"),
    ("HALF_W", "=GROOVE_W / 2", "half groove width"),
    ("RUNG_X0", "=SIDE_X - HALF_W", "rung start (x)"),
    ("RUNG_L", "=SIZE - 2 * SIDE_X + GROOVE_W", "rung length"),
    ("RAIL_Y0", "=RUNG_1_Y - HALF_W", "rail start (y)"),
    ("RAIL_L", f"=RUNG_{len(GAPS_Y)}_Y - RUNG_1_Y + GROOVE_W", "rail length"),
    ("EXIT_Y0", "=EDGE - 1", "exit groove start, past the plate edge"),
    ("EXIT_L", "=RUNG_1_Y + HALF_W - EXIT_Y0", "exit groove length"),
    ("DETOUR_IN_L", "=SLOT_L + 2 * SLOT_RING", "detour groove inner outline, length"),
    ("DETOUR_IN_W", "=SLOT_W + 2 * SLOT_RING", "detour groove inner outline, width"),
    ("DETOUR_OUT_L", "=DETOUR_IN_L + 2 * GROOVE_W", "detour groove outer outline, length"),
    ("DETOUR_OUT_W", "=DETOUR_IN_W + 2 * GROOVE_W", "detour groove outer outline, width"),
    ("MID_RUNG_L", "=CENTER - DETOUR_OUT_W / 2 + HALF_W - RUNG_X0", "centre rung halves length (up to the detour)"),
]
# ------------------------------------------------------------------------------------------------------------
P = {k: v for k, v, _ in PARAMS}
g = P["GROOVE_W"] / 2
side, rung_l = P["SIZE"] - 2 * P["EDGE"], P["SIZE"] - 2 * P["SIDE_X"] + P["GROOVE_W"]

doc = new_doc("part3_wire_plate_v2")
params_sheet(doc, PARAMS + DERIVED)
body = doc.addObject("PartDesign::Body", "WirePlateV2")
body.setExpression(".Placement.Base.z", "Params.Z_BOTTOM")

sk = editable_sketch(body, "PlateSketch")
dim_rect(sk, "plate", P["EDGE"], P["EDGE"], side, side, "Params.EDGE", "Params.EDGE", "Params.SIDE", "Params.SIDE")
plate = body.newObject("PartDesign::Pad", "Plate")
plate.Profile = sk
plate.setExpression("Length", "Params.PLATE_T")

def groove(name, sk):
    f = body.newObject("PartDesign::Pocket", name)
    f.Profile = sk
    f.setExpression("Length", "Params.GROOVE_D")
    return f

# the centre rung (over the slot) is split in two halves that end in the detour groove around the slot
P.update(CENTER=80.0, SLOT_L=18.0, SLOT_W=5.0, SLOT_RING=1.2)
din = (P["SLOT_L"] + 2 * P["SLOT_RING"], P["SLOT_W"] + 2 * P["SLOT_RING"])
dout = (din[0] + 2 * P["GROOVE_W"], din[1] + 2 * P["GROOVE_W"])
mid_l = P["CENTER"] - dout[1] / 2 + g - (P["SIDE_X"] - g)
sk = editable_sketch(body, "RungSketch", "Params.PLATE_T")
for i, y in enumerate(GAPS_Y):
    if abs(y - P["CENTER"]) < 1e-6:
        dim_rect(sk, f"rung{i + 1}L", P["SIDE_X"] - g, y - g, mid_l, P["GROOVE_W"],
                 "Params.RUNG_X0", f"Params.RUNG_{i + 1}_Y - Params.HALF_W", "Params.MID_RUNG_L", "Params.GROOVE_W")
        dim_rect(sk, f"rung{i + 1}R", P["SIZE"] - (P["SIDE_X"] - g) - mid_l, y - g, mid_l, P["GROOVE_W"],
                 "Params.SIZE - Params.RUNG_X0 - Params.MID_RUNG_L", f"Params.RUNG_{i + 1}_Y - Params.HALF_W",
                 "Params.MID_RUNG_L", "Params.GROOVE_W")
    else:
        dim_rect(sk, f"rung{i + 1}", P["SIDE_X"] - g, y - g, rung_l, P["GROOVE_W"],
                 "Params.RUNG_X0", f"Params.RUNG_{i + 1}_Y - Params.HALF_W", "Params.RUNG_L", "Params.GROOVE_W")
groove("Rungs", sk)
sk = editable_sketch(body, "DetourSketch", "Params.PLATE_T")
dim_slot_y(sk, "out", P["CENTER"], P["CENTER"], dout[0], dout[1], "Params.CENTER", "Params.CENTER", "Params.DETOUR_OUT_L", "Params.DETOUR_OUT_W")
dim_slot_y(sk, "in", P["CENTER"], P["CENTER"], din[0], din[1], "Params.CENTER", "Params.CENTER", "Params.DETOUR_IN_L", "Params.DETOUR_IN_W")
groove("SlotDetour", sk)
sk = editable_sketch(body, "RailSketch", "Params.PLATE_T")
for tag, x, ex in (("railL", P["SIDE_X"] - g, "Params.SIDE_X - Params.HALF_W"),
                   ("railR", P["SIZE"] - P["SIDE_X"] - g, "Params.SIZE - Params.SIDE_X - Params.HALF_W")):
    dim_rect(sk, tag, x, GAPS_Y[0] - g, P["GROOVE_W"], GAPS_Y[-1] - GAPS_Y[0] + P["GROOVE_W"],
             ex, "Params.RAIL_Y0", "Params.GROOVE_W", "Params.RAIL_L")
groove("Rails", sk)
sk = editable_sketch(body, "ExitSketch", "Params.PLATE_T")
dim_rect(sk, "exit", P["EXIT_X"] - g, P["EDGE"] - 1, P["GROOVE_W"], GAPS_Y[0] + g - (P["EDGE"] - 1),
         "Params.EXIT_X - Params.HALF_W", "Params.EXIT_Y0", "Params.GROOVE_W", "Params.EXIT_L")
groove("ExitGroove", sk)
sk = editable_sketch(body, "SlotSketch")
dim_slot_y(sk, "slot", P["CENTER"], P["CENTER"], P["SLOT_L"], P["SLOT_W"], "Params.CENTER", "Params.CENTER", "Params.SLOT_L", "Params.SLOT_W")
slot = body.newObject("PartDesign::Pocket", "CentreSlot")
slot.Profile = sk
slot.Type = "ThroughAll"
slot.SideType = "Symmetric"

doc.recompute()
print("sketches not fully constrained / failing:", check_sketches(doc) or "none")
doc.saveAs(os.path.join(OUT_DIR, "part3_wire_plate_v2.FCStd"))
shape = body.Shape.copy()
print(f"wire plate V2: valid {shape.isValid()}, solids {len(shape.Solids)}, volume {shape.Volume:.0f} mm3, bbox {shape.BoundBox}")
shape.exportStep(os.path.join(OUT_DIR, "part3_wire_plate_v2.step"))
import MeshPart
MeshPart.meshFromShape(Shape=shape, LinearDeflection=0.02, AngularDeflection=0.2).write(os.path.join(OUT_DIR, "part3_wire_plate_v2.stl"))
App.closeDocument(doc.Name)
