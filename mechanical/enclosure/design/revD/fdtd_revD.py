# -*- coding: utf-8 -*-
"""
fdtd_revD — simulation acoustique 3D de la rev D TELLE QU'IMPRIMÉE, dans Bernard.

Géométrie (grille 2 mm) : module + cadre (STL voxelisés), corps du HP réel (STL constructeur,
partie y < 140), collerette r 31,1..44,25 fermée, adhésif 1 mm cadre/plaque (plein),
plaque part4b_back y 157..160 avec sa fenêtre x 15,1..144,9 / z 18,1..111,9, panneau arrière
y 160..162,4 (PLEIN, état actuel de Bernard, ou GRILLE = ouvert devant la fenêtre),
intérieur du cube hors module = solide (non modélisé), pièce tout autour avec bords absorbants.
HP couplé (fdtd_core, validé : tube, Helmholtz, caisse close, plaque poreuse).
Coton : fond en pointe (y < 95) rempli, résistance Darcy 15 kRayl/m (coton défait).
Caisse « nue » : perte d'air faible 30 s^-1 (PLA, ordre de grandeur).

Sorties (renders/) : fdtd_champs.png, fdtd_reponse.png, fdtd_mode_2k1.gif, fdtd_revD_log.txt
Durée ~20-30 min (8 cœurs).
"""
import math, os, sys, time
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
DESIGN = os.path.dirname(HERE)
sys.path.insert(0, DESIGN); sys.path.insert(0, os.path.join(DESIGN, "compact_bernard")); sys.path.insert(0, os.path.join(DESIGN, "sim1d"))
from airpath_check import load_stl, voxelize, Grid
from fdtd_core import Sim, Driver, impedance_from_run, pulse_voltage, RHO, C0
import json

OUT = os.path.join(HERE, "renders")
LOG = []
def log(s=""):
    print(s, flush=True); LOG.append(str(s))

DX = 2.0
SCALE = float(os.environ.get("FDTD_SCALE", "1"))   # <1 = essai rapide
P = json.load(open(os.path.join(HERE, "geometry_revD.json")))["P"]
CX, CZ, YM = P["dcx"], P["dcz"], P["y_baf_front"]
g = Grid((-40.0, 44.0, -40.0), (200.0, 262.0, 202.0), DX)
X, Y, Z = np.meshgrid(*g.c, indexing="ij", sparse=True)
t0 = time.time()

module = voxelize(load_stl(os.path.join(HERE, "ND91_revD_module.stl")), g.o, g.shape, g.dx)
frame = voxelize(load_stl(os.path.join(HERE, "ND91_revD_frame.stl")), g.o, g.shape, g.dx)
drv = voxelize(load_stl(os.path.join(DESIGN, "..", "ND91-8_and_-4_3D_FIles", "ND91-8 and -4.stl")) + np.array([CX, YM, CZ]),
               g.o, g.shape, g.dx) & (Y < 140.0)
a_d = math.sqrt(30.4e-4 / math.pi) * 1e3
r = np.sqrt((X - CX) ** 2 + (Z - CZ) ** 2)
flange = (r > a_d) & (r <= 44.25) & (Y > YM) & (Y < YM + 2.0)
# cavity of the module = interior of the stadium (air enclosed by the module)
cube = (X > 0) & (X < 160) & (Y < 160) & (Z > 0) & (Z < 162)
inside_mod = (X > 10.5) & (X < 149.5) & (Z > 13) & (Z < 114) & (Y > 45) & (Y < YM)
frame_zone = (X > 10.5) & (X < 149.5) & (Z > 13) & (Z < 114) & (Y >= YM) & (Y < 157)
tape = frame_zone & (Y > 156) & ~(r <= 47.0)
plate = (Y > 157) & (Y < 160) & (X > 0) & (X < 160) & (Z > 0) & (Z < 162) & \
        ~((X > 15.1) & (X < 144.9) & (Z > 18.1) & (Z < 111.9))
panel_full = (Y > 160) & (Y < 162.4) & (X > -2.2) & (X < 162.2) & (Z > 0) & (Z < 162)
win = (X > 15.1) & (X < 144.9) & (Z > 18.1) & (Z < 111.9)
solid_base = np.zeros(g.shape, bool)
solid_base |= module | frame | drv
solid_base |= np.broadcast_to(flange | tape | plate, g.shape)
# cube interior outside module cavity/frame opening = solid (robot body not modelled)
cav_air = np.broadcast_to(inside_mod, g.shape) & ~module
front_air = np.broadcast_to(frame_zone, g.shape) & ~frame & ~np.broadcast_to(tape, g.shape)
solid_base |= np.broadcast_to(cube, g.shape) & ~cav_air & ~front_air & ~np.broadcast_to(win & (Y > 156) & (Y < 160), g.shape)
cotton = cav_air & np.broadcast_to(Y < 95.0, g.shape) & ~drv
log("grille %s @ %.0f mm ; air dans l enveloppe du module %.3f L (dont poches closes hors caisse, sans effet) ; zone coton %.0f cm3 ; voxelisation %.0f s"
    % (g.shape, DX, (cav_air & ~solid_base).sum() * 8e-6, cotton.sum() * 8e-3, time.time() - t0))

j_m = int(round((YM - g.o[1]) / DX))
Xf, Zf = np.meshgrid(g.c[0], g.c[2], indexing="ij")
rf = np.sqrt((Xf - CX) ** 2 + (Zf - CZ) ** 2)
disk = rf < a_d
seal = rf <= 44.25

def make(panel, with_cotton, bare_sigma=30.0):
    solid = solid_base.copy()
    if panel == "plein":
        solid |= np.broadcast_to(panel_full, g.shape)
    else:
        solid |= np.broadcast_to(panel_full & ~win, g.shape)
    air = ~solid
    air[:, j_m - 1, :][disk] = True; air[:, j_m, :][disk] = True
    s = Sim(air, DX * 1e-3)
    s.set_sponge(14, 0.06)
    # weak air loss inside the box only (bare PLA box), applied through ap
    ap = s.ap.copy()
    ap[cav_air & air] *= np.float32(math.exp(-bare_sigma * s.dt))
    s.ap = ap
    if with_cotton:
        s.set_porous(cotton & air, 15000.0)
    s.add_driver(Driver(), j_m, disk & air[:, j_m - 1, :], seal_xz=seal)
    return s

def pulse_run(panel, cotton_on, T=0.12):
    T *= SCALE
    s = make(panel, cotton_on)
    V, I, vd = [], [], []
    for _ in range(int(T / s.dt)):
        v = pulse_voltage(s.t, fmax=6000.0)
        s.step(v); V.append(v); I.append(s.I); vd.append(s.vd)
    N = 1 << int(math.ceil(math.log2(len(V) * 4)))
    f = np.fft.rfftfreq(N, s.dt)
    Vf = np.fft.rfft(V, N)
    Zf_ = np.abs(Vf / np.fft.rfft(I, N))
    Hv = np.fft.rfft(vd, N) / Vf                      # cone velocity per volt
    return f, Zf_, Hv

def cw_run(panel, cotton_on, freq, n_settle, n_rec=2, frames=0):
    s = make(panel, cotton_on)
    w = 2 * math.pi * freq
    Tset = max(1, n_settle * SCALE) / freq
    nset = int(Tset / s.dt); nrec = int(n_rec / freq / s.dt)
    ix = int(round((80.0 - g.o[0]) / DX))
    acc = np.zeros((g.shape[1], g.shape[2]), np.float64)
    snaps = []
    for k in range(nset + nrec):
        ramp = min(1.0, s.t * freq / 3.0)
        s.step(2.83 * math.sqrt(2) * ramp * math.sin(w * s.t))
        if k >= nset:
            sl = s.p[ix].astype(np.float64)
            acc += sl * sl
            if frames and (k - nset) % max(1, nrec // frames) == 0 and len(snaps) < frames:
                snaps.append(sl.copy())
    prms = np.sqrt(acc / nrec)
    return prms, snaps, s.air[ix]

# ------------------------------------------------------------------ runs
res = {}
for panel, cot in (("grille", False), ("grille", True)):
    t1 = time.time()
    res[(panel, cot)] = pulse_run(panel, cot)
    log("impulsion panneau %s, coton %s : %.0f s" % (panel, cot, time.time() - t1))
fields = {}
for key, (panel, cot, f, nset) in {
        "100 Hz": ("grille", True, 100.0, 4),
        "500 Hz": ("grille", True, 500.0, 8),
        "2,1 kHz nu": ("grille", False, 2100.0, 160),
        "2,1 kHz coton": ("grille", True, 2100.0, 30),
        "1 kHz panneau plein": ("plein", True, 1000.0, 15),
        "1 kHz grille": ("grille", True, 1000.0, 15)}.items():
    t1 = time.time()
    frames = 24 if key.startswith("2,1") else 0
    fields[key] = cw_run(panel, cot, f, nset, frames=frames)
    log("CW %-20s %.0f s" % (key, time.time() - t1))

# ------------------------------------------------------------------ figures
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import animation
ext = [g.o[1], g.o[1] + g.shape[1] * DX, g.o[2], g.o[2] + g.shape[2] * DX]
fig, axs = plt.subplots(2, 3, figsize=(16, 10))
for ax, key in zip(axs.flat, fields):
    prms, _, airsl = fields[key]
    spl = 20 * np.log10(np.maximum(prms, 2e-5) / 2e-5)
    vmax = np.percentile(spl[airsl], 99.5)
    im = ax.imshow(spl.T, origin="lower", extent=ext, cmap="inferno", vmin=vmax - 60, vmax=vmax)
    ax.contour(np.linspace(ext[0], ext[1], g.shape[1]), np.linspace(ext[2], ext[3], g.shape[2]),
               (~airsl).T.astype(float), levels=[0.5], colors="cyan", linewidths=0.6)
    ax.set_title(key + " (2,83 V)"); ax.set_xlabel("y (mm) →arrière du robot"); ax.set_ylabel("z (mm)")
    ax.set_xlim(40, 262); ax.set_ylim(-40, 202)
    plt.colorbar(im, ax=ax, label="dB SPL (RMS)")
fig.suptitle("Rev D — champ de pression, coupe x = 80 (axe du HP). Contours cyan = parois, HP, plaque, panneau")
fig.tight_layout(); fig.savefig(os.path.join(OUT, "fdtd_champs.png"), dpi=95); plt.close(fig)

# response figure
import sim1d as S1
S1.REF = S1.ref_level()
fig, (a1, a2) = plt.subplots(1, 2, figsize=(15, 5.5))
f, Zb, Hb = res[("grille", False)]
_, Zc, Hc = res[("grille", True)]
m = (f > 30) & (f < 5000)
imp1 = np.loadtxt(os.path.join(DESIGN, "sim1d", "imp_revD.csv"), delimiter=",", skiprows=1)
a1.semilogx(f[m], Zb[m], label="FDTD 3D caisse nue"); a1.semilogx(f[m], Zc[m], label="FDTD 3D avec coton")
a1.semilogx(imp1[:, 0], imp1[:, 1], "k--", label="sim1d (1D, validé)")
a1.set_xlim(30, 5000); a1.set_xlabel("Hz"); a1.set_ylabel("|Z| (ohm)"); a1.set_title("Impédance électrique (test d'acceptation)")
a1.grid(which="both", alpha=0.3); a1.legend()
# far-field on-axis half-space SPL from cone volume velocity (2,83 V) + EQ (Linkwitz -> 70 Hz, HP 35 Hz)
Vb = json.load(open(os.path.join(HERE, "geometry_revD.json")))["Vb_net_m3"]
fc = S1.Fs * math.sqrt(1 + S1.Vas / Vb); Qtc = S1.Qts * math.sqrt(1 + S1.Vas / Vb)
def H_eq(fr):
    s = 1j * fr
    lt = (s * s + s * fc / Qtc + fc * fc) / (s * s + s * 70 / 0.707 + 70 * 70)
    q = 1j * fr / 35.0
    return lt * q * q / (q * q + math.sqrt(2) * q + 1)
def spl(H):
    w = 2 * np.pi * f[m]
    p = RHO * w * np.abs(H[m] * 2.83 * 30.4e-4) / (2 * np.pi)
    return 20 * np.log10(p / 2e-5)
heq = np.array([abs(H_eq(x)) for x in f[m]])
a2.semilogx(f[m], spl(Hb), color="tab:blue", alpha=0.5, label="brut, caisse nue")
a2.semilogx(f[m], spl(Hc), color="tab:orange", alpha=0.5, label="brut, coton")
a2.semilogx(f[m], spl(Hb) + 20 * np.log10(heq), color="tab:blue", label="avec EQ, caisse nue")
a2.semilogx(f[m], spl(Hc) + 20 * np.log10(heq), color="tab:orange", lw=2, label="avec EQ, coton")
a2.set_xlim(30, 5000); a2.set_ylim(55, 95); a2.set_xlabel("Hz"); a2.set_ylabel("dB SPL @1 m (demi-espace, 2,83 V)")
a2.set_title("Réponse (piston = débit du cône calculé en 3D)"); a2.grid(which="both", alpha=0.3); a2.legend(loc="lower right")
fig.tight_layout(); fig.savefig(os.path.join(OUT, "fdtd_reponse.png"), dpi=95); plt.close(fig)
# numbers
for lab, H in (("nue", Hb), ("coton", Hc)):
    sp = spl(H) + 20 * np.log10(heq)
    band = (f[m] >= 500) & (f[m] <= 4000)
    ref = np.median(sp[(f[m] >= 300) & (f[m] <= 1000)])
    lo = (f[m] < 200) & (sp < ref - 3)
    f3 = f[m][lo].max() if lo.any() else float("nan")
    log("avec EQ, %-6s : F3 %.0f Hz ; ondulation 500 Hz-4 kHz %+.1f / %+.1f dB" % (lab, f3, (sp[band] - ref).min(), (sp[band] - ref).max()))
pk = [(f[m][i], Zc[m][i]) for i in range(1, m.sum() - 1) if Zc[m][i] > Zc[m][i - 1] and Zc[m][i] > Zc[m][i + 1] and f[m][i] < 400]
log("impédance FDTD avec coton, pics < 400 Hz : %s ; sim1d : 127 Hz / 44 ohm (sans coton)" % ", ".join("%.0f Hz/%.0f ohm" % q for q in pk[:3]))
pr_full = fields["1 kHz panneau plein"][0]; pr_open = fields["1 kHz grille"][0]
iy = int(round((230.0 - g.o[1]) / DX)); iz = int(round((65.0 - g.o[2]) / DX))
log("1 kHz, point dans la pièce (y 230, z 65) : panneau plein %.1f dB / grille %.1f dB"
    % (20 * np.log10(max(pr_full[iy, iz], 2e-9) / 2e-5), 20 * np.log10(max(pr_open[iy, iz], 2e-9) / 2e-5)))

# animation 2.1 kHz bare vs cotton
_, sb, airsl = fields["2,1 kHz nu"]; _, sc, _ = fields["2,1 kHz coton"]
lim = np.percentile(np.abs(np.array(sb))[:, airsl], 99)
fig, (b1, b2) = plt.subplots(1, 2, figsize=(12, 5.5))
ims = []
for k in range(min(len(sb), len(sc))):
    i1 = b1.imshow(sb[k].T, origin="lower", extent=ext, cmap="RdBu_r", vmin=-lim, vmax=lim, animated=True)
    i2 = b2.imshow(sc[k].T, origin="lower", extent=ext, cmap="RdBu_r", vmin=-lim, vmax=lim, animated=True)
    ims.append([i1, i2])
for b, t in ((b1, "2,1 kHz — caisse nue"), (b2, "2,1 kHz — fond garni de coton")):
    b.contour(np.linspace(ext[0], ext[1], g.shape[1]), np.linspace(ext[2], ext[3], g.shape[2]),
              (~airsl).T.astype(float), levels=[0.5], colors="k", linewidths=0.6)
    b.set_xlim(40, 262); b.set_ylim(-40, 202); b.set_title(t); b.set_xlabel("y (mm)"); b.set_ylabel("z (mm)")
ani = animation.ArtistAnimation(fig, ims, interval=120, blit=True)
ani.save(os.path.join(OUT, "fdtd_mode_2k1.gif"), writer="pillow")
plt.close(fig)
log("durée totale %.0f s" % (time.time() - t0))
open(os.path.join(OUT, "fdtd_revD_log.txt"), "w").write("\n".join(LOG) + "\n")
