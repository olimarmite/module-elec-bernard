# Full cube assembly V2 -> Cube_v2.FCStd
# Run the V2 part scripts (part1_base_v2, part2_diffuser_v2, part3_wire_plate_v2, part4_body_v2)
# and part5_side_panel.py first, then: freecadcmd assemble_cube_v2.py
# All V2 parts are modelled in the cube frame (identity placement); the panels are placed as in V1.
# Ref_* = purchased components (rough envelopes), PCB_* = KiCad boards.
import os
import json
import math
import FreeCAD as App
import Part

OUT_DIR = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.getcwd()
V, R = App.Vector, App.Rotation
T = 2.4                 # decorative panel thickness (part 5)
BASE = json.load(open(os.path.join(OUT_DIR, "part6_base.json")))     # written by part6_base.py
TURN = App.Placement(V(160, 0, 0), R(V(0, 0, 1), 90))      # V1 servo frame -> V2 (servo turned 90 deg)

def load(name):
    return Part.read(os.path.join(OUT_DIR, name))

parts = [
    ("BodyFront", "part4a_front_v2.step", App.Placement()),
    ("BodyBack", "part4b_back_v2.step", App.Placement()),
    ("BodyLeft", "part4c_left_v2.step", App.Placement()),
    ("BodyRight", "part4d_right_v2.step", App.Placement()),
    ("ServoRib", "part4g_rib_v2.step", App.Placement()),
    ("LightBase", "part1_base_v2.step", App.Placement()),
    ("WireFrame", "part3_wire_frame_v2.step", App.Placement()),
    ("WireCover", "part3_wire_cover_v2.step", App.Placement()),
    ("Diffuser", "part2_diffuser_v2.step", App.Placement()),
    ("Leaf", "part7_leaf.step", App.Placement()),
    ("Crank", "part8a_crank_v2.step", App.Placement()),
    ("LeafLink", "part8b_link_v3.step", App.Placement()),
    ("FrontPanel", "part5_front_panel.step", App.Placement(V(-T, -T, 0), R(V(0, 0, 1), 0))),
    ("SideBack", "part5_side_panel.step", App.Placement(V(160 + T, 160 + T, 0), R(V(0, 0, 1), 180))),
    ("SideLeft", "part5_side_panel.step", App.Placement(V(-T, 160 + T, 0), R(V(0, 0, 1), -90))),
    ("SideRight", "part5_side_panel.step", App.Placement(V(160 + T, -T, 0), R(V(0, 0, 1), 90))),
    ("BaseTop", "part6a_base_top.step", App.Placement()),
    ("BaseBox", "part6b_base_box.step", App.Placement()),
    ("PotKnob", "part6d_pot_knob.step", App.Placement()),
] + [(f"ButtonCap{i + 1}", "part6c_button_cap.step", App.Placement(V(20.0 * i, 0, 0), R())) for i in range(3)]

def sg90():
    # modelled as in V1 (L 22.8 along x, W 12.2 along z, H 22.7 along y, shaft to +y, tabs on the
    # mount face y = 70.9, body top against the frame at z 137), then turned 90 deg like the mount:
    # shaft along -x, horn at x ~80, the leaf swings front / back
    yb = 68.5 - 18.4    # tab top 18.4 above the servo bottom, on the mount face (part4_body_v2 RIB_Y[0])
    bx0, zc = 80.0 - 5.9, 131.9     # body top against the tray floor underside (z 138)
    s = Part.makeBox(22.8, 22.7, 12.2, V(bx0, yb, zc - 6.1))
    s = s.fuse(Part.makeBox(32.3, 2.5, 12.2, V(bx0 + 11.4 - 16.15, yb + 15.9, zc - 6.1)))
    s = s.fuse(Part.makeCylinder(5.9, 4.0, V(80, yb + 22.7, zc), V(0, 1, 0)))      # round top boss (26.7)
    s = s.fuse(Part.makeCylinder(2.4, 2.3, V(80, yb + 26.7, zc), V(0, 1, 0)))      # Ø4.8 spline, tip 29.0 (TowerPro: 31 with the horn)
    # (no stock horn: part8a_crank is pressed on the spline)
    s.Placement = TURN
    return s

# vertical radar (= part4_body_v2 RADAR_C 80 / 23.5): module x -> up, y -> -x, antenna face z -> front
RADAR_PL = App.Placement(V(80.0 - 4.849, 3.0, 23.5 + 9.6), App.Rotation(App.Matrix(0, 1, 0, 0, 0, 0, -1, 0, -1, 0, 0, 0, 0, 0, 0, 1)))

def radar():
    # HLK-LD2450 24 GHz radar, antenna face (module z+) against the front plate inner face (y 3),
    # facing the front, board centre at x 80, z 24 (= part4_body_v2 RADAR_C). Envelope measured on
    # the vendor STEP (ref/HLK-LD2450.step, 1000 solids: too heavy for the checks): board 44 x 15 x 1.3
    # with its 2 Ø2.2 holes, front parts x 6.19..11.85 y -1.64..10.07 (1.05 high), back parts
    # x -3.55..30.35 y -2.29..10.91 (down to -5.05)
    b = Part.makeBox(44.0, 15.0, 1.3, V(-12.4, -2.652, -1.3))
    for hx, hy in ((-11.62, 11.57), (30.82, -1.87)):
        b = b.cut(Part.makeCylinder(1.1, 2, V(hx, hy, -1.5)))
    s = b.fuse([Part.makeBox(5.66, 11.71, 1.05, V(6.19, -1.64, 0)),
                Part.makeBox(33.9, 13.2, 3.75, V(-3.55, -2.29, -5.05))])
    s.Placement = RADAR_PL
    return s

def max7219(u, z):
    return Part.makeBox(32, 11, 32, V(u - 16, 0, z - 16))

def cheek(u, z):
    pcb = Part.makeBox(16.7, 0.6, 12, V(u - 8.35, 3.0, z - 6))
    return pcb.fuse(Part.makeBox(5, 1.6, 5, V(u - 2.5, 1.4, z - 2.5)))

def touch_wire():
    # tensioned wire of the toothed frame (part3_wire_frame_v2.wire_path, reversed: end along the back ->
    # strands -> lead along the front -> exit at x 80) -> over the tray front wall -> down its outer face -> hole z 126 -> board
    import part3_wire_frame_v2 as wf
    zw = wf.z_wire
    pts = list(reversed(wf.wire_path())) + [V(80, 0.4, zw), V(80, 0.4, 126), V(80, 5.0, 126), V(87.05, 5.0, 126), V(87.05, 6.9, 126)]
    return Part.makeCompound([Part.makeCylinder(0.2, (b - a).Length, a, (b - a).normalize())
                              for a, b in zip(pts, pts[1:]) if (b - a).Length > 1e-6])

CY, CZ = 80.0 + 4.5 * math.cos(math.radians(13)), 131.9 + 4.5 * math.sin(math.radians(13))   # crank pin hole at the neutral angle
refs = [
    ("Ref_SG90", sg90()),
    ("Ref_Cheek_L", cheek(38.0, 56.0)),
    ("Ref_Cheek_R", cheek(122.0, 56.0)),
    ("Ref_TouchWire", touch_wire()),
    ("Ref_Radar_LD2450", radar()),
    ("Ref_LeafAxle", Part.makeCylinder(1.0, 10.0, V(74.5, 81.0, 153.4), V(1, 0, 0)).fuse(        # M2 x 10 pivot screw,
        Part.makeCylinder(1.9, 1.3, V(73.2, 81.0, 153.4), V(1, 0, 0)))),                         # head on the -x collar side
    ("Ref_LeafPin", Part.makeCylinder(1.75 / 2, 3.8, V(78.4, 75.0, 153.4), V(1, 0, 0))),     # 1.75 filament, foot <-> link
    ("Ref_CrankPin", Part.makeCylinder(1.75 / 2, 4.1, V(78.4, CY, CZ), V(1, 0, 0)).fuse(
        Part.makeCylinder(1.5, 0.5, V(77.9, CY, CZ), V(1, 0, 0)))),   # 1.75 filament: link <-> crank, flattened head on the -x side
]

def pcb(name, rot_x, t):
    s = Part.read(os.path.join(OUT_DIR, "pcb", f"pcb_{name}_full.step"))
    s.Placement = App.Placement(t, R(V(1, 0, 0), rot_x))
    return s

def sd_board():
    # SD card board (= part4_body_v2 SD_*): turned 180 deg, socket mouth 0.3 behind the front plate,
    # lying on the shelf, card centre at the mouth slot height (z 50)
    s = Part.read(os.path.join(OUT_DIR, "pcb", "pcb_sd_full.step"))
    s.Placement = App.Placement(V(199.59, -40.275, 52.0 - 1.6 - 1.51), R(V(0, 0, 1), 180))
    return s

pcbs = [
    ("PCB_Touch", pcb("touch", -90, V(80 - 115.55, 3 + 4, 126 - 82))),
    ("PCB_Eye_L", pcb("matrix", 90, V(45.6 - 100, 17.51, 96 + 100))),
    ("PCB_Eye_R", pcb("matrix", 90, V(114.4 - 100, 17.51, 96 + 100))),
    ("PCB_SD", sd_board()),
    # base front panel board: parallel to the sloped base front, glass flush (part6_base.json)
    ("PCB_BaseFront", pcb("front", BASE["pcb_rot_x"], V(*BASE["pcb_t"]))),
]

fc = os.path.join(OUT_DIR, "Cube_v2.FCStd")
doc = App.newDocument("Cube_v2")
shapes = {}
for name, f, pl in parts:
    s = load(f)
    o = doc.addObject("Part::Feature", name)
    o.Shape = s
    o.Placement = pl
    placed = s.copy()
    placed.Placement = pl
    shapes[name] = placed
for name, s in refs + pcbs:
    o = doc.addObject("Part::Feature", name)
    o.Shape = s
    shapes[name] = s
doc.recompute()
doc.saveAs(fc)
bb = App.BoundBox()
for n, s in shapes.items():
    if not n.startswith("Ref_"):
        bb.add(s.BoundBox)
print(f"cube V2 envelope: {bb.XLength:.2f} x {bb.YLength:.2f} x {bb.ZLength:.2f} mm")
print("saved", fc)
