# -*- coding: utf-8 -*-
"""
ND91-4 — rev D : caisse CLOSE monobloc en « stade » pour Bernard + cadre d'espacement.
FreeCAD 1.x : flatpak run --no-a11y-bus --no-session-bus --command=FreeCADCmd org.freecad.FreeCAD build_revD.py < /dev/null

Choix (voir design/shapes/README.md et RAPPORT.md §12) :
  * clos + EQ du TAS5805M (~30 W) : à 30 W le grave est limité par Xmax, le volume compte peu ;
  * stade : parois courbes raides -> parois 3,2 mm (2 périmètres + 15 % gyroïde) suffisent ;
  * impression : bafflre (y=146) SUR LE PLATEAU, parois verticales, dos fermé par dépouille
    à 45° -> une pièce, sans support, sans pont, sans joint ; la collerette du HP pose sur la
    face plateau (la plus plane), pas de lamage (un lamage côté plateau = plafond en porte-à-faux) ;
  * trous de vis du HP BORGNES (la rev C.2 a montré en FDTD qu'un trou traversant = évent) ;
  * cadre d'espacement 10 mm (imprimé à plat) entre bafflre et plaque arrière de Bernard :
    recule le cône (5,3 mm de marge au panneau à Xmax) et ferme le passage vers l'intérieur
    du robot.

Repère Bernard (mm) : x 0..160, y avant -> arrière, z vers le haut. Plaque part4b_back :
y 157..160, fenêtre x 15,1..144,9, z 18,1..111,9 ; panneau arrière y 160..162,4.
Sorties : ND91_revD_module.{stl,step}, ND91_revD_frame.{stl,step}, ND91_revD.FCStd, geometry_revD.json
"""
import json, math, os
import FreeCAD as App
import Part
from FreeCAD import Vector

OUTDIR = os.path.dirname(os.path.abspath(__file__))

P = {
    # envelope (free zone in Bernard, see compact_bernard/README)
    "x0": 10.5, "x1": 149.5, "z0": 13.0, "z1": 114.0, "y_back": 45.0,
    # baffle (printed on the bed): front face = driver flange seat
    "y_baf_front": 146.0, "baf_t": 8.0,
    # walls
    "t": 3.2,
    # driver ND91-4 (manufacturer STEP): centred in the Bernard window
    "dcx": 80.0, "dcz": 65.0, "cut_d": 78.5, "bolt_r": 46.65,
    "pilot_d": 2.8, "pilot_depth": 6.0,          # #6 / 3,5 mm self-tapping screws into PLA, BLIND
    # speaker wires: 2 snug holes through the flat bottom of the stadium
    "wire_d": 1.8, "wire_x": (75.0, 85.0), "wire_y": 128.0,
    # spacer frame between baffle and Bernard back plate
    "frame_t": 10.0,                              # + 1 mm foam tape / gasket -> plate inner face y=157
    "frame_open_r": 47.0, "tab_clear_r": 7.5,
    # v2 (après 1re impression) : le bloc de cosses du HP déborde de l'ouverture côté intérieur
    # (r 41,4 à 7 mm sous la face d'appui) -> chanfrein 45° du bord intérieur, tout le tour
    # (indépendant de l'orientation du HP) ; la collerette (1 mm, pointes à r 57,7) dépasse
    # l'ouverture du cadre -> poche dans le cadre = contour réel de la collerette + jeu.
    "cut_chamfer": 5.0, "flange_pocket_depth": 1.6, "flange_play": 2.5,
    "frame_screw_xz": [(20.0, 22.0), (140.0, 22.0), (20.0, 106.0), (140.0, 106.0)],
    "frame_screw_pilot_d": 2.5, "frame_screw_depth": 6.0, "frame_screw_clear_d": 3.4,
}
P["y_baf_back"] = P["y_baf_front"] - P["baf_t"]          # 138
HZ = 0.5 * (P["z1"] - P["z0"])                            # 50.5
P["y_c"] = P["y_back"] + HZ                               # outer 45 deg closure starts (95.5)

def box(x0, y0, z0, x1, y1, z1):
    return Part.makeBox(x1 - x0, y1 - y0, z1 - z0, Vector(x0, y0, z0))

def cyl_y(x, z, d, y0, y1):
    return Part.makeCylinder(d / 2.0, y1 - y0, Vector(x, y0, z), Vector(0, 1, 0))

def cyl_z(x, y, d, z0, z1):
    return Part.makeCylinder(d / 2.0, z1 - z0, Vector(x, y, z0), Vector(0, 0, 1))

def stadium_face(x0, x1, z0, z1, y):
    R = (z1 - z0) / 2.0; zc = (z0 + z1) / 2.0
    xa, xb = x0 + R, x1 - R
    e1 = Part.LineSegment(Vector(xa, y, z0), Vector(xb, y, z0)).toShape()
    e2 = Part.Arc(Vector(xb, y, z0), Vector(x1, y, zc), Vector(xb, y, z1)).toShape()
    e3 = Part.LineSegment(Vector(xb, y, z1), Vector(xa, y, z1)).toShape()
    e4 = Part.Arc(Vector(xa, y, z1), Vector(x0, y, zc), Vector(xa, y, z0)).toShape()
    return Part.Face(Part.Wire([e1, e2, e3, e4]))

doc = App.newDocument("ND91_revD")

def stadium_body(inset, y_c, y_end):
    """Straight stadium prism from y_c to y_end + 45 deg tapered closure towards -y."""
    x0, x1 = P["x0"] + inset, P["x1"] - inset
    z0, z1 = P["z0"] + inset, P["z1"] - inset
    R = 0.5 * (z1 - z0)
    straight = stadium_face(x0, x1, z0, z1, y_c).extrude(Vector(0, y_end - y_c, 0))
    f = doc.addObject("Part::Feature", "f%d" % int(inset * 10)); f.Shape = stadium_face(x0, x1, z0, z1, y_c)
    ex = doc.addObject("Part::Extrusion", "e%d" % int(inset * 10))
    ex.Base = f; ex.DirMode = "Custom"; ex.Dir = Vector(0, -1, 0)
    ex.LengthFwd = R - 0.5; ex.Solid = True; ex.TaperAngle = -45.0
    doc.recompute()
    return straight.fuse(ex.Shape).removeSplitter()

t = P["t"]
outer = stadium_body(0.0, P["y_c"], P["y_baf_back"] + 0.01)
outer = outer.fuse(box(P["x0"], P["y_baf_back"], P["z0"], P["x1"], P["y_baf_front"], P["z1"]))   # rectangular baffle
# inner cavity: 45 deg surface offset by t along its normal -> starts sqrt(2)-1 later along y
y_ci = P["y_c"] + (math.sqrt(2) - 1) * t
cavity = stadium_body(t, y_ci, P["y_baf_back"])
module = outer.cut(cavity)
# driver cutout + blind pilot holes (from the bed face into the baffle)
cuts = [cyl_y(P["dcx"], P["dcz"], P["cut_d"], P["y_baf_back"] - 1, P["y_baf_front"] + 1)]
# 45 deg chamfer on the cavity-side edge of the cutout: r = cut_d/2 + cut_chamfer at the baffle
# back face, back to cut_d/2 at cut_chamfer mm into the baffle (widens upwards when printed -> no overhang)
cuts.append(Part.makeCone(P["cut_d"] / 2 + P["cut_chamfer"] + 1, P["cut_d"] / 2,
                          P["cut_chamfer"] + 1, Vector(P["dcx"], P["y_baf_back"] - 1, P["dcz"]), Vector(0, 1, 0)))
for ang in (45, 135, 225, 315):
    a = math.radians(ang)
    cuts.append(cyl_y(P["dcx"] + P["bolt_r"] * math.cos(a), P["dcz"] + P["bolt_r"] * math.sin(a),
                      P["pilot_d"], P["y_baf_front"] - P["pilot_depth"], P["y_baf_front"] + 1))
for (fx, fz) in P["frame_screw_xz"]:
    cuts.append(cyl_y(fx, fz, P["frame_screw_pilot_d"], P["y_baf_front"] - P["frame_screw_depth"], P["y_baf_front"] + 1))
for wx in P["wire_x"]:
    cuts.append(cyl_z(wx, P["wire_y"], P["wire_d"], P["z0"] - 1, P["z0"] + t + 1))
for c in cuts:
    module = module.cut(c)
module = module.removeSplitter()
assert module.isValid(), "module invalid"

# ---------------------------------------------------------------- spacer frame
yf0, yf1 = P["y_baf_front"], P["y_baf_front"] + P["frame_t"]
frame = box(P["x0"], yf0, P["z0"], P["x1"], yf1, P["z1"])
opening = cyl_y(P["dcx"], P["dcz"], 2 * P["frame_open_r"], yf0 - 1, yf1 + 1)
for ang in (45, 135, 225, 315):
    a = math.radians(ang)
    opening = opening.fuse(cyl_y(P["dcx"] + P["bolt_r"] * math.cos(a), P["dcz"] + P["bolt_r"] * math.sin(a),
                                 2 * P["tab_clear_r"], yf0 - 1, yf1 + 1))
frame = frame.cut(opening)
# pocket for the driver flange on the baffle side (printed on top -> no overhang): real flange
# outline from the manufacturer STEP, swept over a disc of radius flange_play (Minkowski, 16 dirs)
DRV_STEP = os.path.join(os.path.dirname(os.path.dirname(OUTDIR)), "ND91-8_and_-4_3D_FIles", "ND91-8 and -4.step")
_d = Part.Shape(); _d.read(DRV_STEP)
_d.translate(Vector(P["dcx"], P["y_baf_front"], P["dcz"]))
_slab = box(P["x0"] - 50, yf0 - 0.01, P["z0"] - 50, P["x1"] + 50, yf0 + P["flange_pocket_depth"], P["z1"] + 50)
_fl = [sd.common(_slab) for sd in _d.Solids]
_fl = [f for f in _fl if f.Volume > 1e-6]
for k in range(17):
    dx = dz = 0.0
    if k:
        a = math.radians(22.5 * (k - 1)); dx, dz = P["flange_play"] * math.cos(a), P["flange_play"] * math.sin(a)
    for f in _fl:
        fb = f.BoundBox
        # extrude each flange slab copy to the full pocket depth
        f2 = f.copy(); f2.translate(Vector(dx, 0, dz))
        frame = frame.cut(f2)
        f3 = f2.copy(); f3.translate(Vector(0, P["flange_pocket_depth"] - (fb.YMax - fb.YMin), 0))
        frame = frame.cut(f3)
for (fx, fz) in P["frame_screw_xz"]:
    frame = frame.cut(cyl_y(fx, fz, P["frame_screw_clear_d"], yf0 - 1, yf1 + 1))
    # 90 deg countersink on the plate side (head flush, tape/gasket face stays flat)
    frame = frame.cut(Part.makeCone(P["frame_screw_clear_d"] / 2, 3.1, 1.6, Vector(fx, yf1 - 1.6, fz), Vector(0, 1, 0)))
# reliefs for the 2 lower bosses on the inner face of part4b_back (x 25..35 / 125..135,
# z 8..15, y 154.6..157 in Bernard_v2.FCStd) -> 0.5 mm clearance
for (bx0, bx1) in ((24.5, 35.5), (124.5, 135.5)):
    frame = frame.cut(box(bx0, 154.0, P["z0"] - 1, bx1, yf1 + 1, 15.5))
frame = frame.removeSplitter()
assert frame.isValid(), "frame invalid"

# ---------------------------------------------------------------- driver + volumes
DRV_STEP = os.path.join(os.path.dirname(os.path.dirname(OUTDIR)), "ND91-8_and_-4_3D_FIles", "ND91-8 and -4.step")
drv = Part.Shape(); drv.read(DRV_STEP)
drv.translate(Vector(P["dcx"], P["y_baf_front"], P["dcz"]))   # STEP: flange y 0..2, mounting plane y=0
drv_in = sum(sd.common(cavity).Volume for sd in drv.Solids)
cav_air = cavity
cut_air = cyl_y(P["dcx"], P["dcz"], P["cut_d"], P["y_baf_back"], P["y_baf_front"]).fuse(
    Part.makeCone(P["cut_d"] / 2 + P["cut_chamfer"], P["cut_d"] / 2, P["cut_chamfer"],
                  Vector(P["dcx"], P["y_baf_back"], P["dcz"]), Vector(0, 1, 0)))
Vb = (cavity.Volume + cut_air.Volume - sum(sd.common(cavity.fuse(cut_air)).Volume for sd in drv.Solids)) / 1e9
print("module plastic %.1f cm3 | frame %.1f cm3 | cavity %.3f L | driver inside %.1f cm3 | Vb net %.3f L"
      % (module.Volume / 1e3, frame.Volume / 1e3, cavity.Volume / 1e6, drv_in / 1e3, Vb * 1e3))
bb = drv.BoundBox
print("driver front (dust cap) y=%.1f ; at +Xmax %.1f ; plate inner 157.0 ; panel 160.0" % (bb.YMax, bb.YMax + 4.6))
json.dump({"Vb_net_m3": Vb, "driver_inside_cm3": drv_in / 1e3, "wall_t_mm": t,
           "driver_front_y": bb.YMax, "P": P}, open(os.path.join(OUTDIR, "geometry_revD.json"), "w"), indent=1)

o1 = doc.addObject("Part::Feature", "Module"); o1.Shape = module
o2 = doc.addObject("Part::Feature", "Frame"); o2.Shape = frame
doc.recompute()
import Mesh
def export(shape, name, dev=0.03):
    m = doc.addObject("Mesh::Feature", "m_" + name)
    m.Mesh = Mesh.Mesh(shape.tessellate(dev))
    Mesh.export([m], os.path.join(OUTDIR, name + ".stl"))
    doc.removeObject(m.Name)
export(module, "ND91_revD_module")
export(frame, "ND91_revD_frame")
module.exportStep(os.path.join(OUTDIR, "ND91_revD_module.step"))
frame.exportStep(os.path.join(OUTDIR, "ND91_revD_frame.step"))
for n in [o.Name for o in doc.Objects if o.Name not in ("Module", "Frame")]:
    doc.removeObject(n)
doc.saveAs(os.path.join(OUTDIR, "ND91_revD.FCStd"))
print("DONE")
