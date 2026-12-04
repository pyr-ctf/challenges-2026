# Spéléologie — write-up

**Catégorie :** Misc · **Points :** 150 · **Type :** bot Discord partagé, flag par équipe

## Lancer le challenge

Il faut son propre bot Discord : créer une application sur https://discord.com/developers/applications,
lui ajouter un bot, copier son token, puis l'inviter sur un serveur à soi (scopes `bot` et
`applications.commands`). Dans ce dossier, un fichier `.env` :

```sh
DISCORD_TOKEN=<token du bot>
DISCORD_GUILD_ID=<id de votre serveur>
```

Le bot lit le flag d'une équipe dans `dist/<code>/flag.txt`, où `<code>` (12 caractères hex) est un
lien vers le dossier de l'équipe :

```sh
mkdir -p dist/1 && echo 'pyr-ctf{d1x_s3c0nd3s_d3_b4tt3r13-0123456789ab}' > dist/1/flag.txt
ln -sfn 1 dist/0123456789ab
SPELEOLOGIE_ENV_FILE=.env docker compose up --build
```

Sur Discord : `/start code:0123456789ab`.

## Énoncé

Sur le salon Discord du challenge, `/start code:<code d'équipe>` envoie (en message
éphémère) le plan des galeries du gouffre, un labyrinthe 25×25 : la corde en vert, la sortie
en rouge. Il faut répondre
`/sol h-b-g-d-...` (h = haut, b = bas, d = droite, g = gauche) en **moins de 10 secondes** (la batterie de la lampe frontale). Le bot accepte aussi
les directions séparées par des espaces, des virgules ou collées (`hbgd...`).
Un chemin juste donne le flag de l'équipe, `pyr-ctf{<flag.txt>-<12 hex>}`.

## Solution

10 secondes, c'est trop court pour résoudre un labyrinthe 25×25 à la main, mais assez
pour copier l'image, lancer un solveur et coller la réponse. L'image est une grille
régulière de cases de 30 px (murs `(30,30,30)`, couloirs clairs, entrée verte, sortie
rouge) : on échantillonne le centre de chaque case, on fait un BFS, on imprime le chemin.

```python
#!/usr/bin/env python3
# usage : python3 solve.py gouffre.png
import sys
from collections import deque
from PIL import Image

CELL = 30
img = Image.open(sys.argv[1]).convert("RGB")
cols, rows = img.width // CELL, img.height // CELL
grid, start, end = [], None, None
for r in range(rows):
    row = []
    for c in range(cols):
        p = img.getpixel((c * CELL + CELL // 2, r * CELL + CELL // 2))
        if p[1] > 150 and p[0] < 150:   start = (r, c)   # vert
        elif p[0] > 200 and p[1] < 150: end = (r, c)     # rouge
        row.append(sum(p) < 200)                         # mur
    grid.append(row)

moves = {(-1, 0): "h", (1, 0): "b", (0, 1): "d", (0, -1): "g"}
prev, q = {start: None}, deque([start])
while q:
    cur = q.popleft()
    if cur == end:
        break
    for (dr, dc), m in moves.items():
        n = (cur[0] + dr, cur[1] + dc)
        if 0 <= n[0] < rows and 0 <= n[1] < cols and not grid[n[0]][n[1]] and n not in prev:
            prev[n] = (cur, m)
            q.append(n)
path, cur = [], end
while prev[cur]:
    cur, m = prev[cur]
    path.append(m)
print("/sol " + "-".join(reversed(path)))
```

Flux en jeu : `/start`, clic droit → « Enregistrer l'image », `python3 solve.py
gouffre.png`, coller la ligne dans Discord, Entrée. Un script qui lit l'image directement
dans le presse-papiers (`ImageGrab.grabclipboard()`) et y remet la réponse fait gagner du
temps.

À ne pas faire : piloter un compte utilisateur Discord par script (self-bot), interdit par
les conditions d'utilisation de Discord. Le copier-coller suffit.
