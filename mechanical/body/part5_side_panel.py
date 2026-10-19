# Part 5 - Decorative magnetic panels: side panel (print 3) + front face panel (print 1)
# Thin full-face skins (body + light panel, 160 mm tall) with 45 deg mitred vertical
# edges so the 4 panels close the corners. A lip along the top edge covers the light
# panel wall and holds the diffuser: the 4 lips make the rim around the glowing top.
# Purely decorative and swappable (accessories like glasses / mouth, other colours):
# nothing inside is attached to them.
# A 5x3 mm magnet (the user's) sits in a pocket on the inner face, behind a 0.8 mm skin,
# facing the magnets of the body (part 4): the panels are 3.9 mm thick for it (all 4 the
# same, the mitres must meet). The mitred corners and the top lip locate the panel.
# The FRONT panel: the eye matrices sit flush in the body front plate. In front of each eye
# the panel is thinned from the inside to a 0.6 mm skin on the outer face (like the
# diffuser; the skin prints first, on the bed): light panel colour, the pixels glow through
# with ~3.3 mm of air behind the skin. It also has:
#   - the SD card slot (mouth), aligned with the body's slot
#   - 2 cheek glow pockets (thin skin) in front of the body's 5050 cheek LEDs
# 3D printing: outer face on the bed, no supports (pockets and lip face up).
#
# Builds part5_panels.FCStd with the construction history (Spreadsheet "Params", Bodies
# "SidePanel" and "FrontPanel": Sketch -> Pad / Pocket) and exports the STEP / STL.
# Panel frame: outer face at y = 0, inner face at y = T, x across, z up.
# Run: freecadcmd part5_side_panel.py
import os
import sys
import FreeCAD as App

OUT_DIR = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.getcwd()
sys.path.insert(0, OUT_DIR)
from pdlib import V, new_doc, params_sheet, Body, check_sketches
import Part
import frozen                   # printed panels: their STEP / STL are never rewritten

# ---------------- parameters (mm) - keep in sync with part4 ----------------
BODY = 160.0            # structure width
HEIGHT = 160.0          # structure height (body 140 + light panel 20)
PANEL_Z0 = 0.0          # panel bottom (= cube bottom: the panels go 2 mm down into the base opening with
                        #   the body; they go on 3 mm higher and slide down in the body's magnet slides)
T = 2.4                 # panel thickness (thinner, user 2026-10-04): the 5x3 magnet sits 1.8 mm in it
                        #   (0.6 skin) and sticks out 1.2 mm into a soft recess of the body plate
LIP_T = 2.0             # top lip thickness (sits on the light panel top)
LIP_W = 4.0             # lip reach inward: covers the 4 mm light panel wall, holds the diffuser edge
MITRE_CLEAR = 0.15      # shaved off each mitre so the corners close without binding

MAG_D = 5.0             # 5 x 3 mm disc magnet, no glue: hex pocket 5.0 across flats (user's choice;
                        #   Orca X-Y hole compensation ON)
MAG_DEPTH = 1.8         # leaves a 0.6 mm skin on the outer face
SIDE_MAG_U = (30.0, 130.0)   # along the body face (from its left edge seen from outside)
SIDE_MAG_Z = (10.0, 122.0)
CAP_MAG_U = (50.0, 110.0)    # upper row
CAP_MAG_Z = 131.0

# face (front panel), positions on the body face (u from the left, z from the bottom)
MOUTH_U = 80.0
MOUTH_Z = 52.0          # = part4_body_v2 MOUTH_Z
MOUTH_L = 32.0          # SD card slot (rounded ends), same as the body
MOUTH_W = 3.0

CHEEK_U = (38.0, 122.0)
CHEEK_Z = 56.0
CHEEK_POCKET_D = 14.0   # glow spot
CHEEK_SKIN = 1.2

# eyes (= part4 EYE_U / EYE_Z; the matrix face is flush with the front plate, 32 x 32)
EYE_U = (45.6, 114.4)
EYE_Z = 96.0
EYE_POCKET = 34.0       # pocket from the inside over each 32 mm matrix
EYE_SKIN = 0.6          # skin left on the outer face (like the diffuser SKIN)
# radar HLK-LD2450 behind the front plate window (= part4_body_v2): a block on the panel inner face
# fills the window so the panel is ~3.8 mm thick in front of the antennas (~ half a wavelength at
# 24 GHz in PLA: the best radome thickness); window x 73.15..86.85, z 3.9..42.9 on the body face
# (radar vertical). The block stops RADOME_SLIDE short of the window top: the panel goes on 3 mm higher
# and slides down (magnet slides of the body), the block must fit in the window while lifted
RADOME = (73.15, 86.85, 3.9, 42.9, 0.3, 1.4)  # window x0, x1, z0, z1, clearance, block height
RADOME_SLIDE = 3.0
# ---------------------------------------------------------------------------

W = BODY + 2 * T
SPOTS = [(u, z) for u in SIDE_MAG_U for z in SIDE_MAG_Z] + [(u, CAP_MAG_Z) for u in CAP_MAG_U]
X, Y, Z = V(1, 0, 0), V(0, 1, 0), V(0, 0, 1)

doc = new_doc("part5_panels")
params_sheet(doc, [
    ("HEIGHT", HEIGHT, "structure height (body 140 + light panel 20)"),
    ("PANEL_BOTTOM", PANEL_Z0, "panel bottom above the cube bottom (base top + 0.3)"),
    ("PANEL_T", T, "panel thickness"),
    ("LIP_T", LIP_T, "top lip thickness"),
    ("LIP_W", LIP_W, "lip reach inward"),
    ("MITRE_CLEAR", MITRE_CLEAR, "shaved off each mitre"),
    ("MAG_D", MAG_D, "5x3 magnet hex pocket across flats: press fit, no glue"),
    ("MAG_DEPTH", MAG_DEPTH, "magnet pocket depth (0.6 mm skin left, the magnet sticks out 1.2)"),
    ("MAG_POCKET", f"=MAG_DEPTH + 0.01", "pocket length"),
    ("MOUTH_L", MOUTH_L, "SD card slot length"),
    ("MOUTH_W", MOUTH_W, "SD card slot width"),
    ("CHEEK_POCKET_D", CHEEK_POCKET_D, "cheek glow spot"),
    ("CHEEK_SKIN", CHEEK_SKIN, "skin left in front of the cheek LED"),
    ("CHEEK_POCKET", "=PANEL_T - CHEEK_SKIN + 0.01", "cheek pocket depth"),
    ("EYE_SKIN", EYE_SKIN, "skin left in front of the eyes"),
    ("EYE_POCKET", "=PANEL_T - EYE_SKIN + 0.01", "eye pocket depth"),
])

def trapezoid(depth, z0):
    """Mitred outline: outer face at y = 0 (width W), narrowing 45 deg over depth."""
    c = MITRE_CLEAR
    return [V(c, 0, z0), V(W - c, 0, z0), V(W - depth - c, depth, z0), V(depth + c, depth, z0)]

def panel(name):
    b = Body(doc, name)
    sk = b.sketch("PanelSketch", V(0, 0, PANEL_Z0), Z, X).poly(trapezoid(T, PANEL_Z0))
    b.pad("Panel", sk, HEIGHT - PANEL_Z0, expr="Params.HEIGHT - Params.PANEL_BOTTOM")
    sk = b.sketch("LipSketch", V(0, 0, HEIGHT), Z, X).poly(trapezoid(T + LIP_W, HEIGHT))
    b.pad("Lip", sk, LIP_T, expr="Params.LIP_T")
    # magnet pockets on the inner face (6 hexagons, pocket towards the outer face)
    sk = b.sketch("MagnetSketch", V(0, T + 0.01, 0), -Y, X)
    for u, z in SPOTS:
        sk.hexagon(V(T + u, T + 0.01, z), MAG_D, Z)
    b.pocket("MagnetPockets", sk, MAG_DEPTH + 0.01, along_normal=True, expr="Params.MAG_POCKET")
    return b

side = panel("SidePanel")

front = panel("FrontPanel")
sk = front.sketch("MouthSketch", V(0, 0, 0), Y, X).stadium(V(T + MOUTH_U, 0, MOUTH_Z), MOUTH_L, MOUTH_W, X)
front.pocket("Mouth", sk, None, symmetric=True)
sk = front.sketch("CheekSketch", V(0, CHEEK_SKIN, 0), Y, X)
for cu in CHEEK_U:
    sk.circle(V(T + cu, CHEEK_SKIN, CHEEK_Z), CHEEK_POCKET_D / 2)
front.pocket("CheekPockets", sk, T - CHEEK_SKIN + 0.01, along_normal=True, expr="Params.CHEEK_POCKET")
sk = front.sketch("EyeSketch", V(0, T + 0.01, 0), -Y, X)          # eye pockets from the inside
for eu in EYE_U:
    h = EYE_POCKET / 2
    sk.poly([V(T + eu - h, T + 0.01, EYE_Z - h), V(T + eu + h, T + 0.01, EYE_Z - h),
             V(T + eu + h, T + 0.01, EYE_Z + h), V(T + eu - h, T + 0.01, EYE_Z + h)])
front.pocket("EyePockets", sk, T - EYE_SKIN + 0.01, along_normal=True, expr="Params.EYE_POCKET")

x0, x1, z0, z1, rc, rh = RADOME
sk = front.sketch("RadomeSketch", V(0, T - 0.01, 0), Y, X).poly(
    [V(T + x0 + rc, T - 0.01, z0 + rc), V(T + x1 - rc, T - 0.01, z0 + rc),
     V(T + x1 - rc, T - 0.01, z1 - rc - RADOME_SLIDE), V(T + x0 + rc, T - 0.01, z1 - rc - RADOME_SLIDE)])
front.pad("RadomeBlock", sk, rh + 0.01)

doc.recompute()
bad = check_sketches(doc)
print("sketches not fully constrained / failing:", bad or "none")
doc.saveAs(os.path.join(OUT_DIR, "part5_panels.FCStd"))

import MeshPart
for name, b in (("part5_side_panel", side), ("part5_front_panel", front)):
    shape = b.shape.copy()
    print(f"{name}: {W} x {HEIGHT + LIP_T} x {T} mm (lip {LIP_W} mm), valid {shape.isValid()}, "
          f"solids {len(shape.Solids)}, volume {shape.Volume:.0f} mm3")
    if frozen.is_frozen(name) and not os.environ.get("UNFREEZE"):
        # printed panel: keep its files; warn if a parameter changed its geometry
        printed = Part.read(os.path.join(OUT_DIR, name + ".step"))
        same = (abs(printed.Volume - shape.Volume) < 1e-2
                and abs(printed.common(shape).Volume - printed.Volume) < 1.0)
        print(f"{name}: PRINTED (frozen.json): files kept"
              + ("" if same else "  !! WARNING: the script's geometry now DIFFERS from the printed part"))
        continue
    shape.exportStep(os.path.join(OUT_DIR, name + ".step"))
    MeshPart.meshFromShape(Shape=shape, LinearDeflection=0.02, AngularDeflection=0.2).write(
        os.path.join(OUT_DIR, name + ".stl"))
App.closeDocument(doc.Name)
print(f"cube with panels: {W} x {W} x {HEIGHT + LIP_T} mm (+ base later)")
print("saved to", OUT_DIR)
