# Top copper tracks of the base boards as light solids for the exploded view (-> boards/tracks_*.step).
# Only the F.Cu segments, drawn as flat polygons and fused: no vias, no pads, no zones, no curved faces,
# so the file stays small (the kicad-cli copper export is 5 to 8 MB a board and far too heavy to render).
# Board coordinates as in pcb_import.py: X = KiCad x, Y = -KiCad y. Run: freecadcmd boards/tracks.py
import os, re, math
import FreeCAD as App
import Part

HERE = os.path.dirname(os.path.abspath(__file__))
KICAD = os.path.join(HERE, "../../pcb_design/")
BOARDS = {"main": "kicad_main_Bernard/kicad_main_bernard.kicad_pcb", "alim": "kicad_alim/kicad_alim.kicad_pcb",
          "bonus": "Bernard_Bonus/Bernard_Bonus.kicad_pcb"}
TOP, THICK = 1.5, 0.06          # top of the board, copper thickness as drawn (exaggerated to be seen)
MIN_W = 0.3                     # thinner tracks are drawn this wide, or they vanish in the picture
SEG = re.compile(r'\(segment\s+\(start ([-\d.]+) ([-\d.]+)\)\s+\(end ([-\d.]+) ([-\d.]+)\)\s+\(width ([\d.]+)\)\s+\(layer "F\.Cu"\)')


def track(x0, y0, x1, y1, w):
    """A segment as an elongated octagon (chamfered ends in place of round ones)."""
    d = math.hypot(x1 - x0, y1 - y0)
    if d < 1e-6:
        return None
    ux, uy = (x1 - x0) / d, (y1 - y0) / d
    h, c = w / 2, w / 2 * 0.41
    pts = [(-h, -c), (-c, -h), (d + c, -h), (d + h, -c), (d + h, c), (d + c, h), (-c, h), (-h, c)]
    v = [App.Vector(x0 + a * ux - b * uy, -(y0 + a * uy + b * ux), TOP) for a, b in pts]
    return Part.Face(Part.makePolygon(v + [v[0]]))


for name, f in BOARDS.items():
    faces = [track(*(float(g) for g in m.groups()[:4]), max(float(m.group(5)), MIN_W))
             for m in SEG.finditer(open(KICAD + f).read())]
    faces = [x for x in faces if x]
    bars = [x.extrude(App.Vector(0, 0, THICK)) for x in faces]
    solid = bars[0].fuse(bars[1:]).removeSplitter()        # one solid for each group of tracks that touch
    out = os.path.join(HERE, f"tracks_{name}.step")
    solid.exportStep(out)
    print(f"TRACKS {name}: {len(faces)} segments -> {len(solid.Solids)} solids, {len(solid.Faces)} faces, {os.path.getsize(out) // 1024} kB")
