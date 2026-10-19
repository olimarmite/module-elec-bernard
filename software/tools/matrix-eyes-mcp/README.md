# Matrix Eyes – serveur MCP

Serveur MCP local pour l'éditeur d'animations Matrix Eyes (2 matrices 8×8 MAX7219).
Il permet à Claude Code (ou tout client MCP) de lire, dessiner, régler les intensités et
exporter tes animations, pendant que l'éditeur ouvert dans ton navigateur se met à jour en direct.

```
Claude Code ──stdio/MCP──▶ server.js ──WebSocket──▶ éditeur (http://localhost:7777)
                               │
                               ├── matrix-eyes.json  (projet, sauvegardé à chaque modif)
                               └── export_code ──▶ eyes_animations.h / .c
```

## Installation

Node.js 18 ou plus.

```bash
cd matrix-eyes-mcp
npm install
```

## Brancher sur Claude Code

Depuis le dossier de ton firmware :

```bash
claude mcp add matrix-eyes -- node /chemin/vers/matrix-eyes-mcp/server.js \
  --project ./animations/matrix-eyes.json \
  --export-dir ./src
```

Ou, pour le partager avec le dépôt, un fichier `.mcp.json` à la racine du projet :

```json
{
  "mcpServers": {
    "matrix-eyes": {
      "command": "node",
      "args": ["/chemin/vers/matrix-eyes-mcp/server.js",
               "--project", "./animations/matrix-eyes.json",
               "--export-dir", "./src"]
    }
  }
}
```

Les chemins relatifs partent du dossier où Claude Code est lancé.

| Option | Variable d'env | Défaut |
|---|---|---|
| `--project <fichier>` | `MATRIX_EYES_PROJECT` | `./matrix-eyes.json` |
| `--export-dir <dossier>` | `MATRIX_EYES_EXPORT_DIR` | dossier du projet |
| `--port <n>` | `MATRIX_EYES_PORT` | `7777` (essaie les 10 suivants si occupé) |
| `--share` | `MATRIX_EYES_SHARE=1` | ouvre l'éditeur au réseau local (collaboration, voir plus bas) |
| `--token <texte>` | `MATRIX_EYES_TOKEN` | secret du lien de partage (aléatoire à chaque lancement par défaut) |
| `--no-editor` | | ne lance pas l'éditeur web |

## Utilisation

1. Lance Claude Code dans ton projet, puis demande par exemple « ouvre l'éditeur Matrix Eyes ».
   Claude te donne l'URL (`http://localhost:7777`). Ouvre-la : le badge **Claude connecté** s'allume.
2. Demande ce que tu veux :
   - « Importe src/eyes_animations.h et src/eyes_animations.c »
   - « Crée une animation Angry : sourcils froncés, 3 frames, un léger tremblement »
   - « Ajoute un clin d'œil gauche de 120 ms à la fin d'Idle »
   - « Fais respirer l'intensité de la frame 0 de Happy »
   - « Mes matrices sont montées à l'envers, exporte en conséquence dans src/ »
3. Chaque modification de Claude apparaît dans l'éditeur avec une notification ;
   **Ctrl+Z** dans l'éditeur l'annule. Ce que tu dessines dans l'éditeur est renvoyé au
   serveur, donc Claude le voit à son tour.

Au premier lancement sans fichier projet, le serveur adopte le projet de ton navigateur.

## Collaboration en temps réel

Avec `--share`, d'autres personnes de ton réseau local éditent le même projet en même temps que toi
(et que Claude) :

```bash
claude mcp add matrix-eyes -- node /chemin/vers/matrix-eyes-mcp/server.js --share \
  --project ./animations/matrix-eyes.json --export-dir ./src
```

Au démarrage, le serveur écrit dans ses logs (stderr) un lien par interface réseau, du type
`http://192.168.1.20:7777/?t=<secret>`, et l'outil `open_editor` les donne aussi à Claude.
Envoie ce lien aux personnes de confiance : il donne accès en modification à tout le projet.
Le secret est mémorisé par un cookie, puis retiré de l'adresse.

- **Fusion par animation** : chaque personne n'envoie que les animations qu'elle a modifiées.
  Deux personnes sur des animations différentes ne s'écrasent jamais, y compris pour l'ajout,
  la suppression, l'ordre, les réglages d'export et la couleur de LED.
- **Même animation modifiée en même temps** : c'est la dernière modification reçue par le serveur qui gagne.
- **Noms** : si deux personnes créent le même nom d'animation, le serveur ajoute un chiffre
  (`Dup`, `Dup2`) pour ne pas produire deux identifiants C identiques.
- **Présence** : pastilles de couleur dans l'en-tête (clique sur la tienne pour changer ton nom),
  et points de couleur sur l'animation et la frame où se trouve chaque personne.
- **Annuler (Ctrl+Z)** n'annule que tes propres modifications : le travail des autres reste.
  Les modifications de Claude s'annulent comme avant.
- **Hors ligne** : les modifications faites pendant une coupure sont renvoyées à la reconnexion.

Sécurité : la connexion est en HTTP non chiffré, à réserver à un réseau de confiance (pas de Wi-Fi public).
Sans `--share`, rien ne change : le serveur n'écoute que sur `127.0.0.1`. Avec `--share`, depuis le réseau,
il faut le secret ET que la page vienne du serveur lui-même (les autres sites web ne peuvent pas se connecter
à ta place). Un pare-feu qui bloque le port 7777 (ou le suivant) empêchera les autres de se connecter.
Pour un accès par Internet (tunnel), ce n'est pas géré : ne l'expose pas tel quel.

## Outils exposés

| Outil | Rôle |
|---|---|
| `get_project` | Résumé : animations (ordre de l'enum), durées, réglages d'export, URL |
| `get_animation` | Frames en ASCII (`#` allumé, `.` éteint, œil gauche puis droit), durées, intensités, effets |
| `create_animation` | Nouvelle animation, vide, copiée ou avec ses frames |
| `update_animation` | Renommer, déplacer (ordre de l'enum), paramètre `{OPT}` de la map |
| `delete_animation` | Supprimer |
| `set_frames` | Écrire plusieurs frames (remplacer, ajouter, insérer) |
| `update_frame` | Modifier une frame : pixels, un seul œil, durée, intensité, effet |
| `delete_frames` | Supprimer des frames |
| `transform_frames` | Décaler, miroir, rotation, inverser, copier/miroir/échanger les yeux, durée ou intensité en lot |
| `set_intensity_effect` | Effet d'intensité non destructif (fondu, respiration, pulsation, battement…) ou courbe écrite sur une plage |
| `render_preview` | Planche PNG des frames, pour que Claude vérifie son dessin |
| `configure_export` | Orientation (180°…), intensité par œil, format, nom des fichiers |
| `export_code` | Écrit les fichiers firmware |
| `import_code` | Lit des .h/.c existants (tous les formats connus de l'éditeur) |
| `open_editor` | URL de l'éditeur live |

Format des frames pour `set_frames` / `update_frame` :

```json
{ "pixels": ["..####.. ..####..", ".######. .######.", "...", "(8 lignes)"],
  "duration": 120, "intensity": 15 }
```

ou `"left": [8 lignes de 8]` avec `"right_from_left": "mirror"`.

## Sécurité

Par défaut, le serveur n'écoute que sur `127.0.0.1` et refuse les connexions WebSocket venant d'une
autre origine que `localhost` (voir « Collaboration » pour `--share`). Il ne lit et n'écrit que le fichier projet, le dossier
d'export et les fichiers que tu demandes explicitement d'importer.

## Mettre à jour l'éditeur

`editor.html` est l'éditeur complet ; le serveur réutilise directement son code
d'import/export, donc l'export MCP est identique à celui de l'éditeur. Pour le mettre à
jour, remplace simplement ce fichier.

## Chat avec Claude

L'éditeur contient un chat caché (bouton **Chat** en haut à droite, ou `Ctrl+J`) pour parler directement au Claude connecté.

- Claude répond avec l'outil `chat_reply` ; il lit les messages avec `chat_read`.
- Pour que vos messages **arrivent tout seuls** dans la session Claude Code (sans retaper dans le terminal), lancez Claude Code avec le mode « channels » (préversion de recherche) :
  `claude --dangerously-load-development-channels server:matrix-eyes`
  Sans ce flag, le chat fonctionne quand même : demandez simplement à Claude de « lire le chat ».
- Invités (`--share`) : ils peuvent aussi écrire à Claude. Leurs messages sont limités (500 caractères, 1 toutes les 3 s), marqués `guest` et Claude a pour consigne de ne répondre qu'aux demandes d'édition d'animations via les outils matrix-eyes, et de refuser le reste. Cette limite repose sur les consignes données à Claude, pas sur un filtre technique : ne partagez le lien qu'à des personnes de confiance. `--no-guest-chat` désactive le chat pour les invités.
