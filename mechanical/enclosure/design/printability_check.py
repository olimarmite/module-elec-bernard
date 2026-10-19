# -*- coding: utf-8 -*-
"""
printability_check — porte-à-faux d'un STL dans une orientation d'impression donnée.

Une facette est en porte-à-faux si elle regarde vers le plateau avec un angle > 45° par
rapport à la verticale (composante de la normale vers le plateau > cos 45° + tolérance),
hors facettes posées sur le plateau. Les zones en porte-à-faux sont regroupées ; chacune
est jugée sur sa portée de pont (plus petite emprise dans le plan) : <= 5 mm = OK
(fonds de trous borgnes, trous horizontaux, faîte), au-delà = FAIL.

Usage : python3 printability_check.py fichier.stl axe(x|y|z) bed_value up(+1|-1) [portée_max_mm=5]
  ex. module rev D, bafflre sur le plateau : ... ND91_revD_module.stl y 146 -1
"""
import sys
import numpy as np
sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__)))
from airpath_check import load_stl

def check(fn, axis, bed, up, max_area=20.0, tol_deg=1.0):
    T = load_stl(fn)
    a = "xyz".index(axis)
    n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    area = 0.5 * np.linalg.norm(n, axis=1)
    nn = n / np.maximum(2 * area[:, None], 1e-12)
    down = -up * nn[:, a]                         # component of the normal towards the bed
    cen = T.mean(axis=1)
    on_bed = np.all(np.abs(T[:, :, a] - bed) < 0.05, axis=1)
    lim = np.cos(np.radians(45.0 - tol_deg))
    bad = (down > lim) & ~on_bed & (area > 1e-9)
    A = area[bad].sum()
    lo = cen[bad].min(axis=0) if bad.any() else None
    hi = cen[bad].max(axis=0) if bad.any() else None
    # height above bed of the worst offenders
    h = up * (cen[bad, a] - bed) if bad.any() else np.array([])
    return A, bad.sum(), lo, hi, h, area[on_bed].sum()

def clusters(T, mask):
    """Connected groups of flagged facets (sharing a vertex)."""
    idx = np.flatnonzero(mask)
    key = {}
    parent = list(range(len(idx)))
    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]; i = parent[i]
        return i
    for k, f in enumerate(idx):
        for v in T[f]:
            kv = tuple(np.round(v, 3))
            if kv in key:
                parent[find(k)] = find(key[kv])
            else:
                key[kv] = k
    groups = {}
    for k in range(len(idx)):
        groups.setdefault(find(k), []).append(idx[k])
    return list(groups.values())

if __name__ == "__main__":
    fn, axis, bed, up = sys.argv[1], sys.argv[2], float(sys.argv[3]), int(sys.argv[4])
    max_span = float(sys.argv[5]) if len(sys.argv) > 5 else 5.0
    T = load_stl(fn)
    a = "xyz".index(axis)
    n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    area = 0.5 * np.linalg.norm(n, axis=1)
    nn = n / np.maximum(2 * area[:, None], 1e-12)
    down = -up * nn[:, a]
    on_bed = np.all(np.abs(T[:, :, a] - bed) < 0.05, axis=1)
    bad = (down > np.cos(np.radians(44.0))) & ~on_bed & (area > 1e-9)
    print("%s : surface sur le plateau %.0f mm2 ; facettes > 45° : %.1f mm2" % (fn, area[on_bed].sum(), area[bad].sum()))
    ok = area[on_bed].sum() > 100
    other = [i for i in range(3) if i != a]
    for g in sorted(clusters(T, bad), key=lambda g: -area[g].sum()):
        pts = T[g].reshape(-1, 3)
        ext = pts.max(0) - pts.min(0)
        span = min(ext[other[0]], ext[other[1]])
        h = up * (pts[:, a].mean() - bed)
        good = span <= max_span
        ok = ok and good
        if not good or area[g].sum() > 5:
            print("  zone %5.1f mm2 à %5.1f mm du plateau, emprise %.1f x %.1f mm -> portée de pont %.1f mm %s"
                  % (area[g].sum(), h, ext[other[0]], ext[other[1]], span, "ok" if good else "TROP LARGE"))
    print("  -> %s (pont admis <= %.0f mm)" % ("PASS" if ok else "FAIL", max_span))
    sys.exit(0 if ok else 1)
