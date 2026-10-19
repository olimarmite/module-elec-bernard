# Module ND91-4 rev D — caisse close « stade » monobloc + cadre d'espacement

Remplace le bass-reflex rev C.2 pour Bernard. Choix argumentés dans `../shapes/README.md` :
avec l'EQ du TAS5805M (~30 W mono), le grave est limité par l'excursion (Xmax), pas par le
volume ; la caisse close est la plus simple à fabriquer et ne souffre ni de bruit d'évent,
ni de résonance de tuyau, ni de sensibilité aux tolérances d'impression.

## Pièces (2, imprimées sans support)

| Pièce | Fichier | Impression |
|---|---|---|
| Module (caisse + bafflre) | `ND91_revD_module.stl` | **bafflre (face y=146) sur le plateau**. Parois 3,2 mm = 2 périmètres par face + 15 % gyroïde ; bafflre 8 mm idem. Dos fermé à 45° : aucun pont > 2,8 mm (`printability_check.py`). ~175 cm³ de PLA massif, moins avec l'infill, ~4-5 h |
| Cadre d'espacement 10 mm | `ND91_revD_frame.stl` | à plat, face plaque (y=156) sur le plateau ; aucun porte-à-faux |

`build_revD.py` (FreeCAD, paramétrique) régénère tout + `geometry_revD.json`.

## v2 (14/10/2026) — corrections après la 1re impression

À la pose du HP sur le module imprimé, les trous ne tombaient pas en face. Les trous sont
pourtant conformes (Ø93,3 mesuré sur le STL = fiche Dayton = STEP) ; deux défauts de forme,
masqués par une tolérance trop large de `verify_revD.py` (0,05 cm³) :

1. **Bloc de cosses du HP contre l'ouverture** : sous la face d'appui (y −5 à −8), le HP
   atteint r 41,4 mm pour une ouverture r 39,25 (20 mm³ de recouvrement) -> le HP est poussé
   de ~2 mm à l'opposé des cosses. Correction : **chanfrein 45° de 5 mm sur le bord intérieur
   de l'ouverture, tout le tour** (indépendant de l'orientation du HP ; s'élargit vers le haut
   à l'impression -> pas de porte-à-faux ; 3 mm de PLA conservés jusqu'aux avant-trous).
2. **Collerette sous le cadre** : la collerette (1 mm, pointes à r 57,7) dépassait l'ouverture
   du cadre (27 mm³) -> le cadre aurait reposé sur les pointes. Correction : **poche de 1,6 mm
   dans le cadre** = contour réel de la collerette (STEP Dayton) + 2,5 mm de jeu dans toutes les
   directions (imprimée sur le dessus -> pas de porte-à-faux).

`verify_revD.py` : tolérance ramenée à 0,5 mm³ (bruit de maillage) + test du cadre avec le HP
décalé de 2,5 mm dans 8 directions. Vb net 0,633 L (+0,6 %, négligeable). Tout PASS
(verify, printability, airpath + mutation). Fichiers de la 1re impression : `archive_v1_imprime/`.

**Module v1 déjà imprimé** : utilisable — repercer les avant-trous à Ø3 (6 mm max) en pointant à
travers la collerette, HP calé contre les cosses (~2 mm de décalage, collerette encore 3 mm sur
l'ouverture), un peu de ruban sur la cosse qui touche. **Le cadre v2 est compatible avec le
module v1** (mêmes trous de vis, jeu de 2,5 mm pour le HP décalé). Les rendus de `renders/`
montrent la v1.

## Géométrie

- Enveloppe Bernard x 10,5..149,5, z 13..114, y 45..146 (module) + 146..156 (cadre).
- Section en stade 139 × 101 (bouts R 50,5), partie droite y 95,5..138, fermeture à 45°
  jusqu'à y = 45,5. Bafflre rectangulaire 139 × 101 × 8 mm.
- **Volume net 0,629 L** (HP réel déduit : 41,4 cm³).
- HP centré sur la fenêtre de Bernard (80, 65). Collerette **posée sur la face plateau**
  (pas de lamage = pas de plafond en porte-à-faux, appui le plus plan possible).
- 4 avant-trous **borgnes** Ø2,8 × 6 mm pour vis auto-taraudeuses Ø3,5 (#6) : pas de trou
  traversant (en FDTD, les 4 trous traversants de la rev C.2 formaient un second évent).
- 2 passages de fils Ø1,8 dans le fond plat (y = 128) pour du fil AWG22 (Ø1,5 isolé).
  Jeu résiduel 0,15 mm : fuite négligeable (coupure 1,8 Hz). Sans fils, le contrôle d'air
  détecte bien la fuite (mutation `revD-sansfils`).
- Cadre : ouverture Ø94 + 4 dégagements de pattes ; 2 dégagements pour les bossages bas de
  `part4b_back` ; 4 trous fraisés M3 (vis Ø3 × 16 auto-taraudeuses dans 4 avant-trous
  borgnes du bafflre).

## Montage

1. Passer les 2 fils dans les trous depuis l'extérieur, les ressortir par la découpe, les
   souder au HP.
2. **Ouate de polyester (5-8 g, non tassée) dans le fond à 45°, derrière l'aimant**, par la
   découpe, sans qu'elle touche le panier ni le cône. Indispensable : caisse nue = ±6 dB
   de coloration vers 2 kHz (`../shapes/damping_log.txt`) ; avec ouate ±0,4 dB. Elle
   augmente aussi le volume apparent (~+10-15 %) : fc baisse un peu → régler le Linkwitz
   sur le pic d'impédance **mesuré après garnissage**. À défaut d'ouate : **coton hydrophile
   défait** (boules étirées, disques démaquillants séparés en couches et ébouriffés), 3-5 g,
   remplissant LÂCHEMENT tout le fond en pointe — aussi bon que l'ouate. Disques laissés
   compressés : peu efficaces sous 4 kHz (`../shapes/cotton_log.txt`). Le coton prend
   l'humidité : caisse au sec.
3. HP sur la face plateau du bafflre, 4 vis auto-taraudeuses Ø3,5 × 10.
4. Cadre sur le bafflre, 4 vis M3 × 16 fraisées.
5. Fixation à Bernard : **décision ouverte** (voir ci-dessous). Option sans modifier Bernard :
   adhésif mousse double face 1 mm (type VHB) entre le cadre et la face intérieure de la
   plaque arrière (y = 157), qui assure aussi l'étanchéité du passage.

## Acoustique (`../sim1d/revD_study.py`, `revD_log.txt`)

| Grandeur | Valeur |
|---|---|
| Caisse | fc 128 Hz, Qtc 0,71 |
| Impédance (recette) | **un seul pic : 127 Hz / 44 Ω** (`imp_revD.csv`) — un 2e pic ou un creux = fuite |
| EQ TAS5805M | Linkwitz (f0 128,1 Hz, Q0 0,709) → (70 Hz, Q 0,707), gain 1 en haut ; passe-haut Butterworth 2e ordre 35 Hz ; boost max 8,7 dB |
| Avec EQ | F3 **73 Hz** |
| Limite d'excursion | Xmax atteint à **87 dB SPL @1 m** dans le grave (≈ 3,3 W équivalent plat) → DRC multibande : grave limité, médium libre jusqu'à 30 W |
| Parois (modèle analytique, `../shapes/`) | débit des parois ~46 dB sous le cône, 1er mode ~2 kHz |
| Modes internes (FDTD) | caisse nue : ±6 dB vers 2,1 kHz → **ouate obligatoire** (±0,4 dB) |

## Contrôles (tous PASS)

- `python3 ../airpath_check.py revD` : caisse close, aucune fuite (HP + fils en place).
- `python3 ../printability_check.py ND91_revD_module.stl y 146 -1` (et cadre `y 156 -1`).
- `verify_revD.py` (FreeCAD) : HP réel vs module 0,021 cm³ et vs cadre 0,027 cm³ (contacts) ;
  aucune collision module / cadre / cône à +Xmax avec les pièces de `Bernard_v2.FCStd` ;
  cône à +Xmax à y = 156,7, panneau arrière à y = 160.

## À traiter côté Bernard (projet en lecture seule ici)

1. **Le panneau arrière décoratif (`part5_side_panel`, plein) ferme la fenêtre** : il faut
   une grille devant le HP (≥ 50 % ouvert sur Ø ~90), sans quoi le son est bloqué. Le
   cône à +Xmax reste à 3,3 mm de la face intérieure du panneau.
2. **Fixation** : adhésif mousse (ci-dessus), ou des pattes à ajouter sur `part4b_back` (pas
   encore imprimée). Les trous du cadre tombent dans l'ouverture de la fenêtre (pas de
   matière de plaque en face) : on ne peut pas visser à travers la plaque actuelle. Les
   marges plaque/module (4,6 mm sur les côtés, 2 mm en haut) sont trop étroites pour une vis.

## Simulation acoustique 3D (`fdtd_revD.py` → `renders/fdtd_*.png|gif`, `fdtd_revD_log.txt`)

Rev D telle qu'imprimée dans Bernard (module + cadre voxelisés 2 mm, HP réel couplé, plaque,
panneau plein ou grille, pièce à bords absorbants, coton = milieu poreux Darcy 15 kRayl/m —
modèle validé : `../compact_bernard/val_log.txt` V4, ±0,2 dB).
- Impédance : pic **129 Hz** (sim1d 127 Hz). Hauteur 26 Ω avec bords absorbants, 38 Ω avec
  bords p = 0 (`renders/fdtd_check_sponge.txt`) : les bords absorbants proches amortissent
  artificiellement le grave ; la fréquence est fiable, la hauteur pas.
- Caisse nue : creux/pics étroits de ±2-3 dB vers 2,2-2,8 kHz (modes internes) ; avec coton :
  lisse. Avec EQ : F3 75 Hz.
- 1 kHz, point dans la pièce : panneau plein = rien ne sort (paroi rigide du modèle) ;
  grille = 104 dB → **grille indispensable**.
- La pente au-delà de 1 kHz est un artefact (piston sans directivité ni modes de cône) :
  seules les irrégularités comptent.
