# Editable V2 assembly -> Bernard_v2.FCStd
# Every printed part is an App::Link to its PartDesign Body in its own FCStd (construction
# history + Params spreadsheet): edit a part there, recompute, and the assembly follows.
#   part1_base_v2.FCStd (LightBaseV2), part2_diffuser_v2.FCStd (DiffuserV2),
#   part3_wire_frame_v2.FCStd (WireFrame, WireCover), part4_body_v2.FCStd (Front, Back, Left, Right,
#   ServoRib), part5_panels.FCStd (SidePanel x 3, FrontPanel)
# Purchased components (Ref_*) and KiCad boards (PCB_*) are copied from Cube_v2.FCStd (plain shapes).
# Run after the V2 part scripts and assemble_cube_v2.py: freecadcmd assemble_cube_v2_linked.py
import os
import FreeCAD as App
import Part

OUT_DIR = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.getcwd()
V, R = App.Vector, App.Rotation
T = 2.4                 # decorative panel thickness (part 5)

# (group, link name, source document, body, placement of the body in the cube)
LINKS = [
    ("Body", "BodyFront", "part4_body_v2", "Front", App.Placement()),
    ("Body", "BodyBack", "part4_body_v2", "Back", App.Placement()),
    ("Body", "BodyLeft", "part4_body_v2", "Left", App.Placement()),
    ("Body", "BodyRight", "part4_body_v2", "Right", App.Placement()),
    ("Body", "ServoRib", "part4_body_v2", "ServoRib", None),          # keeps its own (turned) placement
    ("LightPanel", "LightBase", "part1_base_v2", "LightBaseV2", App.Placement()),
    ("LightPanel", "WireFrame", "part3_wire_frame_v2", "WireFrame", App.Placement()),
    ("LightPanel", "WireCover", "part3_wire_frame_v2", "WireCover", App.Placement()),
    ("LightPanel", "Diffuser", "part2_diffuser_v2", "DiffuserV2", None),
    ("Panels", "FrontPanel", "part5_panels", "FrontPanel", App.Placement(V(-T, -T, 0), R(V(0, 0, 1), 0))),
    ("Panels", "SideBack", "part5_panels", "SidePanel", App.Placement(V(160 + T, 160 + T, 0), R(V(0, 0, 1), 180))),
    ("Panels", "SideLeft", "part5_panels", "SidePanel", App.Placement(V(-T, 160 + T, 0), R(V(0, 0, 1), -90))),
    ("Panels", "SideRight", "part5_panels", "SidePanel", App.Placement(V(160 + T, -T, 0), R(V(0, 0, 1), 90))),
]
COLORS = {"LightBase": (0.95, 0.95, 0.95), "WireFrame": (0.6, 0.8, 1.0), "Diffuser": (1.0, 1.0, 1.0),
          "ServoRib": (0.75, 0.93, 0.15)}

src = {}
for _, _, d, _, _ in LINKS:
    if d not in src:
        src[d] = App.openDocument(os.path.join(OUT_DIR, d + ".FCStd"))
cube = App.openDocument(os.path.join(OUT_DIR, "Cube_v2.FCStd"))

doc = App.newDocument("Bernard_v2")
doc.saveAs(os.path.join(OUT_DIR, "Bernard_v2.FCStd"))      # links to other files need a saved owner
groups = {}
for g, name, d, body, pl in LINKS:
    if g not in groups:
        groups[g] = doc.addObject("App::DocumentObjectGroup", g)
    target = src[d].getObject(body)
    lk = doc.addObject("App::Link", name)
    lk.LinkedObject = target
    lk.LinkPlacement = pl if pl is not None else target.Placement
    lk.LinkTransform = False
    groups[g].addObject(lk)
refs = doc.addObject("App::DocumentObjectGroup", "PurchasedAndBoards")
radar = doc.addObject("Part::Feature", "Ref_Radar_LD2450_detailed")      # vendor STEP, for display
rs = Part.read(os.path.join(OUT_DIR, "ref", "HLK-LD2450.step"))
rs.Placement = App.Placement(V(80.0 - 4.849, 3.0, 23.5 + 9.6), App.Rotation(App.Matrix(0, 1, 0, 0, 0, 0, -1, 0, -1, 0, 0, 0, 0, 0, 0, 1)))      # = assemble_cube_v2 RADAR_PL (vertical, connector down)
radar.Shape = rs
refs.addObject(radar)
for o in cube.Objects:
    if o.Name.startswith(("Ref_", "PCB_")) and o.Name != "Ref_Radar_LD2450":
        f = doc.addObject("Part::Feature", o.Name)
        s = o.Shape.copy(); s.Placement = o.Placement
        f.Shape = s
        refs.addObject(f)
doc.recompute()
doc.saveAs(os.path.join(OUT_DIR, "Bernard_v2.FCStd"))

# sanity: each link sits where the plain V2 assembly has it
bad = []
for _, name, _, _, _ in LINKS:
    a, b = doc.getObject(name).Shape, cube.getObject(name).Shape.copy()
    b.Placement = cube.getObject(name).Placement
    com = lambda sh_: sum((x.CenterOfMass * x.Volume for x in sh_.Solids), App.Vector()) * (1.0 / sh_.Volume)
    same_box = all(abs(getattr(a.BoundBox, k) - getattr(b.BoundBox, k)) < 0.01 for k in ("XMin", "XMax", "YMin", "YMax", "ZMin", "ZMax"))
    if abs(a.Volume - b.Volume) > 0.5 or not same_box or (com(a) - com(b)).Length > 0.01:   # (a boolean common
                                                                                          #   fails on some shapes)
        bad.append(f"{name} (link {a.Volume:.1f}, Cube_v2 {b.Volume:.1f} mm3)")
print("links placed like Cube_v2:", "all OK" if not bad else bad)
print("saved", os.path.join(OUT_DIR, "Bernard_v2.FCStd"))
