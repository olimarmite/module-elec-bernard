# bonus_pcb — firmware audio TAS5805M sur ATmega1284P

Firmware bare-metal (C, avr-gcc, sans Arduino) de la carte **Bernard_Bonus** : un ATmega1284P à 16 MHz pilote un ampli classe D **TI TAS5805M** câblé en **PBTL** (mono), via un level shifter TXS0108E. La musique arrive du PC par l'UART : un script Python décode n'importe quel fichier, et la carte la joue. Toutes les protections du haut-parleur sont appliquées **dans le TAS**.

État au 2026-10-04 : chaîne complète validée sur la carte avec un **Dayton ND91-4** (4 Ω, 30 W) en air libre, PVDD 10 V. Voir `agent_handoff/STATUS.md` (état détaillé) et `agent_handoff/REPORT_2026-10-04.md` (rapport de session).

---

## Démarrage rapide

```sh
make re flash                                   # build + flash (profil par défaut : ND91-4, PVDD 10 V)
uv run tools/stream.py musique.mp3              # joue un fichier (touches : + / - volume, m mute, q quitter)
picocom -b 500000 /dev/ttyUSB5                  # console seule (Ctrl-A Ctrl-X pour quitter)
make profile                                    # affiche la protection HP du build (gain, puissance max, filtres)
make sim sim-stream sim-pvdd sim-fault          # bancs de test virtuels (simavr via nix)
```

- Le port série est `/dev/ttyUSB5` (CP2102). À changer dans le Makefile (`UPLOAD_DEVICE`) et via `--port` du script.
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
PC : fichier --ffmpeg--> [Calf Bass Enhancer] --> mu-law 8 bits --UART 500k-->
Carte : ISR RX --> tampon 8 Ko --> boucle principale --> anneau I2S 256 o --> ISR UDRE --> USART1 SPI --> TAS5805M
                                                                 Timer1 OC1A --> LRCLK
TAS5805M : passe-haut + passe-bas + loudness (biquads DSP) --> volume --> gain analogique --> PBTL --> HP
```

| Module | Rôle |
|---|---|
| `srcs/i2c/` | driver TWI (celui de l'utilisateur, API inchangée) |
| `srcs/uart/` | console USART0 : prints bloquants (boot) + file non bloquante (pendant la lecture) |
| `srcs/i2s/i2s.c` | I2S left-justified 16 bits, 32 BCK/trame : USART1 en SPI maître (SCLK, SDIN) + Timer1 CTC (LRCLK) ; ISR UDRE en assembleur (~39 cycles/octet) |
| `srcs/i2s/i2s_probe.c` | analyseur logique logiciel : cale LRCLK sur le MSB à 1 cycle près, affiche les signaux en ASCII |
| `srcs/stream/` | réception UART (ISR asm), tampon 8 Ko, contrôle de flux par crédits, décodage mu-law, commandes de volume |
| `srcs/tas5805m/` | init, volume, fautes, filtres DSP (biquads), loudness |
| `srcs/tone/` | générateur de sinus de test |
| `srcs/main.c` | orchestration, surveillance de l'ampli, ligne de statut |
| `tools/stream.py` | côté PC : décodage ffmpeg, basses virtuelles (Calf), limiteur, envoi rythmé, touches de volume |
| `tools/gen_loudness.py` | généré au build : table loudness + coefficients (modèle Thiele-Small) |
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
| Passe-haut | biquads EQ 1-2 ; ND91-4 : 60 Hz ordre 2 (course max 78 % de Xmax au pire, calculé) |
| Passe-bas | biquad EQ 3 ; ND91-4 : 17 kHz ordre 2 |
| Loudness | biquad EQ 4, plateau 150 Hz : +1 dB de grave par dB de volume sous le max, jusqu'à +8 dB, course < 80 % Xmax |
| Défauts graves | surintensité, DC, surchauffe → sortie coupée (HiZ) **jusqu'au reset** |
| Coupure PVDD | détectée, réinit automatique au retour |

Les biquads sont dans le book 0xAA page 0x24 (format 5.27, `b0 b1 b2 -a1 -a2`, MSB en premier), adresse et format repris des exports TI PurePath Console du dépôt sonocotta/esp32-tas5805m-dac et vérifiés sur la carte.

### Profils (`SPEAKER`, `PVDD` dans le Makefile)
| | small3w (HP de test 3 W) | nd91 (Dayton ND91-4), défaut |
|---|---|---|
| PVDD 5 V | AGAIN 0x1F, max 1,4 W | AGAIN 0x1F, max 3,1 W |
| PVDD 7,5 V | — | AGAIN 0x18, max 6,9 W |
| PVDD 10 V | — | AGAIN 0x13, max 12,2 W (défaut) |
| PVDD 12 V | — | AGAIN 0x12, max 13,7 W |
| Filtres | passe-haut 150 Hz ordre 4 | passe-haut 60 Hz ordre 2, passe-bas 17 kHz, loudness |

`PVDD` décrit l'alimentation, il ne la règle pas : à garder cohérent avec la vraie tension. Puissances = sinus à pleine échelle, volume max.

---

## Options de build

| Variable | Défaut | Effet |
|---|---|---|
| `SPEAKER` / `PVDD` | `nd91` / `10` | profil HP, voir ci-dessus |
| `HPF_HZ`, `HPF_ORDER`, `LPF_HZ` | selon profil | filtres DSP (0 = coupé ; `HPF_HZ=0` bride le volume à −8 dB sur le ND91-4) |
| `LOUDNESS_HZ`, `LOUDNESS_DB` | 150, 8 | loudness (actif seulement avec les paramètres Thiele-Small du profil) |
| `SOURCE` | `stream` | `stream` = musique du PC, `tone` = sinus de test |
| `TONE_HZ`, `SWEEP` | 440, 0 | son de test ; `SWEEP=1` balaye 100 Hz → 8 kHz |
| `VOLUME` | `0x40` (−8 dB) | volume au démarrage |
| `STREAM_FORMAT`, `UART_BAUD` | `ulaw`, 500000 | format et vitesse du lien PC |
| `I2S_UBRR`, `FS_MODE` | 5, 0 | fréquence d'échantillonnage, détection forcée du TAS |

### Options de `tools/stream.py`
`--db` volume de départ (dB), `--bass` force des basses virtuelles Calf (0 = off, défaut 3), `--bass-cutoff` (150 Hz), `--volume` gain PC, `--no-limit`, `--tone F --seconds S` (sinus de test), `--port`, `--baud`, `--format`. Les basses virtuelles demandent le plugin LV2 **Calf** (`sudo dnf install calf`, sinon récupéré via nix).

---

## Console

```
t=05 underruns=00 state=03 fault1=00 play buf=7664 starved=00 fault pin ok
```
- `underruns` : l'anneau I2S s'est vidé (accroc audible), doit rester à 00.
- `state` : 03 = Play, 02 = HiZ, EE = ampli absent. `fault1` : 01 sous-tension PVDD, 04 faute d'horloge.
- `buf` / `starved` : remplissage du tampon de réception, et nombre de fois où le PC n'a pas suivi (1 en fin de fichier = normal).
- `SPEAKER FAULT …` : défaut grave, sortie coupée jusqu'au reset.

---

## Tests

| Commande | Vérifie |
|---|---|
| `make sim` | init, ordre PDN/I2C/horloges, registres finaux, filtres DSP (réponse en fréquence recalculée depuis les octets écrits), loudness, son 440 Hz |
| `make sim-stream` | protocole UART mu-law et s16, contrôle de flux, commandes de volume, ordre volume/loudness |
| `make sim-pvdd` | coupure et retour du PVDD, réinit |
| `make sim-fault` | défaut DC injecté : signalé, jamais réarmé, HiZ |
| `python3 sim/probe_model.py` | calage LRCLK (simavr ne simule pas l'USART en SPI) |

Limites des bancs : simavr ne simule ni les signaux SCLK/SDIN ni les vraies durées de l'USART1 ; le faux TAS ne simule pas le DSP. Sur matériel, tout a été validé à l'oreille et via la console.
