# Étude de forme et d'infill — caisse close monobloc rev D

Script : `shape_study.py` → `shape_study_log.txt`, `shape_fdtd_<forme>.csv`, `shape_walls.csv`.
Hypothèses : enveloppe du module dans Bernard (139 × 101 × 107 mm), bafflre 6 mm imprimé sur
le plateau, dos fermé à 45° (une pièce, sans support), HP réel, ampli TAS5805M mono ~30 W
(≈ 11 V RMS), EQ dans le DAC.

## Résultats

| Forme | Vb net | fc / Qtc | Plat max avec EQ → 70 Hz @30 W | Modes internes (dév. cône) | Paroi 3,2 mm 2 périm. + 15 % | PLA / temps |
|---|---|---|---|---|---|---|
| Boîte 139×101 | 0,80 L | 119 Hz / 0,66 | 85,5 dB | < 0,2 dB < 2 kHz ; +2,0 dB @2,7 kHz | −26 dB, 1er mode 1,16 kHz | 243 g / 5,4 h |
| Coins R25 | 0,78 L | 120 / 0,66 | 85,5 dB | idem ; +1,8 dB | −35 dB, 1,32 kHz | 230 g / 5,1 h |
| **Stade (bouts R50,5)** | **0,68 L** | 125 / 0,69 | **85,5 dB** | idem ; +1,3 dB | **−46 dB, 2,06 kHz** | **205 g / 4,6 h** |
| Cylindre Ø101 | 0,42 L | 148 / 0,82 | 84,3 dB | idem ; +2,0 dB | −50 dB, 5 kHz | 164 g / 3,7 h |

Niveaux à 1 m, en demi-espace.

Influence de l'infill (paroi plate, boîte) : 6 mm creux (2 périmètres, 0 %) **+9 dB** (les
parois rayonnent plus que le cône à leur résonance de 315 Hz) ; 6 mm 2 périm. + 15 % −39 dB ;
+ 40 % −46 dB ; plein −50 dB pour 2× la masse. Sur les formes courbes, l'infill ne change
presque rien (raideur de membrane).

## Lecture

1. **À 30 W, le grave est limité par Xmax** : toutes les formes donnent le même niveau
   max (85,5 dB @1 m plat dès 70 Hz) ; un volume plus petit coûte seulement ~1 dB de boost
   d'EQ en plus. Le cylindre perd 1,2 dB (0,42 L, Qtc 0,82).
2. **La forme intérieure ne colore pas** le cône de façon mesurable sous 2 kHz (≤ 0,2 dB) ;
   +1,3 à +2 dB entre 2 et 4 kHz pour toutes les formes (non modélisé : fuite des modes
   à travers le cône aluminium).
3. **Ce qui départage : les parois.** Les grands panneaux plats imposent des parois épaisses
   en sandwich ; les parois courbes sont raides par construction (membrane), donc minces,
   légères, rapides à imprimer.
4. **Infill : jamais 0 %** (deux peaux non couplées = panneau mou) ; 15 % de gyroïde
   suffit ; au-delà, de la masse et du temps pour peu de gain. L'infill n'absorbe pas le
   son (cellules millimétriques, parois fermées).

## Recommandation

**Stade, parois 3,2 mm, 2 périmètres par face + 15 % gyroïde** : niveau max identique, parois
46 dB sous le cône, 1er mode de paroi à 2 kHz, la pièce la plus légère et la plus rapide qui
garde un bafflre assez large pour les pattes du HP. Si l'on préfère plus de volume (moins
de boost), « coins R25 » en parois 6 mm 2 périm. + 15 %.

## Limites

Modèle de paroi analytique (appuis simples, cœur E·ρ², amortissement estimé), non validé
par mesure ni éléments finis : l'incertitude atteint ~30 dB pour les grands panneaux plats
et ~15 dB pour le stade (voir Sensibilité ci-dessous). Les parois rayonnent dans le corps du robot, pas directement
dans la pièce. Le FDTD des modes internes ne voit que la vitesse du cône.

## Sensibilité (`sensitivity.py` → `sensitivity_log.txt`)

16 jeux d'hypothèses : bords appuyés/encastrés, E 2,5/3,5 GPa, rigidité du gyroïde ρ^1,5/ρ^2,5,
amortissement 0,02/0,06. Débit parois/cône (pire cas), parois 3,2 mm 2 périm. + 15 % :
boîte −43 … **−10,5 dB**, coins R25 −51 … −21 dB, **stade −53 … −38 dB**, cylindre −51 … −48 dB.
En 6 mm : boîte −55 … −28, R25 −62 … −36, stade −55 … −44 dB. Classement stade < R25 < boîte
inversé dans 4 cas sur 32 (bords encastrés, où toutes les formes sont bonnes).
→ Le stade n'est pas « l'optimum » dans tous les cas, c'est le choix le **plus robuste** aux
incertitudes ; en 6 mm, la boîte à coins R25 est équivalente.
Non modélisé (commun à toutes les formes) : vibration du bafflre plat 8 mm (porte la réaction
du moteur ; 1er mode estimé à la main ~1,2 kHz en appuis simples), son des réflexions
internes transmis à travers le cône (caisse sans ouate).

## Amortissement intérieur (`damping_study.py` → `damping_log.txt`)

Le FDTD de forme supposait une perte d'air arbitraire (σ = 150 s⁻¹, Q ~30 à 1,5 kHz). Refait
sur le stade avec 3 niveaux : **caisse PLA nue (σ 30) : −5,5 / +5,7 dB** sur la vitesse du
cône entre 500 Hz et 4 kHz (mode vers 2,1 kHz) ; σ 150 : ±1,3 dB ; **avec ouate (σ ~1500) :
+0,4 dB**. Le grave n'est pas concerné (l'air de la caisse est un ressort qui rend son
énergie ; l'amortissement à fc vient du moteur, Qtc 0,71). Au-delà de ~1 kHz il FAUT
absorber l'onde arrière. Ce modèle ne voit que l'effet moyen sur un cône rigide ; la
transmission par le cache-noyau et les modes de cône s'y ajoutent en réalité.
→ La remarque « +1,3 à +2 dB entre 2 et 4 kHz pour toutes les formes » plus haut valait
pour une caisse déjà amortie : caisse nue, c'est ~±6 dB.

## Absorbant imprimé vs ouate (`mpp_study.py` → `mpp_log.txt`)

Paroi intérieure fendue ou micro-perforée, parallèle au fond à 45°, lame d'air **D = 10 mm**
(D = 15 mm toucherait l'aimant). Meilleur candidat : **fentes 0,3 mm, paroi 1,2 mm, 2 %**
d'ouverture : alpha 0,85 à 2 kHz mais **0,10 à 1 kHz et 0,11 à 4 kHz** (bande étroite).
Tolérance ±0,1 mm : alpha moyen 1,5-3 kHz de 0,51 à 0,76 (la compensation de trous Bambu
corrige le retrait systématique, pas la dispersion). FDTD stade avec l'amortissement
équivalent du pire cas : **−0,3 / +0,6 dB** (ouate : ±0,4 dB). Limites : conversion
absorption → amortissement de type Sabine (approximative dans une si petite caisse) ;
le FDTD applique un amortissement constant en fréquence, ce qui flatte l'absorbant imprimé
au-delà de ~3,5 kHz (estimation ~±1,5 dB là). Au grave, la lame d'air reste reliée à la
caisse à travers les fentes (impédance des fentes ≪ celle de la lame à 128 Hz) : pas de
perte de volume.
