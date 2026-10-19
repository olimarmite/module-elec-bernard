# Part 4 V2 - Cube body, flat plates (every piece prints lying flat, no supports)
# V1 print feedback -> V2:
#   - the user's M3 screws have a flat-under-head 2 mm head (same width as the V1 countersinks):
#     COUNTERBORES Ø6.8 x 2.3 everywhere a head must sit flush (no countersinks any more)
#   - front / back plates screwed into the corner posts at mid height and bottom only (z 12, 70)
#   - NO separate top frame (2026-10-04): the white LED tray (part1_base_v2, 5 mm floor) sits right
#     on the plates and posts (z 138) and IS the frame: 4 M3 x 8 go up through the post top blocks
#     into its floor, the servo mount is screwed under its floor, it holds the servo down.
#   - leaf servo turned 90 deg: shaft along x, the leaf swings front / back. The V1 servo mount
#     (well liked: 2 diamond pins + 2 screws from below) is kept, turned 90 deg about (80, 80),
#     with counterbores instead of countersinks.
#   - 5 x 3 mm magnets (the user's): hex pockets 5.1 across flats in every plate.
#   part4a_front_v2 : face plate - eyes (MAX7219 in flexible windows), cheeks, SD slot + shelf,
#                     touch board standoffs, touch wire groove (as V1)
#   part4b_back_v2  : back plate, large opening (speaker later)
#   part4c_left_v2 / part4d_right_v2 : side plates with the corner posts
#   part4g_rib_v2   : servo mount
# Builds part4_body_v2.FCStd (Spreadsheet "Params" + one PartDesign Body per piece) and exports
# each piece's STEP / STL, in the cube frame (x left->right, y front->back, z up).
# Run: freecadcmd part4_body_v2.py
import os
import sys
import math
import FreeCAD as App
import Part

OUT_DIR = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.getcwd()
sys.path.insert(0, OUT_DIR)
from pdlib import V, new_doc, params_sheet, Body, check_sketches
import frozen                   # printed pieces: their STEP / STL are never rewritten

# ---------------- parameters (mm), world coordinates - keep in sync with part1/part5 ----------------
SIZE = 160.0
T = 3.0                 # plate thickness
WALL_H = 138.0          # plates / posts height: the white LED tray (5 mm floor) sits right on them
                        #   (no separate top frame any more: the tray floor is the frame)
POST = 10.0             # corner posts (on the side plates), 10 x 10
WIN_Z = (18.0, 112.0)   # side / back openings
WIN_INSET = 15.0

MAG_D = 5.0             # 5 x 3 mm disc magnet (the user's), pressed in from the inside, no glue: hex
                        #   pocket 5.0 across flats (user's choice; Orca X-Y hole compensation ON), the
                        #   flats hold the magnet, the corners relieve the plastic
MAG_DEPTH = 3.4
# the panels are 2.4 mm thin: their magnet sticks out 1.2 mm from the panel into a recess of the plate
# outer face; the body magnet sits behind it (0.6 mm skin). The recess is a vertical SLIDE (user): the
# panel is put on MAG_SLIDE higher (its bottom clears the base, its lip clears the diffuser), its magnets
# in the top of the slides, then slides down and snaps onto the body magnets at the bottom of the slides
MAG_RECESS = (5.4, 1.4)         # recess width, depth
MAG_SLIDE = 3.0                 # slide length above the magnet position
MAG_SKIN = MAG_RECESS[1] + 0.6  # body magnet pocket starts 0.6 behind the recess bottom
BOSS_D = 10.0           # boss around each pocket on the inner face
BOSS_T = MAG_SKIN + MAG_DEPTH - 3.0     # plate 3 + boss = skin + pocket
MAG_SPOTS = [(u, z) for u in (30.0, 130.0) for z in (10.0, 122.0)] + [(50.0, 131.0), (110.0, 131.0)]

SCREW_CLEAR = 3.4       # M3 clearance
CBORE_D = 6.8           # counterbore for the user's M3 heads (Ø ~6.4, 2 mm flat under the head)
CBORE_DEPTH = 2.3
# all screw heads: PartDesign Hole of type Counterbore (user's choice 2026-10-04)
SCREW_PILOT = 2.5       # M3 self-tapping into plastic (hex vertical / diamond horizontal in print)
PLATE_SCREW_Z = (12.0, 70.0)        # front / back plates -> posts: mid height + bottom only
PLATE_PILOT_DEPTH = POST + 0.02     # through the post: any screw length fits
# corner posts cut into blocks where screws are (the user's request): bottom (base screw + z 12 plate
# screw), middle (z 70 plate screw) and a top block under the tray: its screw goes UP through the
# top block into the tray floor (the tray comes off from inside, the diffuser stays on). The screw
# is offset along y so a screwdriver reaches it straight from below, past the blocks.
POST_BLOCKS_Z = [(0.0, 20.0), (62.0, 78.0)]
TOP_BLOCK_T = 5.0       # M3 x 8 up through 5 mm of block + 3 mm into the 5 mm tray floor
TOP_BLOCK_Y = 21.0      # top block reach from the front / back outer face (post: 13)
FRAME_SCREW = (6.5, 17.0)   # from the side / front-back outer faces: head (Ø6.4) clear of the plates
BOTTOM_PILOT_DEPTH = 8.0    # base screws: M3, at most 8 mm into the post (the z 12 plate screw)

# face (front plate), positions on the front face: u from the left, z from the bottom
EYE_U = (45.6, 114.4)
EYE_Z = 96.0
EYE_WIN = 32.4          # window for the 32 mm matrix (face flush with the plate front)
BEAM_W = 1.2            # flexible beam = window edge, freed by a slit behind it
SLIT_W = 1.0
BEAM_LEN = 24.0         # free length of each beam (slit length)
BEAM_BACK = 5.0         # beam extends behind the plate (grip depth 3 + 5 mm)
BUMP_IN = 0.35          # grip bump: opening 31.7 at the bumps -> 0.15 mm flex per side
BUMP_LEN = 6.0

CHEEK_U = (38.0, 122.0)
CHEEK_Z = 56.0
CHEEK_SEG = (16.7, 12.0)    # 1-LED segment cut from the SK9822 strip (length along x, width)
CHEEK_WIN = (17.5, 10.0)    # window: the segment rests on its long edges, LED + parts + end pads free
CHEEK_PCB_T = 0.6           # strip PCB + its adhesive tape
HOOK_W, HOOK_T, HOOK_H = 6.0, 1.2, 3.5   # 2 flexible clips on the long edges
HOOK_LIP = 0.5              # clip lip over the PCB back, with a 45 deg lead-in

MOUTH_U = 80.0
MOUTH_Z = 52.0          # (50 -> 52: room for the vertical radar under the SD card shelf, user)
MOUTH_L = 32.0          # SD card slot
MOUTH_W = 3.0
# SD card board (KiCad Bernard_Bonus_SDcard, 35.5 x 33.75, all parts on top, GND pour under it) lying
# on a shelf behind the mouth, socket mouth 0.3 mm behind the plate. KiCad coordinates are mapped
# with the board turned 180 deg: cube x = SD_KX - kx, cube y = ky - SD_KY (mouth ky 43.575 -> y 3.3)
SD_KX, SD_KY = 199.59, 40.275
SD_BOARD = (101.5, 137.0, 47.0, 80.75)  # KiCad board outline (kx0, kx1, ky0, ky1)
SD_BOARD_T = 1.51                       # board thickness (KiCad STEP)
SD_CARD_ABOVE = 1.6     # card centre above the board top in the push-push socket (to confirm)
SD_HOLES = [(103.4, 50.0), (135.4, 50.0), (103.4, 78.0), (135.4, 78.0)]   # to drill by hand, Ø2.2
                        #   (KiCad coordinates: free corners, >= 4 mm from any track; M2 x 6)
SD_PEGS = [(107.51, 49.03), (131.71, 49.03)]   # socket locating pegs under the board (Ø1.8)
SD_SHELF_T = 2.0
SD_RAIL = (6.0, 5.0)    # 2 rails under the shelf along y, under the screw holes: width (x), height (z)
SD_PILOT = 1.6          # M2 self-tapping, diamond (horizontal in print), depth below
SD_PILOT_DEPTH = 6.0
SD_PEG_CLEAR = 2.6      # diamond clearance for the socket pegs through the shelf

# 24 GHz radar HLK-LD2450 (44 x 15 x 1.3 board, antennas on the front face, parts + connector on the
# back) VERTICAL as in its datasheet (wall mounting, fig. 6: long side vertical, "Up" = module +x, the
# chip offset toward the viewer's right), centred under the SD card shelf (its top screw head 0.3 under it):
# its antenna face rests on the plate inner face around a window; the front panel + its block in
# front of it is the radome (~ half a wavelength in PLA at 24 GHz).
# Module frame (its STEP): x -12.4 .. 31.6, y -2.65 .. 12.35, antenna face z = 0, holes Ø2.2.
# Module -> world: x = RADAR_C[0] + (y - RADAR_LOCAL_C[1]), z = RADAR_C[1] - (x - RADAR_LOCAL_C[0]): its JST
# connector (module x 24.4 .. 30.4, plug from the x+ edge) is at the BOTTOM (user 2026-10-13: at the top the plug
# had 2.6 mm under the SD shelf); the cable goes straight down into the base. Turned 180 deg: the radar's X
# (lateral) reading changes sign in the firmware. The 2 holes are point-symmetric: same pilots as before.
RADAR_C = (80.0, 23.5)          # board centre (x, z) on the front face (board x 72.5..87.5, z 1.5..45.5)
RADAR_LOCAL_C = (9.6, 4.849)    # board centre in the module frame
RADAR_WIN = (-9.8, 29.2, -2.0, 11.7)    # window in the module frame (clears the front parts at
                                        #   x 6.2 .. 11.9, y -1.64 .. 10.1; rim around the M2 holes)
RADAR_HOLES = [(-11.62, 11.57), (30.82, -1.87)]   # M2 mounting holes, module frame
RADAR_PILOT = 1.6       # M2 self-tapping, hex through the plate (M2 x 4: tip inside the plate)

# touch wire: continues the groove of the LED tray front wall, then enters the body
TOUCH_X = 80.0
TOUCH_W = 1.0
TOUCH_D = 0.8
TOUCH_IN_Z = 126.0      # hole through the front plate, under the LED tray
TOUCH_HOLE = 2.0        # hex, across flats
# touch PCB (kicad_capacitive_touch, 17 x 18.7) on 4 standoffs right at the wire entry:
# its ELECTRODE pin sits at the entry height, the wire is soldered on the pin's back pad
TOUCH_PCB_HOLES = [(73.55, 118.7), (86.45, 118.7), (86.55, 133.6), (73.65, 133.5)]   # (x, z)
TOUCH_STANDOFF_H = 4.0
TOUCH_STANDOFF_D = 6.0
TOUCH_PCB_PILOT = 2.1   # M2.5 self-tapping (hex, across flats)

# servo mount: the V1 mount, modelled as in V1 (servo shaft along +y) then turned +90 deg about the
# vertical axis through (80, 80): shaft along -x, leaf swinging front / back. Printed lying on its
# servo face (the profile flat on the bed: no overhang).
RIB_Y = (68.5, 80.2)    # front face (servo tabs screwed on it) .. back face (x 79.8: the leaf link passes behind it): the servo sits 2.4 mm further from the
                        # leaf than in V1 so the real SG90 spline (tip 29.0 above its bottom) ends in part8a_crank
RIB_MID = 75.9          # pins and screws plane (fixed by the printed LED tray: MOUNT_SCREWS / MOUNT_PINS x 84.1)
RIB_Z0 = WALL_H - 16.0  # bottom (3.6 mm of material under the servo notch)
RIB_HALF_W = 30.0       # mount body from SERVO_X - 30 to SERVO_X + 30
RIB_PIN_DX = 26.5       # 2 locating pins at SERVO_X +- 26.5, into square holes of the bar
RIB_PIN_L = 2.0         # into blind square holes of the tray floor (2.1 deep + 45 deg roof)
RIB_PIN_DIAG = 3.15     # diamond pins (horizontal in print), corners across: 4 corners press
RIB_PIN_HOLE = 3.0      #   0.075 mm into the flats of a 3.0 mm square hole (vertical in print)
# 2 x M3 x 8 countersunk screwed FROM BELOW through 2 thin side platforms, up into the 3 mm bar:
# the servo comes out from inside the body, the LED tray stays on
RIB_PLAT_L = 16.0       # platforms beyond the mount body (x)
RIB_GUSSET_L = 6.0      # full-width gusset under the platform root (like the SD shelf) ...
RIB_GUSSET_ANGLE = 30.0 #   ... sloped 30 deg from horizontal
RIB_SCREW_DX = 41.0     # screws at SERVO_X +- 41: beyond the gussets, free access from below
RIB_SCREW_L = 8.0
RIB_BITE = 3.0          # M3 x 8 thread length in the tray floor (5 mm)
RIB_CLEAR = 3.4         # clearance through the platform: diamond (horizontal in print)
RIB_CBORE = 6.8         # counterbore under the platform: diamond (horizontal in print), depth CBORE_DEPTH
SHAFT_X = 80.0
SERVO_L, SERVO_W = 22.8, 12.2
SHAFT_Z = WALL_H - SERVO_W / 2   # servo top against the tray floor underside: the tray holds it down
SERVO_SHAFT_FROM_END = 5.9
SERVO_CLEAR = 0.4
SERVO_SCREW_PITCH = 27.8
SERVO_PILOT_D = 1.8     # servo tab screws (kit M2), diamond across flats: horizontal in print

# ----------------------------------------------------------------------------------------------------

S = SIZE
TOP = WALL_H
X, Y, Z = V(1, 0, 0), V(0, 1, 0), V(0, 0, 1)
post_xy = [(POST / 2, T + POST / 2), (S - POST / 2, T + POST / 2),
           (POST / 2, S - T - POST / 2), (S - POST / 2, S - T - POST / 2)]

doc = new_doc("part4_body_v2")
params_sheet(doc, [
    ("PLATE_T", T, "plate thickness"),
    ("WALL_H", WALL_H, "plate / post height: the LED tray sits on top"),
    ("POST", POST, "corner posts 10 x 10"),
    ("MAG_D", MAG_D, "5x3 magnet hex pocket across flats: no glue (hole compensation on)"),
    ("MAG_DEPTH", MAG_DEPTH, "magnet pocket depth"),
    ("MAG_SKIN", MAG_SKIN, "body magnet pocket start from the outer face (recess 1.4 + skin 0.6)"),
    ("MAG_POCKET", "=MAG_DEPTH + 0.01", "pocket length"),
    ("BOSS_PAD", "=MAG_SKIN + MAG_DEPTH - PLATE_T + 0.01", "boss height behind each magnet"),
    ("SCREW_CLEAR", SCREW_CLEAR, "M3 clearance"),
    ("SCREW_PILOT", SCREW_PILOT, "M3 self-tapping pilot (diamond)"),
    ("EYE_WIN", EYE_WIN, "eye window for the 32 mm matrix"),
    ("BEAM_BACK_PAD", BEAM_BACK + 0.01, "flexible beam depth behind the plate"),
    ("BUMP_PAD", T + BEAM_BACK - 1.5 - 0.6, "grip bump length"),
    ("HOOK_PAD", HOOK_H + 0.01, "cheek clip height"),
    ("HOOK_W", HOOK_W, "cheek clip width"),
    ("SD_SHELF_T", SD_SHELF_T, "SD board shelf thickness"),
    ("SD_PILOT_DEPTH", SD_PILOT_DEPTH + 0.01, "SD board M2 pilots"),
    ("STANDOFF_PAD", TOUCH_STANDOFF_H + 0.01, "touch board standoffs"),
    ("STANDOFF_PILOT", TOUCH_STANDOFF_H + 1, "touch board M2.5 pilots"),
    ("TOUCH_GROOVE", WALL_H - (TOUCH_IN_Z - 1) + 0.01, "touch wire V-groove length"),
    ("TOP_BLOCK_T", TOP_BLOCK_T, "post top block under the tray (tray screw from below)"),
    ("CBORE_D", CBORE_D, "counterbore diameter (M3 flat-under-head screws)"),
    ("CBORE_DEPTH", CBORE_DEPTH, "counterbore depth (2 mm heads)"),
    ("BOTTOM_PILOT", BOTTOM_PILOT_DEPTH + 0.01, "post bottom pilot depth (stops below the z 12 plate screw)"),
    ("PLATE_PILOT", PLATE_PILOT_DEPTH, "front/back plate screw pilot, through the post (any screw length)"),
    ("RIB_T", RIB_Y[1] - RIB_Y[0], "servo mount thickness"),
    ("RIB_PIN_L", RIB_PIN_L, "servo mount pin height"),
    ("RIB_PLAT_T", RIB_SCREW_L + CBORE_DEPTH - RIB_BITE, "servo mount platform thickness"),
])

def box_rect(sk, a0, a1, b0, b1, fixed, plane):
    """Rectangle in an axis plane: plane 'xz' (y = fixed), 'xy' (z = fixed), 'yz' (x = fixed)."""
    if plane == "xz":
        pts = [V(a0, fixed, b0), V(a1, fixed, b0), V(a1, fixed, b1), V(a0, fixed, b1)]
    elif plane == "xy":
        pts = [V(a0, b0, fixed), V(a1, b0, fixed), V(a1, b1, fixed), V(a0, b1, fixed)]
    else:
        pts = [V(fixed, a0, b0), V(fixed, a1, b0), V(fixed, a1, b1), V(fixed, a0, b1)]
    return sk.poly(pts)

def magnets(b, pos, n, xdir, mag_d=MAG_D):
    """6 bosses on the inner face + 6 hex magnet pockets from inside (0.6 mm outer skin)."""
    o = pos(0, 0)
    sk = b.sketch("MagnetBossSketch", o + n * (T - 0.01), n, xdir)
    for u, z in MAG_SPOTS:
        sk.circle(pos(u, z) + n * (T - 0.01), BOSS_D / 2)
    b.pad("MagnetBosses", sk, BOSS_T + 0.01, expr="Params.BOSS_PAD")
    sk = b.sketch("MagnetPocketSketch", o + n * MAG_SKIN, n, xdir)
    for u, z in MAG_SPOTS:
        sk.hexagon(pos(u, z) + n * MAG_SKIN, mag_d, Z)
    b.pocket("MagnetPockets", sk, MAG_DEPTH + 0.01, along_normal=True, expr="Params.MAG_POCKET")
    sk = b.sketch("PanelMagnetSlideSketch", o, -n, xdir)        # on the outer face, normal outward
    for u, z in MAG_SPOTS:
        sk.stadium(pos(u, z + MAG_SLIDE / 2), MAG_RECESS[0] + MAG_SLIDE, MAG_RECESS[0], Z)
    b.pocket("PanelMagnetSlides", sk, MAG_RECESS[1] + 0.01)

def end_plate(name, back):
    """Front / back plate: plate, (back window), magnets, counterbored screws into the posts."""
    b = Body(doc, name)
    y0 = S - T if back else 0.0
    n = -Y if back else Y
    pos = (lambda u, z: V(S - u, S, z)) if back else (lambda u, z: V(u, 0, z))
    sk = box_rect(b.sketch("PlateSketch", V(0, y0, 0), Y, X), 0, S, 0, WALL_H, y0, "xz")
    b.pad("Plate", sk, T, expr="Params.PLATE_T")
    if back:
        sk = box_rect(b.sketch("SpeakerWindowSketch", V(0, y0, 0), Y, X),
                      WIN_INSET, S - WIN_INSET, WIN_Z[0], WIN_Z[1], y0, "xz")
        b.pocket("SpeakerWindow", sk, None, symmetric=True)
    magnets(b, pos, n, X)
    # screws: PartDesign Hole, counterbore Ø6.8 x 2.3 from the outer face (the user's flat heads)
    yo = S if back else 0.0
    sk = b.sketch("PlateScrewSketch", V(0, yo, 0), -n, X)
    for x in (POST / 2, S - POST / 2):
        for z in PLATE_SCREW_Z:
            sk.circle(V(x, yo, z), 1.0)
    b.hole("PlateScrews", sk, SCREW_CLEAR, cbore_diameter=CBORE_D, cbore_depth=CBORE_DEPTH)
    return b

def front_face(b):
    """Face features on the front plate body."""
    h, L2, b2 = EYE_WIN / 2, BEAM_LEN / 2, BUMP_LEN / 2

    def eye_rects(sk, c0, c1, a0, a1, yp):
        """4 rectangles around each eye, at distance c0..c1 from the window centre, a0..a1 along the edge."""
        for eu in EYE_U:
            for sg in (-1, 1):
                lo, hi = sorted((sg * c0, sg * c1))
                box_rect(sk, eu + lo, eu + hi, EYE_Z + a0, EYE_Z + a1, yp, "xz")      # left / right edge
                box_rect(sk, eu + a0, eu + a1, EYE_Z + lo, EYE_Z + hi, yp, "xz")      # top / bottom edge

    # eyes: windows + slits that free the flexible beams
    sk = b.sketch("EyeWindowSketch", V(0, 0, 0), Y, X)
    for eu in EYE_U:
        box_rect(sk, eu - h, eu + h, EYE_Z - h, EYE_Z + h, 0, "xz")
    b.pocket("EyeWindows", sk, None, symmetric=True)
    sk = b.sketch("BeamSlitSketch", V(0, 0, 0), Y, X)
    eye_rects(sk, h + BEAM_W, h + BEAM_W + SLIT_W, -L2, L2, 0)
    b.pocket("BeamSlits", sk, None, symmetric=True)
    # cheek windows
    wl, ww = CHEEK_WIN
    sk = b.sketch("CheekWindowSketch", V(0, 0, 0), Y, X)
    for cu in CHEEK_U:
        box_rect(sk, cu - wl / 2, cu + wl / 2, CHEEK_Z - ww / 2, CHEEK_Z + ww / 2, 0, "xz")
    b.pocket("CheekWindows", sk, None, symmetric=True)
    # touch wire: 45 deg V-groove on the outer face (prints on the bed) + hex hole into the body
    z0 = TOUCH_IN_Z - 1
    sk = b.sketch("TouchGrooveSketch", V(0, 0, z0), Z, X).poly(
        [V(TOUCH_X - TOUCH_D, -0.01, z0), V(TOUCH_X + TOUCH_D, -0.01, z0), V(TOUCH_X, TOUCH_D, z0)])
    b.pocket("TouchGroove", sk, WALL_H - z0 + 0.01, along_normal=True, expr="Params.TOUCH_GROOVE")
    sk = b.sketch("TouchHoleSketch", V(0, -1, 0), Y, X).hexagon(V(TOUCH_X, -1, TOUCH_IN_Z), TOUCH_HOLE, Z)
    b.pocket("TouchWireHole", sk, T + 2, along_normal=True)

    # flexible beams behind the plate, grip bumps inside the windows
    sk = b.sketch("BeamBackSketch", V(0, T - 0.01, 0), Y, X)
    eye_rects(sk, h, h + BEAM_W, -L2, L2, T - 0.01)
    b.pad("BeamBacks", sk, BEAM_BACK + 0.01, expr="Params.BEAM_BACK_PAD")
    sk = b.sketch("GripBumpSketch", V(0, 0.6, 0), Y, X)
    eye_rects(sk, h - BUMP_IN, h + 0.01, -b2, b2, 0.6)
    b.pad("GripBumps", sk, T + BEAM_BACK - 1.5 - 0.6, expr="Params.BUMP_PAD")

    # cheeks: 2 clips per segment, each with a 45 deg lead-in lip
    sk = b.sketch("CheekClipSketch", V(0, T - 0.01, 0), Y, X)
    for cu in CHEEK_U:
        for sg in (-1, 1):
            z_edge = CHEEK_Z + sg * (CHEEK_SEG[1] / 2 + 0.2)
            zc0, zc1 = sorted((z_edge, z_edge + sg * HOOK_T))
            box_rect(sk, cu - HOOK_W / 2, cu + HOOK_W / 2, zc0, zc1, T - 0.01, "xz")
    b.pad("CheekClips", sk, HOOK_H + 0.01, expr="Params.HOOK_PAD")
    for i, cu in enumerate(CHEEK_U):
        xs = cu - HOOK_W / 2
        sk = b.sketch(f"CheekLipSketch{i + 1}", V(xs, 0, 0), X, Y)
        yl = T + CHEEK_PCB_T
        for sg in (-1, 1):
            z_edge = CHEEK_Z + sg * (CHEEK_SEG[1] / 2 + 0.2)
            sk.poly([V(xs, yl, z_edge), V(xs, yl, z_edge - sg * HOOK_LIP),
                     V(xs, yl + HOOK_LIP, z_edge - sg * HOOK_LIP), V(xs, yl + 2 * HOOK_LIP, z_edge)])
        b.pad(f"CheekLips{i + 1}", sk, HOOK_W, expr="Params.HOOK_W")

    # mouth: SD board shelf (+ 2 rails under it, under the screw holes), M2 pilots, socket peg holes
    zt = MOUTH_Z - SD_CARD_ABOVE - SD_BOARD_T                  # shelf top = board underside
    cx = lambda kx: SD_KX - kx
    cy = lambda ky: ky - SD_KY
    x0, x1 = cx(SD_BOARD[1]) - 0.3, cx(SD_BOARD[0]) + 0.3
    y1 = cy(SD_BOARD[3]) + 0.3
    sk = box_rect(b.sketch("SDShelfSketch", V(0, 0, zt - SD_SHELF_T), Z, X), x0, x1, T - 0.01, y1, zt - SD_SHELF_T, "xy")
    b.pad("SDShelf", sk, SD_SHELF_T, expr="Params.SD_SHELF_T")
    sk = b.sketch("SDRailSketch", V(0, 0, zt - SD_SHELF_T - SD_RAIL[1]), Z, X)
    for rx in sorted({round(cx(hx), 3) for hx, _ in SD_HOLES}):
        box_rect(sk, rx - SD_RAIL[0] / 2, rx + SD_RAIL[0] / 2, T - 0.01, y1, zt - SD_SHELF_T - SD_RAIL[1], "xy")
    b.pad("SDRails", sk, SD_RAIL[1] + 0.01)
    sk = b.sketch("SDPilotSketch", V(0, 0, zt + 0.01), -Z, X)
    for hx, hy in SD_HOLES:
        sk.diamond(V(cx(hx), cy(hy), zt + 0.01), SD_PILOT, Y)
    b.pocket("SDPilots", sk, SD_PILOT_DEPTH + 0.01, along_normal=True, expr="Params.SD_PILOT_DEPTH")
    sk = b.sketch("SDPegSketch", V(0, 0, zt + 0.01), -Z, X)
    for px, py in SD_PEGS:
        sk.diamond(V(cx(px), cy(py), zt + 0.01), SD_PEG_CLEAR, Y)
    b.pocket("SDPegHoles", sk, SD_SHELF_T + 0.02, along_normal=True)

    # radar window + M2 pilots (module frame -> world: x + X0, y -> z + Z0)
    rx = lambda ly: RADAR_C[0] + (ly - RADAR_LOCAL_C[1])         # module -> world (vertical radar, connector down)
    rz = lambda lx: RADAR_C[1] - (lx - RADAR_LOCAL_C[0])
    sk = box_rect(b.sketch("RadarWindowSketch", V(0, 0, 0), Y, X),
                  rx(RADAR_WIN[3]), rx(RADAR_WIN[2]), rz(RADAR_WIN[0]), rz(RADAR_WIN[1]), 0, "xz")
    b.pocket("RadarWindow", sk, None, symmetric=True)
    sk = b.sketch("RadarPilotSketch", V(0, 0, 0), Y, X)
    for hx, hy in RADAR_HOLES:
        sk.hexagon(V(rx(hy), 0, rz(hx)), RADAR_PILOT, Z)
    b.pocket("RadarPilots", sk, None, symmetric=True)

    # touch board standoffs
    sk = b.sketch("StandoffSketch", V(0, T - 0.01, 0), Y, X)
    for sx, sz in TOUCH_PCB_HOLES:
        sk.circle(V(sx, T - 0.01, sz), TOUCH_STANDOFF_D / 2)
    b.pad("TouchStandoffs", sk, TOUCH_STANDOFF_H + 0.01, expr="Params.STANDOFF_PAD")

    # SD card slot, standoff pilots
    r = MOUTH_W / 2
    sk = b.sketch("SDSlotSketch", V(0, 0, 0), Y, X).stadium(V(MOUTH_U, 0, MOUTH_Z), MOUTH_L, MOUTH_W, X)
    b.pocket("SDSlot", sk, None, symmetric=True)
    sk = b.sketch("StandoffPilotSketch", V(0, T + 0.5, 0), Y, X)
    for sx, sz in TOUCH_PCB_HOLES:
        sk.hexagon(V(sx, T + 0.5, sz), TOUCH_PCB_PILOT, Z)
    b.pocket("StandoffPilots", sk, TOUCH_STANDOFF_H + 1, along_normal=True, expr="Params.STANDOFF_PILOT")
    return b

def side_plate(name, right):
    b = Body(doc, name)
    x0 = S - T if right else 0.0
    n = -X if right else X                          # inward = print-up (outer face on the bed)
    pos = (lambda u, z: V(S, u, z)) if right else (lambda u, z: V(0, S - u, z))
    px0 = S - POST if right else 0.0
    sk = box_rect(b.sketch("PlateSketch", V(x0, 0, 0), X, Y), T, S - T, 0, WALL_H, x0, "yz")
    b.pad("Plate", sk, T, expr="Params.PLATE_T")
    for i, (za, zb) in enumerate(POST_BLOCKS_Z):                  # post blocks around the plate screws
        sk = b.sketch(f"PostBlockSketch{i + 1}", V(0, 0, za), Z, X)
        box_rect(sk, px0, px0 + POST, T, T + POST, za, "xy")
        box_rect(sk, px0, px0 + POST, S - T - POST, S - T, za, "xy")
        b.pad(f"PostBlocks{i + 1}", sk, zb - za)
    zt = WALL_H - TOP_BLOCK_T                                    # top blocks under the tray
    sk = b.sketch("TopBlockSketch", V(0, 0, zt), Z, X)
    box_rect(sk, px0, px0 + POST, T, TOP_BLOCK_Y, zt, "xy")
    box_rect(sk, px0, px0 + POST, S - TOP_BLOCK_Y, S - T, zt, "xy")
    b.pad("TopBlocks", sk, TOP_BLOCK_T, expr="Params.TOP_BLOCK_T")
    sk = box_rect(b.sketch("WindowSketch", V(x0, 0, 0), X, Y),
                  T + WIN_INSET, S - T - WIN_INSET, WIN_Z[0], WIN_Z[1], x0, "yz")
    b.pocket("Window", sk, None, symmetric=True)
    magnets(b, pos, n, Y)
    posts = [(px, py) for px, py in post_xy if (px > S / 2) == right]
    # tray screw clearance up through the top blocks, base screw pilots (diamonds: horizontal in print)
    fx = S - FRAME_SCREW[0] if right else FRAME_SCREW[0]
    sk = b.sketch("TopBlockClearSketch", V(0, 0, zt - 0.01), Z, X)
    for fy in (FRAME_SCREW[1], S - FRAME_SCREW[1]):
        sk.diamond(V(fx, fy, zt - 0.01), SCREW_CLEAR, n)
    b.pocket("FrameScrewClearance", sk, TOP_BLOCK_T + 0.02, along_normal=True)
    sk = b.sketch("PostBottomPilotSketch", V(0, 0, -0.01), Z, X)
    for px, py in posts:
        sk.diamond(V(px, py, -0.01), SCREW_PILOT, n)
    b.pocket("PostBottomPilots", sk, BOTTOM_PILOT_DEPTH + 0.01, along_normal=True, expr="Params.BOTTOM_PILOT")
    # front / back plate screws: along y into the posts
    for label, py, yf, ny in (("Front", T + POST / 2, T - 0.01, Y), ("Back", S - T - POST / 2, S - T + 0.01, -Y)):
        px = [p for p, q in posts if q == py][0]
        sk = b.sketch(f"{label}PlatePilotSketch", V(0, yf, 0), ny, X)
        for z in PLATE_SCREW_Z:
            sk.diamond(V(px, yf, z), SCREW_PILOT, n)
        b.pocket(f"{label}PlatePilots", sk, PLATE_PILOT_DEPTH, along_normal=True, expr="Params.PLATE_PILOT")
    return b

SERVO_X = SHAFT_X - SERVO_SHAFT_FROM_END + SERVO_L / 2      # servo body centre
NOTCH = (SERVO_L + SERVO_CLEAR, SERVO_W + SERVO_CLEAR)
RIB_YC = RIB_MID                                             # pins and screws (printed tray holes)
RIB_SCREWS = [SERVO_X - RIB_SCREW_DX, SERVO_X + RIB_SCREW_DX]
RIB_PINS = [SERVO_X - RIB_PIN_DX, SERVO_X + RIB_PIN_DX]
RIB_SEAT_Z = WALL_H + RIB_BITE - RIB_SCREW_L - CBORE_DEPTH   # platform underside (head in a counterbore)
TURN = App.Placement(V(S, 0, 0), App.Rotation(Z, 90))      # V1 servo frame -> V2: (x, y) -> (160 - y, x)
def turn(x, y):
    p = TURN.multVec(V(x, y, 0))
    return p.x, p.y

def servo_rib(name):
    """V1 servo mount (one profile padded 10 mm: notch, side platforms, 30 deg gussets; tab pilots,
    2 diamond pins, 2 screws from below), counterbored, turned 90 deg about (80, 80)."""
    b = Body(doc, name)
    y0, y1 = RIB_Y
    zb = SHAFT_Z - NOTCH[1] / 2                                  # notch floor
    drop = RIB_GUSSET_L * math.tan(math.radians(RIB_GUSSET_ANGLE))
    pts = []
    for sx in (-1, 1):                                           # half profile, outside -> notch
        side = [V(SERVO_X + sx * (RIB_HALF_W + RIB_PLAT_L), y0, WALL_H),
                V(SERVO_X + sx * (RIB_HALF_W + RIB_PLAT_L), y0, RIB_SEAT_Z),
                V(SERVO_X + sx * (RIB_HALF_W + RIB_GUSSET_L), y0, RIB_SEAT_Z),
                V(SERVO_X + sx * RIB_HALF_W, y0, RIB_SEAT_Z - drop),
                V(SERVO_X + sx * RIB_HALF_W, y0, RIB_Z0)]
        pts += side if sx < 0 else side[::-1]
    sk = b.sketch("RibSketch", V(0, y0, 0), Y, X)
    sk.poly(pts)
    b.pad("Mount", sk, y1 - y0, expr="Params.RIB_T")
    sk = box_rect(b.sketch("ServoNotchSketch", V(0, y0, 0), Y, X),
                  SERVO_X - NOTCH[0] / 2, SERVO_X + NOTCH[0] / 2, zb, WALL_H + 1, y0, "xz")
    b.pocket("ServoNotch", sk, None, symmetric=True)
    sk = b.sketch("ServoPilotSketch", V(0, y0 - 1, 0), Y, X)
    for dx in (-SERVO_SCREW_PITCH / 2, SERVO_SCREW_PITCH / 2):   # vertical in the print: hexagons
        sk.hexagon(V(SERVO_X + dx, y0 - 1, SHAFT_Z), SERVO_PILOT_D, Z)
    b.pocket("ServoPilots", sk, y1 - y0 + 2, along_normal=True)
    sk = b.sketch("RibPinSketch", V(0, 0, WALL_H), Z, X)         # horizontal in the print: diamonds
    for x in RIB_PINS:
        sk.diamond(V(x, RIB_YC, WALL_H), RIB_PIN_DIAG / 2 ** 0.5, X)
    b.pad("RibPins", sk, RIB_PIN_L, expr="Params.RIB_PIN_L")
    # screws from below: diamond clearance + diamond counterbore (horizontal in print)
    sk = b.sketch("RibScrewSketch", V(0, 0, RIB_SEAT_Z), -Z, X)     # Hole counterbore from the underside
    for x in RIB_SCREWS:
        sk.circle(V(x, RIB_YC, RIB_SEAT_Z), 1.0)
    b.hole("RibScrews", sk, SCREW_CLEAR, cbore_diameter=CBORE_D, cbore_depth=CBORE_DEPTH)
    b.body.Placement = TURN                                      # V1 frame -> turned 90 deg
    return b

bodies = {
    "part4a_front_v2": front_face(end_plate("Front", False)),
    "part4b_back_v2": end_plate("Back", True),
    "part4c_left_v2": side_plate("Left", False),
    "part4d_right_v2": side_plate("Right", True),
    "part4g_rib_v2": servo_rib("ServoRib"),
}
doc.recompute()
bad = check_sketches(doc)
print("sketches not fully constrained / failing:", bad or "none")
doc.saveAs(os.path.join(OUT_DIR, "part4_body_v2.FCStd"))

import MeshPart
for name, b in bodies.items():
    shape = b.shape.copy()
    bb = shape.BoundBox
    print(f"{name:14s} {bb.XLength:6.1f} x {bb.YLength:6.1f} x {bb.ZLength:6.1f} mm  valid {shape.isValid()} "
          f"solids {len(shape.Solids)}")
    if frozen.is_frozen(name) and not os.environ.get("UNFREEZE"):
        # printed piece: keep its files; warn if a shared parameter changed its geometry
        printed = Part.read(os.path.join(OUT_DIR, name + ".step"))
        same = (abs(printed.Volume - shape.Volume) < 1e-2      # (boolean noise of the common: ~0.3 mm3)
                and abs(printed.common(shape).Volume - printed.Volume) < 1.0)
        print(f"{name:14s} PRINTED (frozen.json): files kept"
              + ("" if same else "  !! WARNING: the script's geometry now DIFFERS from the printed part"))
        continue
    shape.exportStep(os.path.join(OUT_DIR, name + ".step"))
    MeshPart.meshFromShape(Shape=shape, LinearDeflection=0.02, AngularDeflection=0.2).write(
        os.path.join(OUT_DIR, name + ".stl"))
App.closeDocument(doc.Name)
print(f"eyes: {EYE_WIN} mm windows, flexible beams {BEAM_W} x {BEAM_LEN} mm, grip opening {EYE_WIN - 2 * BUMP_IN:.1f} mm")
print("saved to", OUT_DIR)
