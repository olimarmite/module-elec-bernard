# Compatibility check of the V2 cube (Cube_v2.FCStd). Run after assemble_cube_v2.py:
#   freecadcmd compat_check_v2.py      -> every FAIL = a part that would not fit
# Checks: overlaps, seating, every screw (counterbore, clearance, pilot, length, tool access),
# servo mount pins, servo clamped by the frame, leaf swing (front / back), magnets, SD card,
# touch wire, cheeks.
import os
import sys
import math
import itertools
import FreeCAD as App
import Part

OUT_DIR = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.getcwd()
sys.path.insert(0, OUT_DIR)
import frozen

V = App.Vector
results = []
def check(ok, what, detail=""):
    results.append((bool(ok), what, detail))

bad = frozen.check()
check(not bad, "printed (V1) parts' files untouched", ", ".join(bad))

doc = App.openDocument(os.path.join(OUT_DIR, "Cube_v2.FCStd"))
sh = {}
for o in doc.Objects:
    s = o.Shape.copy()
    s.Placement = o.Placement
    sh[o.Name] = s
inside = lambda name, p: sh[name].isInside(p, 1e-4, True)
gap = lambda a, b: sh[a].distToShape(sh[b])[0]

allowed = {("Diffuser", "Ref_LeafAxle"),   # pivot screw threads into the +x collar side
           ("Leaf", "Ref_LeafPin"), ("Crank", "Ref_SG90"), ("Crank", "Ref_CrankPin"),   # pressed: axle, pin, spline, crank pin
           ("BodyFront", "PCB_Eye_L"), ("BodyFront", "PCB_Eye_R"), ("WireFrame", "Ref_TouchWire"), ("WireCover", "Ref_TouchWire"),
           ("LightBase", "ServoRib")}            # servo mount diamond pins in the tray floor (checked below)
overlaps = [(a, b, round(sh[a].common(sh[b]).Volume, 2)) for a, b in itertools.combinations(sh, 2)
            if sh[a].common(sh[b]).Volume > 0.05 and (a, b) not in allowed and (b, a) not in allowed]
check(not overlaps, "no unwanted overlap between parts", str(overlaps) if overlaps else "")

for a, b, what in (("BodyFront", "BodyLeft", "front plate against the left posts"),
                   ("BodyFront", "BodyRight", "front plate against the right posts"),
                   ("BodyBack", "BodyLeft", "back plate against the left posts"),
                   ("BodyBack", "BodyRight", "back plate against the right posts"),
                   ("LightBase", "BodyFront", "LED tray (= top frame) on the front plate"),
                   ("LightBase", "BodyBack", "LED tray on the back plate"),
                   ("LightBase", "BodyLeft", "LED tray on the left plate + posts"),
                   ("LightBase", "BodyRight", "LED tray on the right plate + posts"),
                   ("ServoRib", "LightBase", "servo mount under the tray floor"),
                   ("Ref_SG90", "LightBase", "tray floor holds the servo down"),
                   ("WireFrame", "LightBase", "wire frame on the tray rebate step"),
                   ("Diffuser", "WireCover", "diffuser rim on the wire cover (stack: frame, wire, cover, diffuser)"),
                   ("FrontPanel", "Diffuser", "front panel lip on the diffuser rim"),
                   ("FrontPanel", "BodyFront", "front panel against the front plate"),
                   ("FrontPanel", "LightBase", "front panel against the tray wall")):
    g = gap(a, b)
    check(g < 1e-3, what, f"gap {g:.3f} mm")

# ---- front / back plates -> posts: counterbore (Ø6.8 x 2.3), clearance, pilot through the post
for plate, yo, d in (("BodyFront", 0.0, 1), ("BodyBack", 160.0, -1)):
    for x, post in ((5.0, "BodyLeft"), (155.0, "BodyRight")):
        for z in (12.0, 70.0):
            y = lambda t: yo + d * t
            # counterbore Ø6.8 x 2.3, clearance Ø3.4
            ok = not inside(plate, V(x + 3.0, y(1.0), z)) and not inside(plate, V(x + 3.0, y(2.2), z)) \
                and inside(plate, V(x + 3.0, y(2.6), z)) and not inside(plate, V(x + 1.5, y(2.9), z)) \
                and all(not inside(post, V(x, y(t), z)) for t in (3.3, 8.0, 12.7)) \
                and inside(post, V(x + 2.0, y(8.0), z))
            check(ok, f"{plate} screw x{x:.0f} z{z:.0f}: counterbore Ø6.8 x 2.3, clearance, pilot through {post}")
# ---- posts cut into blocks; 4 x M3 x 8 from below, up through the top blocks into the tray floor
PILOTS = [(6.5, 17.0), (153.5, 17.0), (6.5, 143.0), (153.5, 143.0)]
for x, y in PILOTS:
    post = "BodyLeft" if x < 80 else "BodyRight"
    ok = not inside(post, V(x, y, 135.5)) and inside(post, V(x + (1.8 if x < 80 else -1.8), y + 1.8, 135.5)) \
        and not inside("LightBase", V(x, y, 139.5)) and inside("LightBase", V(x + 1.6, y, 139.5)) \
        and not inside("LightBase", V(x, y, 141.1)) and inside("LightBase", V(x, y, 141.8))
    check(ok, f"tray screw from below at ({x},{y}): through the post top block, 3 mm into a blind pilot (45 deg roof) of the tray floor")
    tool = Part.makeCylinder(3.3, 132.98, V(x, y, 0.0))            # head + straight screwdriver from below
    hit = {k: round(tool.common(s).Volume, 2) for k, s in sh.items() if tool.common(s).Volume > 1e-3}
    check(not hit, f"tray screw at ({x},{y}): straight screwdriver from the bottom of the body", str(hit) if hit else "")
for post, px in (("BodyLeft", 5.0), ("BodyRight", 155.0)):
    check(not inside(post, V(px, 8.0, 100.0)) and not inside(post, V(px, 8.0, 40.0)) and inside(post, V(px, 8.0, 10.0))
          and inside(post, V(px, 8.0, 75.0)), f"{post}: posts cut into blocks (bottom, middle, top)")
relief = [p for p in (V(9, 29.55, 145), V(9, 130.45, 145), V(151, 29.55, 145), V(40, 80, 145), V(120, 80, 145))
          if inside("LightBase", p)]
check(not relief, "no relief inside the tray", str(relief) if relief else "")

# ---- servo mount under the tray floor: 2 diamond pins in square holes, 2 M3 x 8 from below (counterbored)
for py in (59.0, 112.0):
    px = 84.1
    zone = Part.makeBox(4, 4, 3, V(px - 2, py - 2, 138))
    press = sh["ServoRib"].common(sh["LightBase"]).common(zone).Volume
    check(0 < press < 0.5 and inside("ServoRib", V(px, py, 139.5)) and not inside("ServoRib", V(px, py, 140.3))
          and inside("LightBase", V(px, py, 141.8)),
          f"servo mount pin at ({px},{py}) in a blind hole of the tray floor", f"interference {press:.3f} mm3")
outside = sh["ServoRib"].common(sh["LightBase"]).cut(Part.makeCompound(
    [Part.makeBox(4, 4, 3, V(84.1 - 2, py - 2, 138)) for py in (59.0, 112.0)])).Volume
check(outside < 1e-3, "servo mount touches the tray only at its pins", f"{outside:.4f} mm3")
for py in (44.5, 126.5):
    px = 84.1
    ok = not inside("ServoRib", V(px, py + 3.0, 131.5)) and inside("ServoRib", V(px, py + 3.0, 133.5)) \
        and not inside("ServoRib", V(px, py, 135.5)) \
        and not inside("LightBase", V(px, py, 139.5)) and inside("LightBase", V(px + 1.6, py, 139.5)) \
        and inside("LightBase", V(px, py, 141.8))
    check(ok, f"servo mount screw at ({px},{py}): counterbore, clearance, 3 mm into a blind pilot of the tray floor")
    tool = Part.makeCylinder(3.3, 30, V(px, py, 100.69))
    hit = {k: round(tool.common(s).Volume, 2) for k, s in sh.items() if tool.common(s).Volume > 1e-3}
    check(not hit, f"servo mount screw at y{py}: tool free from below", str(hit) if hit else "")

# ---- centre slot (leaf / antenna, mechanism to come): along y through diffuser, wire plate, tray floor
st = Part.makeCylinder(1.5, 30, V(80, 80, 135.0))
hit = {k: round(st.common(sh[k]).Volume, 3) for k in ("LightBase", "WireFrame", "Ref_TouchWire", "Diffuser") if st.common(sh[k]).Volume > 1e-4}
check(not hit, "centre slot open through tray floor, wire frame strands, diffuser", str(hit) if hit else "")
band = Part.makeBox(5.0, 19.0, 3.0, V(77.5, 70.5, 157.0))
check(band.common(sh["Ref_TouchWire"]).Volume < 1e-6, "no wire strand across the leaf slot (centre band free)")
for k, z, half in (("Diffuser", 159.7, 9.5), ("LightBase", 141.5, 5.5)):
    check(not sh[k].isInside(V(80, 80 + half - 0.3, z), 1e-4, True) and sh[k].isInside(V(80, 80 + half + 0.3, z), 1e-4, True)
          and sh[k].isInside(V(83.0, 80, z), 1e-4, True), f"{k}: centre slot 5 x {2 * half:.0f} along y")

# ---- leaf lever (part7_leaf): M2 x 10 pivot screw: free in the -x collar side and the leaf, threads into the +x side
AX, AY, AZ = 80.0, 81.0, 153.4
ax = sh["Ref_LeafAxle"]
lo, hi = Part.makeBox(10, 10, 10, V(70, AY - 5, AZ - 5)), Part.makeBox(10, 10, 10, V(80, AY - 5, AZ - 5))
bite = ax.common(sh["Diffuser"]).common(hi).BoundBox
check(ax.common(sh["Diffuser"]).common(lo).Volume < 1e-4 and ax.common(sh["Leaf"]).Volume < 1e-4 and bite.XLength > 1.9
      and sh["Diffuser"].distToShape(Part.makeCylinder(1.9, 1.3, V(73.2, AY, AZ), V(1, 0, 0)))[0] < 1e-3
      and all(inside("Diffuser", V(x, AY, AZ + 1.7)) and inside("Diffuser", V(x, AY, AZ - 1.7)) for x in (75.5, 84.5))
      and inside("Leaf", V(81, AY, AZ + 1.5)) and inside("Leaf", V(81, AY, AZ - 1.5)) and inside("Leaf", V(79, AY, AZ - 1.5)),
      "leaf pivot screw M2 x 10: head on the -x collar side, free in it and in the leaf, threads into the +x side",
      f"thread length {bite.XLength:.1f} mm (M2 x 12: 1 mm out of the collar)")
g = sh["Ref_TouchWire"].distToShape(sh["Diffuser"])[0]
check(g > 0.5, "slot collar under the diffuser clear of the touch wire strands (y 68 / 92)", f"gap {g:.2f} mm")
g = sh["Leaf"].distToShape(sh["Diffuser"])[0]
check(0.15 < g < 1.0, "leaf inside the slot collar / under the skin with clearance", f"gap {g:.2f} mm")
# degrees of freedom of the leaf on its axle (servo link off): axial slide, side tilts (wobble) about y / z
def free_angle(axis, ex=("Diffuser",)):
    a = 0.0
    while a < 20:
        lf = sh["Leaf"].copy(); lf.rotate(V(AX, AY, AZ), axis, a + 0.25)
        if any(lf.common(sh[k]).Volume > 1e-3 for k in ex):
            break
        a += 0.25
    return a
lb = sh["Leaf"].BoundBox
slide = (lb.XMin - 77.5, 82.5 - lb.XMax)
hole_play = math.degrees(math.atan((2.2 - 2.0) / 4.4))        # leaf hole across flats - M2 screw, over the leaf thickness
wob = {k: min(free_angle(v), hole_play) for k, v in (("y", V(0, 1, 0)), ("z", V(0, 0, 1)))}
tip = 180.0 - AZ
check(max(slide) <= 0.35 and max(wob.values()) <= 3.0,
      "leaf degrees of freedom: only the tilt about the axle (x); axial slide and wobble small",
      f"slide +/-{max(slide):.2f} mm, wobble about y {wob['y']:.1f} deg / z {wob['z']:.1f} deg "
      f"(tip +/-{tip * math.tan(math.radians(wob['y'])):.1f} mm sideways)")
def leaf_hit(a):
    lf = sh["Leaf"].copy()
    lf.rotate(V(AX, AY, AZ), V(1, 0, 0), a)
    return [k for k in ("Diffuser", "LightBase", "WireFrame", "WireCover", "Ref_TouchWire") if lf.common(sh[k]).Volume > 1e-3]
swing = {}
for sgn in (1, -1):
    a = 0
    while a < 60 and not leaf_hit(sgn * (a + 1)):
        a += 1
    swing[sgn] = a
check(min(swing.values()) >= 15, "leaf alone tilts at least +/-15 deg without touching the diffuser / tray",
      f"upright to the front {swing[1]} deg (60 = not searched further), to the back {swing[-1]} deg")

# ---- servo drive (part8_servo_link): crank on the spline, link, leaf = 4-bar; crossed (leaf turns the other way)
S = (80.0, 131.9); RS = 4.5; LP = (AY, AZ); RL = 6.0; PHI0 = math.radians(13.0)   # part8_servo_link CRANK_ANGLE
P0 = V(80, S[0] + RS * math.cos(PHI0), S[1] + RS * math.sin(PHI0)); H0 = V(80, LP[0] - RL, LP[1]); LL = (H0 - P0).Length
cs = sh["Ref_SG90"].common(sh["Crank"])
check(inside("Crank", V(81.5, S[0] + 2.6, S[1])) and cs.Volume > 0.01
      and abs(cs.BoundBox.XMin - 80.9) < 0.05 and abs(cs.BoundBox.XMax - 82.9) < 0.05
      and sh["Crank"].distToShape(sh["Ref_SG90"].cut(Part.makeCylinder(2.5, 3, V(80.8, S[0], S[1]), V(1, 0, 0))))[0] > 0.2,
      "crank: hex bore (through) pressed on the SG90 spline (2 mm grip), clear of its top boss", f"press {cs.Volume:.2f} mm3")
# link <-> crank: closed ring on a 1.75 filament pin (flattened head on the -x side, free in the ring, pressed in the crank hole)
scr = sh["Ref_CrankPin"]
head = Part.makeCylinder(1.5, 0.5, V(77.9, P0.y, P0.z), V(1, 0, 0))
bite = scr.common(sh["Crank"]).BoundBox
_d = (H0 - P0).normalize(); _n = V(0, -_d.z, _d.y)
ring_ok = (scr.common(sh["LeafLink"]).Volume < 1e-4 and head.distToShape(sh["LeafLink"])[0] < 1e-3
           and inside("LeafLink", V(79.1, P0.y, P0.z) + _n * 1.45) and inside("LeafLink", V(79.1, P0.y, P0.z) - _n * 1.45)
           and inside("LeafLink", V(79.1, P0.y, P0.z) + _d * 1.45) and not inside("LeafLink", V(79.1, P0.y, P0.z) + _d * 0.9))
tool = Part.makeCylinder(3.0, 40, V(37.0, P0.y, P0.z), V(1, 0, 0))     # screwdriver + fingers coming from the -x side
hit = {k: round(tool.common(v).Volume, 2) for k, v in sh.items() if not k.startswith(("Ref_Crank", "Ref_Leaf")) and tool.common(v).Volume > 1e-3}
check(not hit, "crank pin reachable from the -x side (free path, Ø6, from x 37 to the head)", str(hit) if hit else "")
check(ring_ok and bite.XLength > 2.0 and not inside("Crank", V(81.0, P0.y, P0.z)) and inside("Crank", V(82.7, P0.y, P0.z))
      and sh["Crank"].distToShape(sh["LeafLink"])[0] > 0.05,
      "link closed ring on the 1.75 crank pin: free in the ring, head against it, pressed in the crank hole, clear of the crank",
      f"pin in the crank {bite.XLength:.1f} mm")
pin = sh["Ref_LeafPin"]
check(pin.common(sh["LeafLink"]).Volume < 1e-4 and inside("LeafLink", V(79.1, H0.y, H0.z + 1.2))
      and 77.5 < pin.BoundBox.XMin and pin.BoundBox.XMax < 82.5,
      "leaf pin: pressed in the foot, free in the link, trapped between the collar walls")
def pos(phi, th):
    P = V(80, S[0] + RS * math.cos(PHI0 + phi), S[1] + RS * math.sin(PHI0 + phi))
    H = V(80, LP[0] - RL * math.cos(th), LP[1] - RL * math.sin(th))
    return P, H
def solve(phi):
    f = lambda th: (pos(phi, th)[1] - pos(phi, th)[0]).Length - LL
    lo, hi = -1.2, 1.2
    best = None
    for i in range(240):                                   # sign change nearest to 0
        a, b = lo + i * 0.01, lo + (i + 1) * 0.01
        if f(a) * f(b) <= 0 and (best is None or abs(a) < abs(best[0])):
            best = (a, b)
    if best is None:
        return None
    a, b = best
    for _ in range(50):
        m = (a + b) / 2
        a, b = (a, m) if f(a) * f(m) <= 0 else (m, b)
    return (a + b) / 2
fixed = ("Diffuser", "LightBase", "WireFrame", "WireCover", "Ref_TouchWire", "ServoRib", "Ref_SG90", "Ref_LeafAxle")
def drive_hits(phi_deg):
    phi = math.radians(phi_deg)
    th = solve(phi)
    if th is None:
        return None, ["no solution (toggle)"]
    P, H = pos(phi, th)
    cr = sh["Crank"].fuse(sh["Ref_CrankPin"]); cr.rotate(V(80, S[0], S[1]), V(1, 0, 0), phi_deg)
    lf = sh["Leaf"].copy().fuse(sh["Ref_LeafPin"]); lf.rotate(V(AX, AY, AZ), V(1, 0, 0), math.degrees(th))
    lk = sh["LeafLink"].copy()
    v0, v = H0 - P0, H - P
    lk.rotate(P0, V(1, 0, 0), math.degrees(math.atan2(v.z, v.y) - math.atan2(v0.z, v0.y)))
    lk.translate(P - P0)
    hits = [f"{n}-{k}" for n, s in (("crank", cr), ("link", lk), ("leaf", lf)) for k in fixed
            if not (n == "crank" and k == "Ref_SG90") and not (n == "leaf" and k == "Ref_LeafAxle") and s.common(sh[k]).Volume > 1e-3]
    hits += [m for m, a, b in (("link-crank", lk, cr), ("link-leaf", lk, lf), ("crank-leaf", cr, lf)) if a.common(b).Volume > 1e-3]
    return math.degrees(th), hits
foot_hidden = True
rng = {}
for sgn in (1, -1):
    a, last = 0, 0.0
    while a < 60:
        th, hits = drive_hits(sgn * (a + 2))
        if hits:
            break
        a, last = a + 2, th
        lf = sh["Leaf"].common(Part.makeBox(10, 8, 12, V(75, AY - 10, AZ - 6)))   # foot (in front of the boss)
        lf.rotate(V(AX, AY, AZ), V(1, 0, 0), th)
        foot_hidden = foot_hidden and lf.BoundBox.ZMax < 159.4
    rng[sgn] = (a, last)
th0, hits0 = drive_hits(0)
check(not hits0 and abs(th0) < 0.5 and min(abs(rng[1][1]), abs(rng[-1][1])) >= 33 and foot_hidden,
      "servo drive: crank + link + leaf move without touching anything, leaf reaches +/-33 deg, foot stays under the skin",
      f"servo +{rng[1][0]} deg -> leaf {rng[1][1]:+.1f} deg, servo -{rng[-1][0]} deg -> leaf {rng[-1][1]:+.1f} deg "
      f"(leaf + = upright to the front; 60 = not searched further){'; at 0: ' + str(hits0) if hits0 else ''}")

# ---- magnets 5 x 3: body pocket <-> panel pocket, grip (5.1 hex)
panels = [sh[k] for k in ("FrontPanel", "SideBack", "SideLeft", "SideRight")]
inb = lambda shapes, p: any(s.isInside(p, 1e-4, True) for s in shapes)
faces = {"front": ("BodyFront", lambda u, z: V(u, 0, z), V(0, -1, 0)), "back": ("BodyBack", lambda u, z: V(160 - u, 160, z), V(0, 1, 0)),
         "left": ("BodyLeft", lambda u, z: V(0, 160 - u, z), V(-1, 0, 0)), "right": ("BodyRight", lambda u, z: V(160, u, z), V(1, 0, 0))}
spots = [(u, z) for u in (30, 130) for z in (10, 122)] + [(u, 131) for u in (50, 110)]
for fname, (bname, pos, out) in faces.items():
    ok = fit = grip = slide = 0
    for u, z in spots:
        # panel magnet: 1.8 in the panel (0.6 skin), 1.2 out into the plate slide (5.4 wide x 1.4, 3 mm long);
        # body magnet behind the recess (0.6 skin), loaded from inside
        pm = Part.makeCylinder(2.5, 3.0, pos(u, z) + out * 1.8, out * -1)
        ok += all((not inside(bname, pos(u, z) - out * 1.0), inside(bname, pos(u, z) - out * 1.7),
                   not inside(bname, pos(u, z) - out * 2.5), not inb(panels, pos(u, z) + out * 1.0),
                   inb(panels, pos(u, z) + out * 2.1), pm.common(sh[bname]).Volume < 1e-3,
                   all(pm.common(p).Volume < 1e-3 for p in panels)))
        side = Part.makeCylinder(2.5, 2.6, pos(u, z) - out * 2.2, out * -1)     # body magnet side, clear of the skin
        squeeze = side.common(sh[bname]).Volume                                # flats bite into the magnet
        fit += squeeze < 1.0 and side.distToShape(sh[bname])[0] < 0.01        # flats touch the magnet
        grip += Part.makeCylinder(2.4, 2.6, pos(u, z) - out * 2.2, out * -1).common(sh[bname]).Volume < 1e-4
        slide += all(Part.makeCylinder(2.5, 1.2, pos(u, z + dz), out * -1).common(sh[bname]).Volume < 1e-3
                     for dz in (0.75, 1.5, 2.25, 3.0))                           # free up the 3 mm slide
    check(ok == fit == grip == slide == len(spots), f"{fname} face: panel magnet slides 3 mm down the plate slide onto the body magnet, aligned, held (5.0 hex)",
          f"aligned {ok}, held {fit}, centred {grip}, slide free {slide} / {len(spots)}")

# ---- LED tray: 6 strip rows, small snap teeth (0.3 overhang, 2 mm, 4 per side, staggered)
rows = [16.8, 42.3, 67.8, 92.2, 117.7, 143.2]
gx = lambda k: 80 - 75 + k * 1000 / 60
sides = ((-1, (1, 3, 5, 7)), (1, (2, 4, 6, 8)))
teeth = sum(inside("LightBase", V(gx(k), y + s * (6.2 - 0.35), 142.75)) for s, ks in sides for k in ks for y in rows)
over = sum(inside("LightBase", V(gx(k), y + s * (6.2 - 0.55), 142.75)) for s, ks in sides for k in ks for y in rows)
none = sum(inside("LightBase", V(gx(k), y + s * (6.2 - 0.35), 142.75)) for s, ks in sides for k in range(10) if k not in ks for y in rows)
check(teeth == 48 and over == 0 and none == 0, "6 rows, 48 small snap teeth (0.3 mm over the strip edge, 4 per side, staggered)",
      f"teeth {teeth}/48, too long {over}, extra {none}")

# ---- 24 GHz radar, vertical (datasheet), centred under the SD shelf: antenna face on the plate, window, M2 pilots
rad = sh["Ref_Radar_LD2450"]
RC, RL = (80.0, 23.5), (9.6, 4.849)          # = part4_body_v2 RADAR_C, RADAR_LOCAL_C
rxz = lambda lx, ly: (RC[0] + (ly - RL[1]), RC[1] - (lx - RL[0]))    # turned: JST connector at the bottom
for hx, hy in ((-11.62, 11.57),):        # top screw: M2 head (Ø3.8 x 1.3) + a Ø3 screwdriver from inside, under the SD shelf
    hxz = rxz(hx, hy)
    tool = Part.makeCylinder(1.9, 1.3, V(hxz[0], 4.3, hxz[1]), V(0, 1, 0)).fuse(Part.makeCylinder(1.5, 60, V(hxz[0], 5.6, hxz[1]), V(0, 1, 0)))
    hit = {k: round(tool.common(sh[k]).Volume, 2) for k in sh if not k.startswith(("Ref_Radar",)) and tool.common(sh[k]).Volume > 1e-3}
    check(not hit, f"radar top M2 screw: head and screwdriver clear under the SD shelf", str(hit) if hit else "")
cz = rxz(30.35, 0)[1]                  # JST mating face (module x 30.35, plug from the board edge): its plug + cable
plug = Part.makeBox(9.1, 3.7, 10.0, V(rxz(0, 0.35)[0], 4.35, cz - 10.0))   # 10 mm straight down into the base
hit = {k: round(plug.common(sh[k]).Volume, 2) for k in sh if not k.startswith("Ref_Radar") and plug.common(sh[k]).Volume > 1e-3}
check(not hit and cz < 4.0, f"radar JST connector at the bottom (z {cz:.2f}): plug and cable go 10 mm straight down into the base",
      str(hit) if hit else "")
check(abs(rad.BoundBox.ZLength - 44.0) < 0.1 and abs(rad.BoundBox.XLength - 15.0) < 0.1, "radar board vertical (44 tall, 15 wide)",
      f"{rad.BoundBox.XLength:.1f} x {rad.BoundBox.ZLength:.1f}")
check(rad.distToShape(sh["BodyFront"])[0] < 0.05, "radar board rests on the front plate inner face")
hit = {k: round(rad.common(sh[k]).Volume, 2) for k in sh if not k.startswith(("Ref_Radar", "PCB")) and rad.common(sh[k]).Volume > 0.01}
check(not hit, "radar clear of every part (front parts in the window, connector behind)", str(hit) if hit else "")
check(not inside("BodyFront", V(80, 2.0, 23.5)) and inside("FrontPanel", V(80, -1.2, 23.5)) and inside("FrontPanel", V(80, 1.2, 23.5))
      and not inside("FrontPanel", V(80, 1.6, 23.5)),
      "radar window in the front plate, the panel + its block fill 3.8 mm in front of it (radome)")
for hx, hy in ((-11.62, 11.57), (30.82, -1.87)):
    p = V(rxz(hx, hy)[0], 1.5, rxz(hx, hy)[1])
    check(not inside("BodyFront", p) and inside("BodyFront", p + V(1.6, 0, 0)) and inside("BodyFront", p + V(0, 0, 1.6)),
          f"radar M2 pilot at x {p.x:.1f} z {p.z:.1f} through the plate, plastic around it")

# ---- SD card board on its shelf: 4 hand-drilled holes -> M2 pilots, socket pegs clear, mouth behind the slot
sd = sh["PCB_SD"]
check(sd.distToShape(sh["BodyFront"])[0] < 0.05 and sd.BoundBox.YMin > 3.0, "SD board on its shelf, socket mouth just behind the plate",
      f"mouth at y {sd.BoundBox.YMin:.2f}")
for kx, ky in ((103.4, 50.0), (135.4, 50.0), (103.4, 78.0), (135.4, 78.0)):
    p = V(199.59 - kx, ky - 40.275, 48.89)
    ok = not inside("BodyFront", p - V(0, 0, 0.5)) and not inside("BodyFront", p - V(0, 0, 5.5)) \
        and inside("BodyFront", p - V(0, 0, 6.5)) and inside("BodyFront", p + V(1.6, 0, -3)) and inside("BodyFront", p + V(0, 1.6, -3))
    check(ok, f"SD board hole (KiCad {kx}, {ky}) -> M2 pilot 6 mm in the shelf rail")
mouth = Part.makeBox(24, 3.3 + 10, 2.1, V(68, -10, 50.95))
check(mouth.common(sh["FrontPanel"]).Volume + mouth.common(sh["BodyFront"]).Volume < 1e-3,
      "SD card path from the panel slot to the socket mouth")

# ---- base (socle): cube on its 4 hollow columns, cube screws from below, 2 pieces screwed together,
# front PCB in the side grooves, screen glass flush, pot shaft and button caps through the front
check(gap("BodyLeft", "BaseBox") < 1e-3 and gap("BodyRight", "BaseBox") < 1e-3, "cube posts rest on the base columns")
check(gap("BaseTop", "BaseBox") < 1e-3, "base top piece rests on the box walls")
SLIDE = 3.0     # = part4_body_v2 MAG_SLIDE
for pn in ("FrontPanel", "SideBack", "SideLeft", "SideRight"):
    p = sh[pn]
    up = p.copy(); up.translate(V(0, 0, SLIDE))
    lifted_clear = up.distToShape(sh["BaseTop"])[0] > 0.5 and up.distToShape(sh["Diffuser"])[0] > 0.5 \
        and all(up.common(sh[k]).Volume < 1e-3 for k in ("LightBase", "BodyFront", "BodyBack", "BodyLeft", "BodyRight"))
    check(p.BoundBox.ZMin < 2.0 and p.distToShape(sh["BaseTop"])[0] > 0.25 and lifted_clear,
          f"{pn} goes 2 mm into the base; put on {SLIDE} mm higher it clears the base and the diffuser, magnets in the slides")
check(all(sh[k].distToShape(sh["BaseTop"])[0] > 2.0 for k in ("BodyFront", "BodyBack", "BodyLeft", "BodyRight")),
      "cube body sinks 2 mm into the base opening (panels around it)")
for px, py in ((5.0, 8.0), (155.0, 8.0), (5.0, 152.0), (155.0, 152.0)):
    post = "BodyLeft" if px < 80 else "BodyRight"
    ok = not inside("BaseBox", V(px, py, -20)) and not inside("BaseBox", V(px, py, -1.0)) \
        and inside("BaseBox", V(px + 2.4, py, -1.0)) and inside("BaseBox", V(px, py + 3.4, -5.2)) \
        and inside(post, V(px + 2.0, py, 4.0))
    tool = Part.makeCylinder(3.0, 37.9, V(px, py, -43.5))       # up to the 45 deg roof of the bore (z -5.5)
    ok = ok and tool.common(sh["BaseBox"]).Volume < 1e-3
    check(ok, f"cube screw at post ({px},{py}): screwdriver up the column, M3 x 12 head on the bore roof, into the post pilot")
import json
BASE = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "part6_base.json")))
for x, y in BASE["joins"]:
    ok = not inside("BaseBox", V(x + 3.0, y, -42.0)) and not inside("BaseBox", V(x, y, -40.5)) \
        and not inside("BaseTop", V(x, y, -38.0)) and inside("BaseTop", V(x + 2.0, y, -38.0)) and inside("BaseTop", V(x, y, -31.5))
    check(ok, f"base assembly screw at ({x:.1f},{y:.1f}): counterbore under the floor, 8 mm pilot in the top piece")
pcbf = sh["PCB_BaseFront"]
check(not any(pcbf.common(sh[k]).Volume > 1e-3 for k in ("BaseTop", "BaseBox", "BodyFront", "BodyLeft", "BodyRight")),
      "base front PCB clear of the base (grooves, window, holes, cube columns) and of the cube")
lin, lout, rin, rout = (V(*p) for p in BASE["groove_probe"])
# printed box (2026-10-12): the side grooves start 0.375 OUTSIDE the board ends (design error), the board
# (199.25, KiCad Edge.Cuts) does not enter them: it stands between the groove mouths (200.0 apart), bottom
# edge in the floor groove. This checks that real state (no false claim of engagement).
wall = lambda p, sgn: next(i * 0.01 for i in range(1, 300) if inside("BaseBox", p + V(sgn * i * 0.01, 0, 0)))
nl = V(*BASE["face_normal"]) * 1.2     # beside the groove (its sides), not in it
gl = wall(V(BASE["pcb_x"][0], lin.y, lin.z) + nl, -1)
gr = wall(V(BASE["pcb_x"][1], rin.y, rin.z) + nl, 1)
check(not inside("BaseBox", lin) and inside("BaseBox", lout) and not inside("BaseBox", rin) and inside("BaseBox", rout)
      and abs(gl - 0.375) < 0.02 and abs(gr - 0.375) < 0.02,
      "base front PCB between the side groove mouths (printed box: board NOT in the grooves, 0.375 gap each end)",
      f"gaps {gl:.2f} / {gr:.2f}")
for i, c in enumerate(BASE["pcb_top_back"]):
    c, k = V(*c), BASE["pcb_stop_clear"]
    check(inside("PCB_BaseFront", c + V(0, -0.1, -0.1)) and not inside("BaseTop", c + V(0, k - 0.05, 0))
          and inside("BaseTop", c + V(0, k + 0.05, 0)) and inside("BaseTop", c + V(0, k + 0.05, 2.0)),
          f"base top stop {k} mm behind the front PCB top back corner ({'left' if i == 0 else 'right'} end): the board cannot tip back")
fo, fn = V(*BASE["face_origin"]), V(*BASE["face_normal"])
depth = lambda shp: min((v.Point - fo).dot(fn) for v in shp.Vertexes)
check(abs(depth(pcbf) - BASE["screen_skin"]) < 0.05 and abs(depth(sh["BaseTop"])) < 0.05,
      f"screen glass {BASE['screen_skin']} mm behind the face skin", f"glass {depth(pcbf):.2f}, face {depth(sh['BaseTop']):.2f}")
check(not any(inside("BaseTop", V(*p)) for p in BASE["screen_aa"]), "screen bezel opening clears the whole lit area")
k = sh["PotKnob"]
check(k.distToShape(pcbf)[0] < 0.05 and k.distToShape(sh["BaseTop"])[0] > 0.2 and abs(depth(k) + BASE["knob_proud"]) < 0.05,
      f"pot knob: pressed on the shaft, free in the wall hole, {BASE['knob_proud']} mm proud", f"gap to the base {k.distToShape(sh['BaseTop'])[0]:.2f}")
for i in range(3):
    c = sh[f"ButtonCap{i + 1}"]
    check(c.distToShape(pcbf)[0] < 0.05 and c.distToShape(sh["BaseTop"])[0] < 0.05 and abs(depth(c) + BASE["cap_proud"]) < 0.05,
          f"button cap {i + 1}: on its switch, held by the wall step, {BASE['cap_proud']} mm proud")

# ---- paths and face
card = Part.makeBox(24, 30, 2.1, V(68, -10, 50.95))
blocked = card.common(sh["FrontPanel"]).Volume + card.common(sh["BodyFront"]).Volume
check(blocked < 1e-3, "SD card path through the front panel + front plate", f"blocked {blocked:.3f} mm3")
import part3_wire_frame_v2 as wf
zw = wf.z_wire             # the wire between the frame and the cover
pts = [V(80, 7.0, zw), V(80, 4.5, zw), V(80, 0.4, zw), V(80, 0.4, 126), V(80, 5.0, 126), V(87.05, 5.0, 126)]
hit = {}
for a, b in zip(pts, pts[1:]):
    seg = Part.makeCylinder(0.2, (b - a).Length, a, (b - a).normalize())
    for k, s in sh.items():
        if not k.startswith(("Ref", "PCB")) and seg.common(s).Volume > 1e-4:
            hit[k] = round(seg.common(s).Volume, 4)
check(not hit, "touch wire route (between frame and cover -> tray wall slot -> front plate -> touch board)", str(hit) if hit else "")
# ---- wire frame: teeth under the diffuser skin, clamps (hex plate + M3 x 8 into a pilot of the boss), strands
fr = sh["WireFrame"]
check(fr.BoundBox.ZMax < 159.3 and fr.BoundBox.ZMin > 146.5 and fr.common(sh["Diffuser"]).Volume < 1e-4
      and gap("WireFrame", "LightBase") < 1e-3, "wire frame on the rebate step, between the LEDs and the diffuser (clear of it)",
      f"z {fr.BoundBox.ZMin:.1f} .. {fr.BoundBox.ZMax:.1f}")
import part3_wire_frame_v2 as wf
cv = sh["WireCover"]
check(cv.common(sh["Diffuser"]).Volume < 1e-4 and cv.BoundBox.ZMax < 159.25 and abs(cv.BoundBox.ZMin - wf.Z_COVER) < 0.01,
      "wire cover laid on the wire, under the diffuser skin")
t0 = wf.teeth_rects()[0]
check(gap("WireCover", "WireFrame") < 1e-3 and inside("WireFrame", V((t0[0] + t0[1]) / 2, (t0[2] + t0[3]) / 2, wf.Z_COVER + 0.5))
      and not inside("WireCover", V((t0[0] + t0[1]) / 2, (t0[2] + t0[3]) / 2, wf.Z_COVER + 0.5)),
      f"wire cover pressed onto the {len(wf.teeth_rects())} teeth (snug pockets, {wf.TOOTH[2] - wf.WIRE_D:.1f} mm engagement)")
w = sh["Ref_TouchWire"]
check(w.BoundBox.ZMax < 159.4 - 0.5, "wire strands under the diffuser skin", f"top z {w.BoundBox.ZMax:.2f}")
for sx, sz in ((73.55, 118.7), (86.45, 118.7), (86.55, 133.6), (73.65, 133.5)):
    tip = 3.0 + 4.0 + 1.6 - 5.0
    check(not inside("BodyFront", V(sx, tip + 0.2, sz)) and inside("BodyFront", V(sx + 2.4, tip + 0.2, sz)),
          f"touch board M2.5 x 5 at ({sx},{sz}) ends inside the standoff pilot")
for cu in (38.0, 122.0):
    check(not inside("FrontPanel", V(cu, -0.5, 56.0)) and not inside("BodyFront", V(cu, 1.5, 56.0)),
          f"cheek at x{cu:.0f}: panel glow pocket in front of the plate window")
for eu in (45.6, 114.4):
    check(inside("FrontPanel", V(eu, -2.1, 96.0)) and not inside("FrontPanel", V(eu, -1.5, 96.0))
          and not inside("BodyFront", V(eu, 1.5, 96.0)),
          f"eye at x{eu}: matrix window in the plate, 0.6 mm panel skin in front")

App.closeDocument(doc.Name)
results = [r for r in results if r[1]]
n_fail = sum(not ok for ok, _, _ in results)
for ok, what, detail in results:
    print(f"{'PASS' if ok else 'FAIL'}  {what}" + (f"  ({detail})" if detail else ""))
print(f"\n{len(results) - n_fail}/{len(results)} checks passed" + ("" if not n_fail else f", {n_fail} FAIL"))
