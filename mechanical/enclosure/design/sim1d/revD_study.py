# -*- coding: utf-8 -*-
"""
revD_study — caisse close stade rev D (géométrie : revD/geometry_revD.json) avec l'EQ du
TAS5805M (~30 W mono). Sorties : revD_log.txt, resp_revD.csv (brut + avec EQ), imp_revD.csv.

EQ proposé (biquads du TAS5805M, fs 48 kHz) :
  1. Linkwitz transform : (fc, Qtc) de la caisse -> (f_t = 70 Hz, Q_t = 0,707)
  2. passe-haut Butterworth 2e ordre à f_hp (protection d'excursion sous f_t)
  3. limiteur (DRC) : seuil = niveau d'entrée qui amène Xmax au pire cas (calculé ici).
Fuite des passages de fils : 2 fentes annulaires (trou Ø1,8, fil Ø1,5, paroi 3,2 mm) en
Poiseuille -> résistance de fuite R ; coupure de fuite 1/(2 pi R Cab).
"""
import json, math, os
import sim1d as S

HERE = os.path.dirname(os.path.abspath(__file__))
G = json.load(open(os.path.join(S.DESIGN, "revD", "geometry_revD.json")))
Vb = G["Vb_net_m3"]
LOG = []
def log(s=""):
    print(s); LOG.append(str(s))

fc = S.Fs * math.sqrt(1 + S.Vas / Vb)
Qtc = S.Qts * math.sqrt(1 + S.Vas / Vb)
FT, QT, FHP = 70.0, 0.707, 35.0

def H_lt(f):
    """Standard Linkwitz transform (unity gain at high frequency):
    (s^2 + s wc/Qc + wc^2) / (s^2 + s wt/Qt + wt^2)."""
    s = 1j * f
    return (s * s + s * fc / Qtc + fc * fc) / (s * s + s * FT / QT + FT * FT)

def H_hp(f):
    s = 1j * f / FHP
    return s * s / (s * s + math.sqrt(2) * s + 1)

def H_eq(f):
    return H_lt(f) * H_hp(f)

# leak through the wire passages (annular slit, Poiseuille)
w_gap = (1.8 - 1.5) / 2 * 1e-3
perim = math.pi * 1.65e-3
R1 = 12 * S.MU * 3.2e-3 / (w_gap ** 3 * perim)
R = R1 / 2
Cab = Vb / (S.RHO * S.CS ** 2)
f_leak = 1 / (2 * math.pi * R * Cab)

S.REF = S.ref_level()
lf = lambda f: S.load_sealed(f, Vb)
rows = S.response(lf, [], Vg=2.83, flo=20, fhi=2000, n=400)
a = S.analyze(rows)
imp = S.impedance_rows(lf)
pk, _ = S.imp_features(imp, 40, 400)

# with EQ at 2.83 V nominal input level
out = []
worst_x = 0.0
for r in rows:
    g = abs(H_eq(r["f"]))
    out.append((r["f"], r["spl"], r["spl"] + 20 * math.log10(g), r["x"] * 1e3, r["x"] * g * math.sqrt(2) * 1e3))
    worst_x = max(worst_x, r["x"] * g * math.sqrt(2))
F3eq = max(f for f, s0, s1, x0, x1 in out if f < 200 and s1 < S.REF - 3.0)
V_lim = 2.83 * S.Xmax / worst_x           # amplifier output (before EQ boost) at which Xmax is reached
P_lim = V_lim ** 2 / 4.0
lvl = S.REF + 20 * math.log10(V_lim / 2.83)
boost = max(20 * math.log10(abs(H_eq(f))) for f in range(20, 300))

log("rev D — caisse close stade : Vb net %.3f L (HP déduit) ; fc %.1f Hz, Qtc %.3f" % (Vb * 1e3, fc, Qtc))
log("brut (2,83 V) : F3 %.0f Hz ; impédance : pic %s (test d'acceptation : un seul pic à fc)"
    % (a["F3"], ", ".join("%.0f Hz / %.1f ohm" % p for p in pk)))
log("EQ : Linkwitz (%.0f Hz, Q %.2f) -> (%.0f Hz, Q %.3f) + passe-haut BW2 %.0f Hz ; boost max %.1f dB"
    % (fc, Qtc, FT, QT, FHP, boost))
log("avec EQ : F3 %.0f Hz ; Xmax atteint à %.2f V RMS de sortie équivalente plat (%.1f W/4 ohm)"
    " -> niveau plat max %.1f dB SPL @1 m (demi-espace) ; seuil DRC à régler à ~%.0f dB sous le plein niveau 30 W"
    % (F3eq, V_lim, P_lim, lvl, 20 * math.log10(11.0 / V_lim) if V_lim < 11 else 0))
log("fuite des 2 passages de fils (jeu 0,15 mm) : R %.2g Pa.s/m3 -> coupure %.2f Hz (négligeable si < 10 Hz)" % (R, f_leak))
log("biquads (TAS5805M) : LT = (s² + s·w0/Q0 + w0²)/(s² + s·wp/Qp + wp²) avec f0 %.1f Hz, Q0 %.3f, fp 70 Hz, Qp 0,707"
    " (gain 1 en haut) ; HP Butterworth 2e ordre 35 Hz" % (fc, Qtc))
S.save_csv("resp_revD.csv", ["Hz", "SPL_brut_dB", "SPL_EQ_dB", "x_rms_brut_mm", "x_peak_EQ_mm"], out)
S.save_csv("imp_revD.csv", ["Hz", "Z_ohms"], imp)
open(os.path.join(HERE, "revD_log.txt"), "w").write("\n".join(LOG) + "\n")
