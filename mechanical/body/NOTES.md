# Bernard — cube robot de bureau (FreeCAD)

Cube de 164,8 × 164,8 × 162 mm (+ socle à venir) : dessus lumineux (bandeau LED), visage en
façade (yeux en matrices 8×8, joues, bouche = fente carte SD), feuille sur un servo au
sommet. Modèle cible : l'image de référence partagée par l'utilisateur (cube blanc, dessus
violet, yeux pixel, joues rouges, socle avec bouton, écran et 3 boutons).

L'utilisateur parle **français**. Imprimante **Bambu Lab**, slicer **OrcaSlicer** (flatpak).

## Règles
- **Pièces imprimées = gelées.** `frozen.json` liste les pièces déjà imprimées (sha256 de
  leurs fichiers). Ne jamais les modifier : faire une nouvelle version (`partX_v2.py`).
  `python3 frozen.py` vérifie, `python3 frozen.py freeze <pièce> "<note>"` gèle une pièce
  (puis tag `printed/<pièce>-vN`). Le hook `tools/pre-commit` refuse tout commit qui
  change un fichier gelé (à réinstaller après un clone : `cp tools/pre-commit .git/hooks/`).
  Les autres pièces doivent rester compatibles avec la géométrie gelée.
- **Ne jamais faire réimprimer pour rien.** Toute modification se fait sur les pièces non
  imprimées, en s'adaptant à la géométrie gelée. Après chaque modification : régénérer,
  `assemble_cube.py`, puis `compat_check.py` (freecadcmd) → **0 FAIL** exigé. Il vérifie les
  fichiers gelés, les chevauchements, les appuis entre pièces, chaque vis (trou ↔ avant-trou,
  vis qui ne se croisent pas), les goupilles, les 24 paires d'aimants, les passages (carte SD,
  tige de la feuille, fil tactile), le servo et les joues. Ajouter un contrôle à chaque
  nouvelle interface.
- **Zéro support** : toute pièce doit sortir sans support dans Orca (supports auto
  activés). Exception acceptée par l'utilisateur (2026-10-04) : les **lamages** (counterbore
  Ø6,8 × 2,3, PartDesign Hole) de la façade / l'arrière V2 (côté plateau, 9 petits supports) et du
  support servo V2 (couché, ~120) — « on mettra des supports au pire ». Après une modification de géométrie : `sh print/orca_check/check_supports.sh`.
- Trous verticaux à l'impression = **hexagonaux** ; trous couchés = **losanges à 45°**
  (un hexagone couché a des pans à 30° que le slicer supporte). Rainures sur la face côté
  plateau = **en V à 45°**.
- Vérifier chaque ajustement numériquement dans FreeCAD (interférences, `isInside`,
  distances) avant de l'affirmer ; montrer le résultat dans le GUI via le MCP freecad.
- Scripts paramétriques : tous les réglages sont en tête de fichier, commentés.

## Chaîne de génération
```
part1_base.py  part2_diffuser.py  part3_wire_plate.py  part4_body.py  part5_side_panel.py
      -> *.step / *.stl (repère monde du cube)
assemble_cube.py   -> Cube.FCStd (+ Ref_* = composants achetés, PCB_* = cartes KiCad)
compat_check.py    -> contrôle de compatibilité (pièces imprimées incluses), 0 FAIL exigé
print_export.py    -> print/*.3mf + *.stl orientés pour l'impression (+ rapport de porte-à-faux)
print/orca_check/check_supports.sh -> découpe Orca de chaque pièce, compte les supports
pcb/pcb_import.py  -> pcb/PCBs.FCStd + pcb/pcb_*_full.step (cartes + volumes d'encombrement)
```
**PartDesign (historique de construction) :** les scripts restent la source de vérité (choix
fait : c'est moi l'éditeur principal ; si l'utilisateur modifie un FCStd à la main, reporter la
modification dans le script). Chaque script construit un FCStd avec l'historique complet via
`pdlib.py` : Spreadsheet `Params` (alias) → Body → Sketch → Pad / Pocket / Hole (fraisures =
PartDesign Hole), puis exporte les STEP depuis les Bodies. Géométrie donnée en coordonnées du
cube ; esquisses **entièrement cotées** (plus de contrainte Block, 2026-10-04) avec des cotes
nommées selon une règle unique (`pdlib.Sketch`) : rectangles `rN_x/_y/_w/_h`, cercles `cN_x/_y/_d`,
hexagones / losanges `hN_` / `qN_` `_x/_y` (centre) `_d` (sommets opposés) `_a` (angle), fentes
`sN_c1_x…/_d`, autres polygones `pN_vK_x/_y` ; épaisseurs / profondeurs liées au Spreadsheet
(diffuseur et plaque des fils V2 : toutes leurs cotes liées à `Params`). Assemblage éditable
`Bernard_v2.FCStd` (liens vers les Bodies). Fichiers : `part2_diffuser.FCStd` (diffuseur, esquisses cotées), `part4_body.FCStd`
(6 Bodies : Front, Back, Left, Right, TopFrame, Pin), `part5_panels.FCStd` (SidePanel,
FrontPanel). Pièces gelées (part1, part3) : encore des solides Python sans historique (ne pas
les régénérer). À chaque conversion : comparer au STEP précédent (matière ajoutée / retirée).
Alias refusés : noms qui ressemblent à une cellule (`T`, `C`, `P0`…). Un FCStd construit en
headless n'a pas d'affichage : rendre les Tips visibles dans le GUI. Ouvrir `part4_body.FCStd`
dans le GUI prend > 90 s (recalcul) : passer un `timeout` plus long au MCP.

Exécution : FreeCAD headless — le partage NAS `/mnt/nas/media` (autofs) casse la sandbox, y compris celle du
relais D-Bus de flatpak (« Failed to sync with dbus proxy ») d'où `--no-a11y-bus --no-session-bus` :
lancer `flatpak run --no-a11y-bus --no-session-bus --command=FreeCADCmd --nofilesystem=host --filesystem=home org.freecad.FreeCAD
.run_v2.py --pass "script1.py,script2.py"` (exécute les scripts, sortie dans `check_v2.txt`) ; ou
`execute_code_headless` du MCP / `freecadcmd` quand ils marchent, scripts
lancés avec `__file__` = leur chemin. Fermer les documents ouverts dans le GUI avant de
régénérer. `Cube_exploded.FCStd` = vue éclatée faite à la main (déplacements), pas un
assemblage FreeCAD natif.

## Pièces (repère : x gauche→droite, y avant→arrière, z haut ; corps 160×160×140)
| Fichier | Pièce | Matière | État |
|---|---|---|---|
| part1_base | bac LED noir 160×160×20 : 8 canaux de bandeau SK9822 (dents de clipsage à 45°), rebord pour la plaque des fils, logement du diffuseur, fente centrale de la feuille 10×5, fente fils LED (13 ; 21,5), fente + rainure extérieure du fil tactile (x = 80) | PLA **noir** | **IMPRIMÉ 2026-09-23, gelé** |
| part2_diffuser | diffuseur fin : peau 0,6 mm (`SKIN`) + bordure jusqu'à 5 mm (`RIM_IN`) qui pince le bord de la plaque des fils et la sortie du fil ; rien d'autre sous la peau (décision : pas de plots, ils se verraient) ; fil collé à la cyano ; imprimé à l'envers | blanc | **IMPRIMÉ 2026-09-24, gelé** (FCStd compris) |
| part3_wire_frame_v2 / part3_wire_cover_v2 | **remplace la plaque des fils V2** (pas pratique), **sans vis** : **empilement sur une seule marche** du bac (plus de rebord, `STACK` de part1_base_v2) : cadre A (anneau plat 0,7, bord à 2,2 comme le diffuseur, centré par la paroi de 2 mm) avec **dents** à gauche / droite, fil émaillé 0,4 tendu en **zigzag** (14 brins le long de x, pas 9,5, aucun brin sur la bande centrale de la feuille), **tenu par sa seule tension** ; couvercle B (anneau 1,4) **emboîté en force** sur les 13 dents (dents et logements arrondis R0,5, `TOOTH_R`), le fil coincé entre A et B ; le diffuseur pose sur B, les lèvres des panneaux tiennent le tout ; le départ du fil sort entre A et B par la fente du bac (x 80) | blanc | à imprimer (A 10 min, B 14 min, 0 support) |
| part3_wire_plate | plaque des fils 1,2 mm, échelle de rainures (électrode tactile en fil émaillé) + rainure de sortie en V vers l'avant | **transparent** | **IMPRIMÉ 2026-09-24 en blanc (diffuse trop), gelé** ; à réimprimer tel quel en transparent |
| part4a_front | façade : yeux (fenêtres 32,4 à poutres souples + bosses de serrage), joues (segments 5050 clipsés), fente SD + étagère, 4 entretoises carte tactile, rainure en V du fil tactile | blanc | **IMPRIMÉ 2026-09-27, gelé** (fichiers de la pièce ; `part4_body.py` la reconstruit encore dans l'historique et avertit si un paramètre partagé la ferait diverger) |
| part4b_back | plaque arrière, grande ouverture (haut-parleur à venir), vissée | blanc | à imprimer |
| part4c_left / part4d_right | plaques latérales avec poteaux d'angle 10×10 ; en haut de chaque poteau, une goupille en losange (3,35 entre coins, 2,5 mm : 0,025 mm de jeu nominal, le trou imprimé sort plus petit → serrage) dans le trou de vis Ø3,4 du cadre imprimé (1,5 mm de prise) — **à l'essai, ça tient mal** ; la droite revient à une vis fraisée par le cadre dans un avant-trou 2,5 × **20 mm** (M3×8 à M3×20, `TOP_PILOT_DEPTH_RIGHT`) ; pour ça, pas de vis de plaque à z 128 dans les poteaux droits : le trou avant droit z 128 de la façade imprimée reste vide, la vis arrière droite descend à z 110 (`PLATE_SCREW_Z_RIGHT`) | blanc | part4c_left (goupilles) **IMPRIMÉE 2026-09-29, gelée** ; part4d_right (vis) **IMPRIMÉE 2026-10-02, gelée** |
| part4e_top | cadre du haut imprimé à plat, dessus vers le haut : 4 goupilles intégrées à nervures d'écrasement (serrent dans les trous Ø2,9 du bac imprimé → le bac tient seul), barre transversale 8 mm **continue** (plus de passage pour le servo : elle plaque le dessus du servo, axe à z 130,9) | blanc | **IMPRIMÉ 2026-09-27, gelé** |
| part4g_rib | support du servo SG90 horizontal sous la barre du cadre : un profil symétrique extrudé 10 mm (92 × 10 × 16 mm, 9 cm³), imprimé couché sur sa face avant (aucun porte-à-faux) ; plateformes latérales fines (5,6 mm) avec goussets pleins à 30° à la racine ; 2 goupilles en losange serrées par les coins dans des trous carrés 3,0 de la barre ; 2 × M3×8 fraisées **par le dessous**, au-delà des goussets (pointe 0,6 mm sous le dessus de la barre) → servo démontable sans retirer le bac LED | blanc | **IMPRIMÉ 2026-09-27, gelé** |
| part5_side_panel (×3) / part5_front_panel | panneaux décoratifs magnétiques **2,4 mm** (aimant 5×3 qui dépasse dans un creux du corps ; les 4 identiques en épaisseur pour que les onglets à 45° se rejoignent → cube 164,8 mm), pleine face, lèvre haute qui tient le diffuseur ; avant (une seule pièce, **claire**) : fente SD + spots de joues + devant chaque œil une poche 34 mm par l'intérieur laissant une peau de 0,6 mm sur la face extérieure (≈ 3,3 mm d'air entre matrice et peau ; choix de l'utilisateur plutôt qu'un insert séparé contre la matrice) | côtés couleur libre / avant **blanc** | part5_front_panel **IMPRIMÉ 2026-10-16, gelé** (bloc radar à 100 %, `part5_side_panel.py` garde ses fichiers et avertit s'il diverge) ; côtés à imprimer |

Visserie : l'utilisateur a surtout des **M3×8** (fraisées) → tout est en M3×8.
Fixations : plaques avant/arrière → poteaux (12 × M3×8 fraisées, horizontales, à z 12 / 70 /
128 à travers le centre des poteaux, avant-trous traversant tout le poteau : toute longueur de vis passe, jusqu'à M3×20 vérifié), cadre → dessus des
poteaux (à gauche goupilles, tiennent mal ; à droite 2 vis fraisées M3×8 à M3×20, avant-trou 20 mm), support servo → barre du cadre (2 goupilles serrées + 2 × M3×8 par le dessous), socle → dessous des poteaux (M3, avant-trou 8 mm, à venir) : les avant-trous verticaux
s'arrêtent avant les vis horizontales (écart 2,5 mm), carte tactile (4 × M2,5×5, à visser AVANT le
cadre : le servo bloque ensuite le tournevis), servo (2 × M2 du kit, sur le cadre posé à plat). Aimants : ceux de l'utilisateur font **5×3 mm** ; dans le corps (chargés par l'intérieur, peau 0,6) : poches hex 5,0 en V2 (serrées sans colle, compensation de trous Orca activée), 6,1 sur la façade et la plaque gauche imprimées (prévues pour 6×3 → coller) ; panneaux 2,4 mm, poches hex 5,0 × 1,8 (l'aimant dépasse de 1,2 dans un creux du corps) ; 6 par face, mêmes pôles partout.
Détails : `print/PRINTING.md`.

## V2 (2026-10-02) — refonte après les retours d'impression de la V1
Retours V1 : goupilles du cadre cassées dans le bac (fixation pénible), bac flottant au milieu,
plaque des fils 1,2 mm trop opaque, logements d'aimants trop grands (aimants 5×3), vis à **tête
plate de 2 mm** (Ø ≈ 6,4, pas fraisées), servo à 90° (la feuille doit aller avant / arrière).
Scripts V2 séparés, sorties `*_v2.step/.stl/.FCStd` (la V1 imprimée reste gelée, intacte) :
```
part1_base_v2.py  part2_diffuser_v2.py  part3_wire_plate_v2.py  part4_body_v2.py  (+ part5 inchangé)
assemble_cube_v2.py -> Cube_v2.FCStd        compat_check_v2.py -> 0 FAIL exigé (91 contrôles)
assemble_cube_v2_linked.py -> Bernard_v2.FCStd : assemblage ÉDITABLE (App::Link vers les Bodies
                    PartDesign de chaque fichier de pièce : modifier la pièce, recalculer, l'assemblage suit)
print_export.py (pièces _v2 incluses)        check_supports.sh : 0 support sur les 9 pièces V2
```
- **Bac V2 = cadre du haut** (refonte 2026-10-04, plus de pièce cadre) — **IMPRIMÉ 2026-10-13, gelé** (ne plus lancer `part1_base_v2.py`) : imprimé en **blanc** (renvoie la
  lumière), fond de **5 mm** posé directement sur les plaques et les poteaux (z 138 ; dessus du fond
  toujours à z 143 : LED, air et diffuseur inchangés) ; feuillure du diffuseur de 4,5 mm (cadre du fil + fil +
  couvercle + diffuseur empilés, plus de rebord) ; **6 rangées de bandeau** (54 LED, pas 25,5,
  écart central 12 mm), accroches plus petites (débord 0,3, 2 mm, 4 par côté, **en quinconce** : intervalles 1-3-5-7 devant, 2-4-6-8 derrière) ; fixé par **4 vis M3×8
  par le dessous**, à travers les blocs du haut des poteaux, dans des avant-trous borgnes du fond
  (2,4 + toit à 45°, 3 mm de prise) ; le support servo se visse et se goupille sous le fond ; **aucun
  relief ni trou dans la lumière**. Si la lumière filtre à travers les parois blanches : adhésif alu
  à l'extérieur ou paroi extérieure noire (AMS).
- **Fente centrale** (feuille / antenne, mécanisme à revoir) le long de y : diffuseur 5 × 19, plaque
  des fils 5 × 18 (rainure du fil tactile qui la contourne), fond du bac 5 × 11, cadre 5 × 14. Essais
  de mécanisme écartés : trou-pivot, manivelle, 2 tiges parallèles.
- **Diffuseur V2** (**IMPRIMÉ 2026-10-18, gelé**, script compris : il garde ses fichiers) et **plaque des fils V2** = modèles **éditables** dans FreeCAD
  (`part2_diffuser_v2.FCStd`, `part3_wire_plate_v2.FCStd`) : esquisses à cotes nommées liées à la
  feuille `Params` (changer une valeur puis Recalculer ; ex. `SKIN`, `RUNG_3_Y`). Diffuseur = V1 + fente
  centrale (`SLOT_L`, `SLOT_W`) ; plaque des fils 0,6 mm transparente, rainures 0,8 × 0,4 (fil 0,4 à fleur).
- **Corps V2** (façade `part4a_front_v2` **IMPRIMÉE 2026-10-14, gelée** ; plaque gauche `part4c_left_v2` **IMPRIMÉE 2026-10-15, gelée**, plaque droite `part4d_right_v2` (son miroir) **IMPRIMÉE 2026-10-17, gelée** ; `part4_body_v2.py` garde ses fichiers et avertit si elle diverge) : aimants 5×3 **serrés sans colle** : logements hex **5,0** entre plats (corps et panneaux, choix de l'utilisateur),
  dimensionnés pour la **compensation de trous X-Y d'Orca activée** (les trous sortent à la cote) ; plaques avant/arrière vissées aux poteaux à z 12 / 70
  seulement, **lamage** (counterbore) Ø6,8 × 2,3 (accepté avec supports) ; **poteaux coupés en blocs** (bas z 0–20, milieu z 62–78, haut
  5,4 mm sous le cadre, allongé à 21 mm du bord) : la vis du cadre M3×8 **monte par le dessous** à
  travers le bloc du haut (axe à x 6,5 / y 17 depuis les faces extérieures, tournevis droit depuis
  le bas du corps) et se visse dans le cadre (avant-trou 2,5).
- **Cadre V2 : supprimé** (fusionné dans le bac).
- **Panneaux 2,4 mm** (2026-10-04, « façade plus fine ») : aimant 5×3 à moitié dans le panneau (1,8,
  peau 0,6) qui **dépasse de 1,2 mm** dans une **glissière verticale** de la face extérieure des plaques
  du corps (5,4 de large × 1,4, 3 mm plus longue vers le haut, `MAG_SLIDE`) : on pose le panneau 3 mm
  plus haut (son bas passe au-dessus du socle, sa lèvre au-dessus du diffuseur), puis il glisse vers le bas
  et s'aimante (idée de l'utilisateur) ; l'aimant du corps recule derrière (peau
  0,6, bossage 2,4) : 0,8 mm entre les aimants. Le fond plat des creux (côté plateau) prend de petits
  supports dans Orca (accepté comme les lamages ; ou imprimer sans support : ce sont des ponts de
  5,4). Panneau avant : un bloc au dos remplit la fenêtre du radar → 3,8 mm devant les antennes
  (≈ λ/2, capot radar). Cube 164,8 mm.
- **Carte SD** (KiCad `Bernard_Bonus_SDcard`, 35,5 × 33,75, composants dessus, masse en dessous,
  importée : `pcb/pcb_sd_full.step`) posée à plat sur une étagère de la façade (2 mm + 2 rails 6 × 5
  sous les trous), tournée de 180°, entrée du support à 0,3 mm derrière la façade, carte au milieu
  de la fente (centre 1,6 au-dessus de la carte, `SD_CARD_ABOVE`, à confirmer) ; **4 trous Ø2,2 à
  percer à la main** aux coins libres (KiCad (103,4 ; 50), (135,4 ; 50), (103,4 ; 78), (135,4 ; 78),
  ≥ 4 mm de toute piste), 4 vis M2×6 dans des avant-trous 1,6 × 6 ; trous de passage des 2 ergots du
  support.
- **Radar HLK-LD2450** (24 GHz, 44 × 15 × 1,3, STEP fabricant `ref/HLK-LD2450.step`) **vertical**, **retourné
  de 180° : connecteur JST en bas** (2026-10-13 : en haut, la fiche n'avait que 2,6 mm sous l'étagère SD ; le câble
  descend droit dans le socle ; dans le firmware, inverser le signe du X du radar), **centré sous la carte SD** : centre
  x 80 / z 23,5 (la bouche / carte SD remonte de 50 à **52** pour laisser passer la tête de la vis du haut
  et le tournevis sous l'étagère), face antennes plaquée contre l'intérieur de la façade, fenêtre
  13,7 × 39 devant les antennes, panneau + bloc = 3,8 mm (≈ λ/2 dans le PLA, capot radar ; bloc raccourci de
  3 mm en haut pour la glissière) ; 2 vis M2×4
  dans ses trous d'angle (avant-trous hex 1,6 traversants). Dans `Cube_v2` : enveloppe simplifiée
  (le STEP de 1000 solides est trop lourd pour les contrôles) ; STEP détaillé dans `Bernard_v2`.
- **Levier de la feuille** (`part7_leaf.py`, 2026-10-17, dessin de l'utilisateur ; **IMPRIMÉ 2026-10-18, gelé**, script compris) : pièce en L (4,4 mm d'épaisseur, 0,3 de
  jeu) qui pivote dans la fente centrale : montant = **tige fine 3 × 3** (côté +x, face plateau) qui sort de **20 mm** au-dessus du cube, pointe chanfreinée 0,6 et
  **encoche en V** (0,4 de chaque côté y, à 4 mm du bout) pour une **pièce à clipser dessus** (à faire ; `ROD`, `CLIP_*`), pivot au coude sur une **vis M2×10
  (ou ×12)** (le long de x, **y 81 / z 153,4 : 6 mm sous la peau**, pour que le pied ne sorte jamais de la fente)
  tête côté −x d'une **collerette** tout autour de la fente sous la peau du diffuseur V2 (8,5 de haut, côtés 3, bouts 1,5 :
  brins du fil tactile à y 68 / 92 à 0,8 ; `PIVOT_Y`, `PIVOT_DROP`, `COLLAR_*`), passage losange 2,2 côté −x, **vissée** dans
  le côté +x (avant-trou losange 1,6, 2 mm de filet en M2×10, 3 en M2×12), **libre** dans le levier (hex 2,2) ;
  ballant ±2,5° (bout ±1,6 mm), glissement ±0,3 ; seul il bascule de 37° en arrière (bout de la fente) à 46° en
  avant. Pied aminci côté −x (et dessous du bossage) pour la biellette, goupille filament 1,75 à y 75 (serrée dans le pied,
  libre dans la biellette, prisonnière des parois de la collerette).
- **Commande servo** (`part8_servo_link.py` → `part8a_crank`, `part8b_link` : **IMPRIMÉES 2026-10-18, gelées**, le script garde leurs fichiers), **SG90 standard** (cannelé Ø4,8 dont le bout
  est à 29,0 du fond du servo ; TowerPro : 31 avec le palonnier, patte à 16) : quadrilatère croisé. Le servo **recule de
  2,4 mm** (face d'appui des pattes du support servo V2 à x 91,5, `RIB_Y = (68.5, 80.2)`, vis / goupilles toujours sur le
  plan 75,9 du bac imprimé) pour que le cannelé finisse dans la manivelle. **Manivelle** 4,5 mm (moyeu Ø6,6, bras 5, alésage hex 4,6 traversant, 2 mm de prise sur le cannelé, sans vis), **inclinée de 13° vers le
  haut au neutre** (`CRANK_ANGLE` : équilibre la course) ; **V1 imprimée** (`part8a_crank` téton Ø3 + `part8b_link` mâchoire en C : retenue de 0,08 mm
  seulement, la biellette sortait à la moindre force) **remplacée** par **`part8a_crank_v2`** (trou borgne hex 1,7 × 2,4 au rayon de la manivelle pour une goupille filament 1,75, pas de téton) +
  **`part8b_link_v3`** : biellette 1,4 mm (x 78,4–79,8, 22,5 entre axes) par la fente du fond, **rond complet aux deux bouts, sans vis** (trou rond Ø2,0 libre sur une
  goupille filament 1,75 : en haut serrée dans le pied de la feuille, en bas serrée dans la manivelle, **bout côté −x aplati au fer chaud = rivet**). Un rond
  complet ne s'enfile pas sur un téton intégral (la biellette doit rester à x ≥ 77,5 pour passer la fente 5 mm du fond ; avec la meilleure inclinaison possible
  le rond n'atteint que x 78,9 : pas de retenue fiable) → on pose la goupille **par le dessous, côté −x** (dégagement Ø6 vérifié), diffuseur et feuille posés, feuille inclinée
  jusqu'à ce que le rond soit en face du trou de la manivelle. **Course : servo +36° → feuille 34° en arrière, servo −60° → feuille 34° en avant** (sens inversé, non
  linéaire près de l'avant), sans collision sur toute la course, pied toujours sous la peau (`compat_check_v2`). 0 support.
- **Support servo V2** (`part4g_rib_v2`, **IMPRIMÉ 2026-10-18, gelé**, `part4_body_v2.py` garde ses fichiers) = support V1 (apprécié) tourné de 90° autour de (80, 80), 11,7 d'épaisseur ; manivelle libre de −71° à +41° (butées : support / fond du bac), course utilisée −60° … +36° : axe du servo le long
  de x, feuille avant / arrière, débattement mesuré ±15,3° ; lamages en losange 6,8 sous les plateformes.

## Socle (part6_base.py, 2026-10-04) → part6_base.FCStd, part6a/b/c *.step/.stl, part6_base.json
212 × 219 × 45 mm (z −43 … 2) ; **façade penchée vers l'arrière de 30°** (`FACE_TILT`, choix de
l'utilisateur ; pencher plus n'amincit pas le socle avant ~55° : carte + 2 cm d'écran = bloc 37 × 21,5) ;
le cube est **reculé** (bord avant 39,6 mm devant le cube, arrière 13,6) pour que le haut de la carte
passe devant les colonnes du cube. **Chanfreins** 1,5 sur les arêtes extérieures (dessus, coins, arêtes
de la façade, dessous), 1,0 sur l'ouverture du cube, arête avant du dessus asymétrique 0,5 / 1,5 (sinon
supports). L'écran est **décalé à gauche** (sa place sur la carte KiCad ; le centrer demanderait 261 mm, plus que le
plateau de 256 : l'utilisateur garde le décalage) ; la carte est placée pour que le potar et le dernier bouton
soient à la même distance des bords (`PCB_TX` calculé), cales sur les côtés pour les rainures.
- **part6a_base_top** (dessus + façade penchée) : ouverture du cube avec ses panneaux (−2,7 … 162,7 : il
  s'enfonce de 2 mm et pose sur les colonnes du fond) ; les panneaux descendent dans l'ouverture et
  s'enlèvent en les remontant de 3 mm (glissières des aimants) puis en les tirant ; écran OLED 3,12" : verre **0,8 mm derrière une peau** de la façade, ouverture = zone allumée
  (76,8 × 19,2, supposée centrée sur le verre ; vitre mesurée à 32 mm du bord gauche de la carte, `glass_x0` de pcb_import) + 0,6, **lunette chanfreinée** de 3,2 tout autour (bas ≥ 45°), trou du potar 7,2, 3 trous de boutons étagés ; imprimé **dessus contre le plateau**, trous en
  goutte d'eau → **0 support** (1 h 41) ; **2 butées verticales** (4 × 3, `PCB_STOP`) descendent du dessus à 0,2 mm derrière
  le coin haut arrière de la carte façade, aux deux bouts (la carte n'est pas tenue par les rainures du fond imprimé) ; le haut du module écran passe dans un dégagement du dessus.
- **part6b_base_box** (fond + arrière + côtés) — **IMPRIMÉ 2026-10-12, gelé** (`part6_base.py` ne réécrit plus ses fichiers et avertit si le script diverge) : la carte façade (199,25 × 36,75) glisse le long de la
  pente dans 2 rainures inclinées des côtés et se pose dans une rainure du fond ; **erreur de conception** : les
  rainures commencent 0,375 mm au-delà des bords de la carte (parois à 200,0, carte KiCad 199,25 vérifiée) → la
  carte n'entre pas dans les rainures latérales (tenue par la rainure du fond et les butées du dessus) ; 4 colonnes creuses
  sous les poteaux du cube : **vis M3×12 par le dessous** (tournevis dans la colonne, tête sur un toit à
  45°) ; 5 × M3×8 par le dessous dans le dessus (lamages : 8 petits supports, accepté) ; 3 h 58.
- **part6c_button_cap** ×3 : capuchon à collerette sur chaque bouton 12 × 12 (**dépasse de 3 mm**).
- **part6d_pot_knob** : bouton du potar Ø14, emmanché sur l'axe (alésage hex 6,0) à travers un trou 10,6 de
  la façade, **dépasse de 6,5 mm** ; imprimé tête en bas.
Repère de la façade : `F(u, s, d)` (s le long de la pente, d vers l'intérieur) ; placement de la carte
dans `part6_base.json` (lu par `assemble_cube_v2.py` et `compat_check_v2.py`). Potar : corps 9 mm + axe
Ø6 jusqu'à 20 mm (`POT_BODY_H`, à confirmer). Reste à placer : carte main, alim, haut-parleur.

## Électronique (KiCad 10 flatpak `org.kicad.kicad`, `kicad-cli`)
Projet : `/home/sushi/Documents/dev/42/module_elec/hardware/module-elec-bernard/pcb_design`
(ne pas modifier sans demande explicite ; alim et « bonus » viendront plus tard).
- **main** (88×44, ATmega2560 + CH340C) → ira dans le socle.
- **capacitive_touch** (17×18,7, AT42QT1010) → sur la façade, broche ELECTRODE à 7 mm de
  l'entrée du fil (x 80, z 126).
- **led_matrix** (36×36, MAX7219) ×2 → derrière les yeux ; matrice supposée surélevée de
  8,5 mm sur barrettes (`MATRIX_RAISE`, à confirmer).
- **front_panel** (199×37 : potentiomètre, 3 boutons, écran via JST) → façade du socle.
Revue faite : points confirmés à corriger côté KiCad — pastilles GND/VBUS de l'USB-C sans
net (nom de broches symbole ≠ empreinte), J4 broches 2/3 inversées schéma/PCB,
MAX7219 pilotés depuis le côté 3,3 V du level shifter (VIH 3,5 V), gerbers main datés du
2 sept. (à régénérer). Suggestions : SYNC de l'AT42QT1010 vers le MCU (mesure entre deux
trames du bandeau), connecteur servo avec 5 V/GND + condensateur. (Le « court-circuit
CLK » annoncé une fois était une erreur de parsing : le bandeau a bien son horloge USART3.)
Attention en lisant les netlists : garder les noms de nets hiérarchiques complets.

## En suspens
- Socle : placer la carte main, l'alim, le haut-parleur ; hauteur réelle du potar.
- Débattement de la feuille ±7° : proposer d'allonger les fentes diffuseur + plaque des
  fils à ~18 mm (±15°) — question non tranchée.
- Fixation du bac LED au corps (seulement goupilles + lèvres des panneaux) : proposer 2 vis.
- Retours d'impression attendus : serrage matrice (`BUMP_IN`), aimants (`MAG_D`),
  clipsage bandeau (`PCB_POCKET`, `LIP_OVER`), dimensions réelles du lecteur SD.
