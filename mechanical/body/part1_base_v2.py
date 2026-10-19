# Part 1 V2 - LED tray, WHITE (reflects the light: brighter), 160 x 160 x 22, cube frame z 138 .. 160
# V1 feedback: the press-fit pins of the top frame broke off inside the tray, the tray middle
# floated. V2 (2026-10-04 rework): no separate top frame any more - this tray IS the frame:
#   - 5 mm floor sitting right on the body plates and corner posts (z 138); its top stays at
#     z 143 (LEDs, air gap and diffuser unchanged)
#   - 4 x M3 x 8 FROM BELOW up through the post top blocks into the floor (3 mm of thread), the
#     servo mount screwed under the floor (2 x M3 x 8 + 2 diamond pins): all blind from below,
#     nothing in the light, no relief in the tray; the tray holds the servo down
#   - centre slot 5 x 11 along y in the 12 mm centre gap (leaf / antenna, mechanism to come).
#   - 6 strip rows (54 LEDs), pitch 25.5; smaller, fewer snap teeth (easier to clip the strips in).
#   - touch wire frame + wire + cover stacked under the diffuser in one deeper rebate (no ledge).
# Strip channels with 45 deg snap teeth (no glue), pry notch,
# LED wire pass, touch wire slot + outer groove (x = 80): as V1.
# PartDesign history in part1_base_v2.FCStd. Print floor down, no support.
# Run: freecadcmd part1_base_v2.py
import os
import sys

OUT_DIR = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.getcwd()
sys.path.insert(0, OUT_DIR)
import FreeCAD as App
from pdlib import V, new_doc, params_sheet, Body, check_sketches

# ---------------- parameters (mm), cube frame ----------------
Z0 = 138.0              # tray bottom = body plates / posts top
SIZE = 160.0
THICK = 5.0             # floor (it is also the top frame)
WALL = 4.0
AIR_GAP = 15.0          # floor top -> diffuser underside
TOP = 2.0               # diffuser thickness (rebate depth)
WALL_TOP = 2.0          # wall beside the diffuser
STACK = 0.7 + 0.4 + 1.4 # touch wire frame + wire + cover (part3_wire_frame_v2) under the diffuser: they all sit in
                        #   the diffuser rebate, on one step (no ledge any more, user), centred by the 2 mm wall
NOTCH_W = 12.0          # pry notch (front wall) to lift the diffuser
NOTCH_DEPTH = 1.0

STRIP_W = 12.0          # SK9822 5050 strip
STRIP_CLEAR = 0.4
PCB_POCKET = 0.5
LIP_T = 0.5
LIP_OVER = 0.3          # snap tooth overhang on the strip edge (V1: 0.5, too hard to fit)
LIP_LEN = 2.0           # tooth length (V1: 3)
LIP_GAPS = ((1, 3, 5, 7), (2, 4, 6, 8))   # teeth at these LED gaps, front side / back side of each channel:
                        #   staggered (quinconce, user 2026-10-13), 4 per side (V1: all 8 gaps, both sides)
ROWS = 6                # 6 strip rows (V1: 8) -> 54 LEDs
LED_PITCH = 1000.0 / 60
LEDS_PER_ROW = 9
CH_END_MARGIN = 1.0
CENTER_GAP = 12.0       # between the two middle channels (leaf slot + centre screws)
ROW_PITCH = 25.5        # other rows: 13.1 mm between channels, ~ the wall margins (even light)

SLOT = (5.0, 11.0)      # centre slot through the floor (leaf / antenna): x width, y length (12 mm gap)
LED_HOLE = (10.0, 5.0)  # LED wire pass (x length, y width), next to the strip input
LED_HOLE_X = 13.0
TOUCH_X, TOUCH_W, TOUCH_D = 80.0, 1.0, 0.8

# blind holes FROM BELOW in the floor (= part4_body_v2): no hole opens inside the tray
POST_SCREWS = [(6.5, 17.0), (153.5, 17.0), (6.5, 143.0), (153.5, 143.0)]   # up through the post top blocks
MOUNT_SCREWS = [(84.1, 44.5), (84.1, 126.5)]    # servo mount (turned) screws
MOUNT_PINS = [(84.1, 59.0), (84.1, 112.0)]      # servo mount diamond pins
PILOT = 2.5             # M3 self-tapping, hex across flats (vertical in print)
PILOT_DEPTH = 2.4       # + a 45 deg roof (a flat end got Orca supports): apex 0.35 under the channel
                        #   floors; the M3 x 8 bites 3 mm (it cuts its last 0.6 mm into the roof)
PIN_HOLE = (3.0, 2.1)   # square hole for the mount's diamond pins (2 long), depth + 45 deg roof
# ----------------------------------------------------------------------------------------------

ch_w = STRIP_W + STRIP_CLEAR
ch_len = LEDS_PER_ROW * LED_PITCH + 2 * CH_END_MARGIN
ch_depth = PCB_POCKET + LIP_T
c = SIZE / 2
row4 = c - CENTER_GAP / 2 - ch_w / 2              # last row below the centre gap
half = ROWS // 2
ROWS_Y = sorted([row4 - i * ROW_PITCH for i in range(half)] + [SIZE - (row4 - i * ROW_PITCH) for i in range(half)])
GAPS_Y = [(a + b) / 2 for a, b in zip(ROWS_Y, ROWS_Y[1:])]           # centre of each gap between rows

zf = Z0 + THICK                          # floor top
z_dif = zf + AIR_GAP                     # diffuser underside
z_step = z_dif - STACK                   # rebate step: wire frame underside
H = THICK + AIR_GAP + TOP
X, Y, Z = V(1, 0, 0), V(0, 1, 0), V(0, 0, 1)

def rect(sk, x0, x1, y0, y1, z):
    return sk.poly([V(x0, y0, z), V(x1, y0, z), V(x1, y1, z), V(x0, y1, z)])

doc = new_doc("part1_base_v2")
params_sheet(doc, [
    ("TRAY_H", H, "tray height"),
    ("FLOOR", THICK, "floor thickness"),
    ("INNER_DEPTH", H - THICK, "pocket inside the walls"),
    ("REBATE", TOP + STACK, "rebate depth: diffuser + wire frame stack"),
    ("CH_DEPTH", ch_depth, "strip channel depth"),
    ("LIP_LEN", LIP_LEN, "snap tooth length"),
    ("PILOT_DEPTH", PILOT_DEPTH + 0.01, "M3 pilots from below (post blocks, servo mount)"),
])

b = Body(doc, "LightBaseV2")
b.pad("Tray", rect(b.sketch("TraySketch", V(0, 0, Z0), Z, X), 0, SIZE, 0, SIZE, Z0), H, expr="Params.TRAY_H")
b.pocket("Inside", rect(b.sketch("InsideSketch", V(0, 0, Z0 + H), Z, X), WALL, SIZE - WALL, WALL, SIZE - WALL, Z0 + H),
         H - THICK, expr="Params.INNER_DEPTH")
b.pocket("DiffuserRebate", rect(b.sketch("RebateSketch", V(0, 0, Z0 + H), Z, X),
                                WALL_TOP, SIZE - WALL_TOP, WALL_TOP, SIZE - WALL_TOP, Z0 + H), TOP + STACK, expr="Params.REBATE")
# pry notch on the front wall
sk = rect(b.sketch("NotchSketch", V(0, 0, z_dif - NOTCH_DEPTH), Z, X),
          c - NOTCH_W / 2, c + NOTCH_W / 2, -0.01, WALL_TOP + 0.01, z_dif - NOTCH_DEPTH)
b.pocket("PryNotch", sk, TOP + NOTCH_DEPTH + 0.01, along_normal=True)

# strip channels + snap teeth
x0 = c - ch_len / 2
sk = b.sketch("ChannelSketch", V(0, 0, zf), Z, X)
for yc in ROWS_Y:
    rect(sk, x0, x0 + ch_len, yc - ch_w / 2, yc + ch_w / 2, zf)
b.pocket("StripChannels", sk, ch_depth, expr="Params.CH_DEPTH")
wl = LIP_OVER + STRIP_CLEAR / 2
zw = zf - ch_depth + PCB_POCKET - STRIP_CLEAR / 2       # tooth underside at the channel wall
for k in sorted(set(LIP_GAPS[0] + LIP_GAPS[1])):
    xs = c - LEDS_PER_ROW * LED_PITCH / 2 + k * LED_PITCH - LIP_LEN / 2
    sk = b.sketch(f"SnapTeethSketch{k}", V(xs, 0, 0), X, Y)
    for yc in ROWS_Y:
        for s in [s for s, gaps in zip((-1, 1), LIP_GAPS) if k in gaps]:
            yw = yc + s * ch_w / 2
            sk.poly([V(xs, yw + s * 0.01, zw), V(xs, yw + s * 0.01, zw + wl), V(xs, yw - s * wl, zw + wl)])
    b.pad(f"SnapTeeth{k}", sk, LIP_LEN, expr="Params.LIP_LEN")

# holes: leaf slot (along y), LED wire pass, screw pilots from below, touch wire slot + groove
sk = b.sketch("CentreSlotSketch", V(0, 0, Z0 - 0.01), Z, X).stadium(V(c, c, Z0 - 0.01), SLOT[1], SLOT[0], Y)
b.pocket("CentreSlot", sk, THICK + 0.02, along_normal=True)
sk = b.sketch("LedWireSketch", V(0, 0, Z0 - 0.01), Z, X).stadium(V(LED_HOLE_X, GAPS_Y[0], Z0 - 0.01), LED_HOLE[0], LED_HOLE[1], X)
b.pocket("LedWirePass", sk, THICK + 0.02, along_normal=True)
sk = b.sketch("PilotSketch", V(0, 0, Z0 - 0.01), Z, X)       # blind pilots from below
for x, y in POST_SCREWS + MOUNT_SCREWS:
    sk.hexagon(V(x, y, Z0 - 0.01), PILOT, X)
b.pocket("ScrewPilots", sk, PILOT_DEPTH + 0.01, along_normal=True, expr="Params.PILOT_DEPTH")
sk = b.sketch("PinHoleSketch", V(0, 0, Z0 - 0.01), Z, X)
for x, y in MOUNT_PINS:
    h = PIN_HOLE[0] / 2
    rect(sk, x - h, x + h, y - h, y + h, Z0 - 0.01)
b.pocket("MountPinHoles", sk, PIN_HOLE[1] + 0.01, along_normal=True)
# 45 deg roofs over the blind holes (ridge along x): no flat ceiling on the bed side
for i, (x, y, hx, hy, zt) in enumerate([(x, y, PILOT / 3 ** 0.5 + 0.01, PILOT / 2 + 0.01, Z0 + PILOT_DEPTH)
                                        for x, y in POST_SCREWS + MOUNT_SCREWS] +
                                       [(x, y, PIN_HOLE[0] / 2 + 0.01, PIN_HOLE[0] / 2 + 0.01, Z0 + PIN_HOLE[1])
                                        for x, y in MOUNT_PINS]):
    sk = b.sketch(f"RoofSketch{i + 1}", V(x - hx, 0, 0), X, Y).poly(
        [V(x - hx, y - hy, zt - 0.01), V(x - hx, y + hy, zt - 0.01), V(x - hx, y, zt + hy)])
    b.pocket(f"HoleRoof{i + 1}", sk, 2 * hx, along_normal=True)
zs = z_step - 0.3                         # touch wire slot: from under the frame top up
sk = rect(b.sketch("TouchSlotSketch", V(0, 0, zs), Z, X), TOUCH_X - TOUCH_W / 2, TOUCH_X + TOUCH_W / 2, -0.01, WALL + 0.01, zs)
b.pocket("TouchSlot", sk, Z0 + H - zs + 0.01, along_normal=True)
sk = rect(b.sketch("TouchGrooveSketch", V(0, 0, Z0 - 0.01), Z, X), TOUCH_X - TOUCH_W / 2, TOUCH_X + TOUCH_W / 2, -0.01, TOUCH_D, Z0 - 0.01)
b.pocket("TouchOuterGroove", sk, H + 0.02, along_normal=True)

doc.recompute()
bad = check_sketches(doc)
print("sketches not fully constrained / failing:", bad or "none")
doc.saveAs(os.path.join(OUT_DIR, "part1_base_v2.FCStd"))
shape = b.shape.copy()
print(f"rows y = {[round(y, 2) for y in ROWS_Y]}, gaps y = {[round(y, 2) for y in GAPS_Y]}")
print(f"tray V2: valid {shape.isValid()}, solids {len(shape.Solids)}, volume {shape.Volume:.0f} mm3, bbox {shape.BoundBox}")
print("pilots from below:", POST_SCREWS + MOUNT_SCREWS, "pin holes:", MOUNT_PINS)
shape.exportStep(os.path.join(OUT_DIR, "part1_base_v2.step"))
import MeshPart
MeshPart.meshFromShape(Shape=shape, LinearDeflection=0.02, AngularDeflection=0.2).write(os.path.join(OUT_DIR, "part1_base_v2.stl"))
App.closeDocument(doc.Name)
