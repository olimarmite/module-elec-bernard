# -*- coding: utf-8 -*-
"""
eq_study — avec un EQ dans le DAC, quelle charge pour le module Bernard ?

On ne compare plus des courbes brutes (l'EQ les redresse) mais le NIVEAU MAX atteignable par
fréquence, borné par :
  * l'excursion (Xmax 4,6 mm),
  * la tension de l'ampli (paramètre : 3,5 V RMS ~ ampli classe D 3 W sous 5 V ; 11 V ~ 30 W),
  * pour le bass-reflex : 10 m/s crête en sortie d'évent (bruit d'écoulement).
Puis, pour une cible EQ « passe-haut Butterworth 2e ordre à f_t » (Linkwitz transform pour le
clos), le niveau plat maximal utilisable dans la bande f >= f_t / 2 et le gain d'EQ requis.

Charges (même encombrement intérieur que le module rev C.2) :
  BR   rev C.2 tel que construit (geometry.json)
  CLOS1  clos, tout le volume intérieur rendu à la caisse (évent + parois supprimés)
  CLOS2  clos monobloc imprimable sans support : dos en toit à 45° (perte ~0,3 L)
Sorties : eq_study_log.txt, eq_maxspl.csv
"""
import json, math, os
import sim1d as S

HERE = os.path.dirname(os.path.abspath(__file__))
LOG = []
def log(s=""):
    print(s); LOG.append(str(s))

G = json.load(open(os.path.join(S.DESIGN, "compact_bernard", "geometry.json")))
Vb_br = G["Vb_net_m3"]
segs = [(s["L_m"], s["S_m2"]) for s in G["port_segments"]]
V_port = G["port_air_cm3"] * 1e-6
V_walls = 0.040e-3                     # duct walls (CAD: 263 - ~223 cm3 shell-only)
V_clos1 = Vb_br + V_port + V_walls
# gable roof at 45 deg closing a 95 mm (z) x 133 mm (x) section: prism 0.5*95*47.5*133
V_clos2 = V_clos1 - 0.5 * 95 * 47.5 * 133 * 1e-9

fb_br = 64.0
loads = {
    "BR rev C.2 (%.2f L + évent)" % (Vb_br * 1e3): (lambda f: S.load_br(f, Vb_br, segs, QL=10.0, fb_hint=fb_br), G["exit_slot_m2"]),
    "CLOS1 %.2f L (volume de l'évent rendu)" % (V_clos1 * 1e3): (lambda f: S.load_sealed(f, V_clos1), None),
    "CLOS2 %.2f L (monobloc, dos à 45°)" % (V_clos2 * 1e3): (lambda f: S.load_sealed(f, V_clos2), None),
}
FREQS = [35, 40, 45, 50, 55, 60, 65, 70, 80, 90, 100, 120, 150, 200, 300]
AMPS = (3.5, 11.0)

def per_volt(lf, f):
    """SPL at 1 V (1 m, half space), excursion per volt (m), opening peak velocity per volt."""
    rows = S.response(lf, [0.0] if lf(100.0)[1] else [], Vg=1.0, flo=f, fhi=f * 1.0001, n=1)
    r = rows[0]
    return r["spl"], r["x"] * math.sqrt(2), (r["Uo"][0] * math.sqrt(2) if r["Uo"] else 0.0)

def max_spl(lf, Sopen, f, Vamp):
    spl1, x1, u1 = per_volt(lf, f)
    V = min(Vamp, S.Xmax / x1)
    lim = "amp" if Vamp <= S.Xmax / x1 else "Xmax"
    if Sopen and u1 > 0:
        Vp = 10.0 * Sopen / u1
        if Vp < V:
            V, lim = Vp, "évent"
    return spl1 + 20 * math.log10(V), lim

csv = ["Hz," + ",".join("%s@%.1fV" % (k.split()[0], a) for k in loads for a in AMPS)]
tab = {}
for k, (lf, So) in loads.items():
    for a in AMPS:
        tab[(k, a)] = [max_spl(lf, So, f, a) for f in FREQS]
for i, f in enumerate(FREQS):
    csv.append("%d," % f + ",".join("%.1f" % tab[(k, a)][i][0] for k in loads for a in AMPS))
open(os.path.join(HERE, "eq_maxspl.csv"), "w").write("\n".join(csv) + "\n")

log("Niveau max (dB SPL, 1 m, demi-espace) par fréquence ; limite entre parenthèses")
for a in AMPS:
    log("— ampli %.1f V RMS (%.0f W / 4 ohm) —" % (a, a * a / 4))
    log("  Hz   " + "".join("%-34s" % k[:32] for k in loads))
    for i, f in enumerate(FREQS):
        log("  %3d  " % f + "".join("%-34s" % ("%5.1f dB (%s)" % tab[(k, a)][i]) for k in loads))

# EQ target: 2nd-order Butterworth high-pass at ft; flat level L usable if, for all f >= ft/2,
# L + HP_ft(f) <= maxSPL(f). Also report the EQ boost needed at ft vs the raw response.
log("")
log("Cible EQ : passe-haut Butterworth 2e ordre à ft (contrôle jusqu'à ft/2).")
log("Niveau plat max utilisable (dB SPL @1 m) et boost d'EQ max requis :")
for a in AMPS:
    log("— ampli %.1f V —" % a)
    for k, (lf, So) in loads.items():
        out = []
        for ft in (50, 60, 70, 80):
            L = 1e9
            boost = 0.0
            ref = S.response(lf, [0.0] if So else [], Vg=1.0, flo=300, fhi=400, n=4)
            ref1 = sum(r["spl"] for r in ref) / len(ref)
            f = ft / 2.0
            while f <= 300:
                s = complex(0, f / ft)
                hp = 20 * math.log10(abs(s * s / (s * s + math.sqrt(2) * s + 1)))
                m, _ = max_spl(lf, So, f, a)
                L = min(L, m - hp)
                spl1, _, _ = per_volt(lf, f)
                boost = max(boost, (ref1 + hp) - spl1)
                f *= 1.05
            out.append("ft %d Hz : %5.1f dB, boost %4.1f dB" % (ft, L, boost))
        log("  %-36s %s" % (k[:36], " | ".join(out)))
open(os.path.join(HERE, "eq_study_log.txt"), "w").write("\n".join(LOG) + "\n")
