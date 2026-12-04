# Casteret - write-up

**Catégorie :** Web · **Points :** 300 · **Type :** même instance multijoueur que Gavarnie, flag par équipe · **Prérequis :** Gavarnie

## Lancer le challenge

Gavarnie et Casteret tournent dans le même jeu (`Web/Gavarnie`). On y entre avec un code d'équipe
de 12 caractères hex, lien vers le dossier de l'équipe qui contient son flag :

```sh
mkdir -p ../Gavarnie/dist/1 && echo 'pyr-ctf{Isard_Sans_Corde-0123456789ab}' > ../Gavarnie/dist/1/flag.txt
ln -sfn 1 ../Gavarnie/dist/0123456789ab
mkdir -p dist/1 && echo 'pyr-ctf{Gr0tt3_38ad6615f0-0123456789ab}' > dist/1/flag.txt
ln -sfn 1 dist/ba9876543210
cd ../Gavarnie && docker compose up --build
```

Gavarnie : http://localhost:20000/?code=0123456789ab ; Casteret : http://localhost:20000/?code=ba9876543210.

## Énoncé

Débloqué une fois Gavarnie résolu. Le lien du challenge ouvre le même cirque
(`gavarnie.pyr-ctf.fr`), mais avec un code propre à Casteret (`?code=...`). L'énoncé parle
d'une grotte glacée sous le cirque, et d'isards qui broutent au bord d'un trou.

## Solution

1. Avec le code de Casteret, au fond du cirque, tout à gauche de la prairie : une touffe de
   lichen autour d'un petit trou (14 px, trop étroit pour le grimpeur de 20 px). Avec ce code
   seulement, **E** propose « Brouter le lichen ». Avec le code de Gavarnie, rien : on voit
   juste d'autres joueurs disparaître dans le trou.
2. Brouter rétrécit le grimpeur (10x14) pendant 5 s : il glisse dans le puits, puis dans un
   boyau de 18 px de haut qu'il faut ramper (~700 px à 50 px/s, environ 15 s). Au bout de 5 s
   il reprend sa taille, coincé dans la roche, et la faille le recrache dehors. Le lichen ne
   repousse qu'au bout de 60 s. Honnêtement, c'est impossible.
3. Tricher sur les stats du join (la faille de Gavarnie) ne sert à rien : sous terre, le
   serveur impose sa vitesse de reptation, le saut par défaut, et vérifie que tout le trajet
   reste dans la roche ouverte.
4. Dans Burp (*WebSockets history*), brouter envoie `{"type":"eat"}`, le serveur répond
   `munching` (0,6 s) puis `small` avec `until` (horodatage de fin). En renvoyant `eat`
   plusieurs fois **pendant** la mastication (Repeater, ou depuis la console), chaque `eat`
   rallonge `until` de 5 s : le serveur ne pose le délai de repousse qu'**après** les 0,6 s de
   mastication (race condition, `await asyncio.sleep` avant d'écrire `lichen_ready`).
   ```js
   // console, posé à côté du lichen, avec la socket du jeu (Chrome : queryObjects(WebSocket))
   for (let i = 0; i < 5; i++) ws.send('{"type":"eat"}')
   ```
   Quatre `eat` ou plus dans la même rafale suffisent (20 s et plus).
5. On rampe jusqu'au bout du boyau, on tombe dans la salle de Casteret. Au fond à droite,
   contre la paroi de glace, un registre : **E** pendant 2 s pour le signer
   (`cave_sign_start` puis `cave_sign`). Le serveur renvoie
   `{"type":"cave_win","flag":"pyr-ctf{...}","register":[...]}`. La corde à gauche ramène à
   la prairie.
