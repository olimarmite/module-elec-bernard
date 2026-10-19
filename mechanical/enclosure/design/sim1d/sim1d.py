# -*- coding: utf-8 -*-
"""
sim1d — moteur 1D de référence pour l'enceinte ND91-4 (version 2).

Chaque nombre publié (RAPPORT.md, READMEs) trace vers ce script et ses sorties
(CSV + sim1d_log.txt dans ce dossier). numpy non requis.

v2 (reprise) — ce qui change par rapport à v1 :
  * la géométrie n'est plus recopiée à la main : rev B est lue dans le dictionnaire P
    de design/build_enclosure.py, rev C dans compact_bernard/geometry.json (écrit par
    build_compact.py, volumes mesurés sur le CAD, HP réel déduit) ;
  * ligne rev B en sections ÉTAGÉES réelles (stub / P2 / U bas / P3 / U haut / P4 /
    conduit plancher / bouche) + chambre du HP (compliance au nœud de jonction, absente
    en v1) + claies modélisées une à une (impédance exacte de fente visqueuse) +
    résonateur de Helmholtz (absent en v1) ;
  * pertes de paroi de Kirchhoff (couche limite visco-thermique) au lieu d'une constante
    arbitraire ; correction de bout intérieur des évents ; pertes de caisse QL ;
  * somme en champ lointain avec la vraie distance membrane / bouche (axe HP, 1 m) ;
  * métriques : F3 = plus haute fréquence < 200 Hz sous ref-3 dB (+1 pas), référence =
    même HP sur baffle infini 200-400 Hz ; ondulation mesurée AU-DESSUS de 1,5·F3
    (v1 cherchait le « creux » dès 60 Hz, donc mesurait la coupure) ;
  * comparaison BR / TL à VOLUME INTÉRIEUR TOTAL égal (v1 ne comptait pas le volume de
    l'évent : jusqu'à 1,2 L d'évent pour « 1,09 L ») ;
  * validations C (bass-reflex vs Thiele 4e ordre) et D (tuyau quart d'onde) ajoutées.

Usage:  python3 sim1d.py
"""
import ast, cmath, json, math, os

HERE = os.path.dirname(os.path.abspath(__file__))
DESIGN = os.path.dirname(HERE)
OUT = HERE

# ---------------------------------------------------------------- HP params
# Source: ND91-4_data/TEXT/ND91-4_dats.txt (mesures DATS), croisees avec la spec.
Re = 4.28; Le = 0.832e-3; Bl = 4.59; Mms = 4.8e-3; Cms = 0.96e-3; Qms = 4.24
Fs = 74.0; Sd = 30.4e-4; Xmax = 4.6e-3
RHO = 1.204; CS = 343.0; RHC2 = RHO * CS * CS
NU = 1.5e-5; MU = 1.81e-5; GAMMA = 1.4; PR = 0.71
Rms = 2 * math.pi * Fs * Mms / Qms
Vas_stated = 1.4e-3
Vas = RHC2 * Sd * Sd * Cms            # 1,26 L : le moteur est construit sur (Mms, Cms)
Qes = 2 * math.pi * Fs * Mms * Re / Bl ** 2
Qts = Qes * Qms / (Qes + Qms)

# ---------------------------------------------------------------- elements
def Zm_free(f):
    w = 2 * math.pi * f
    return complex(Rms, w * Mms - 1.0 / (w * Cms))

def Ze(f, le=Le):
    return complex(Re, 2 * math.pi * f * le)

def solve_driver(f, Za, Vg=2.83, le=Le):
    """Rear acoustic load Za (Pa.s/m3) -> cone velocity v, current I."""
    Zm = Zm_free(f) + Sd * Sd * Za
    v = Bl * Vg / (Ze(f, le) * Zm + Bl * Bl)
    I = (Vg - Bl * v) / Ze(f, le)
    return v, I

def kirchhoff_alpha(w, S, perim):
    """Visco-thermal boundary-layer attenuation (Np/m) of a duct (wide-duct limit)."""
    return (perim / (2.0 * S)) * math.sqrt(w * NU / 2.0) / CS * (1.0 + (GAMMA - 1.0) / math.sqrt(PR))

def tube(w, L, S, perim=None, extra_alpha=0.0, cmul=1.0):
    if perim is None:
        perim = 2 * math.sqrt(math.pi * S)
    a = kirchhoff_alpha(w, S, perim)
    gam = complex(a + extra_alpha, w / (CS * cmul) + a)
    Zc = RHO * CS * cmul / S
    ch, sh = cmath.cosh(gam * L), cmath.sinh(gam * L)
    return ((ch, Zc * sh), (sh / Zc, ch))

def series(Z):
    return ((1.0, Z), (0.0, 1.0))

def shunt(Y):
    return ((1.0, 0.0), (Y, 1.0))

def mm(A, B):
    return ((A[0][0] * B[0][0] + A[0][1] * B[1][0], A[0][0] * B[0][1] + A[0][1] * B[1][1]),
            (A[1][0] * B[0][0] + A[1][1] * B[1][0], A[1][0] * B[0][1] + A[1][1] * B[1][1]))

def chain(elems):
    M = ((1.0, 0.0), (0.0, 1.0))
    for e in elems:
        M = mm(M, e)
    return M

def rad_impedance(w, S):
    """Baffled piston, low-ka expansion (mass end correction 8a/3pi)."""
    a = math.sqrt(S / math.pi)
    ka = w * a / CS
    return RHO * CS / S * complex(ka * ka / 2.0, 8.0 * ka / (3.0 * math.pi))

def end_mass(w, S, k=0.61):
    """Inner (unflanged) end correction as a series acoustic mass."""
    return complex(0.0, w * RHO * k * math.sqrt(S / math.pi) / S)

def slit_plate(w, n, width, length, t):
    """Exact viscous-slit impedance (Crandall/Stinson, thermal effects neglected) of a plate
    with n parallel slits (width x length), thickness t. Valid from the Poiseuille limit
    (R = 12 mu t / (n w^3 l)) up to the boundary-layer regime."""
    Sopen = n * width * length
    teff = t + width                      # end corrections ~ w/2 per side
    kv = cmath.sqrt(complex(0.0, w / NU))
    x = kv * width / 2.0
    F = 1.0 - cmath.tanh(x) / x
    return complex(0.0, w * RHO * teff) / (Sopen * F)

def compliance_Y(w, V):
    return complex(0.0, w * V / RHC2)

# ---------------------------------------------------------------- generic loads
class Load:
    """Rear load seen by the cone: Za and the transfer T = U_out / U_rear for each radiating
    opening (list of (T, distance offset in m from the cone along the listening axis))."""

def load_sealed(f, Vb, QL=None):
    w = 2 * math.pi * f
    Y = compliance_Y(w, Vb)
    return 1.0 / Y, []

def load_br(f, Vb, segs, QL=10.0, inner_k=0.61, rad_S=None, fb_hint=None):
    """Bass-reflex: box Vb (+ leak/absorption losses QL at fb_hint), port = list of (L, S)
    segments from the box to the exit, inner end correction, baffled radiation at the exit."""
    w = 2 * math.pi * f
    elems = [series(end_mass(w, segs[0][1], inner_k))]
    for (L, S) in segs:
        elems.append(tube(w, L, S))
    M = chain(elems)
    Sx = rad_S or segs[-1][1]
    Zr = rad_impedance(w, Sx)
    Zin = (M[0][0] * Zr + M[0][1]) / (M[1][0] * Zr + M[1][1])
    Um_per_Uin = 1.0 / (M[1][0] * Zr + M[1][1])
    Y = compliance_Y(w, Vb) + 1.0 / Zin
    if QL:
        wb = 2 * math.pi * (fb_hint or 60.0)
        Y += 1.0 / (QL / (wb * Vb / RHC2))       # parallel loss resistance R = QL / (wb Cab)
    Za = 1.0 / Y
    T = (Za / Zin) * Um_per_Uin
    return Za, [T]

def line_node(f, Vnode, secA, secB, Zr):
    """Junction node (compliance Vnode) between a closed section A and an open section B."""
    MA = chain(secA)
    ZinA = MA[0][0] / MA[1][0]                       # closed end: U_end = 0
    MB = chain(secB)
    ZinB = (MB[0][0] * Zr + MB[0][1]) / (MB[1][0] * Zr + MB[1][1])
    UmB = 1.0 / (MB[1][0] * Zr + MB[1][1])
    w = 2 * math.pi * f
    Y = compliance_Y(w, Vnode) + 1.0 / ZinA + 1.0 / ZinB
    Za = 1.0 / Y
    return Za, (Za / ZinB) * UmB

# ---------------------------------------------------------------- response
def response(loadfn, d_open, Vg=2.83, flo=20.0, fhi=1000.0, n=400, le=Le, r=1.0):
    """On the driver axis at r (half space). d_open = extra path length (m) to each opening."""
    rows = []
    for i in range(n + 1):
        f = flo * (fhi / flo) ** (i / n)
        w = 2 * math.pi * f
        k = w / CS
        Za, Ts = loadfn(f)
        v, I = solve_driver(f, Za, Vg, le)
        Ud = Sd * v
        acc = Ud * cmath.exp(-1j * k * r) / r
        Uo = []
        for T, d in zip(Ts, d_open):
            Uout = -T * Ud                              # rear injects -Ud
            Uo.append(Uout)
            acc += Uout * cmath.exp(-1j * k * (r + d)) / (r + d)
        p = w * RHO * abs(acc) / (2 * math.pi)          # half space
        spl = 20 * math.log10(max(p, 1e-12) / 2e-5)
        x = abs(v) / w
        rows.append(dict(f=f, spl=spl, x=x, I=abs(I), Z=abs(Vg / I), Uo=[abs(u) for u in Uo]))
    return rows

def ref_level(Vg=2.83):
    """Same driver on an infinite baffle (rear load = 0), mean SPL 200-400 Hz (mass-controlled
    band, below the Le roll-off; a 300-1000 Hz reference sits ~2 dB under the real passband
    and flatters every F3)."""
    rows = response(lambda f: (0j, []), [], Vg=Vg, flo=200.0, fhi=400.0, n=40)
    return sum(r["spl"] for r in rows) / len(rows)

REF = None

def analyze(rows, S_open=None):
    ref = REF
    lowband = [r for r in rows if r["f"] <= 200.0]
    below = [r["f"] for r in lowband if r["spl"] < ref - 3.0]
    F3 = rows[0]["f"]
    if below:
        fb_ = max(below)
        nxt = [r["f"] for r in rows if r["f"] > fb_]
        F3 = nxt[0] if nxt else fb_
    band = [r for r in rows if 1.5 * F3 <= r["f"] <= 500.0]
    pk = max(band, key=lambda r: r["spl"])
    dp = min(band, key=lambda r: r["spl"])
    xr = [r for r in rows if 40.0 <= r["f"] <= 200.0]
    xpk = max(xr, key=lambda r: r["x"])
    # r["x"] is the RMS excursion (Vg is RMS); Xmax is a PEAK value -> x_peak = sqrt(2) x_rms
    # (v1 and the first v2 draft compared RMS to Xmax: Vg(Xmax) overstated by sqrt(2))
    VgX = 2.83 * Xmax / (math.sqrt(2) * xpk["x"])
    out = dict(F3=F3, peak=pk["spl"] - ref, peakF=pk["f"], dip=dp["spl"] - ref, dipF=dp["f"],
               VgX=VgX, xF=xpk["f"])
    if S_open:
        # peak opening velocity (m/s, peak) over 30-150 Hz at the Xmax-limited voltage
        u = max(r["Uo"][0] for r in rows if 30.0 <= r["f"] <= 150.0)
        out["v_open"] = u * (VgX / 2.83) * math.sqrt(2) / S_open
    return out

def impedance_rows(loadfn, flo=20.0, fhi=1000.0, n=300):
    out = []
    for i in range(n + 1):
        f = flo * (fhi / flo) ** (i / n)
        Za, _ = loadfn(f)
        _, I = solve_driver(f, Za, 1.0)
        out.append((f, abs(1.0 / I)))
    return out

def imp_features(imp, flo=30.0, fhi=200.0):
    """Peaks and the dip between them (BR/TL acceptance test)."""
    pts = [(f, z) for f, z in imp if flo <= f <= fhi]
    peaks = [pts[i] for i in range(1, len(pts) - 1) if pts[i][1] > pts[i - 1][1] and pts[i][1] > pts[i + 1][1]]
    dips = [pts[i] for i in range(1, len(pts) - 1) if pts[i][1] < pts[i - 1][1] and pts[i][1] < pts[i + 1][1]]
    return peaks, dips

def save_csv(fn, header, rows):
    with open(os.path.join(OUT, fn), "w") as fh:
        fh.write(",".join(header) + "\n")
        for r in rows:
            fh.write(",".join("%.6g" % v for v in r) + "\n")

LOG = []
def log(s=""):
    print(s); LOG.append(str(s))

# ================================================================ VALIDATIONS
def validation_A():
    zma = []
    with open(os.path.join(DESIGN, "..", "ND91-4_data", "ZMA", "ND91-4.zma")) as fh:
        for line in fh:
            if line.startswith("*") or not line.strip():
                continue
            p = line.split()
            zma.append((float(p[0]), float(p[1])))
    rows, pk_s, pk_m, dev = [], (0, 0), (0, 0), []
    for (f, zm) in zma:
        if 10 <= f <= 500:
            Z = abs(Ze(f) + Bl * Bl / Zm_free(f))
            rows.append((f, zm, Z, Z - zm))
            if 40 <= f <= 120:
                pk_m = max(pk_m, (zm, f)); pk_s = max(pk_s, (Z, f))
            if 40 <= f <= 400:
                dev.append(abs(Z - zm))
    save_csv("val_impedance.csv", ["Hz", "zma_ohms", "sim_ohms", "delta"], rows)
    ok = abs(pk_s[0] - pk_m[0]) < 3.0 and abs(pk_s[1] - pk_m[1]) < 3.0
    log("VALIDATION A  impédance à l'air libre vs ZMA : pic %.1f ohm @%.0f Hz (mesure %.1f @%.0f) ;"
        " écart moyen 40-400 Hz %.2f ohm, max %.2f  -> %s"
        % (pk_s[0], pk_s[1], pk_m[0], pk_m[1], sum(dev) / len(dev), max(dev), "PASS" if ok else "FAIL"))
    return ok

def validation_B():
    Vb = 0.7e-3
    fc = Fs * math.sqrt(1 + Vas / Vb); Qtc = Qts * math.sqrt(1 + Vas / Vb)
    rows = response(lambda f: load_sealed(f, Vb), [], le=0.0, flo=20, fhi=1000, n=400)
    ref0 = sum(r["spl"] for r in rows if 400 <= r["f"] <= 1000) / len([1 for r in rows if 400 <= r["f"] <= 1000])
    dev = 0.0
    for r in rows:
        if 30 <= r["f"] <= 300:
            s = complex(0, r["f"] / fc)
            H = s * s / (s * s + s / Qtc + 1)
            dev = max(dev, abs(20 * math.log10(abs(H)) - (r["spl"] - ref0)))
    ok = dev < 0.5
    log("VALIDATION B  clos 0,7 L (Le=0) vs 2e ordre exact (fc %.1f Hz, Qtc %.3f, Vas moteur %.2f L) :"
        " écart max 30-300 Hz %.2f dB  -> %s" % (fc, Qtc, Vas * 1e3, dev, "PASS" if ok else "FAIL"))
    log("              NB : Vas DATS annoncé 1,40 L, Vas déduit de Cms 1,26 L ; le moteur suit (Mms, Cms).")
    return ok

def validation_C():
    """Bass-reflex vs Thiele/Small 4th-order closed form. Short lumped port, no port
    losses except Kirchhoff, box loss QL. fb taken from the simulated impedance dip."""
    Vb, segs, QL = 2.0e-3, [(0.18, 5e-4)], 10.0
    lf = lambda f: load_br(f, Vb, segs, QL=QL, fb_hint=None)
    imp = impedance_rows(lf, 20, 300, 600)
    _, dips = imp_features(imp, 30, 150)
    fb0 = dips[0][0]
    lf = lambda f: load_br(f, Vb, segs, QL=QL, fb_hint=fb0)
    imp = impedance_rows(lf, 20, 300, 600)
    _, dips = imp_features(imp, 30, 150)
    fb = dips[0][0]
    rows = response(lf, [0.0], le=0.0, flo=20, fhi=1000, n=600)
    ref0 = sum(r["spl"] for r in rows if 400 <= r["f"] <= 1000) / len([1 for r in rows if 400 <= r["f"] <= 1000])
    h, a, Qt, Ql = fb / Fs, Vas / Vb, Qts, QL
    T0 = 1.0 / (2 * math.pi * math.sqrt(Fs * fb))
    a1 = (Ql + h * Qt) / (math.sqrt(h) * Ql * Qt)
    a2 = (h + (a + 1 + h * h) * Qt * Ql) / (h * Qt * Ql)
    a3 = (h * Ql + Qt) / (math.sqrt(h) * Qt * Ql)
    dev = 0.0
    for r in rows:
        if 25 <= r["f"] <= 300:
            s = complex(0, 2 * math.pi * r["f"] * T0)
            G = s ** 4 / (s ** 4 + a1 * s ** 3 + a2 * s ** 2 + a3 * s + 1)
            dev = max(dev, abs(20 * math.log10(abs(G)) - (r["spl"] - ref0)))
    ok = dev < 1.0
    log("VALIDATION C  bass-reflex 2 L, évent 5 cm2 x 180 mm (fb simulé %.1f Hz, QL %.0f) vs Thiele 4e ordre :"
        " écart max 25-300 Hz %.2f dB  -> %s" % (fb, QL, dev, "PASS" if ok else "FAIL"))
    return ok

def validation_D():
    """Closed-open uniform pipe: first input-impedance maximum vs c/(4 (L + 0.85 a))."""
    L, S = 1.0, 30e-4
    a = math.sqrt(S / math.pi)
    best = (0.0, 0)
    for i in range(4000):
        f = 60 + i * 0.01
        w = 2 * math.pi * f
        M = tube(w, L, S)
        Zr = rad_impedance(w, S)
        Zin = (M[0][0] * Zr + M[0][1]) / (M[1][0] * Zr + M[1][1])
        best = max(best, (abs(Zin), f))      # driven at the closed end: quarter-wave = |Zin| MAXIMUM
    f_an = CS / (4 * (L + 8 * a / (3 * math.pi)))
    err = (best[1] - f_an) / f_an
    ok = abs(err) < 0.01
    log("VALIDATION D  tuyau 1 m x 30 cm2 ouvert/bafflé : 1er maximum de Zin %.2f Hz vs c/4(L+0,85a) %.2f Hz"
        " (écart %+.2f %%, dispersion de couche limite incluse)  -> %s" % (best[1], f_an, 100 * err, "PASS" if ok else "FAIL"))
    return ok

def validation_E():
    """Slit model: low-frequency limit must equal Poiseuille 12 mu t/(n w^3 l)."""
    n, wd, l, t = 5, 0.6e-3, 0.06, 3.2e-3
    Z = slit_plate(2 * math.pi * 0.5, n, wd, l, t)
    R_p = 12 * MU * (t + wd) / (n * wd ** 3 * l)
    err = (Z.real - R_p) / R_p
    ok = abs(err) < 0.03
    log("VALIDATION E  fente visqueuse, limite basse fréquence vs Poiseuille : %.3g vs %.3g Pa.s/m3 (%+.1f %%) -> %s"
        % (Z.real, R_p, 100 * err, "PASS" if ok else "FAIL"))
    return ok

# ================================================================ rev A / rev B tower
def tower_params():
    s = open(os.path.join(DESIGN, "build_enclosure.py")).read()
    i = s.index("P = {")
    j = s.index("\n}\n", i) + 2
    return ast.literal_eval(s[i + 4:j])

def tower_load(variant):
    """variant: 'revB' (printed slits + Helmholtz) or 'revA' (polyester wadding estimate,
    same geometry, no slits / no HH). Geometry = build_enclosure.py after the reprise fix."""
    P = tower_params()
    mm_ = 1e-3
    Wd = (P["x_i1"] - P["x_i0"]) * mm_
    part = P["part"]
    y_stub0 = P["y_i0"]; y_stub1 = y_stub0 + P["stub_d"]
    y_p2_0 = y_stub1 + part; y_p2_1 = y_p2_0 + P["p2_d"]
    y_p3_0 = y_p2_1 + part; y_p3_1 = y_p3_0 + P["p3_d"]
    y_p4_0 = y_p3_1 + part; y_p4_1 = P["y_i1"]
    S = lambda d: Wd * d * mm_
    perim = lambda d: 2 * (Wd + d * mm_)
    stub_L = (P["z_pock"] - (P["z_duct"] + part)) * mm_
    p2_L = (P["z_pock"] - P["z_ubot"]) * mm_
    ub_h = P["z_ubot"] - (P["z_duct"] + part)
    ub_L = (0.5 * (y_p3_0 + y_p3_1) - 0.5 * (y_p2_0 + y_p2_1)) * mm_
    p3_L = (P["z_utop"] - P["z_ubot"]) * mm_
    ut_h = P["z_utop_ceiling"] - P["z_utop"]
    ut_L = (0.5 * (y_p4_0 + y_p4_1) - 0.5 * (y_p3_0 + y_p3_1)) * mm_
    p4_L = (P["z_utop"] - P["z_duct"]) * mm_
    fl_h = P["z_duct"] - P["z_floor"]
    fl_L = (0.5 * (y_p4_0 + y_p4_1) - P["y_i0"]) * mm_
    mouth_S = (P["mouth_x1"] - P["mouth_x0"]) * fl_h * mm_ * mm_
    wall_L = P["y_i0"] * mm_
    # pocket (driver chamber) volume minus driver displacement (42 cm3 measured on the STEP)
    Vp = ((P["pock_x1"] - P["pock_x0"]) * (P["pock_y1"] - P["pock_y0"]) * (P["pock_top_z0"] - P["z_pock"])
          + (P["pock_x1"] - P["pock_x0"]) * (P["pock_y1"] - P["pock_top_y0"]) * (P["z_int"] - P["pock_top_z0"])) * 1e-9 - 42e-6
    n_sl = lambda d: int((d - 1.0) // P["slit_pitch"])
    stub_webs = []
    z = P["stub_webs_z0"]
    while z + P["plate_t"] <= 320.0:
        stub_webs.append((P["z_pock"] - (z + P["plate_t"] / 2)) * mm_)   # distance from junction
        z += P["stub_webs_step"]
    p2_webs = [(P["z_pock"] - (z + P["plate_t"] / 2)) * mm_ for z in P["p2_webs"]]
    p3_webs = [((z + P["plate_t"] / 2) - P["z_ubot"]) * mm_ for z in P["p3_webs"]]
    # Helmholtz absorber (rev B): cavity + neck duct with two slit plates, opening in the top U
    V_hh = (P["hh_x1"] - P["hh_x0"]) * (P["hh_y1"] - P["hh_y0"]) * (P["hh_z1"] - P["hh_z0"]) * 1e-9
    S_nk = (P["hh_neck_x1"] - P["hh_neck_x0"]) * (P["hh_neck_y1"] - P["hh_neck_y0"]) * 1e-6
    L_nk = (P["hh_z0"] - P["hh_duct_z0"]) * mm_
    n_nk = n_sl(P["hh_neck_y1"] - P["hh_neck_y0"])
    geo = dict(stub_L=stub_L, p2_L=p2_L, ub_L=ub_L, p3_L=p3_L, ut_L=ut_L, p4_L=p4_L, fl_L=fl_L,
               Vp=Vp, V_hh=V_hh, S=dict(stub=S(P["stub_d"]), p2=S(P["p2_d"]), p3=S(P["p3_d"]),
                                     p4=S(y_p4_1 - y_p4_0), mouth=mouth_S),
               n_webs=(len(stub_webs), len(p2_webs), len(p3_webs)),
               d_mouth=(P["dcz"] - 0.5 * (P["z_floor"] + P["z_duct"])) * mm_)

    def seg_with_webs(w, L, d, webs, nsl, wadding):
        """Tube of length L (depth d) with slit plates at the given distances from its start."""
        el, pos = [], 0.0
        ea, cm = wadding if wadding else (0.0, 1.0)
        for xw in sorted(webs):
            el.append(tube(w, xw - pos, S(d), perim(d), ea, cm))
            el.append(series(slit_plate(w, nsl, P["slit_w"] * mm_, P["slit_len"] * mm_, P["plate_t"] * mm_) /
                             1.0))
            pos = xw
        el.append(tube(w, L - pos, S(d), perim(d), ea, cm))
        return el

    def lf(f):
        w = 2 * math.pi * f
        if variant == "revB":
            wadA = wadB = None
            sw, p2w, p3w = stub_webs, p2_webs, p3_webs
        else:
            # rev A wadding: heuristic of v1 kept as an ESTIMATE (alpha ~ f, isothermal c x0.87)
            wad = (0.8 * f / 100.0, 0.87)
            wadA = wadB = wad
            sw, p2w, p3w = [], [], []
        secA = seg_with_webs(w, stub_L, P["stub_d"], sw, n_sl(P["stub_d"]), wadA)
        secB = seg_with_webs(w, p2_L, P["p2_d"], p2w, n_sl(P["p2_d"]), wadB)
        secB.append(tube(w, ub_L, Wd * ub_h * mm_, 2 * (Wd + ub_h * mm_)))
        secB += seg_with_webs(w, p3_L, P["p3_d"], p3w, n_sl(P["p3_d"]), wadB if variant == "revA" else None)
        secB.append(tube(w, ut_L / 2, Wd * ut_h * mm_, 2 * (Wd + ut_h * mm_)))
        if variant == "revB":
            Zp = slit_plate(w, n_nk, P["slit_w"] * mm_, P["slit_len"] * mm_, P["plate_t"] * mm_)
            Z_hh = 2 * Zp + complex(0, w * RHO * (L_nk + 0.85 * math.sqrt(S_nk / math.pi)) / S_nk) \
                + 1.0 / compliance_Y(w, V_hh)
            secB.append(shunt(1.0 / Z_hh))
        secB.append(tube(w, ut_L / 2, Wd * ut_h * mm_, 2 * (Wd + ut_h * mm_)))
        secB.append(tube(w, p4_L, S(y_p4_1 - y_p4_0), perim(y_p4_1 - y_p4_0)))
        secB.append(tube(w, fl_L, Wd * fl_h * mm_, 2 * (Wd + fl_h * mm_)))
        secB.append(tube(w, wall_L, mouth_S))
        Za, T = line_node(f, Vp, secA, secB, rad_impedance(w, mouth_S))
        return Za, [T]
    return lf, geo

def run_tower():
    res = {}
    for tag, desc in (("revA", "ouate (estimation, même géométrie)"), ("revB", "claies + Helmholtz imprimés")):
        lf, geo = tower_load(tag)
        d = math.hypot(1.0, geo["d_mouth"]) - 1.0
        rows = response(lf, [d])
        a = analyze(rows, S_open=geo["S"]["mouth"])
        imp = impedance_rows(lf)
        pk, dp = imp_features(imp, 25, 200)
        res[tag] = (a, geo)
        log("%s TL — %s : F3 %.0f Hz | au-dessus de 1,5·F3 : pic %+.1f dB @%.0f, creux %+.1f dB @%.0f |"
            " Vg(Xmax) %.1f V (@%.0f Hz) | bouche %.1f m/s crête @Xmax"
            % (tag, desc, a["F3"], a["peak"], a["peakF"], a["dip"], a["dipF"], a["VgX"], a["xF"], a["v_open"]))
        log("      impédance 25-200 Hz : pics %s ; creux %s"
            % (", ".join("%.0f Hz/%.0f ohm" % p for p in pk), ", ".join("%.0f Hz/%.1f ohm" % p for p in dp)))
        save_csv("resp_%s.csv" % tag, ["Hz", "SPL_dB_1m_2pi", "x_mm", "I_A", "U_mouth"],
                 [(r["f"], r["spl"], r["x"] * 1e3, r["I"], r["Uo"][0]) for r in rows])
        save_csv("imp_%s.csv" % tag, ["Hz", "Z_ohms"], imp)
    g = res["revB"][1]
    log("      géométrie (build_enclosure.py) : stub %.0f mm/%.1f cm2 | P2 %.0f/%.1f | U bas %.0f | P3 %.0f/%.1f |"
        " U haut %.0f | P4 %.0f/%.1f | plancher %.0f | bouche %.1f cm2 ; chambre HP %.0f cm3 ; HH %.0f cm3 ;"
        " claies %d/%d/%d"
        % (g["stub_L"] * 1e3, g["S"]["stub"] * 1e4, g["p2_L"] * 1e3, g["S"]["p2"] * 1e4, g["ub_L"] * 1e3,
           g["p3_L"] * 1e3, g["S"]["p3"] * 1e4, g["ut_L"] * 1e3, g["p4_L"] * 1e3, g["S"]["p4"] * 1e4,
           g["fl_L"] * 1e3, g["S"]["mouth"] * 1e4, g["Vp"] * 1e6, g["V_hh"] * 1e6, *g["n_webs"]))
    return res

# ================================================================ rev C compact
def revC_geometry():
    G = json.load(open(os.path.join(DESIGN, "compact_bernard", "geometry.json")))
    segs = [(s["L_m"], s["S_m2"]) for s in G["port_segments"]]
    return G["Vb_net_m3"], segs, G

def run_revC(QL=10.0):
    Vb, segs, G = revC_geometry()
    lf0 = lambda f: load_br(f, Vb, segs, QL=None)
    _, dips = imp_features(impedance_rows(lf0, 20, 300, 600), 30, 200)
    fb = dips[0][0] if dips else 70.0
    lf = lambda f: load_br(f, Vb, segs, QL=QL, fb_hint=fb)
    imp = impedance_rows(lf)
    pk, dp = imp_features(imp, 25, 200)
    # port exit (x 134, z 81) vs cone centre (80, 65): 56 mm apart in the baffle plane
    d = math.hypot(1.0, math.hypot(0.054, 0.016)) - 1.0
    rows = response(lf, [d])
    a = analyze(rows, S_open=G["exit_slot_m2"])
    log("revC.2 BR compact (geometry.json : Vb net %.3f L, évent %.0f mm, sections %.1f-%.1f cm2, QL %.0f) :"
        % (Vb * 1e3, 1e3 * sum(s[0] for s in segs), 1e4 * min(s[1] for s in segs), 1e4 * max(s[1] for s in segs), QL))
    log("      fb %.0f Hz | F3 %.0f Hz | au-dessus de 1,5·F3 : pic %+.1f dB @%.0f, creux %+.1f dB @%.0f |"
        " Vg(Xmax) %.1f V (@%.0f Hz) | sortie d'évent %.1f m/s crête @Xmax"
        % (fb, a["F3"], a["peak"], a["peakF"], a["dip"], a["dipF"], a["VgX"], a["xF"], a["v_open"]))
    log("      impédance 25-200 Hz (test d'acceptation) : pics %s ; creux %s"
        % (", ".join("%.0f Hz/%.0f ohm" % p for p in pk), ", ".join("%.0f Hz/%.1f ohm" % p for p in dp)))
    save_csv("resp_revC.csv", ["Hz", "SPL_dB_1m_2pi", "x_mm", "I_A", "U_port"],
             [(r["f"], r["spl"], r["x"] * 1e3, r["I"], r["Uo"][0]) for r in rows])
    save_csv("imp_revC.csv", ["Hz", "Z_ohms"], imp)
    sealed = analyze(response(lambda f: load_sealed(f, Vb), []))
    log("      référence clos même volume : F3 %.0f Hz" % sealed["F3"])
    return a, fb

# ================================================================ BR vs TL at equal total volume
def compare(tl_res):
    log("Comparaison à VOLUME INTÉRIEUR TOTAL égal (caisse + évent + 15 % de parois d'évent) ;")
    log("critères : sortie d'évent <= 10 m/s crête à la tension Xmax, fb >= 55 Hz, Vg(Xmax) >= 4,5 V,")
    log("évent localisé (longueur <= lambda(fb)/8), QL 10 :")
    log("  charge                      V total   Vb net   évent            fb    F3    v évent  VgX")
    for Vt in (1.2e-3, 2.0e-3, 3.0e-3, 5.4e-3):
        best = None
        for S_cm2 in (3, 4, 5, 6, 8, 10, 12, 15, 20):
            S = S_cm2 * 1e-4
            for Lmm in range(40, 701, 20):
                L = Lmm * 1e-3
                Vb = Vt - 1.15 * S * L
                if Vb < 0.3e-3:
                    continue
                lf0 = lambda f, Vb=Vb, S=S, L=L: load_br(f, Vb, [(L, S)], QL=None)
                _, dips = imp_features(impedance_rows(lf0, 30, 200, 160), 35, 190)
                if not dips:
                    continue
                fb = dips[0][0]
                if fb < 55.0 or L > CS / fb / 8.0:
                    continue
                lf = lambda f, Vb=Vb, S=S, L=L, fb=fb: load_br(f, Vb, [(L, S)], QL=10.0, fb_hint=fb)
                a = analyze(response(lf, [0.0], fhi=600.0, n=220), S_open=S)
                if a["v_open"] <= 10.0 and a["VgX"] >= 4.5:
                    if best is None or a["F3"] < best[0]["F3"]:
                        best = (a, Vb, S, L, fb)
        if best:
            a, Vb, S, L, fb = best
            log("  BR évent droit              %.1f L    %.2f L   %4.1f cm2 x %3.0f mm  %3.0f   %3.0f   %4.1f     %.1f V"
                % (Vt * 1e3, Vb * 1e3, S * 1e4, L * 1e3, fb, a["F3"], a["v_open"], a["VgX"]))
        else:
            log("  BR %.1f L : pas de solution aux contraintes" % (Vt * 1e3))
    for tag in ("revB", "revA"):
        a = tl_res[tag][0]
        log("  TL %s (tour construite)    5.4 L    —        bouche 57 cm2        —     %3.0f   %4.1f     %.1f V"
            % (tag, a["F3"], a["v_open"], a["VgX"]))

# ================================================================ run
if __name__ == "__main__":
    log("=" * 78)
    log("sim1d v2 — moteur 1D ND91-4 (référence projet)")
    log("=" * 78)
    log("HP : Fs %.0f Hz, Qts %.3f (Qes %.3f, Qms %.2f), Vas moteur %.2f L (DATS annoncé %.2f L)"
        % (Fs, Qts, Qes, Qms, Vas * 1e3, Vas_stated * 1e3))
    oks = [validation_A(), validation_B(), validation_C(), validation_D(), validation_E()]
    REF = ref_level()
    log("Référence de niveau : HP sur baffle infini, 2,83 V/1 m, moyenne 200-400 Hz = %.1f dB (spec 85,6 dB)" % REF)
    log("-" * 78)
    tl = run_tower()
    log("-" * 78)
    run_revC()
    log("-" * 78)
    compare(tl)
    log("-" * 78)
    log("VALIDATIONS : %s" % ("TOUTES PASS" if all(oks) else "ÉCHEC — ne pas utiliser les chiffres de conception"))
    with open(os.path.join(OUT, "sim1d_log.txt"), "w") as fh:
        fh.write("\n".join(LOG) + "\n")
    raise SystemExit(0 if all(oks) else 1)
