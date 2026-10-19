# -*- coding: utf-8 -*-
"""
fdtd_revD_check — réponses aux points de la relecture externe de fdtd_revD.

A. Pic d'impédance 26 vs 44 ohm : bords p = 0 (pas d'éponge), AUCUNE perte dans la caisse,
   durée doublée (0,24 s) ; le même enregistrement tronqué à 0,12 s montre l'effet de la
   troncature. Valeur à 30 Hz comparée à sim1d (Re identique : 4,28 ohm dans les deux).
B. Effet de la géométrie AVANT (cadre + fenêtre + grille) sur le son dans la pièce :
   pression à deux points extérieurs (axe, 45°), caisse nue / coton / RÉFÉRENCE (même HP,
   même caisse, mais bafflre plat infini au plan y = 146 : pas de tunnel).
Sorties : renders/fdtd_check.png, renders/fdtd_check_log.txt
"""
import math, os
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(HERE, "fdtd_revD.py")).read().split("# ------------------------------------------------------------------ runs")[0]
exec(src.replace("__file__", '"%s/fdtd_revD.py"' % HERE))
LOG2 = []
def log2(s=""):
    print(s, flush=True); LOG2.append(s)
orig_make = make

def make_release(panel, with_cotton):
    s = orig_make(panel, with_cotton)
    s.ap = None                                     # no sponge, no box loss
    rel = np.zeros(s.shape, bool); rel[0] = rel[-1] = True; rel[:, -1] = True; rel[:, :, 0] = rel[:, :, -1] = True
    s.release_idx = np.flatnonzero(rel & s.air)
    return s

def make_reference(panel, with_cotton):
    """Same rear (module, driver), but infinite flat baffle at y=146: everything at y >= 146
    is room air except the flange ring; everything outside the module at y < 146 is solid."""
    solid = solid_base.copy()
    front = np.broadcast_to(Y >= YM, g.shape)
    solid[front] = False
    solid |= np.broadcast_to(flange, g.shape)
    behind = np.broadcast_to((Y < YM) & ~inside_mod, g.shape)
    solid |= behind
    air = ~solid
    air[:, j_m - 1, :][disk] = True; air[:, j_m, :][disk] = True
    s = Sim(air, DX * 1e-3)
    s.set_sponge(14, 0.06)
    ap = s.ap.copy(); ap[cav_air & air] *= np.float32(math.exp(-30.0 * s.dt)); s.ap = ap
    if with_cotton:
        s.set_porous(cotton & air, 15000.0)
    s.add_driver(Driver(), j_m, disk & air[:, j_m - 1, :], seal_xz=seal)
    return s

def run(mk, panel, cot, T, probes=()):
    s = mk(panel, cot)
    idx = [tuple(int(round((c - o) / DX)) for c, o in zip(p, g.o)) for p in probes]
    V, I, P = [], [], [[] for _ in probes]
    for _ in range(int(T / s.dt)):
        v = pulse_voltage(s.t, fmax=6000.0)
        s.step(v); V.append(v); I.append(s.I)
        for k, ii in enumerate(idx):
            P[k].append(s.p[ii])
    return s.dt, np.array(V), np.array(I), [np.array(q) for q in P]

def zspec(dt, V, I, n):
    N = 1 << 20
    f = np.fft.rfftfreq(N, dt)
    return f, np.abs(np.fft.rfft(V[:n], N) / np.fft.rfft(I[:n], N))

# ---------------- A
dt, V, I, _ = run(make_release, "grille", False, 0.24)
import sim1d as S1
Vb = json.load(open(os.path.join(HERE, "geometry_revD.json")))["Vb_net_m3"]
for n, tag in ((len(V) // 2, "0,12 s (tronqué)"), (len(V), "0,24 s")):
    f, Z = zspec(dt, V, I, n)
    m = (f > 60) & (f < 300); i = np.argmax(Z[m])
    z30 = Z[np.argmin(np.abs(f - 30))]
    log2("A. bords p=0, sans perte, %-16s : pic %.1f Hz / %.1f ohm ; |Z| à 30 Hz %.2f ohm" % (tag, f[m][i], Z[m][i], z30))
lf = lambda fr: S1.load_sealed(fr, Vb)
imp = S1.impedance_rows(lf, 20, 400, 800)
pk = max(imp, key=lambda r: r[1] if 60 < r[0] < 300 else 0)
z30 = min(imp, key=lambda r: abs(r[0] - 30))[1]
log2("   sim1d (Re %.2f ohm, Vb %.3f L)                : pic %.1f Hz / %.1f ohm ; |Z| à 30 Hz %.2f ohm" % (S1.Re, Vb * 1e3, pk[0], pk[1], z30))
# current at the end of the record (truncation check)
log2("   |I| max sur les 10 dernières ms : %.2e A (crête du début : %.2e A)" % (np.abs(I[-int(0.01 / dt):]).max(), np.abs(I).max()))
fA, ZA = zspec(dt, V, I, len(V)); fA2, ZA2 = zspec(dt, V, I, len(V) // 2)

# ---------------- B
probes = [(80.0, 230.0, 65.0), (80.0, 205.0, 125.0)]          # on axis 70 mm past the panel ; ~45 deg up
out = {}
for tag, mk, cot in (("nue", orig_make, False), ("coton", orig_make, True), ("référence bafflre plat", make_reference, True)):
    dt, V, I, P = run(mk, "grille", cot, 0.05, probes)
    N = 1 << 17
    f = np.fft.rfftfreq(N, dt)
    out[tag] = (f, [np.abs(np.fft.rfft(p, N) / np.fft.rfft(V, N)) for p in P])
    log2("B. %-24s simulé" % tag)
fB = out["nue"][0]
m = (fB > 300) & (fB < 5000)
for k, nm in enumerate(("axe", "45°")):
    d_nc = 20 * np.log10(out["nue"][1][k][m] / out["coton"][1][k][m])
    d_cr = 20 * np.log10(out["coton"][1][k][m] / out["référence bafflre plat"][1][k][m])
    log2("   point %-4s : nue − coton  %+5.1f … %+5.1f dB (300 Hz-5 kHz) ; coton − référence (effet du tunnel avant) %+5.1f … %+5.1f dB"
         % (nm, d_nc.min(), d_nc.max(), d_cr.min(), d_cr.max()))

import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
fig, ax = plt.subplots(1, 3, figsize=(18, 5))
mA = (fA > 25) & (fA < 400)
ax[0].plot(fA[mA], ZA[mA], label="FDTD bords p=0, 0,24 s"); ax[0].plot(fA2[mA], ZA2[mA], "--", label="même, tronqué 0,12 s")
ax[0].plot([r[0] for r in imp], [r[1] for r in imp], "k:", label="sim1d"); ax[0].set_xlim(25, 400)
ax[0].set_title("A. Impédance : troncature et bords"); ax[0].set_xlabel("Hz"); ax[0].set_ylabel("ohm"); ax[0].legend(); ax[0].grid(alpha=.3)
for k, nm in enumerate(("axe (70 mm devant le panneau)", "≈45° au-dessus")):
    for tag, st in (("nue", "-"), ("coton", "-"), ("référence bafflre plat", "k--")):
        ax[k + 1].semilogx(fB[m], 20 * np.log10(out[tag][1][k][m] / 2e-5), st, label=tag, lw=1.2)
    ax[k + 1].set_title("B. Pression dans la pièce, point " + nm); ax[k + 1].set_xlabel("Hz"); ax[k + 1].set_ylabel("dB re 20 µPa par volt")
    ax[k + 1].legend(); ax[k + 1].grid(which="both", alpha=.3)
fig.tight_layout(); fig.savefig(os.path.join(HERE, "renders", "fdtd_check.png"), dpi=95)
open(os.path.join(HERE, "renders", "fdtd_check_log.txt"), "w").write("\n".join(LOG2) + "\n")
