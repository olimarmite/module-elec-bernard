# Board models for the mechanical assembly, from the KiCad boards (-> boards/pcb_*_full.step)
# The KiCad STEP export only carries 3D models for stock KiCad parts (0603, SOT-223...):
# every Bernard_Library part gets a stand-in block = its courtyard x a typical height,
# so the boards can be checked for fit in the cube.
# Board coordinates = KiCad STEP export: X = KiCad x, Y = -KiCad y, component side up (Z).
# Run: freecadcmd boards/pcb_import.py   (after exporting boards/pcb_<name>.step with
#      kicad-cli pcb export step --subst-models)
import os
import re
import math
import FreeCAD as App
import Part
import Import

HERE = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.getcwd()
KICAD = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../pcb_design/")  # this repository
BOARDS = {
    "touch": "kicad_capacitive_touch/kicad_capacitive_touch.kicad_pcb",
    "matrix": "kicad_led_matrix/kicad_led_matrix.kicad_pcb",
    "main": "kicad_main_Bernard/kicad_main_bernard.kicad_pcb",
    "front": "kicad_front_panel/kicad_front_panel.kicad_pcb",
    "sd": "Bernard_Bonus_SDcard/Bernard_Bonus_SD_card.kicad_pcb",
    "alim": "kicad_alim/kicad_alim.kicad_pcb",
    "bonus": "Bernard_Bonus/Bernard_Bonus.kicad_pcb",
}
MATRIX_RAISE = 8.5      # 8x8 matrix on female headers above the parts under it (assumption)
MATRIX_H = 7.5          # 1088AS-type 32 x 32 matrix body
# front panel buttons (user, 2026-10-04): 12 x 12 mm tactile switch, SMD 4 pins, vertical, round
# actuator, 18 mm total height (user, 2026-10-04)
BUTTON_BODY = (12.0, 3.8)       # square body side, height
POT_BODY_H = 9.0        # potentiometer: body height on the board (to confirm) ...
POT_SHAFT = (6.0, 20.0) #   ... shaft Ø and its top above the board (~2 cm, user)
BUTTON_CAP = (7.0, 18.0)        # round actuator diameter, total height above the board (user: 18 mm)
# front panel screen (user, 2026-10-04): 3.12" OLED 256 x 64 (SSD1322), module 100.5 x 33.5 x 6.3,
# glass 88 x 27.8 x 2, active area 76.78 x 19.18; plugged on the 2 x 8 pin headers PH_1*8_1 / _2
# (KiCad x 143.1 / 146.55, y 47 .. 64.78) on its right edge, top of the glass ~20 mm above the board
SCREEN = dict(module=(100.5, 33.5, 6.3), glass=(88.0, 27.8, 2.0), top=20.0,
              glass_x0=22.0 + 32.0,      # glass left edge (KiCad x): 32 mm from the board left edge (measured)
              pins_x=(143.1, 146.55), pins_y=(47.0, 47.0 + 7 * 2.54), edge=2.0)

# typical body height above the board (mm), by footprint name
HEIGHTS = [
    (r"8x8 led matrix", None),                 # handled apart (raised)
    (r"PinHeader_1x\d+_2\.54", 8.5),
    (r"JST.*VH.*horizontal", 10.0),
    (r"JST.*(1\.5mm_V|ZH.*vertical)", 6.0),
    (r"type-C", 3.3),
    (r"ATmega", 1.2), (r"CH340", 1.75), (r"Lvl_shifter", 1.2), (r"MAX72", 2.65),
    (r"Capacitive_sensor", 1.1), (r"Crystal", 1.2), (r"Debug Led", 0.8),
    (r"socket SD", 3.0),                      # full-size SD push-push socket (height to confirm)
    (r"Reset Button", 3.5), (r"Boutton controle", "button"), (r"Potentiometer", "pot"),
]

def parse(text):
    tok = re.compile(r'\(|\)|"(?:\\.|[^"\\])*"|[^\s()]+')
    stack = [[]]
    for m in tok.finditer(text):
        t = m.group(0)
        if t == '(':
            stack.append([])
        elif t == ')':
            l = stack.pop(); stack[-1].append(l)
        else:
            stack[-1].append(t[1:-1] if t.startswith('"') else t)
    return stack[0][0]

def find(node, name):
    return [c for c in node if isinstance(c, list) and c and c[0] == name]

def first(node, name):
    r = find(node, name)
    return r[0] if r else None

def height_for(lib):
    for pat, h in HEIGHTS:
        if re.search(pat, lib):
            return h if h is not None else "matrix"
    return 0.0

def courtyard(fp, layers=("F.CrtYd", "F.Fab", "F.SilkS"), kinds=("fp_line", "fp_rect", "fp_poly", "fp_circle")):
    xs, ys = [], []
    for kind in kinds:
        for g in find(fp, kind):
            layer = first(g, "layer")[1]
            if layer not in layers:
                continue
            for k in ("start", "end", "center"):
                p = first(g, k)
                if p:
                    xs.append(float(p[1])); ys.append(float(p[2]))
            pts = first(g, "pts")
            if pts:
                for xy in find(pts, "xy"):
                    xs.append(float(xy[1])); ys.append(float(xy[2]))
    if not xs:                                  # fall back on the pads
        for p in find(fp, "pad"):
            a, s = first(p, "at"), first(p, "size")
            xs += [float(a[1]) - float(s[1]) / 2, float(a[1]) + float(s[1]) / 2]
            ys += [float(a[2]) - float(s[2]) / 2, float(a[2]) + float(s[2]) / 2]
    return min(xs), max(xs), min(ys), max(ys)

def jst(fp, x0, x1, y0, y1, z0, h, side_entry):
    """A JST header drawn in its courtyard (KiCad has no 3D model for the VH and ZH series): a shroud open
    on top (vertical) or on the side away from the pins (horizontal), with its pins. Footprint coordinates."""
    pads = [(float(first(p, "at")[1]), float(first(p, "at")[2])) for p in find(fp, "pad")]
    body = Part.makeBox(x1 - x0, y1 - y0, h, App.Vector(x0, y0, z0))
    if not side_entry:
        w, pin = 0.5, 0.5
        body = body.cut(Part.makeBox(x1 - x0 - 2 * w, y1 - y0 - 2 * w, h, App.Vector(x0 + w, y0 + w, z0 + 1.0)))
        cx = (x0 + x1) / 2                                         # the two keying slots of one long wall
        for dx in (-(x1 - x0) / 4, (x1 - x0) / 4):
            body = body.cut(Part.makeBox(0.8, w * 2, h, App.Vector(cx + dx - 0.4, y0 - w / 2, z0 + 1.5)))
        for px, py in pads:
            body = body.fuse(Part.makeBox(pin, pin, h - 1.0, App.Vector(px - pin / 2, py - pin / 2, z0)))
        return body.removeSplitter()
    w, pin = 0.9, 1.0
    py = pads[0][1]
    far, near = (y1, y0) if abs(y1 - py) > abs(y0 - py) else (y0, y1)   # the plug goes in on the far side
    back = py + (far - py) * 0.25                                  # back wall of the cavity, past the pins
    lo, hi = min(back, far), max(back, far)
    body = body.cut(Part.makeBox(x1 - x0 - 2 * w, hi - lo, h - 2 * w, App.Vector(x0 + w, lo, z0 + w)))
    for px, _ in pads:
        a, b = sorted((back, back + (far - back) * 0.8))
        body = body.fuse(Part.makeBox(pin, b - a + 0.5, pin, App.Vector(px - pin / 2, a - 0.25, z0 + h / 2 - pin / 2)))
    return body.removeSplitter()


JST_VOLUMES = {}        # board -> volumes of its JST headers, for build.py (solidcraft) to colour them

def stand_ins(pcb_file, top_z):
    b = parse(open(KICAD + pcb_file).read())
    out = []
    for fp in find(b, "footprint"):
        lib = fp[1].split(":")[-1]
        h = height_for(lib)
        if not h:
            continue
        ref = {p[1]: p[2] for p in find(fp, "property")}.get("Reference", "?")
        at = first(fp, "at")
        ox, oy, rot = float(at[1]), float(at[2]), float(at[3]) if len(at) > 3 else 0.0
        x0, x1, y0, y1 = courtyard(fp) if "socket SD" not in lib else \
            courtyard(fp, ("F.Fab",), ("fp_rect",))          # the SD socket body (its courtyard is far larger)
        z0, hz = top_z, h
        if h == "matrix":
            z0, hz = top_z + MATRIX_RAISE, MATRIX_H
        if h == "button":                                        # 12 x 12 tactile switch, round actuator
            cx, cy, a = (x0 + x1) / 2, (y0 + y1) / 2, BUTTON_BODY[0]
            blk = Part.makeBox(a, a, BUTTON_BODY[1], App.Vector(cx - a / 2, cy - a / 2, z0)).fuse(
                Part.makeCylinder(BUTTON_CAP[0] / 2, BUTTON_CAP[1] - BUTTON_BODY[1], App.Vector(cx, cy, z0 + BUTTON_BODY[1])))
        elif h == "pot":                                         # body + shaft (2 cm in all)
            cx_, cy_ = (x0 + x1) / 2, (y0 + y1) / 2
            blk = Part.makeBox(x1 - x0, y1 - y0, POT_BODY_H, App.Vector(x0, y0, z0)).fuse(
                Part.makeCylinder(POT_SHAFT[0] / 2, POT_SHAFT[1] - POT_BODY_H, App.Vector(cx_, cy_, z0 + POT_BODY_H)))
        elif "JST" in lib:
            blk = jst(fp, x0, x1, y0, y1, z0, hz, "horizontal" in lib)
            JST_VOLUMES.setdefault(pcb_file, []).append(round(blk.Volume, 3))
        else:
            blk = Part.makeBox(x1 - x0, y1 - y0, hz, App.Vector(x0, y0, z0))
        # footprint local -> board: rotate (KiCad angle, y down) then translate, then flip y
        blk.rotate(App.Vector(0, 0, 0), App.Vector(0, 0, 1), -rot)
        blk.translate(App.Vector(ox, oy, 0))
        m = App.Matrix(); m.A22 = -1                                  # KiCad y down -> STEP y up
        blk = blk.transformGeometry(m)
        out.append((f"{ref}_{lib}"[:40], blk))
    if "front_panel" in pcb_file:                                # the screen on its pin headers
        mx, my, mt = SCREEN["module"]
        gx, gy, gt = SCREEN["glass"]
        x1 = SCREEN["glass_x0"] - SCREEN["edge"] + mx            # module right edge (glass placed as measured)
        yc = sum(SCREEN["pins_y"]) / 2
        zt = top_z + SCREEN["top"]
        module = Part.makeBox(mx, my, mt - gt, App.Vector(x1 - mx, yc - my / 2, zt - mt))
        glass = Part.makeBox(gx, gy, gt, App.Vector(x1 - mx + SCREEN["edge"], yc - gy / 2, zt - gt))
        m = App.Matrix(); m.A22 = -1
        out.append(("SCREEN_3.12in_OLED_module", module.transformGeometry(m)))
        out.append(("SCREEN_3.12in_OLED_glass", glass.transformGeometry(m)))
    return out

doc = App.newDocument("PCBs")
x_off = 0.0
for name, f in BOARDS.items():
    if not os.path.exists(KICAD + f):          # board being reworked in KiCad: keep its last model
        print(f"{name:6s} board SKIPPED: {f} not found, pcb_{name}_full.step kept as it was")
        continue
    tmp = App.newDocument("tmp_" + name)
    Import.insert(os.path.join(HERE, f"pcb_{name}.step"), tmp.Name)
    # each KiCad 3D model sits in an App::Part that carries its placement on the board
    def placed(o):
        sh = o.Shape.copy()
        sh.Placement = o.getGlobalPlacement()
        return sh
    shapes = [placed(o) for o in tmp.Objects
              if o.TypeId == "Part::Feature" and not o.Shape.isNull() and o.Shape.Solids]
    App.closeDocument(tmp.Name)
    board = [s for s in shapes if s.BoundBox.XLength > 15 and s.BoundBox.ZLength < 2.0]
    top_z = max(s.BoundBox.ZMax for s in board)
    parts = [s for s in shapes if s not in board]
    blocks = stand_ins(f, top_z)
    full = Part.makeCompound([s for s in shapes] + [b for _, b in blocks])
    full.exportStep(os.path.join(HERE, f"pcb_{name}_full.step"))
    grp = doc.addObject("App::DocumentObjectGroup", f"PCB_{name}")
    ob = doc.addObject("Part::Feature", f"{name}_board"); ob.Shape = Part.makeCompound(board); grp.addObject(ob)
    op = doc.addObject("Part::Feature", f"{name}_kicad_models"); op.Shape = Part.makeCompound(parts or [Part.Shape()]); grp.addObject(op)
    for lbl, blk in blocks:
        o = doc.addObject("Part::Feature", f"{name}_{re.sub(r'[^A-Za-z0-9_]', '_', lbl)}"); o.Shape = blk; grp.addObject(o)
    bb = full.BoundBox
    print(f"{name:6s} board {Part.makeCompound(board).BoundBox.XLength:.1f} x {Part.makeCompound(board).BoundBox.YLength:.1f}, "
          f"top at z {top_z:.2f}, {len(parts)} KiCad models + {len(blocks)} stand-ins, envelope height {bb.ZMax:.1f} mm")
import json
json.dump({n: JST_VOLUMES.get(f, []) for n, f in BOARDS.items()}, open(os.path.join(HERE, "jst_volumes.json"), "w"), indent=1)
