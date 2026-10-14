# bonus_pcb — firmware audio TAS5805M sur ATmega1284P

Firmware bare-metal (C, avr-gcc, sans Arduino) de la carte **Bernard_Bonus** : un ATmega1284P à 16 MHz pilote un ampli classe D **TI TAS5805M** câblé en **PBTL** (mono), via un level shifter TXS0108E. La musique arrive du PC par l'UART : un script Python décode n'importe quel fichier, et la carte la joue. Toutes les protections du haut-parleur sont appliquées **dans le TAS**.

État au 2026-10-14 : chaîne complète validée sur la carte avec un **Dayton ND91-4** (4 Ω, 30 W) dans l'enceinte close **rev D** (0,63 L), PVDD 10 V. Voir `agent_handoff/STATUS.md` (état détaillé) et `agent_handoff/REPORT_2026-10-04.md` (rapport de session).

---

## Démarrage rapide

```sh
make re flash                                   # build + flash (profil par défaut : ND91-4 en enceinte rev D, PVDD 10 V)
uv run tools/stream.py musique.mp3              # joue un fichier (touches : + / - volume, m mute, q quitter)
uv run tools/stream_live.py --virtual-sink      # son du PC en direct : sortie "Bernard_TAS5805M" à choisir dans les réglages son
uv run tools/sdcard.py ~/Musique               # prépare une carte SD (choix, ordre, tags, conversion, gravure)
uv run tools/control.py                         # télécommande : flèches morceau/volume, 1-9, espace, m ; état en direct
picocom -b 500000 /dev/ttyUSB5                  # console seule (Ctrl-A Ctrl-X pour quitter)
make profile                                    # affiche la protection HP du build (gain, puissance max, filtres)
make sim sim-stream sim-pvdd sim-fault          # bancs de test virtuels (simavr via nix)
```

- Le port série change selon l'ordre de branchement (`/dev/ttyUSB0` en ce moment, CP2102) : `UPLOAD_DEVICE` dans le Makefile, `--port` pour le script (défaut `/dev/ttyUSB5`).
- Toujours `make re flash` quand on change une option : les options de build ne sont pas suivies par les dépendances de Make.
- Le script ouvre le port, ce qui redémarre la carte : c'est normal, il attend son premier message pour envoyer.

---

## Matériel (schéma `pcb_design/Bernard_Bonus`)

| Signal | ATmega1284P | Côté TAS5805M (via TXS0108E) |
|---|---|---|
| I2S SDIN | PD3 (TXD1, USART1 en SPI maître) | SDIN (8) |
| I2S SCLK | PD4 (XCK1) | SCLK (7) |
| I2S LRCLK | PD5 (OC1A, Timer1) | LRCLK (6) |
| I2C SCL / SDA | PC0 / PC1 (TWI, **400 kHz**) | SCL (11) / SDA (10), pull-ups 4,7 kΩ des deux côtés |
| PDN | PC2 | PDN (12), pull-up 10 kΩ |
| ADR/FAULT | PC3 | ADR/FAULT (3), 15 kΩ vers 3,3 V |
| Console + stream | PD0/PD1 (USART0, **500 kbaud**) | — |

- Sortie PBTL conforme au schéma d'application TI (OUT_A± ensemble → L1, OUT_B± → L2, 10 µH + 680 nF).
- Adresse I2C trouvée : **0x2C** (le datasheet prévoit 0x2D avec 15 kΩ ; les pull-ups du TXS0108E faussent sans doute la mesure). Le firmware essaie les deux.
- Le TAS **ne répond pas en I2C sans PVDD**, même si DVDD vient du LDO de la carte.

---

## Architecture

```
PC : fichier --ffmpeg (limiteur)--> mu-law 8 bits --UART 500k-->
Carte : ISR RX --> tampon 8 Ko --> boucle principale --> anneau I2S 256 o --> ISR UDRE --> USART1 SPI --> TAS5805M
                                                                 Timer1 OC1A --> LRCLK
TAS5805M : passe-haut + Linkwitz + passe-bas + plateau de grave (biquads DSP) --> volume --> gain analogique --> PBTL --> HP
```

| Module | Rôle |
|---|---|
| `srcs/i2c/` | driver TWI (celui de l'utilisateur, API inchangée) |
| `srcs/uart/` | console USART0 : prints bloquants (boot) + file non bloquante (pendant la lecture) |
| `srcs/i2s/i2s.c` | I2S left-justified 16 bits, 32 BCK/trame : USART1 en SPI maître (SCLK, SDIN) + Timer1 CTC (LRCLK) ; ISR UDRE en assembleur (~39 cycles/octet) |
| `srcs/i2s/i2s_probe.c` | analyseur logique logiciel : cale LRCLK sur le MSB à 1 cycle près, affiche les signaux en ASCII |
| `srcs/stream/` | réception UART (ISR asm), tampon 8 Ko, contrôle de flux par crédits, décodage mu-law, commandes de volume |
| `srcs/tas5805m/` | init, volume, fautes, écriture des biquads DSP (coefficients générés), plateau de grave |
| `srcs/tone/` | générateur de sinus de test |
| `srcs/main.c` | orchestration, surveillance de l'ampli, ligne de statut |
| `tools/stream.py` | côté PC : décodage ffmpeg, limiteur, envoi rythmé, touches de volume |
| `tools/stream_live.py` | côté PC : capture en direct (PipeWire/PulseAudio via ffmpeg), latence ~150 ms, compensation de dérive d'horloge |
| `tools/gen_dsp.py` | lancé au build : tous les coefficients DSP + table du plateau de grave (modèle Thiele-Small, air libre ou enceinte close) → `build/gen/dsp_gen.h` |
| `sim/` | banc virtuel simavr + faux TAS5805M ; modèle Python du calage LRCLK |

### Fréquence d'échantillonnage
`fs = F_CPU / (64 × (UBRR+1))`. Avec 16 MHz, **seul UBRR=5 (41 667 Hz) marche en détection auto** (le TAS le classe « 48 kHz »). UBRR=6 (35 714 Hz) est refusé en auto mais passe avec `FS_MODE=6` (32 kHz forcé + erreur ignorée). Les fichiers sont rééchantillonnés à 41 667 Hz par `stream.py`. Un quartz de 18,432 MHz donnerait 48 kHz exacts avec UBRR=5.

### Protocole UART (PC ↔ carte)
- PC → carte : audio mono mu-law (1 octet/échantillon). `0x7F, v` = commande « volume DIG_VOL = v » (0x7F est le zéro « négatif » du mu-law, jamais envoyé comme audio).
- Carte → PC : texte de console + messages de crédit `0x02, libre(u16 LE), reçu(u32 LE)`. Le PC n'envoie que tant que `envoyé - reçu < libre` : pas de débordement possible, un message perdu ne fait que ralentir.
- Option 16 bits brut à 1 Mbaud (`STREAM_FORMAT=s16 UART_BAUD=1000000`), validée en simulation seulement : le CP2102 ne tient pas 1 Mbaud.

---

## Protection du haut-parleur (dans le TAS, quelle que soit la source)

| Protection | Comment |
|---|---|
| Plafond de puissance | pleine échelle = `min(PVDD, √(W × Ω))` via le gain analogique (`AGAIN`) + volume numérique max ; vérifié à la compilation |
| EQ fixe | biquads EQ 1-3 : passe-haut, transformée de Linkwitz (enceinte close), passe-bas |
| Plateau de grave | biquad EQ 4, recalculé à chaque cran de volume : coupe le grave à fort volume, le relève à faible volume, course de la membrane < 80 % Xmax (sinus pleine échelle, toute fréquence) |
| Défauts graves | surintensité, DC, surchauffe → sortie coupée (HiZ) **jusqu'au reset** |
| Coupure PVDD | détectée, réinit automatique au retour |
| Relecture DSP | au démarrage, les 4 biquads sont relus dans la puce et comparés (`-> DSP verified`) ; après chaque changement de volume, le plateau de grave est relu (`bass shelf readback ok`) |

Les biquads sont dans le book 0xAA page 0x24 (format 5.27, `b0 b1 b2 -a1 -a2`, MSB en premier), adresse et format repris des exports TI PurePath Console du dépôt sonocotta/esp32-tas5805m-dac et vérifiés sur la carte.

### Profils (`SPEAKER`, `PVDD` dans le Makefile)
| | small3w (HP de test 3 W) | nd91 (Dayton ND91-4), défaut |
|---|---|---|
| PVDD 5 V | AGAIN 0x1F, max 1,4 W | AGAIN 0x1F, max 3,1 W |
| PVDD 7,5 V | — | AGAIN 0x18, max 6,9 W |
| PVDD 10 V | — | AGAIN 0x13, max 12,2 W (défaut) |
| PVDD 12 V | — | AGAIN 0x12, max 13,7 W |
| Filtres | passe-haut 150 Hz ordre 4 | `ENCLOSURE=revd` (défaut) : passe-haut 35 Hz, Linkwitz 128 → 70 Hz, passe-bas 17 kHz, plateau 100 Hz de −12 à +4 dB ; F3 71 Hz. `ENCLOSURE=free` : passe-haut 60 Hz, plateau 150 Hz jusqu'à +8 dB |

`PVDD` décrit l'alimentation, il ne la règle pas : à garder cohérent avec la vraie tension. Puissances = sinus à pleine échelle, volume max.

---

## Options de build

| Variable | Défaut | Effet |
|---|---|---|
| `SPEAKER` / `PVDD` | `nd91` / `10` | profil HP, voir ci-dessus |
| `ENCLOSURE` | `revd` | ND91-4 : `revd` (close 0,629 L) ou `free` (air libre) |
| `BOX_L`, `HPF_HZ`, `HPF_ORDER`, `LT_F0/Q0/FP/QP`, `LPF_HZ` | selon profil | DSP fixe (0 = coupé). Avec de l'ouate, baisser `LT_F0` (~122) |
| `SHELF_HZ`, `SHELF_MIN_DB`, `SHELF_MAX_DB` | selon profil | plateau de grave suivant le volume |
| `SOURCE` | `stream` | `stream` = musique du PC, `tone` = sinus de test |
| `TONE_HZ`, `SWEEP` | 440, 0 | son de test ; `SWEEP=1` balaye 100 Hz → 8 kHz |
| `VOLUME` | `0x40` (−8 dB) | volume au démarrage |
| `STREAM_FORMAT`, `UART_BAUD` | `ulaw`, 500000 | format et vitesse du lien PC |
| `I2S_UBRR`, `FS_MODE` | 5, 0 | fréquence d'échantillonnage, détection forcée du TAS |

### `tools/stream_live.py` (son du PC en direct)
- `--virtual-sink` : crée une sortie audio « Bernard_TAS5805M » (supprimée en quittant) ; les applis qu'on y envoie (ou toute la sortie par défaut) jouent sur la carte, et seulement sur elle.
- Sans option : capture ce que joue la sortie par défaut (le son reste aussi sur les HP du PC). `--source NOM` pour une autre source (`pactl list short sources`).
- `--latency-ms` (défaut 150) : avance gardée sur la carte, au moins ~110 ms (la carte démarre à un demi-tampon).
- Mêmes touches et options de volume que `stream.py` (`--db`, `--volume`, `--no-limit`, `--port`).
- Les deux scripts survivent à un redémarrage de la carte (faux contact sur RESET ou l'alim) ou à une coupure du port USB : reprise automatique et volume renvoyé.

### `tools/sdcard.py` (préparer une carte SD, sans système de fichiers)
- Interface texte en 4 étapes : choix de la carte (disques amovibles seulement, jamais le disque système ; son répertoire est relu), ajout de fichiers du dossier (espace), liste de lecture (morceaux `[card]` déjà présents + `[new]`, ordre avec `u`/`d`, retrait avec `x`, tags), résumé (`n` normalisation, `c` compactage).
- Métadonnées artiste / titre / album, toujours en **ASCII pur** (translittération `unidecode` : « Björk » → « Bjork », « Мумий Тролль » → « Mumii Troll' »). Source : tags du fichier, sinon le nom « Artiste - Titre » (sans « (Official Video) » etc.). Dans la liste : `e` éditer, `l`/`L` recherche MusicBrainz (ce morceau / tous, sans clé, stricte : titre + artiste ou durée doivent coïncider, albums studio officiels préférés, tags existants conservés), `f`/`F` reconnaissance audio : d'abord AcoustID s'il est configuré (empreinte Chromaprint calculée par ffmpeg lui-même, muxer `chromaprint` présent dans le ffmpeg de Fedora ; sinon `fpcalc` ; clé gratuite https://acoustid.org/new-application dans `ACOUSTID_KEY` ou `~/.config/bonus_sdcard/acoustid_key`, jamais dans le dépôt), puis Shazam sans clé (client non officiel `shazamio`, peut casser ; jusqu'à 3 passages, résultat « confirmé » si deux concordent, sinon « Shazam? … check » ; un résultat qui contredit les tags existants ne les remplace pas). MusicBrainz complète l'album manquant. Changer les tags d'un morceau déjà sur la carte ne réécrit que le répertoire.
- Les morceaux déjà sur la carte sont conservés : réordonner ou retirer ne réécrit que le répertoire ; les nouveaux morceaux sont écrits après les données existantes, le répertoire en dernier (une gravure interrompue laisse l'ancien répertoire valide). Un morceau retiré laisse un trou ; `c` (compacter) relit les morceaux gardés et réécrit tout de façon contiguë. Une carte sans répertoire bonus_pcb est entièrement réécrite.
- `sudo` est demandé une fois au lancement (lecture/écriture brute du périphérique).
- Conversion : WAV PCM 16 bits mono 41 667 Hz, en-tête de 44 octets, volume homogène (EBU R128 −16 LUFS, crêtes −1,5 dB, désactivable avec `n`) ; les tags ASCII sont aussi ajoutés dans un chunk `LIST/INFO` après les échantillons (le WAV reste étiqueté sur un PC).
- Gravure : hors interface, confirmation en retapant le nom du périphérique, démontage, `sudo dd`, relecture et comparaison. La première gravure d'une carte normale **efface tout** (partition et FAT).
- Format (version 2) : secteur 0 = en-tête (`BRNRDSD1`, version, nombre de morceaux, fréquence, CRC-32), secteurs 1-63 = répertoire (128 octets par morceau, 252 max : LBA, tailles, durée, titre 40, artiste 36, album 32), puis les WAV complets, chacun aligné sur un secteur. Le firmware lit aussi la version 1 (entrées de 64 octets, un nom).
- Sans interface : `sdcard.py build --out carte.img fichiers...`, `sdcard.py inspect carte.img|/dev/sdX`, `sdcard.py devices`, `sdcard.py tags [--musicbrainz] [--shazam] [--acoustid] fichiers...`.

### Lecture de la carte SD (firmware)
- Au démarrage, une carte avec un répertoire valide (CRC vérifié) → lecture de la liste en boucle ; sinon, attente du flux PC comme avant. Chaque morceau est contrôlé (RIFF, PCM, mono, 41 667 Hz, 16 bits) ; un morceau non conforme est sauté avec un message.
- Lecture continue (CMD18, SPI 8 MHz) directement dans un anneau de 2 Ko (~24 ms), enchaînement des morceaux sans trou ; mêmes DSP et protections que pour le PC.
- Budget CPU (trame I2S = 384 cycles) : ISR UDRE ~156 cycles/trame (~40 %), lecture SD ~21 cycles/octet soit ~18 % du temps à 83 kB/s, copie anneau SD → I2S en bloc (`i2s_write_mono_le`, ~20 cycles/trame). Le débit SD est mesuré au démarrage (`SD read speed`, ~450 kB/s sur la carte MSSD0 avec l'ISR active). Première version (un appel `next_sample` par échantillon + SPI octet par octet) : ~50 kB/s utiles seulement, son haché (`buf=0 starved=FF`).
- Télécommande : `uv run tools/control.py [--port /dev/ttyUSB0] [--verbose]` affiche la liste, le morceau en cours, et une ligne d'état (position, volume, tampon, ampli) ; ←/→ morceau précédent/suivant, ↑/↓ volume ±1 dB (borné par le profil du HP), `1`-`9` morceau N, espace pause, `m` muet, `q` quitter. Ouvrir le port redémarre la carte (DTR). Les mêmes touches marchent dans n'importe quel terminal série (`picocom -b 500000 /dev/ttyUSB0` : `n`/`p`, `+`/`-`, ...).
- Un flux PC (`stream.py`, `stream_live.py`) prend la main dès qu'il arrive (≥ 32 octets d'un coup, des touches isolées n'y suffisent pas) ; 3 s après la fin du flux, la carte reprend le morceau en cours depuis son début.

### Options de `tools/stream.py`
`--db` volume de départ (dB), `--volume` gain PC, `--no-limit`, `--highpass` passe-haut PC en plus, `--tone F --seconds S` (sinus de test), `--port`, `--baud`, `--format`.

---

## Console

```
reset cause: reset-pin via bootloader (...)
t=05 underruns=00 state=03 fault1=00 play buf=7664 starved=00 fault pin ok
```
- `reset cause` (au démarrage) : `power-on` (mise sous tension), `reset-pin via bootloader` (bouton reset, ou DTR quand un programme ouvre le port série ; Urboot démarre le firmware par un reset watchdog, d'où MCUSR 0 et r2 0x08), `BROWN-OUT` (le 5 V de l'ATmega est descendu sous 2,7 V). Un redémarrage inattendu pendant la lecture se diagnostique avec cette ligne.
- `underruns` : l'anneau I2S s'est vidé (accroc audible), doit rester à 00.
- `state` : 03 = Play, 02 = HiZ, EE = ampli absent. `fault1` : 01 sous-tension PVDD, 04 faute d'horloge.
- `buf` / `starved` : remplissage du tampon de réception, et nombre de fois où le PC n'a pas suivi (1 en fin de fichier = normal).
- `SPEAKER FAULT …` : défaut grave, sortie coupée jusqu'au reset.

---

## Tests

| Commande | Vérifie |
|---|---|
| `make sim` | init, ordre PDN/I2C/horloges, registres finaux, DSP (réponse recalculée depuis les octets écrits, comparée au `.expect` du générateur), plateau de grave, son 440 Hz |
| `make sim-stream` | protocole UART mu-law et s16, contrôle de flux, commandes de volume, ordre volume/loudness |
| `make sim-pvdd` | coupure et retour du PVDD, réinit |
| `make sim-sd` | fausse carte SDHC (SPI) : répertoire v2, morceaux 1 → 3 → 1 sans trou et à l'échantillon près, morceau 2 (44,1 kHz) refusé, CMD18/CMD12, touche `n`, prise de main par un flux PC |
| `make sim-sd-image SD_IMAGE=carte.img` | le firmware sur une image faite par `tools/sdcard.py` |
| `make sim-fault` | défaut DC injecté : signalé, jamais réarmé, HiZ |
| `uv run sim/probe_model.py` | calage LRCLK (simavr ne simule pas l'USART en SPI) |

Limites des bancs : simavr ne simule ni les signaux SCLK/SDIN ni les vraies durées de l'USART1 ; le faux TAS ne simule pas le DSP. Sur matériel, tout a été validé à l'oreille et via la console.
