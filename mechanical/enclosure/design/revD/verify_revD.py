# -*- coding: utf-8 -*-
"""verify_revD — HP réel, collisions Bernard (module + cadre), marge cône/panneau, pièces valides.
FreeCAD : flatpak run --no-a11y-bus --no-session-bus --command=FreeCADCmd org.freecad.FreeCAD verify_revD.py < /dev/null
Toute assertion échouée -> exception (code non nul). Complète airpath_check.py revD et
printability_check.py (topologie d'air et porte-à-faux sur les STL)."""
import json, os
import FreeCAD as App
import Part
from FreeCAD import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
# Dayton's 3D model of the driver, not in the repository (see ../../README.md): download it here
DRV_STEP = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../ND91-8_and_-4_3D_FIles/ND91-8 and -4.step")
BERNARD = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../../body/Bernard_v2.FCStd")
G = json.load(open(os.path.join(HERE, "geometry_revD.json")))
P = G["P"]

ok = True
def check(name, cond, val=""):
    global ok
    print("%-62s %-14s %s" % (name, val, "PASS" if cond else "FAIL"))
    ok = ok and bool(cond)

module = Part.Shape(); module.read(os.path.join(HERE, "ND91_revD_module.step"))
frame = Part.Shape(); frame.read(os.path.join(HERE, "ND91_revD_frame.step"))
check("module valide et fermé", module.isValid() and module.isClosed())
check("cadre valide et fermé", frame.isValid() and frame.isClosed())

drv = Part.Shape(); drv.read(DRV_STEP)
drv.translate(Vector(P["dcx"], P["y_baf_front"], P["dcz"]))
i_mod = sum(module.common(s).Volume for s in drv.Solids) / 1e3
i_frm = sum(frame.common(s).Volume for s in drv.Solids) / 1e3
# strict: the v1 tolerance (0.05 cm3) hid the terminal block (20 mm3) and the flange tips
# under the frame (27 mm3), both found at the first print. 0.5 mm3 = tessellation noise only.
check("HP réel vs module : interférence < 0,5 mm3", i_mod * 1e3 < 0.5, "%.2f mm3" % (i_mod * 1e3))
check("HP réel vs cadre (collerette, cône) : interférence < 0,5 mm3", i_frm * 1e3 < 0.5, "%.2f mm3" % (i_frm * 1e3))
# frame must also accept a driver mounted off-centre (real flange / hand-drilled holes)
import math
worst = 0.0
for k in range(8):
    a = math.radians(45 * k)
    dS = drv.copy(); dS.translate(Vector(P["flange_play"] * math.cos(a), 0, P["flange_play"] * math.sin(a)))
    worst = max(worst, sum(frame.common(s).Volume for s in dS.Solids))
check("cadre vs HP décalé de %.1f mm (8 directions) : < 0,5 mm3" % P["flange_play"], worst < 0.5, "%.2f mm3" % worst)
# cone at +Xmax (rigid translation of the whole driver model = conservative for the dust cap)
drvX = drv.copy(); drvX.translate(Vector(0, 4.6, 0))

bdoc = App.openDocument(BERNARD)
bad = []
for o in bdoc.Objects:
    if o.TypeId == "App::DocumentObjectGroup":
        continue
    try:
        sh = o.Shape
        if sh.isNull():
            continue
        for nm, part in (("module", module), ("cadre", frame)):
            v = part.common(sh).Volume
            if v > 1.0:
                bad.append((nm, o.Name, v / 1e3))
        if o.Name in ("SideBack", "BodyBack"):
            front = Part.makeBox(60, 20, 60, Vector(P["dcx"] - 30, P["y_baf_front"], P["dcz"] - 30)).common(drvX)
            v = front.common(sh).Volume
            if v > 0.5:
                bad.append(("cône à +Xmax", o.Name, v / 1e3))
    except Exception as e:
        print("  (objet %s ignoré : %s)" % (o.Name, e))
for b in bad:
    print("  COLLISION %-12s x %-14s %.2f cm3" % b)
check("aucune collision module / cadre / cône(+Xmax) avec Bernard", not bad, "%d" % len(bad))
# frame must bear on the back plate inner face (y=157) through a 1 mm tape/gasket
fb = frame.BoundBox
check("cadre : face plaque à y=156 (+1 mm joint/adhésif -> 157)", abs(fb.YMax - 156.0) < 0.01, "y=%.2f" % fb.YMax)
db = drvX.BoundBox
check("cône à +Xmax devant le panneau arrière (y < 160 - 2)", db.YMax < 158.0, "y=%.1f" % db.YMax)
print("VERIFY revD:", "PASS" if ok else "FAIL")
if not ok:
    raise RuntimeError("VERIFY revD FAILED")
