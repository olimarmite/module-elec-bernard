# Part 3 V2 - capacitive touch electrode: TOOTHED FRAME + TENSIONED WIRE + SNAP-ON COVER FRAME (replaces
# the wire plate, not practical; no screws, user 2026-10-12). Cube frame. Builds part3_wire_frame_v2.FCStd
# (Bodies "WireFrame", "WireCover") and exports part3_wire_frame_v2.step / part3_wire_cover_v2.step (+ .stl).
#   WireFrame (A): a flat ring (0.7 mm) on the step of the tray's diffuser rebate, centred by the 2 mm wall
#                  like the diffuser; stack: frame, wire, cover, diffuser (one step, user).
#                  Teeth on the left / right: one enamelled wire (0.4) zig-zags along x in STRANDS (regular
#                  pitch, none across the centre band of the leaf slot), turning behind the teeth; it holds
#                  by its own tension. Its lead (front, to the exit at x 80) and its end (back) lie on the
#                  ring top.
#                  Print flat, teeth up.
#   WireCover (B): a thin ring pressed onto A over the wire: its pockets fit the teeth snugly (press fit,
#                  no hooks, user); the diffuser rim rests on it (held by the panel lips): the wire lead / end
#                  and the turns behind the teeth are trapped between A and B. Print flat.
# Wire path (for the assembly / checks): wire_path() below.
# Run: freecadcmd part3_wire_frame_v2.py
import os
import sys

OUT_DIR = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.getcwd()
sys.path.insert(0, OUT_DIR)
import FreeCAD as App
from pdlib import V, new_doc, params_sheet, Body, check_sketches

# ---------------- parameters (mm), cube frame - keep in sync with part1_base_v2 / part2_diffuser_v2 -------
SIZE = 160.0
Z_DIF = 158.0           # diffuser underside (part2_diffuser_v2 / part1_base_v2)
FRAME_T = 0.7           # frame ring thickness
RING = (2.2, 8.2)       # ring outer / inner edge from the outside (outer 2.2 = the diffuser's: tray wall 2 + 0.2)
WIRE_D = 0.4
TOOTH = (5.9, 1.5, 1.4) # teeth: outer face from the outside, thickness, height above A (into B's pockets)
COVER_T = 1.4           # cover ring thickness (the diffuser rim rests on it)
TOOTH_R = 0.5           # teeth vertical edges rounded (more faithful print), the cover pockets too
TOOTH_FIT = (0.0, 0.2)  # cover pockets around the teeth: across the tooth thickness (0: snug press fit, Orca
                        #   hole compensation ON), along its length
STRAND_Y = (11.0, 68.0) # strands of the front half: first, last (the back half mirrors: 92 .. 149)
STRANDS_HALF = 7        # strands per half (pitch 9.5); the centre band 68 .. 92 stays free (leaf slot 70.5 .. 89.5)
WIRE_X = 5.5            # wire behind the left / right teeth, and its lead / end along the front / back (= y)
EXIT_X = 80.0           # lead exit (front) through the tray wall slot, between the frame and the cover
# ---------------------------------------------------------------------------------------------------------
X, Y, Z = V(1, 0, 0), V(0, 1, 0), V(0, 0, 1)
pitch = (STRAND_Y[1] - STRAND_Y[0]) / (STRANDS_HALF - 1)
ys = [STRAND_Y[0] + i * pitch for i in range(STRANDS_HALF)]
STRANDS = ys + [SIZE - y for y in reversed(ys)]
Z_COVER = Z_DIF - COVER_T                     # cover underside (touches the wire)
Z_A = Z_COVER - WIRE_D                        # frame top (the wire lies on it)
Z_STEP = Z_A - FRAME_T                        # frame underside = tray rebate step
z_wire = Z_A + WIRE_D / 2                     # wire centre
wx = (WIRE_X, SIZE - WIRE_X)

def rect(sk, x0, x1, y0, y1, z):
    return sk.poly([V(x0, y0, z), V(x1, y0, z), V(x1, y1, z), V(x0, y1, z)])

def ring(sk, a, b, z):                        # square ring between offsets a (outer) and b (inner)
    rect(sk, a, SIZE - a, a, SIZE - a, z)
    return rect(sk, b, SIZE - b, b, SIZE - b, z)

def wire_path():
    """Centre line of the wire: exit -> lead along the front -> strands (behind the teeth) -> end along the back."""
    pts = [V(EXIT_X, 0.4, z_wire), V(EXIT_X, WIRE_X + 1.0, z_wire), V(wx[0], WIRE_X + 1.0, z_wire)]
    for i, y in enumerate(STRANDS):
        near, far = (wx[0], wx[1]) if i % 2 == 0 else (wx[1], wx[0])
        if i == 0:
            pts.append(V(near, y, z_wire))
        pts.append(V(far, y, z_wire))
        if i + 1 < len(STRANDS):
            pts.append(V(far, STRANDS[i + 1], z_wire))
    pts += [V(wx[0], SIZE - WIRE_X - 1.0, z_wire), V(25.0, SIZE - WIRE_X - 1.0, z_wire)]
    return pts

def teeth_rects(grow=(0.0, 0.0)):
    """Teeth footprints: right side between strands (1,2), (3,4) ..., left side between (2,3), (4,5) ...
    grow = (across the tooth, along it)."""
    out, r = [], WIRE_D / 2
    for i in range(len(STRANDS) - 1):
        y0, y1 = STRANDS[i] + r - grow[1], STRANDS[i + 1] - r + grow[1]
        x0 = SIZE - TOOTH[0] - TOOTH[1] if i % 2 == 0 else TOOTH[0]
        out.append((x0 - grow[0], x0 + TOOTH[1] + grow[0], y0, y1))
    return out

if __name__ == "__main__":
    doc = new_doc("part3_wire_frame_v2")
    params_sheet(doc, [("RING_T", FRAME_T, "frame ring thickness (on the tray rebate step)"),
                       ("TOOTH_H", TOOTH[2], "teeth height above the frame (into the cover pockets)"),
                       ("COVER_T", COVER_T, "cover ring thickness")])
    # ---------------- A: toothed frame ----------------
    f = Body(doc, "WireFrame")
    f.pad("Ring", ring(f.sketch("RingSketch", V(0, 0, Z_STEP), Z, X), RING[0], RING[1], Z_STEP), FRAME_T,
          expr="Params.RING_T")
    sk = f.sketch("TeethSketch", V(0, 0, Z_A), Z, X)
    for x0, x1, y0, y1 in teeth_rects():
        rect(sk, x0, x1, y0, y1, Z_A)
    f.pad("Teeth", sk, TOOTH[2], expr="Params.TOOTH_H")
    corners = [(x, y) for x0, x1, y0, y1 in teeth_rects() for x in (x0, x1) for y in (y0, y1)]
    vert_at = lambda pts, za, zb: (lambda p, q: abs(p.x - q.x) < 1e-6 and abs(p.y - q.y) < 1e-6
                                   and {round(p.z, 3), round(q.z, 3)} == {round(za, 3), round(zb, 3)}
                                   and any(abs(p.x - x) < 1e-4 and abs(p.y - y) < 1e-4 for x, y in pts))
    f.fillet("TeethRound", TOOTH_R, vert_at(corners, Z_A, Z_A + TOOTH[2]))
    # ---------------- B: press-fit cover ----------------
    c = Body(doc, "WireCover")
    c.pad("CoverRing", ring(c.sketch("CoverSketch", V(0, 0, Z_COVER), Z, X), RING[0], RING[1], Z_COVER), COVER_T,
          expr="Params.COVER_T")
    sk = c.sketch("ToothPocketSketch", V(0, 0, Z_COVER), Z, X)
    for x0, x1, y0, y1 in teeth_rects(TOOTH_FIT):
        rect(sk, x0, x1, y0, y1, Z_COVER)
    c.pocket("ToothPockets", sk, COVER_T + 0.01, along_normal=True)
    pc = [(x, y) for x0, x1, y0, y1 in teeth_rects(TOOTH_FIT) for x in (x0, x1) for y in (y0, y1)]
    c.fillet("PocketRound", TOOTH_R, vert_at(pc, Z_COVER, Z_DIF))
    doc.recompute()
    print("sketches not fully constrained / failing:", check_sketches(doc) or "none")
    doc.saveAs(os.path.join(OUT_DIR, "part3_wire_frame_v2.FCStd"))
    import MeshPart
    for name, body in (("part3_wire_frame_v2", f), ("part3_wire_cover_v2", c)):
        s = body.shape.copy()
        bb = s.BoundBox
        print(f"{name}: {bb.XLength:.1f} x {bb.YLength:.1f} x {bb.ZLength:.1f} (z {bb.ZMin:.2f}..{bb.ZMax:.2f}), "
              f"valid {s.isValid()}, solids {len(s.Solids)}, {s.Volume / 1000:.1f} cm3")
        s.exportStep(os.path.join(OUT_DIR, name + ".step"))
        MeshPart.meshFromShape(Shape=s, LinearDeflection=0.02, AngularDeflection=0.2).write(os.path.join(OUT_DIR, name + ".stl"))
    print(f"strands y: {', '.join(f'{y:.1f}' for y in STRANDS)} (pitch {pitch:.2f}), wire "
          f"{sum((b - a).Length for a, b in zip(wire_path(), wire_path()[1:])) / 1000:.2f} m + lead")
    App.closeDocument(doc.Name)
