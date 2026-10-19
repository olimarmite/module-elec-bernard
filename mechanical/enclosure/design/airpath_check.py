# -*- coding: utf-8 -*-
"""
airpath_check — contrôle GÉNÉRIQUE de topologie d'air sur les STL imprimés.

Pourquoi : les vérifications par sondes ponctuelles (verify.py,
verify_compact.py) ne testent que les endroits auxquels on a pensé. Elles ont
laissé passer (a) l'absence totale de parois d'évent du module rev C et
(b) le court-circuit U-bas -> conduit plancher des tours rev A/B.

Méthode (indépendante des scripts de construction : on lit ce qui sera imprimé) :
  1. voxelisation des STL (parité de rayons le long de y) ;
  2. bouchons déclarés (HP dans sa découpe, vis dans leurs trous) = solide ;
     zones perméables déclarées (claies à fentes) = air ;
  3. BFS 6-connexe depuis l'arrière de la membrane jusqu'à l'extérieur :
     longueur du plus court chemin d'air (norme L1, majorant du chemin réel),
     volume d'air enclos, et point de sortie atteint.
  4. assert : chemin >= longueur attendue * tolérance, sortie = sortie prévue.

Usage : python3 airpath_check.py [all|revB|revC|revA]   (numpy seul ; all = revB + revC,
        revA = archive connue défectueuse, à lancer explicitement)
Sortie : airpath_log.txt ; code retour non nul si un design échoue.
"""
import os, struct, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
LOG = []
def log(s=""):
    print(s, flush=True); LOG.append(str(s))

# ------------------------------------------------------------------ STL
def load_stl(fn):
    d = open(fn, "rb").read()
    n = struct.unpack("<I", d[80:84])[0]
    a = np.frombuffer(d[84:84 + 50 * n],
                      dtype=np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")]))
    return a["v"].astype(np.float64)

def voxelize(tris, origin, shape, dx):
    """Solid occupancy by ray parity along +y for every (x,z) column centre.
    Column centres are offset by an irrational fraction so rays never graze
    the (mostly integer-mm) CAD edges."""
    nx, ny, nz = shape
    ox, oy, oz = origin
    eps = 0.0137
    xc = ox + (np.arange(nx) + 0.5 + eps) * dx
    zc = oz + (np.arange(nz) + 0.5 + eps * 1.7) * dx
    hits = [[] for _ in range(nx * nz)]
    A = tris[:, 0]; B = tris[:, 1]; C = tris[:, 2]
    for t in range(len(tris)):
        a, b, c = A[t], B[t], C[t]
        x0, x1 = min(a[0], b[0], c[0]), max(a[0], b[0], c[0])
        z0, z1 = min(a[2], b[2], c[2]), max(a[2], b[2], c[2])
        i0 = max(0, int(np.ceil((x0 - ox) / dx - 0.5 - eps)))
        i1 = min(nx - 1, int(np.floor((x1 - ox) / dx - 0.5 - eps)))
        k0 = max(0, int(np.ceil((z0 - oz) / dx - 0.5 - eps * 1.7)))
        k1 = min(nz - 1, int(np.floor((z1 - oz) / dx - 0.5 - eps * 1.7)))
        if i1 < i0 or k1 < k0:
            continue
        X, Z = np.meshgrid(xc[i0:i1 + 1], zc[k0:k1 + 1], indexing="ij")
        # barycentric in the xz projection
        d = (b[2] - c[2]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[2] - c[2])
        if abs(d) < 1e-12:
            continue
        l1 = ((b[2] - c[2]) * (X - c[0]) + (c[0] - b[0]) * (Z - c[2])) / d
        l2 = ((c[2] - a[2]) * (X - c[0]) + (a[0] - c[0]) * (Z - c[2])) / d
        l3 = 1.0 - l1 - l2
        m = (l1 >= 0) & (l2 >= 0) & (l3 >= 0)
        if not m.any():
            continue
        Y = l1 * a[1] + l2 * b[1] + l3 * c[1]
        ii, kk = np.nonzero(m)
        for i, k, y in zip(ii + i0, kk + k0, Y[m]):
            hits[i * nz + k].append(y)
    solid = np.zeros(shape, dtype=bool)
    yc = oy + (np.arange(ny) + 0.5) * dx
    for idx, hs in enumerate(hits):
        if len(hs) < 2:
            continue
        hs = np.sort(np.array(hs))
        i, k = divmod(idx, nz)
        for j in range(0, len(hs) - 1, 2):
            solid[i, (yc > hs[j]) & (yc < hs[j + 1]), k] = True
    return solid

# ------------------------------------------------------------------ helpers
class Grid:
    def __init__(self, lo, hi, dx):
        self.dx = dx
        self.o = np.array(lo, float)
        self.shape = tuple(int(np.ceil((h - l) / dx)) for l, h in zip(lo, hi))
        self.c = [self.o[a] + (np.arange(self.shape[a]) + 0.5) * dx for a in range(3)]
    def box(self, x0, y0, z0, x1, y1, z1):
        X, Y, Z = np.meshgrid(*self.c, indexing="ij", sparse=True)
        return (X > x0) & (X < x1) & (Y > y0) & (Y < y1) & (Z > z0) & (Z < z1)
    def cyl_y(self, xc, zc, r, y0, y1):
        X, Y, Z = np.meshgrid(*self.c, indexing="ij", sparse=True)
        return ((X - xc) ** 2 + (Z - zc) ** 2 < r * r) & (Y > y0) & (Y < y1)
    def cyl_x(self, yc, zc, r, x0, x1):
        X, Y, Z = np.meshgrid(*self.c, indexing="ij", sparse=True)
        return ((Y - yc) ** 2 + (Z - zc) ** 2 < r * r) & (X > x0) & (X < x1)
    def cyl_z(self, xc, yc, r, z0, z1):
        X, Y, Z = np.meshgrid(*self.c, indexing="ij", sparse=True)
        return ((X - xc) ** 2 + (Y - yc) ** 2 < r * r) & (Z > z0) & (Z < z1)

def driver_plug(g, cx, cz, y_fl0, y_fl1, y_scr0, y_scr1):
    """The driver seals its cutout with its FLANGE only (disc r=44.25, thickness from the
    STEP: 2 mm), plus 4 screws on the 93.3 circle at 45 deg. Deliberately NOT a generous
    disc: a groove or recess wider than the flange must show up as a leak."""
    m = g.cyl_y(cx, cz, 44.25, y_fl0, y_fl1)
    for ang in (45, 135, 225, 315):
        a = np.radians(ang)
        m = m | g.cyl_y(cx + 46.65 * np.cos(a), cz + 46.65 * np.sin(a), 2.2, y_scr0, y_scr1)
    return m

def shift_or(f):
    g = f.copy()
    g[1:] |= f[:-1]; g[:-1] |= f[1:]
    g[:, 1:] |= f[:, :-1]; g[:, :-1] |= f[:, 1:]
    g[:, :, 1:] |= f[:, :, :-1]; g[:, :, :-1] |= f[:, :, 1:]
    return g

def flood(air, seed, maxit=100000):
    """BFS wavefront; returns distance (in cells, -1 = unreached)."""
    dist = np.full(air.shape, -1, dtype=np.int32)
    front = seed & air
    dist[front] = 0
    seen = front.copy()
    n = 0
    while front.any() and n < maxit:
        n += 1
        nxt = shift_or(front) & air & ~seen
        dist[nxt] = n
        seen |= nxt
        front = nxt
    return dist

# ------------------------------------------------------------------ check
def check(cfg):
    log("=" * 70)
    log("%s — %s" % (cfg["name"], cfg["desc"]))
    g = Grid(cfg["lo"], cfg["hi"], cfg["dx"])
    solid = np.zeros(g.shape, dtype=bool)
    for fn in cfg["stl"]:
        solid |= voxelize(load_stl(os.path.join(HERE, fn)), g.o, g.shape, g.dx)
    log("  grille %s @ %.1f mm, solide %.0f cm3" % (g.shape, g.dx, solid.sum() * g.dx ** 3 / 1e3))
    for tag, m in cfg["plugs"](g):
        solid |= m
    for tag, m in cfg["permeable"](g):
        solid &= ~m
    air = ~solid
    outside = np.zeros(g.shape, dtype=bool)
    outside[0] = outside[-1] = True
    outside[:, 0] = outside[:, -1] = True
    outside[:, :, 0] = outside[:, :, -1] = True
    src = cfg["source"](g) & air
    assert src.any(), "source region has no air cells"
    dist = flood(air, src)
    reach = dist >= 0
    escaped = (reach & outside).any()
    ok = True
    if not escaped:
        log("  sortie : AUCUNE (volume clos) — volume d'air relié %.3f L" % (reach.sum() * g.dx ** 3 / 1e6))
        ok = cfg["expect_path_mm"] is None
    else:
        # first exit reached = shortest path from the driver rear to the outside
        # enclosed air = reached cells that are inside the part's bounding box
        inner = cfg["inner"](g)
        # exit point = first reached cell outside the part envelope
        dout = np.where(reach & ~inner, dist, 1 << 30)
        L = float(dout.min()) * g.dx
        idx = np.unravel_index(int(np.argmin(dout)), g.shape)
        pt = tuple(float(g.c[a][idx[a]]) for a in range(3))
        log("  plus court chemin d'air arrière-membrane -> hors enveloppe : %.0f mm (L1)" % L)
        log("  point où l'air quitte l'enveloppe : x=%.0f y=%.0f z=%.0f" % pt)
        log("  air relié à l'arrière de la membrane (dans l'enveloppe) : %.3f L"
            % ((reach & inner).sum() * g.dx ** 3 / 1e6))
        exp = cfg["expect_path_mm"]
        if exp is None:
            log("  attendu : volume clos -> FUITE")
            ok = False
        else:
            ok = L >= exp * cfg.get("tol", 0.85)
            log("  attendu : >= %.0f mm (%.0f %% de %.0f mm)  ->  %s"
                % (exp * cfg.get("tol", 0.85), 100 * cfg.get("tol", 0.85), exp, "OK" if ok else "COURT-CIRCUIT"))
            ex = cfg.get("expect_exit")
            if ex is not None:
                inside_exit = all(ex[a][0] <= pt[a] <= ex[a][1] for a in range(3))
                log("  sortie dans la zone prévue %s : %s" % (ex, inside_exit))
                ok = ok and inside_exit
    log("  => %s" % ("PASS" if ok else "FAIL"))
    return ok

# ------------------------------------------------------------------ designs
def tower(name, stl, desc, rods):
    # tower: x 0..140, y 0..128 (front y=0), z 0..430 ; driver axis y at x=70, z=378
    return dict(
        name=name, desc=desc, stl=stl, dx=2.0,
        lo=(-6.0, -6.0, -6.0), hi=(146.0, 134.0, 436.0),
        plugs=lambda g: [("HP (collerette r44.25 sur la face avant) + 4 vis", driver_plug(g, 70.0, 378.0, -2.1, 0.1, -3.0, 7.0)),
                         ("passe-fil du panneau toit", g.cyl_z(108.0, 16.0, 5.0, 420.0, 437.0)),
                         ("vis du panneau toit", np.any([g.cyl_z(bx, by, 2.6, 415.0, 437.0) for (bx, by) in
                                                        [(13.0, 26.0), (127.0, 26.0), (35.0, 70.0), (105.0, 70.0)]], axis=0)),
                         ("tiges M5 dans leurs alésages", np.any([g.cyl_z(rx, ry, 2.7, -7.0, 437.0) for (rx, ry) in rods], axis=0))],
        permeable=lambda g: [],     # claies : traitées ci-dessous (chemin en ligne)
        source=lambda g: g.cyl_y(70.0, 378.0, 30.0, 6.5, 12.0),
        inner=lambda g: g.box(0, 0, 0, 140, 128, 430),
        expect_path_mm=1069.0 - 276.0 + 46.0,   # junction->mouth (L - offset) + pocket
        tol=0.85,
        expect_exit=((7.0, 133.0), (-2.5, 1.0), (3.0, 51.0)),
    )

def tower_permeable(g, webs):
    # slit field only: slits are 60 mm long centred on x=70 (x 40..100), per channel depth
    return [("claies", g.box(40.0, y0, z - 0.1, 100.0, y1, z + 3.3)) for (z, y0, y1) in webs]

DESIGNS = {}
_tB = tower("revB", ["ND91_TL_revB_shell_full.stl", "ND91_TL_revB_roof_panel.stl"],
            "tour TL zéro-retouche (claies imprimées)",
            rods=[(6.0, 6.0), (134.0, 6.0), (6.0, 122.0), (134.0, 122.0)])
_webs = [(74.0 + 24.0 * k, 6.0, 18.0) for k in range(11)] + \
        [(z, 22.0, 43.0) for z in (110.0, 170.0, 230.0, 290.0)] + \
        [(z, 47.0, 77.0) for z in (110.0, 170.0, 230.0)]
_tB["permeable"] = lambda g: tower_permeable(g, _webs) + \
    [("claies col HH", g.box(54.0, 100.0, 311.9, 118.0, 110.0, 321.3))]
DESIGNS["revB"] = _tB
DESIGNS["revA"] = tower("revA", ["revA_archive/ND91_TL_shell_full.stl", "revA_archive/ND91_TL_roof_panel.stl"],
                        "tour TL ouate (archive)",
                        rods=[(30, 3.0), (110, 3.0), (30, 125.0), (110, 125.0), (3.0, 64.0), (137.0, 64.0)])

DESIGNS["revC"] = dict(
    name="revC", desc="module BR compact Bernard",
    stl=["compact_bernard/ND91_compact_module.stl"], dx=1.0,
    lo=(4.0, 39.0, 7.0), hi=(156.0, 158.0, 120.0),
    plugs=lambda g: [("HP (collerette r44.25 dans son lamage y150..152) + 4 vis", driver_plug(g, 80.0, 65.0, 149.9, 152.1, 144.0, 153.0)),
                     ("vis M3 latérales", np.any([g.cyl_x(yc, zc, 2.0, 5.0, 15.0) | g.cyl_x(yc, zc, 2.0, 145.0, 155.0)
                                                   for yc in (130.0, 70.0) for zc in (40.0, 90.0)], axis=0))],
    permeable=lambda g: [],
    source=lambda g: g.cyl_y(80.0, 65.0, 30.0, 138.0, 144.0) & ~g.cyl_y(80.0, 65.0, 17.5, 0, 200),
    inner=lambda g: g.box(10.5, 45.0, 13.0, 149.5, 152.0, 114.0),
    # expected = port centreline written by build_compact.py (geometry.json)
    expect_path_mm=1e3 * sum(sg["L_m"] for sg in __import__("json").load(
        open(os.path.join(HERE, "compact_bernard", "geometry.json")))["port_segments"]),
    tol=0.85,
    expect_exit=((124.0, 144.0), (151.0, 154.0), (65.0, 97.0)),   # the exit slot
)

_wires = lambda g: np.any([g.cyl_z(wx, 128.0, 0.9, 5.0, 20.0) for wx in (75.0, 85.0)], axis=0)
DESIGNS["revD"] = dict(
    name="revD", desc="caisse close stade (monobloc) — HP + fils en place",
    stl=["revD/ND91_revD_module.stl"], dx=1.0,
    lo=(4.0, 40.0, 7.0), hi=(156.0, 150.0, 120.0),
    plugs=lambda g: [("HP (collerette r44.25 sur la face plateau y146..148)", driver_plug(g, 80.0, 65.0, 145.9, 148.1, 139.0, 148.1)),
                     ("fils Ø1,5 dans leurs trous Ø1,8 (jeu résiduel non voxelisable, cf. sim1d)", _wires(g))],
    permeable=lambda g: [],
    source=lambda g: g.cyl_y(80.0, 65.0, 30.0, 130.0, 137.0) & ~g.cyl_y(80.0, 65.0, 17.5, 0, 200),
    inner=lambda g: g.box(10.5, 45.0, 13.0, 149.5, 146.0, 114.0),
    expect_path_mm=None,          # sealed box: no air path to the outside
)
DESIGNS["revD-sansfils"] = dict(DESIGNS["revD"], name="revD-sansfils",
    desc="MUTATION : fils absents (doit FUIR)",
    plugs=lambda g: DESIGNS["revD"]["plugs"](g)[:1])

if __name__ == "__main__":
    which = sys.argv[1] if len(sys.argv) > 1 else "all"
    # "all" = designs to be printed; revA is an archive with known defects (run it explicitly)
    names = ["revB", "revC", "revD"] if which == "all" else [which]
    res = {n: check(DESIGNS[n]) for n in names}
    log("=" * 70)
    log("BILAN : " + ", ".join("%s %s" % (n, "PASS" if r else "FAIL") for n, r in res.items()))
    with open(os.path.join(HERE, "airpath_log.txt" if which == "all" else "airpath_log_%s.txt" % which), "w") as fh:
        fh.write("\n".join(LOG) + "\n")
    sys.exit(0 if all(res.values()) else 1)
