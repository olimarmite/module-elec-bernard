# Small helper to build PartDesign bodies (construction history) from geometry written in
# cube coordinates. Used by the part scripts, which stay the source of truth: they build
# <part>.FCStd (Spreadsheet + Body with Sketch -> Pad / Pocket ...) and export the STEP.
#
#   doc = new_doc("part5_panels")
#   sheet = params_sheet(doc, [("T", 2.0, "panel thickness"), ...])
#   b = Body(doc, "SidePanel")
#   sk = b.sketch("OutlineSketch", origin=V(0, 0, 0), normal=V(0, 0, 1), xdir=V(1, 0, 0))
#   sk.poly([V(...), ...])                  # world points lying in the sketch plane
#   b.pad("Panel", sk, 160.0, expr="Params.HEIGHT")
#   b.pocket("MagnetPockets", sk2, 1.21, along_normal=True)
#
# Sketch geometry is locked with Block constraints (every sketch fully constrained). The
# lengths of pads / pockets can be bound to the spreadsheet with expr="Params.<alias>".
import math
import FreeCAD as App
import Part
import Sketcher

V = App.Vector

def new_doc(name):
    return App.newDocument(name)

def params_sheet(doc, rows, name="Params"):
    """rows: (alias, value or '=formula', note). Aliases must not look like a cell (P0, C...)."""
    sheet = doc.addObject("Spreadsheet::Sheet", name)
    sheet.set("A1", "Parameter"); sheet.set("B1", "Value (mm)"); sheet.set("C1", "Note")
    for i, (alias, value, note) in enumerate(rows, start=2):
        sheet.set(f"A{i}", alias)
        sheet.set(f"B{i}", str(value))
        sheet.set(f"C{i}", note)
        try:
            sheet.setAlias(f"B{i}", alias)
        except ValueError:
            raise ValueError(f"spreadsheet alias refused: {alias!r} (looks like a cell / reserved)")
    doc.recompute()
    return sheet


class Sketch:
    """Sketch built from world points; every element is fully constrained by NAMED dimensions
    (editable in FreeCAD), with a fixed naming scheme:
      rectangles (axis-aligned)  rN_x, rN_y (first corner), rN_w, rN_h
      other polygons             pN_vK_x, pN_vK_y (each vertex)
      hexagons / diamonds        hN_ / qN_ : _x, _y (centre), _d (corners across), _a (angle)
      circles                    cN_x, cN_y (centre), cN_d (diameter)
      slots (stadium)            sN_c1_x, sN_c1_y, sN_c2_x, sN_c2_y (end centres), sN_d (width)
    Coordinates are in the sketch's own frame (its origin and axes); a 0 coordinate is a
    point-on-axis constraint instead of a dimension."""
    def __init__(self, obj, placement):
        self.obj = obj
        self.pl = placement
        self.inv = placement.inverse()
        self.normal = placement.Rotation.multVec(V(0, 0, 1))
        self.n = {"r": 0, "p": 0, "c": 0, "s": 0, "h": 0, "q": 0}

    def _loc(self, p):
        q = self.inv.multVec(p)
        if abs(q.z) > 1e-6:
            raise ValueError(f"{self.obj.Name}: point {p} is {q.z:.4f} mm off the sketch plane")
        return V(round(q.x, 9), round(q.y, 9), 0)

    def _tag(self, kind):
        self.n[kind] += 1
        return f"{kind}{self.n[kind]}"

    def _dim(self, c, name):
        self.obj.renameConstraint(self.obj.addConstraint(c), name)

    def _xy(self, g, pos, pt, name):
        """Fix point (g, pos) at pt: named DistanceX / DistanceY from the sketch origin."""
        s = self.obj
        if abs(pt.x) < 1e-7:
            s.addConstraint(Sketcher.Constraint("PointOnObject", g, pos, -2))
        else:
            self._dim(Sketcher.Constraint("DistanceX", -1, 1, g, pos, pt.x), f"{name}_x")
        if abs(pt.y) < 1e-7:
            s.addConstraint(Sketcher.Constraint("PointOnObject", g, pos, -1))
        else:
            self._dim(Sketcher.Constraint("DistanceY", -1, 1, g, pos, pt.y), f"{name}_y")

    def poly(self, pts):
        """Closed polygon through world points (in the sketch plane)."""
        loc = [self._loc(p) for p in pts]
        s = self.obj
        g0 = s.GeometryCount
        for a, b in zip(loc, loc[1:] + loc[:1]):
            s.addGeometry(Part.LineSegment(a, b))
        n = len(loc)
        for i in range(n):
            s.addConstraint(Sketcher.Constraint("Coincident", g0 + i, 2, g0 + (i + 1) % n, 1))
        e = [(loc[(i + 1) % n] - loc[i]) for i in range(n)]
        axis = n == 4 and all(abs(v.x) < 1e-7 or abs(v.y) < 1e-7 for v in e) and \
            (abs(e[0].y) < 1e-7) != (abs(e[1].y) < 1e-7)
        if axis:                                   # axis-aligned rectangle: corner + width + height
            t = self._tag("r")
            hz = [i for i in range(4) if abs(e[i].y) < 1e-7]
            vt = [i for i in range(4) if abs(e[i].x) < 1e-7]
            for i in hz:
                s.addConstraint(Sketcher.Constraint("Horizontal", g0 + i))
            for i in vt:
                s.addConstraint(Sketcher.Constraint("Vertical", g0 + i))
            self._xy(g0, 1, loc[0], t)
            self._dim(Sketcher.Constraint("DistanceX", g0 + hz[0], 1, g0 + hz[0], 2, e[hz[0]].x), f"{t}_w")
            self._dim(Sketcher.Constraint("DistanceY", g0 + vt[0], 1, g0 + vt[0], 2, e[vt[0]].y), f"{t}_h")
        else:                                      # any polygon: every vertex
            t = self._tag("p")
            for i in range(n):
                self._xy(g0 + i, 1, loc[i], f"{t}_v{i + 1}")
        return self

    def rect(self, p0, p1, p2, p3):
        return self.poly([p0, p1, p2, p3])

    def circle(self, center, r):
        s = self.obj
        t = self._tag("c")
        g = s.addGeometry(Part.Circle(self._loc(center), V(0, 0, 1), r))
        self._xy(g, 3, self._loc(center), t)
        self._dim(Sketcher.Constraint("Diameter", g, 2 * r), f"{t}_d")
        return self

    def _regular(self, kind, center, R, n, up):
        """Regular n-gon: vertices on a construction circle (centre kN_x / kN_y, diameter kN_d =
        corners across), equal sides, a construction radius to the first corner at angle kN_a."""
        q = self.normal.cross(up)
        pts = [self._loc(center + (up * math.cos(2 * math.pi * i / n) + q * math.sin(2 * math.pi * i / n)) * R)
               for i in range(n)]
        lc = self._loc(center)
        s = self.obj
        t = self._tag(kind)
        g0 = s.GeometryCount
        for a, b in zip(pts, pts[1:] + pts[:1]):
            s.addGeometry(Part.LineSegment(a, b))
        circ = s.addGeometry(Part.Circle(lc, V(0, 0, 1), R), True)
        rad = s.addGeometry(Part.LineSegment(lc, pts[0]), True)
        for i in range(n):
            s.addConstraint(Sketcher.Constraint("Coincident", g0 + i, 2, g0 + (i + 1) % n, 1))
            s.addConstraint(Sketcher.Constraint("PointOnObject", g0 + i, 1, circ))
        for i in range(1, n):
            s.addConstraint(Sketcher.Constraint("Equal", g0, g0 + i))
        s.addConstraint(Sketcher.Constraint("Coincident", rad, 1, circ, 3))
        s.addConstraint(Sketcher.Constraint("Coincident", rad, 2, g0, 1))
        self._xy(circ, 3, lc, t)
        self._dim(Sketcher.Constraint("Diameter", circ, 2 * R), f"{t}_d")
        ang = math.atan2(pts[0].y - lc.y, pts[0].x - lc.x)
        self._dim(Sketcher.Constraint("Angle", rad, ang), f"{t}_a")
        return self

    def hexagon(self, center, af, up):
        """Hexagon, af = width across flats, one vertex toward 'up' (in the plane).
        Dimensions: hN_x, hN_y (centre), hN_d (corners across = af x 2 / sqrt 3), hN_a."""
        return self._regular("h", center, af / 3 ** 0.5, 6, up)

    def diamond(self, center, af, up):
        """Square turned 45 deg, af = width across flats, a corner toward 'up'.
        Dimensions: qN_x, qN_y (centre), qN_d (corners across = af x sqrt 2), qN_a."""
        return self._regular("q", center, af / 2 ** 0.5, 4, up)

    def stadium(self, center, length, width, along):
        """Rounded slot (2 lines + 2 half circles), long axis 'along' (in the plane)."""
        r, st = width / 2, (length - width) / 2
        a = V(along).normalize()
        b = self.normal.cross(a)
        c0, c1 = center - a * st, center + a * st
        lc0, lc1 = self._loc(c0), self._loc(c1)
        ang = math.atan2(self._loc(center + a).y - self._loc(center).y,
                         self._loc(center + a).x - self._loc(center).x)
        s = self.obj
        t = self._tag("s")
        L1 = s.addGeometry(Part.LineSegment(self._loc(c0 + b * r), self._loc(c1 + b * r)))
        A1 = s.addGeometry(Part.ArcOfCircle(Part.Circle(lc1, V(0, 0, 1), r), ang - math.pi / 2, ang + math.pi / 2))
        L2 = s.addGeometry(Part.LineSegment(self._loc(c1 - b * r), self._loc(c0 - b * r)))
        A2 = s.addGeometry(Part.ArcOfCircle(Part.Circle(lc0, V(0, 0, 1), r), ang + math.pi / 2, ang + 3 * math.pi / 2))
        s.addConstraint(Sketcher.Constraint("Tangent", L1, 2, A1, 2))
        s.addConstraint(Sketcher.Constraint("Tangent", A1, 1, L2, 1))
        s.addConstraint(Sketcher.Constraint("Tangent", L2, 2, A2, 2))
        s.addConstraint(Sketcher.Constraint("Tangent", A2, 1, L1, 1))
        s.addConstraint(Sketcher.Constraint("Equal", A1, A2))
        self._xy(A1, 3, lc1, f"{t}_c1")
        self._xy(A2, 3, lc0, f"{t}_c2")
        self._dim(Sketcher.Constraint("Diameter", A1, width), f"{t}_d")
        return self


class Body:
    def __init__(self, doc, name):
        self.doc = doc
        self.name = name
        self.body = doc.addObject("PartDesign::Body", name)
        self.xy = [f for f in self.body.Origin.OriginFeatures if f.Role == "XY_Plane"][0]

    def _new(self, type_id, name):
        """New feature; if another body already uses the label, suffix it with this body's name
        (instead of FreeCAD's Plate001, Plate002...)."""
        obj = self.body.newObject(type_id, name)
        if obj.Label != name:
            obj.Label = f"{name}_{self.name}"
        return obj

    def sketch(self, name, origin, normal, xdir):
        """Sketch on the plane through 'origin' with the given normal; sketch X = xdir."""
        n, x = V(normal).normalize(), V(xdir).normalize()
        pl = App.Placement(origin, App.Rotation(x, n.cross(x), n, "ZXY"))
        obj = self._new("Sketcher::SketchObject", name)
        obj.AttachmentSupport = [(self.xy, "")]
        obj.MapMode = "FlatFace"
        obj.AttachmentOffset = pl
        return Sketch(obj, pl)

    def _length(self, feat, length, expr):
        feat.Length = length
        if expr:
            feat.setExpression("Length", expr)

    def pad(self, name, sk, length, along_normal=True, expr=None):
        f = self._new("PartDesign::Pad", name)
        f.Profile = sk.obj
        self._length(f, length, expr)
        f.Reversed = not along_normal
        return f

    def pocket(self, name, sk, length=None, along_normal=False, symmetric=False, expr=None):
        """length None = through all. PartDesign pockets cut against the sketch normal by default."""
        f = self._new("PartDesign::Pocket", name)
        f.Profile = sk.obj
        if length is None:
            f.Type = "ThroughAll"
        else:
            self._length(f, length, expr)
        if symmetric:
            f.SideType = "Symmetric"
        else:
            f.Reversed = along_normal
        return f

    def hole(self, name, sk, diameter, csk_diameter=None, csk_angle=90.0, depth=None,
             cbore_diameter=None, cbore_depth=None):
        """PartDesign Hole at each circle centre of the sketch, drilled against the sketch
        normal (put the sketch on the entry face, normal pointing out of the material)."""
        self.doc.recompute()            # the Hole needs a computed base feature
        f = self._new("PartDesign::Hole", name)
        f.Profile = sk.obj
        f.Threaded = False
        f.ThreadType = "None"
        f.Diameter = diameter
        if depth is None:
            f.DepthType = "ThroughAll"
        else:
            f.DepthType = "Dimension"
            f.Depth = depth
        if csk_diameter:
            f.HoleCutType = "Countersink"
            f.HoleCutDiameter = csk_diameter
            f.HoleCutCountersinkAngle = csk_angle
        if cbore_diameter:              # counterbore for flat-under-head screws (cylinder / pan head)
            f.HoleCutType = "Counterbore"
            f.HoleCutDiameter = cbore_diameter
            f.HoleCutDepth = cbore_depth
        return f

    def fillet(self, name, radius, pick):
        """PartDesign Fillet on the straight edges of the current tip for which pick(p0, p1) is true."""
        self.doc.recompute()
        tip = self.body.Tip
        edges = [f"Edge{i + 1}" for i, e in enumerate(tip.Shape.Edges)
                 if len(e.Vertexes) == 2 and e.Curve.TypeId == "Part::GeomLine"
                 and pick(e.Vertexes[0].Point, e.Vertexes[1].Point)]
        if not edges:
            raise ValueError(f"fillet {name}: no edge picked")
        f = self._new("PartDesign::Fillet", name)
        f.Base = (tip, edges)
        f.Radius = radius
        return f

    def loft_cut(self, name, sk, sections):
        """Ruled subtractive loft from sketch sk through the sketches in sections (e.g. a bezel)."""
        f = self._new("PartDesign::SubtractiveLoft", name)
        f.Profile = sk.obj
        f.Sections = [x.obj for x in sections]
        f.Ruled = True
        return f

    def chamfer(self, name, size, pick):
        """PartDesign Chamfer on the straight edges of the current tip for which pick(p0, p1) is
        true (p0, p1 = end points). Edges are picked by geometry: rerun the script after edits."""
        self.doc.recompute()
        tip = self.body.Tip
        edges = [f"Edge{i + 1}" for i, e in enumerate(tip.Shape.Edges)
                 if len(e.Vertexes) == 2 and e.Curve.TypeId == "Part::GeomLine"
                 and pick(e.Vertexes[0].Point, e.Vertexes[1].Point)]
        if not edges:
            raise ValueError(f"chamfer {name}: no edge picked")
        f = self._new("PartDesign::Chamfer", name)
        f.Base = (tip, edges)
        f.Size = size
        return f

    @property
    def shape(self):
        return self.body.Shape


def check_sketches(doc):
    """Solve every sketch, return the ones that are not fully constrained or fail."""
    bad = []
    for o in doc.Objects:
        if o.TypeId == "Sketcher::SketchObject":
            if o.solve() != 0 or not getattr(o, "FullyConstrained", True):
                bad.append(o.Name)
    return bad


def same_shape(a, b, tol=1e-2):
    """Volumes equal and full overlap (within tol mm3)."""
    return abs(a.Volume - b.Volume) < tol and abs(a.common(b).Volume - a.Volume) < tol


# ---- editable sketches: dimensions as named constraints bound to the spreadsheet ----------------
def editable_sketch(body, name, z_expr=None):
    """Sketch on the body's XY plane (body local frame), optionally lifted by a spreadsheet expression.
    Its geometry is fully constrained by named dimensions (edit them in FreeCAD, or the spreadsheet)."""
    xy = [f for f in body.Origin.OriginFeatures if f.Role == "XY_Plane"][0]
    sk = body.newObject("Sketcher::SketchObject", name)
    sk.AttachmentSupport = [(xy, "")]
    sk.MapMode = "FlatFace"
    if z_expr:
        sk.setExpression(".AttachmentOffset.Base.z", z_expr)
    return sk

def _named(sk, constraint, name, expr):
    i = sk.addConstraint(constraint)
    sk.renameConstraint(i, name)
    if expr:
        sk.setExpression(f".Constraints.{name}", expr)
    return i

def dim_rect(sk, tag, x0, y0, w, h, ex_x=None, ex_y=None, ex_w=None, ex_h=None):
    """Rectangle fully constrained by 4 named dimensions: corner (tag_x, tag_y) from the sketch
    origin, width tag_w, height tag_h - each optionally bound to a spreadsheet expression."""
    g = sk.GeometryCount
    pts = [V(x0, y0, 0), V(x0 + w, y0, 0), V(x0 + w, y0 + h, 0), V(x0, y0 + h, 0)]
    for a, b in zip(pts, pts[1:] + pts[:1]):
        sk.addGeometry(Part.LineSegment(a, b))
    for i in range(4):
        sk.addConstraint(Sketcher.Constraint("Coincident", g + i, 2, g + (i + 1) % 4, 1))
    sk.addConstraint(Sketcher.Constraint("Horizontal", g))
    sk.addConstraint(Sketcher.Constraint("Horizontal", g + 2))
    sk.addConstraint(Sketcher.Constraint("Vertical", g + 1))
    sk.addConstraint(Sketcher.Constraint("Vertical", g + 3))
    _named(sk, Sketcher.Constraint("DistanceX", -1, 1, g, 1, x0), f"{tag}_x", ex_x)
    _named(sk, Sketcher.Constraint("DistanceY", -1, 1, g, 1, y0), f"{tag}_y", ex_y)
    _named(sk, Sketcher.Constraint("DistanceX", g, 1, g, 2, w), f"{tag}_w", ex_w)
    _named(sk, Sketcher.Constraint("DistanceY", g + 1, 1, g + 1, 2, h), f"{tag}_h", ex_h)

def dim_slot_y(sk, tag, cx, cy, length, width, ex_cx=None, ex_cy=None, ex_len=None, ex_w=None):
    """Rounded slot along y (2 vertical lines + 2 half circles), fully constrained by named
    dimensions: centre (tag_cx, tag_cy), overall length tag_len, width tag_w (spreadsheet-bound)."""
    r, st = width / 2, length - width
    y0, y1 = cy - st / 2, cy + st / 2
    g = sk.GeometryCount
    sk.addGeometry(Part.LineSegment(V(cx + r, y0, 0), V(cx + r, y1, 0)))                       # g   right
    sk.addGeometry(Part.ArcOfCircle(Part.Circle(V(cx, y1, 0), V(0, 0, 1), r), 0, math.pi))     # g+1 top
    sk.addGeometry(Part.LineSegment(V(cx - r, y1, 0), V(cx - r, y0, 0)))                       # g+2 left
    sk.addGeometry(Part.ArcOfCircle(Part.Circle(V(cx, y0, 0), V(0, 0, 1), r), math.pi, 2 * math.pi))  # g+3 bottom
    sk.addConstraint(Sketcher.Constraint("Tangent", g, 2, g + 1, 1))
    sk.addConstraint(Sketcher.Constraint("Tangent", g + 1, 2, g + 2, 1))
    sk.addConstraint(Sketcher.Constraint("Tangent", g + 2, 2, g + 3, 1))
    sk.addConstraint(Sketcher.Constraint("Tangent", g + 3, 2, g, 1))
    sk.addConstraint(Sketcher.Constraint("Vertical", g))
    sk.addConstraint(Sketcher.Constraint("Equal", g + 1, g + 3))
    _named(sk, Sketcher.Constraint("Diameter", g + 1, width), f"{tag}_w", ex_w)
    _named(sk, Sketcher.Constraint("DistanceY", g + 3, 3, g + 1, 3, st), f"{tag}_st",
           f"({ex_len}) - ({ex_w})" if ex_len and ex_w else None)
    _named(sk, Sketcher.Constraint("DistanceX", -1, 1, g + 1, 3, cx), f"{tag}_cx", ex_cx)
    _named(sk, Sketcher.Constraint("DistanceY", -1, 1, g + 3, 3, y0), f"{tag}_y0",
           f"({ex_cy}) - (({ex_len}) - ({ex_w})) / 2" if ex_cy and ex_len and ex_w else None)
