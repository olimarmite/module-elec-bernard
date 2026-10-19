# Part 6 - Base (socle) under the cube, 212 x 219 x 45 mm, in the cube frame (z -43 .. 2)
# The front face LEANS BACK (FACE_TILT, like the user's sketch): screen, pot and buttons face up toward
# the user. Leaning back moves the top of the front PCB (20 mm behind the glass) backward: the cube sits
# toward the back of the base (front edge 40.6 mm ahead of the cube, back 13.6) so the board clears the
# cube columns. 30 deg (user's choice): the base cannot be thinner than ~45 mm below ~55 deg (the board +
# the 20 mm screen standoff is a 37 x 21.5 block), each extra degree only pushes the front forward.
# Two printed pieces + 3 small button caps:
#   part6a_base_top    : top + sloped front face. The cube sits 2 mm deep in the top opening, on the 4
#                        cube columns of the box. Front: window for the 3.12" OLED glass (flush with the
#                        face; 45 deg bevel under it), shaft hole for the potentiometer, 3 stepped button
#                        holes, pocket for the screen module; 3 ribs on the front wall + 2 back corner
#                        columns take the 5 assembly screws from below.
#                        Printed TOP FACE DOWN (clean top): holes are teardrops (no support).
#                        Screen: glass 0.8 mm behind the face skin, opening = lit area + 0.6, chamfered bezel.
#   part6b_base_box    : bottom + back + sides. The front panel PCB (199.25 x 36.75, KiCad
#                        kicad_front_panel) slides down the slope into 2 grooves of the side walls and
#                        rests in a floor groove; 4 hollow columns under the cube posts: the cube is
#                        screwed from below (M3 x 12, screwdriver up the column, the head bears on the 45
#                        deg roof of the bore); 5 M3 x 8 from below into the top piece. Printed bottom down.
#   part6c_button_cap  : x 3, a stepped cap on each 12 x 12 tactile switch (2 mm lower than the glass):
#                        flange behind the wall step, stem 3 mm proud.
#   part6d_pot_knob    : knob pressed on the pot shaft (its top is flush with the face): stem through the
#                        wall, head 6 mm proud. Printed head down.
# Face frame: u = x, s = distance up the slope from the bottom front edge, d = depth into the base,
# perpendicular to the face (F() below). Front PCB: KiCad STEP (X = kx, Y = -ky, Z = component side) ->
# u = X + PCB_TX, s = Y + PCB_S, d = GLASS_Z - Z (glass flush). Placement written to part6_base.json
# (read by assemble_cube_v2.py and compat_check_v2.py).
# PartDesign history in part6_base.FCStd. Run: freecadcmd part6_base.py
import os
import sys
import math
import json

OUT_DIR = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.getcwd()
sys.path.insert(0, OUT_DIR)
import FreeCAD as App
from pdlib import V, new_doc, params_sheet, Body, check_sketches

# ---------------- parameters (mm), cube frame ----------------
SIZE = 212.0            # base outer width (x), centred on the cube: the board is shifted so that the pot
                        #   and the last button are as far from the side edges (equal margins, user)
SIZE_Y = 219.0          # base depth (y)
C = 80.0                # cube centre (x)
Y_FRONT = -43.0         # base front bottom edge (y); the base runs Y_FRONT .. Y_FRONT + SIZE_Y
FACE_TILT = 30.0        # front face lean (deg from vertical, top toward the back)
Z_TOP, Z_BOT = 2.0, -43.0   # base top face, bottom face (45 mm)
WALL = 3.0
RIM_T = 2.5             # top plate thickness (z -0.5 .. 2)
FLOOR_T = 3.0
CUBE_OPEN = (-2.7, 162.7)   # top opening (the cube with its 2.4 mm panels: -2.4 .. 162.4, 0.3 clear); the
                            #   panels go on 3 mm higher and slide down (magnet slides of the body)
CUBE_POSTS = [(5.0, 8.0), (155.0, 8.0), (5.0, 152.0), (155.0, 152.0)]   # cube corner posts (centres)
COL = 10.0              # hollow cube columns (outer square), under the posts, up to z 0
COL_BORE = 7.0          # screwdriver bore (hex across flats), from below
COL_CAP = 2.0           # cap at the top (clearance hole)
COL_ROOF = 3.5          # 45 deg roof over the bore (a flat ceiling got supports 40 mm up the bore): the
                        #   flat M3 head bears on the 2 slopes ~5.2 mm under the cube -> M3 x 12 (6.8 in the post)
CLEAR, PILOT = 3.4, 2.5
CBORE = (6.8, 2.3)      # the user's flat 2 mm M3 heads
PCB_X = (22.0, 221.25)  # board outline (STEP X, Y)
PCB_Y = (-76.25, -39.5)
PCB_END_CLEAR = 0.375   # board ends <-> groove faces
PCB_BOTTOM_S = 14.9     # board bottom edge up the slope (its back corner 1.5 mm above the floor bottom, in
                        #   the floor groove; the screen module top then ends 0.3 under the top edge)
PCB_GROOVE = (1.0, 0.2) # side grooves for the PCB ends: depth, clearance (in the walls, or in a block on
GROOVE_BLOCK = 2.5      #   the wall where the board end is farther: block thickness around the groove)
FLOOR_GROOVE = 4.0      # floor groove under the board edge (length up the slope)
PCB_STOP = (4.0, 3.0, 3.0, 0.2)   # top piece: 2 vertical stops behind the board's top back corner, at its ends
                        #   (the printed box's side grooves start 0.375 beyond the board ends: they do not hold
                        #   it, and gravity tips it back): width along x, thickness y, reach below the corner,
                        #   clearance. Vertical front face: the top piece goes on without touching the board.
GLASS = (54.0, 142.0, -69.79, -41.99, 21.51)      # screen glass (STEP X, Y range, top Z)
SCREEN_AA = (76.78, 19.18)  # lit (active) area of the 3.12" 256 x 64 OLED, assumed centred on the glass
SCREEN_SKIN = 0.8       # face skin in front of the glass (the glass sits in a pocket behind it)
SCREEN_MARGIN = 0.6     # opening = active area + this margin on each side (at the glass)
BEZEL = 3.2             # 45 deg-ish chamfer around the opening (length on the face); the lower edge must
                        #   stay >= 45 deg from the bed (top piece printed top down): >= SKIN * 3.73 at 30 deg
MODULE = (52.0, 152.5, -72.64, -39.14, 19.51)    # screen module (front at Z 19.51)
MODULE_RELIEF = (3.0, 7.0)  # the module top reaches under the rim behind the wall: relief (length up the slope, depth)
POT = (30.0, -56.8)     # potentiometer shaft centre (STEP X, Y)
KNOB = (14.0, 6.0, 10.0, 6.0, 8.0, 0.5)   # pot knob (part6d): head Ø, head height (proud), stem Ø, shaft
                        #   bore (hex across flats, press fit on the Ø6 shaft), bore depth, gap head <-> face
POT_HOLE = KNOB[2] + 0.6    # wall hole for the knob stem
BUTTONS = [(168.0, -57.0), (188.0, -57.0), (208.0, -57.0)]   # tactile switch centres (STEP X, Y)
BUTTON_TOP_Z = 19.51    # actuator top (STEP Z)
CAP = (6.8, 9.2, 0.8, 3.0)    # cap stem Ø, flange Ø, flange thickness, stem proud of the front face
CAP_HOLE = (7.2, 9.6)   # wall hole for the stem, counterbore for the flange
RIB_X = (42.1, 157.5, 217.6)   # front wall ribs, STEP X (between the pot, the screen and the buttons)
RIB = (6.0, 8.0)        # rib width (x), depth (y, from the wall inner face)
RIB_PILOT = 4.5         # assembly pilot behind the wall inner face (at the floor; the wall leans over it)
BACK_COL = 8.0          # back corner columns (top piece), square, in the back corners of the box
JOIN_PILOT_DEPTH = 8.0
CHAMFER = 1.5           # outer edges: top perimeter, corners, sloped front corners, bottom perimeter (45 deg,
                        #   on the bed side for both pieces: no overhang)
FRONT_TOP_CHAMFER = (0.5, 1.5)   # front top edge: on the top, down the slope
OPEN_CHAMFER = 1.0      # cube opening top edge (lead-in for the cube)
# ---------------------------------------------------------------------------------------------------
PCB_TX = C - (POT[0] + BUTTONS[-1][0]) / 2    # PCB STEP X -> cube x (pot and last button symmetric)
X, Y, Z = V(1, 0, 0), V(0, 1, 0), V(0, 0, 1)
x0, x1 = C - SIZE / 2, C + SIZE / 2          # -23 .. 183
y0, y1 = Y_FRONT, Y_FRONT + SIZE_Y
zr = Z_TOP - RIM_T                            # rim underside (-0.5)
zf = Z_BOT + FLOOR_T                          # floor top (-40)
sa, ca, ta = (f(math.radians(FACE_TILT)) for f in (math.sin, math.cos, math.tan))
ES, NN = V(0, sa, ca), V(0, ca, -sa)          # up the slope, into the base
def F(u, s_, d):                              # face frame -> cube frame
    return V(u, y0 + s_ * sa + d * ca, Z_BOT + s_ * ca - d * sa)
face_y = lambda z: y0 + (z - Z_BOT) * ta      # outer face, inner face (y at height z)
inner_y = lambda z: face_y(z) + WALL / ca
PCB_S = PCB_BOTTOM_S - PCB_Y[0]
GZ = GLASS[4]
GD = GZ + SCREEN_SKIN                         # d of the board plane (STEP Z = 0) - its components: d = GD - Z
su = lambda Y_: Y_ + PCB_S                    # PCB STEP Y -> s
JOINS = [(x + PCB_TX, inner_y(zf) + RIB_PILOT) for x in RIB_X] + \
        [(x0 + WALL + BACK_COL / 2, y1 - WALL - BACK_COL / 2), (x1 - WALL - BACK_COL / 2, y1 - WALL - BACK_COL / 2)]

def rect(sk, a0, a1, b0, b1, plane, k):
    pts = {"xy": [V(a0, b0, k), V(a1, b0, k), V(a1, b1, k), V(a0, b1, k)],
           "xz": [V(a0, k, b0), V(a1, k, b0), V(a1, k, b1), V(a0, k, b1)],
           "yz": [V(k, a0, b0), V(k, a1, b0), V(k, a1, b1), V(k, a0, b1)]}[plane]
    return sk.poly(pts)

def yz(sk, x, pts):
    return sk.poly([V(x, y_, z_) for y_, z_ in pts])

def face_rect(sk, u0, u1, s0, s1, d):
    return sk.poly([F(u0, s0, d), F(u1, s0, d), F(u1, s1, d), F(u0, s1, d)])

def teardrop(sk, u, s_, dia, d, n=16):
    """Round hole in a face-plane sketch with a 45 deg point toward -s (= up when printed top face down)."""
    r = dia / 2
    pts = [F(u + r * math.cos(math.radians(a)), s_ + r * math.sin(math.radians(a)), d)
           for a in [-45 + 270 * i / n for i in range(n + 1)]]
    pts.append(F(u, s_ - r * 2 ** 0.5, d))
    return sk.poly(pts)

def face_sketch(body, name, d, normal=1):
    return body.sketch(name, F(0, 0, d), NN * normal, X)

doc = new_doc("part6_base")
params_sheet(doc, [("RIM_T", RIM_T, "top plate thickness"), ("FLOOR_T", FLOOR_T, "bottom plate thickness"),
                   ("WALL", WALL, "walls"), ("BASE_H", Z_TOP - Z_BOT, "base height"),
                   ("JOIN_PILOT", JOIN_PILOT_DEPTH + 0.01, "assembly screw pilots (M3 x 8 from below)")])

# ================= part6a: top + sloped front =================
t = Body(doc, "BaseTop")
sk = yz(t.sketch("RimSketch", V(x0, 0, 0), X, Y), x0, [(face_y(zr), zr), (y1, zr), (y1, Z_TOP), (face_y(Z_TOP), Z_TOP)])
t.pad("TopPlate", sk, SIZE)
sk = rect(t.sketch("CubeOpeningSketch", V(0, 0, Z_TOP), Z, X), CUBE_OPEN[0], CUBE_OPEN[1], CUBE_OPEN[0], CUBE_OPEN[1], "xy", Z_TOP)
t.pocket("CubeOpening", sk, RIM_T + 0.01)
zt = zr + 0.01
sk = yz(t.sketch("FrontWallSketch", V(x0, 0, 0), X, Y), x0,
        [(face_y(zf), zf), (inner_y(zf), zf), (inner_y(zt), zt), (face_y(zt), zt)])
t.pad("FrontWall", sk, SIZE)
for i, x in enumerate(RIB_X):
    xa = x + PCB_TX - RIB[0] / 2
    sk = yz(t.sketch(f"RibSketch{i + 1}", V(xa, 0, 0), X, Y), xa,
            [(inner_y(zf) - 0.01, zf), (inner_y(zf) + RIB[1], zf), (inner_y(zt) + RIB[1], zt), (inner_y(zt) - 0.01, zt)])
    t.pad(f"Rib{i + 1}", sk, RIB[0])
sk = t.sketch("BackColumnSketch", V(0, 0, zf), Z, X)
for x, y in JOINS[3:]:
    rect(sk, x - BACK_COL / 2, x + BACK_COL / 2, y - BACK_COL / 2, y + BACK_COL / 2, "xy", zf)
t.pad("BackColumns", sk, zr - zf + 0.01)
# screen: module pocket from inside (lower edge chamfered), glass window (+ 45 deg bevel under it), pot, buttons
m0, m1 = MODULE[0] + PCB_TX - 0.3, MODULE[1] + PCB_TX + 0.3
md = WALL - (GD - MODULE[4] - 0.2)           # pocket depth into the wall from inside (0.4)
ms0, ms1 = su(MODULE[2]) - 0.3, su(MODULE[3]) + 0.3
sk = t.sketch("ModulePocketSketch", V(m0, 0, 0), X, Y).poly(
    [F(m0, ms0 - md, WALL + 0.01), F(m0, ms0, WALL - md), F(m0, ms1, WALL - md), F(m0, ms1, MODULE_RELIEF[1]),
     F(m0, ms1 - MODULE_RELIEF[0], MODULE_RELIEF[1]), F(m0, ms1 - MODULE_RELIEF[0], WALL + 0.01)])
t.pocket("ScreenModulePocket", sk, m1 - m0, along_normal=True)
# glass pocket from inside (lower edge chamfered for printing), then the bezel opening through the skin
g0, g1, gs0, gs1 = GLASS[0] + PCB_TX - 0.3, GLASS[1] + PCB_TX + 0.3, su(GLASS[2]) - 0.3, su(GLASS[3]) + 0.3
gk = WALL - SCREEN_SKIN
sk = t.sketch("GlassPocketSketch", V(g0, 0, 0), X, Y).poly(
    [F(g0, gs0 - gk, WALL + 0.01), F(g0, gs0, SCREEN_SKIN), F(g0, gs1, SCREEN_SKIN), F(g0, gs1, WALL + 0.01)])
t.pocket("GlassPocket", sk, g1 - g0, along_normal=True)
gu, gs = (GLASS[0] + GLASS[1]) / 2 + PCB_TX, su((GLASS[2] + GLASS[3]) / 2)
wu, ws = SCREEN_AA[0] / 2 + SCREEN_MARGIN, SCREEN_AA[1] / 2 + SCREEN_MARGIN
di, do_ = SCREEN_SKIN + 0.01, -0.01
grow = BEZEL * (di - do_) / SCREEN_SKIN       # the bezel continued to the sketch planes
sk_in = face_sketch(t, "WindowInnerSketch", di)
face_rect(sk_in, gu - wu, gu + wu, gs - ws, gs + ws, di)
sk_out = face_sketch(t, "WindowOuterSketch", do_)
face_rect(sk_out, gu - wu - grow, gu + wu + grow, gs - ws - grow, gs + ws + grow, do_)
t.loft_cut("ScreenBezel", sk_in, [sk_out])
sk = teardrop(face_sketch(t, "PotHoleSketch", 0.0), POT[0] + PCB_TX, su(POT[1]), POT_HOLE, 0.0)
t.pocket("PotShaftHole", sk, None, symmetric=True)
db = GD - BUTTON_TOP_Z - CAP[2]               # wall step depth (cap flange front face, 2.0)
sk = face_sketch(t, "ButtonHoleSketch", 0.0)
for bx, by in BUTTONS:
    teardrop(sk, bx + PCB_TX, su(by), CAP_HOLE[0], 0.0)
t.pocket("ButtonHoles", sk, None, symmetric=True)
sk = face_sketch(t, "ButtonCboreSketch", WALL + 0.01)
for bx, by in BUTTONS:
    teardrop(sk, bx + PCB_TX, su(by), CAP_HOLE[1], WALL + 0.01)
t.pocket("ButtonCounterbores", sk, WALL + 0.01 - db)
# chamfers (edges picked by geometry)
e_ = 0.01
near = lambda a, b: abs(a - b) < e_
both = lambda f: (lambda p, q: f(p) and f(q))
on_face = lambda p: near(p.y, face_y(p.z))
outer_xy = lambda p: near(p.x, x0) or near(p.x, x1) or near(p.y, y1) or on_face(p)
corner = lambda p: (near(p.x, x0) or near(p.x, x1)) and (near(p.y, y1) or on_face(p))
t.chamfer("TopEdgeChamfer", CHAMFER, lambda p, q: (both(lambda v: near(v.z, Z_TOP))(p, q) and (
    (near(p.x, q.x) and near(p.x, x0) or near(p.x, q.x) and near(p.x, x1)) or (near(p.y, q.y) and near(p.y, y1))
    )) or (both(corner)(p, q) and not near(p.z, q.z)))
# front top edge (120 deg): asymmetric, 0.5 on the top, 1.5 down the slope -> the chamfer face stays
# ~46 deg from the bed when printed top face down (a symmetric one would be 30 deg: supports)
f = t.chamfer("FrontTopChamfer", FRONT_TOP_CHAMFER[0], both(lambda v: near(v.z, Z_TOP) and on_face(v)))
f.ChamferType = "Two distances"
f.Size2 = FRONT_TOP_CHAMFER[1]
t.chamfer("CubeOpeningChamfer", OPEN_CHAMFER, both(lambda v: near(v.z, Z_TOP) and CUBE_OPEN[0] - e_ <= v.x <= CUBE_OPEN[1] + e_
                                                   and CUBE_OPEN[0] - e_ <= v.y <= CUBE_OPEN[1] + e_))
# stops behind the board top back corner (the board leans back: that corner is its rearmost point)
pc = F(0, PCB_S + PCB_Y[1], GD)               # board top back corner (y, z)
zs = pc.z - PCB_STOP[2]
sk = t.sketch("PcbStopSketch", V(0, 0, zs), Z, X)
for xa_ in (PCB_X[0] + PCB_TX + 0.2, PCB_X[1] + PCB_TX - 0.2 - PCB_STOP[0]):
    rect(sk, xa_, xa_ + PCB_STOP[0], pc.y + PCB_STOP[3], pc.y + PCB_STOP[3] + PCB_STOP[1], "xy", zs)
t.pad("PcbStops", sk, zr - zs + 0.01)
sk = t.sketch("JoinPilotSketch", V(0, 0, zf - 0.01), Z, X)
for x, y in JOINS:
    sk.hexagon(V(x, y, zf - 0.01), PILOT, X)
t.pocket("JoinPilots", sk, JOIN_PILOT_DEPTH + 0.01, along_normal=True, expr="Params.JOIN_PILOT")

# ================= part6b: bottom + back + sides =================
b = Body(doc, "BaseBox")
sk = yz(b.sketch("FloorSketch", V(x0, 0, 0), X, Y), x0, [(face_y(Z_BOT), Z_BOT), (y1, Z_BOT), (y1, zf), (face_y(zf), zf)])
b.pad("Floor", sk, SIZE)
zw = zf - 0.01
side = [(inner_y(zw), zw), (y1 - WALL + 0.01, zw), (y1 - WALL + 0.01, zr), (inner_y(zr), zr)]
b.pad("LeftWall", yz(b.sketch("LeftWallSketch", V(x0, 0, 0), X, Y), x0, side), WALL)
b.pad("RightWall", yz(b.sketch("RightWallSketch", V(x1 - WALL, 0, 0), X, Y), x1 - WALL, side), WALL)
sk = rect(b.sketch("BackWallSketch", V(0, 0, zw), Z, X), x0, x1, y1 - WALL, y1, "xy", zw)
b.pad("BackWall", sk, zr - zw)
# PCB grooves: sloped slots in the side walls (the board slides down the slope) + floor groove
d0, d1 = GD - 1.51 - PCB_GROOVE[1], GD + PCB_GROOVE[1]
sb = PCB_BOTTOM_S - 0.3
band = lambda xk, s0, s1: [F(xk, s0, d0), F(xk, s1, d0), F(xk, s1, d1), F(xk, s0, d1)]
def clip_z(pts, z0, z1):                      # clip a polygon (world points) to z0 <= z <= z1
    for keep in (lambda p: p.z >= z0, lambda p: p.z <= z1):
        k = z0 if keep(V(0, 0, z0 + 1)) and not keep(V(0, 0, z0 - 1)) else z1
        out = []
        for i, p in enumerate(pts):
            q = pts[i - 1]
            if keep(p) != keep(q):
                t_ = (k - q.z) / (p.z - q.z)
                out.append(q + (p - q) * t_)
            if keep(p):
                out.append(p)
        pts = out
    return pts
for side, end, wall_in, sgn in (("Left", PCB_X[0] + PCB_TX - PCB_END_CLEAR, x0 + WALL, -1),
                                ("Right", PCB_X[1] + PCB_TX + PCB_END_CLEAR, x1 - WALL, 1)):
    if abs(end - wall_in) > 0.01:            # board end away from the wall: block on the wall for the groove
        xa_, xb_ = sorted((wall_in - sgn * 0.01, end))
        # front face along the slope, back face vertical (a sloped back face would overhang 30 deg)
        A, B = F(xa_, sb, d0 - GROOVE_BLOCK), F(xa_, 80.0, d0 - GROOVE_BLOCK)
        yb_ = max(p.y for p in clip_z([F(xa_, sb, d1 + GROOVE_BLOCK), F(xa_, 80.0, d1 + GROOVE_BLOCK),
                                       F(xa_, 80.0, d1), F(xa_, sb, d1)], zf, zr))
        pts = clip_z([V(xa_, A.y, zf - 0.01), A, B, V(xa_, yb_, B.z), V(xa_, yb_, zf - 0.01)], zf - 0.01, zr)
        sk = b.sketch(f"{side}GrooveBlockSketch", V(xa_, 0, 0), X, Y).poly(pts)
        b.pad(f"{side}GrooveBlock", sk, xb_ - xa_)
    xg = end + sgn * PCB_GROOVE[0] if sgn < 0 else end
    sk = b.sketch(f"{side}PcbGrooveSketch", V(xg, 0, 0), X, Y).poly(band(xg, sb, 80.0))
    b.pocket(f"{side}PcbGroove", sk, PCB_GROOVE[0] + 0.01, along_normal=True)
xg = PCB_X[0] + PCB_TX - PCB_END_CLEAR - PCB_GROOVE[0]     # floor groove: the board length + the side grooves
sk = b.sketch("FloorGrooveSketch", V(xg, 0, 0), X, Y).poly(band(xg, sb, sb + FLOOR_GROOVE))
b.pocket("FloorGroove", sk, PCB_X[1] - PCB_X[0] + 2 * (PCB_END_CLEAR + PCB_GROOVE[0]), along_normal=True)
# hollow columns under the cube posts (cube screwed from below through the cap)
sk = b.sketch("CubeColumnSketch", V(0, 0, zf - 0.01), Z, X)
for px, py in CUBE_POSTS:
    rect(sk, px - COL / 2, px + COL / 2, py - COL / 2, py + COL / 2, "xy", zf - 0.01)
b.pad("CubeColumns", sk, -zf + 0.01)
sk = b.sketch("ColumnBoreSketch", V(0, 0, Z_BOT - 0.01), Z, X)
for px, py in CUBE_POSTS:
    sk.hexagon(V(px, py, Z_BOT - 0.01), COL_BORE, X)
zb = -COL_CAP - COL_ROOF                      # bore top, then the 45 deg roof up to the cap
b.pocket("ColumnBores", sk, zb - Z_BOT + 0.01, along_normal=True)
for i, (px, py) in enumerate(CUBE_POSTS):
    hx, hy = COL_BORE / 3 ** 0.5 + 0.01, COL_BORE / 2 + 0.01    # hex: corners along x, flats along y
    sk = b.sketch(f"ColumnRoofSketch{i + 1}", V(px - hx, 0, 0), X, Y).poly(
        [V(px - hx, py - hy, zb - 0.01), V(px - hx, py + hy, zb - 0.01), V(px - hx, py, zb + hy)])
    b.pocket(f"ColumnRoof{i + 1}", sk, 2 * hx, along_normal=True)
sk = b.sketch("ColumnClearSketch", V(0, 0, zb), Z, X)
for px, py in CUBE_POSTS:
    sk.hexagon(V(px, py, zb), CLEAR, X)
b.pocket("ColumnScrewHoles", sk, -zb + 0.02, along_normal=True)
# assembly screws from below into the top piece (counterbored, flat heads)
sk = b.sketch("JoinScrewSketch", V(0, 0, Z_BOT), -Z, X)
for x, y in JOINS:
    sk.circle(V(x, y, Z_BOT), 1.0)
b.hole("JoinScrews", sk, CLEAR, cbore_diameter=CBORE[0], cbore_depth=CBORE[1])

b.chamfer("BoxEdgeChamfer", CHAMFER, lambda p, q: (both(lambda v: near(v.z, Z_BOT))(p, q) and (
    (near(p.x, q.x) and (near(p.x, x0) or near(p.x, x1))) or (near(p.y, q.y) and near(p.y, y1)) or (on_face(p) and on_face(q))))
    or (both(corner)(p, q) and not near(p.z, q.z)))

# ================= part6c: button cap (at the first button; the others are copies along x) =================
cap = Body(doc, "ButtonCap")
bu, bs = BUTTONS[0][0] + PCB_TX, su(BUTTONS[0][1])
da = GD - BUTTON_TOP_Z                        # actuator top (d = 2.8)
sk = face_sketch(cap, "FlangeSketch", da, -1).circle(F(bu, bs, da), CAP[1] / 2)
cap.pad("Flange", sk, CAP[2])
sk = face_sketch(cap, "StemSketch", da - CAP[2] + 0.01, -1).circle(F(bu, bs, da - CAP[2] + 0.01), CAP[0] / 2)
cap.pad("Stem", sk, da - CAP[2] + CAP[3] + 0.01)

# ================= part6d: pot knob =================
knob = Body(doc, "PotKnob")
pu, ps = POT[0] + PCB_TX, su(POT[1])
sk = face_sketch(knob, "KnobHeadSketch", -KNOB[5], -1).circle(F(pu, ps, -KNOB[5]), KNOB[0] / 2)
knob.pad("KnobHead", sk, KNOB[1])
sk = face_sketch(knob, "KnobStemSketch", -KNOB[5] - 0.01).circle(F(pu, ps, -KNOB[5] - 0.01), KNOB[2] / 2)
knob.pad("KnobStem", sk, KNOB[4] + KNOB[5] + 0.01)
sk = face_sketch(knob, "KnobBoreSketch", KNOB[4]).hexagon(F(pu, ps, KNOB[4]), KNOB[3], ES)
knob.pocket("KnobBore", sk, KNOB[4] + 0.01)

json.dump({"face_tilt": FACE_TILT, "face_origin": list(F(0, 0, 0)), "face_normal": list(NN), "face_up": list(ES),
           "pcb_rot_x": 90.0 - FACE_TILT, "pcb_t": list(F(PCB_TX, PCB_S, GD)), "screen_skin": SCREEN_SKIN,
           "screen_aa": [list(F(gu + i * SCREEN_AA[0] / 2, gs + j * SCREEN_AA[1] / 2, SCREEN_SKIN / 2)) for i in (-1, 1) for j in (-1, 1)], "joins": JOINS,
           "groove_probe": [list(F(PCB_X[0] + PCB_TX - PCB_END_CLEAR - 0.5, PCB_BOTTOM_S + 15, GD - 0.75)),
                            list(F(PCB_X[0] + PCB_TX - PCB_END_CLEAR - PCB_GROOVE[0] - 0.5, PCB_BOTTOM_S + 15, GD - 0.75)),
                            list(F(PCB_X[1] + PCB_TX + PCB_END_CLEAR + 0.5, PCB_BOTTOM_S + 15, GD - 0.75)),
                            list(F(PCB_X[1] + PCB_TX + PCB_END_CLEAR + PCB_GROOVE[0] + 0.5, PCB_BOTTOM_S + 15, GD - 0.75))],
           "pcb_x": [PCB_X[0] + PCB_TX, PCB_X[1] + PCB_TX],
           "pcb_top_back": [list(F(PCB_X[i] + PCB_TX + (2.2 if i == 0 else -2.2), PCB_S + PCB_Y[1], GD)) for i in (0, 1)],
           "pcb_stop_clear": PCB_STOP[3],
           "cap_step": 20.0, "cap_proud": CAP[3], "knob_proud": KNOB[1] + KNOB[5]},
          open(os.path.join(OUT_DIR, "part6_base.json"), "w"), indent=1)
doc.recompute()
print("sketches not fully constrained / failing:", check_sketches(doc) or "none")
doc.saveAs(os.path.join(OUT_DIR, "part6_base.FCStd"))
import MeshPart
import Part
import frozen                                  # printed parts (frozen.json) are not rewritten
for name, body in (("part6a_base_top", t), ("part6b_base_box", b), ("part6c_button_cap", cap), ("part6d_pot_knob", knob)):
    s = body.shape.copy()
    bb = s.BoundBox
    print(f"{name}: {bb.XLength:.1f} x {bb.YLength:.1f} x {bb.ZLength:.1f}, valid {s.isValid()}, solids {len(s.Solids)}, "
          f"volume {s.Volume / 1000:.0f} cm3")
    if frozen.is_frozen(name):                 # printed: its files are never rewritten
        old = Part.read(os.path.join(OUT_DIR, name + ".step"))
        same = abs(old.Volume - s.Volume) < 1.0 and abs(old.common(s).Volume - s.Volume) < 1.0
        print(f"  {name} PRINTED (frozen.json): files kept" + ("" if same else " - WARNING: the script now differs from the printed part!"))
        continue
    s.exportStep(os.path.join(OUT_DIR, name + ".step"))
    MeshPart.meshFromShape(Shape=s, LinearDeflection=0.02, AngularDeflection=0.2).write(os.path.join(OUT_DIR, name + ".stl"))
App.closeDocument(doc.Name)
