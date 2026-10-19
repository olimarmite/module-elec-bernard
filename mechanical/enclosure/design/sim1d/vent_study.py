# -*- coding: utf-8 -*-
"""
vent_study — version à ÉVENT de la rev D (même enveloppe, même EQ, TAS5805M ~30 W = 11 V).

Comparaison à méthode identique :
  niveau max par fréquence = min(limite ampli 11 V, limite Xmax, limite évent),
  cible EQ = passe-haut Butterworth 4e ordre à ft (forme naturelle d'un BR ; la caisse close
  reçoit la même cible), vérifiée de ft/2 à 300 Hz -> niveau plat max utilisable.
Évent : volume intérieur total fixé (cavité rev D = 0,629 L net) ; Vb = total - 1,25 x volume
de l'évent (parois) ; évent droit ou plié de section S, longueur L ; évasé (rayon ~ diamètre)
-> limite 17 m/s crête (droit à bords vifs : 10 m/s).
Sorties : vent_study_log.txt
"""
import math, os, json
import sim1d as S

HERE = os.path.dirname(os.path.abspath(__file__))
G = json.load(open(os.path.join(S.DESIGN, "revD", "geometry_revD.json")))
VT = G["Vb_net_m3"]
LOG = []
def log(s=""):
    print(s, flush=True); LOG.append(s)

VAMP = 11.0
def per_volt(lf, f, opening):
    r = S.response(lf, [0.0] if opening else [], Vg=1.0, flo=f, fhi=f * 1.0001, n=1)[0]
    return r["spl"], r["x"] * math.sqrt(2), (r["Uo"][0] * math.sqrt(2) if opening else 0.0)

def maxspl(lf, Sp, vlim, f):
    spl1, x1, u1 = per_volt(lf, f, Sp is not None)
    V, lim = min(VAMP, S.Xmax / x1), "Xmax" if S.Xmax / x1 < VAMP else "ampli"
    if Sp:
        Vp = vlim * Sp / max(u1, 1e-12)
        if Vp < V:
            V, lim = Vp, "évent"
    return spl1 + 20 * math.log10(V), lim

def flat_level(lf, Sp, vlim, ft, order=4):
    L, worst = 1e9, None
    f = ft / 2
    while f <= 300:
        s = 1j * f / ft
        if order == 4:
            hp = abs(s ** 4 / (s ** 4 + 2.6131 * s ** 3 + 3.4142 * s ** 2 + 2.6131 * s + 1))
        else:
            hp = abs(s * s / (s * s + math.sqrt(2) * s + 1))
        m, lim = maxspl(lf, Sp, vlim, f)
        v = m - 20 * math.log10(hp)
        if v < L:
            L, worst = v, (f, lim)
        f *= 1.06
    return L, worst

def fb_of(Vb, L, Sp):
    lf0 = lambda f: S.load_br(f, Vb, [(L, Sp)], QL=None, inner_k=0.85)
    _, dips = S.imp_features(S.impedance_rows(lf0, 25, 250, 220), 28, 240)
    return dips[0][0] if dips else None

S.REF = S.ref_level()
sealed = lambda f: S.load_sealed(f, VT)
log("Enveloppe rev D : volume intérieur net %.3f L ; ampli %.0f V ; cible Butterworth 4e ordre" % (VT * 1e3, VAMP))
for ft in (60, 70, 80):
    Ls, w = flat_level(sealed, None, None, ft)
    log("  CLOS rev D           ft %d Hz : niveau plat max %.1f dB (limite %s @%.0f Hz)" % (ft, Ls, w[1], w[0]))
log("")
best = {}
for Lmax, tag in ((0.085, "droit (<= 85 mm, axe y)"), (0.30, "plié (<= 300 mm)")):
    for vlim, vtag in ((17.0, "évasé"), (10.0, "bords vifs")):
        cand = []
        for S_cm2 in (2, 3, 4, 5, 6, 8, 10):
            Sp = S_cm2 * 1e-4
            for Lmm in range(20, int(Lmax * 1e3) + 1, 10):
                Lp = Lmm * 1e-3
                Vb = VT - 1.25 * Sp * Lp
                if Vb < 0.25e-3:
                    continue
                fb = fb_of(Vb, Lp, Sp)
                if fb is None or fb < 45 or fb > 130:
                    continue
                lf = lambda f, Vb=Vb, Lp=Lp, Sp=Sp, fb=fb: S.load_br(f, Vb, [(Lp, Sp)], QL=10.0, fb_hint=fb, inner_k=0.85)
                for ft in (60, 70, 80):
                    Lv, w = flat_level(lf, Sp, vlim, ft)
                    cand.append((ft, Lv, S_cm2, Lmm, fb, Vb, w))
        for ft in (60, 70, 80):
            c = max((x for x in cand if x[0] == ft), key=lambda x: x[1])
            best[(tag, vtag, ft)] = c
            log("  BR %-24s %-10s ft %d Hz : %.1f dB  [évent %d cm2 x %d mm, fb %.0f Hz, Vb %.3f L ; limite %s @%.0f Hz]"
                % (tag, vtag, ft, c[1], c[2], c[3], c[4], c[5] * 1e3, c[6][1], c[6][0]))
open(os.path.join(HERE, "vent_study_log.txt"), "w").write("\n".join(LOG) + "\n")
