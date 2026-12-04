# Gavarnie — write-up

**Catégorie :** Web · **Points :** 200 · **Type :** une instance multijoueur partagée, flag par équipe

## Lancer le challenge

Gavarnie et Casteret tournent dans le même jeu (`Web/Gavarnie`). On y entre avec un code d'équipe
de 12 caractères hex, lien vers le dossier de l'équipe qui contient son flag :

```sh
mkdir -p dist/1 && echo 'pyr-ctf{Isard_Sans_Corde-0123456789ab}' > dist/1/flag.txt
ln -sfn 1 dist/0123456789ab
mkdir -p ../Casteret/dist/1 && echo 'pyr-ctf{Gr0tt3_38ad6615f0-0123456789ab}' > ../Casteret/dist/1/flag.txt
ln -sfn 1 ../Casteret/dist/ba9876543210
docker compose up --build
```

Gavarnie : http://localhost:20000/?code=0123456789ab ; Casteret : http://localhost:20000/?code=ba9876543210.

## Énoncé

Un platformer dans le navigateur : on part du fond du cirque de Gavarnie et il faut sortir
par la brèche de Roland, tout en haut. Tous les joueurs du CTF sont dans le même cirque et se
voient entre eux. Le lien donné par CTFd contient le code de l'équipe (`?code=...`).

## Solution

1. On grimpe. Près de 600 corniches sur cinq zones, de plus en plus étroites (jusqu'à 20 px
   pour un personnage de 20 px), avec des pierres qui s'effondrent, du verglas, des corniches
   mouvantes en haut, des rafales et des chutes de pierres. Et le parcours change à chaque
   fois qu'une équipe sort. Il faut des heures. Et même au bout, au replat sous la brèche, la
   dernière marche (300 px) est trois fois plus haute que le saut du personnage (~94 px).
   Impossible avec les stats normales. On voit en revanche d'autres joueurs (et les isards)
   faire des sauts énormes.
2. Modifier la physique en local (DevTools, `PLAYER_STATS` / `stats` dans `game.js`) ne
   suffit pas : le serveur renvoie le joueur en arrière avec un message explicite :
   `mouvement impossible : avec jump=520 et gravity=1400, tu ne montes pas de plus de 119 px`.
   Le serveur vérifie donc les positions, et il le fait **à partir de stats qu'il connaît**.
3. Dans Burp (onglet *WebSockets history*), le premier message envoyé par le client est le join :
   ```json
   {"type":"join","pseudo":"toto","code":"<code>","stats":{"speed":220,"jump":520,"gravity":1400}}
   ```
   Le serveur accepte ces stats sans les borner, les renvoie dans `welcome`, et le client
   simule ensuite sa physique avec elles.
4. On intercepte le join (Proxy → *Intercept* activé, ou une règle *Match and replace* sur
   les messages WebSocket) et on remplace par exemple `"jump":520` par `"jump":1500` (ou
   `"gravity":1400` par `"gravity":200`). On saute alors à plusieurs centaines de pixels, et
   le serveur trouve ça normal. On rejoint la brèche en quelques sauts.
5. Arrivé sur la brèche, il faut se poser à côté du cairn, appuyer sur **E** et rester 2 s
   pour signer le registre du sommet (`sign_start` puis `sign`, vérifiés par le serveur
   sur la dernière position validée). Le serveur renvoie alors
   `{"type":"win","flag":"pyr-ctf{...}","register":[...]}` : le flag de l'équipe dont le
   code est dans l'URL, sur la page du registre. Sans code valide, on ne peut pas entrer
   (bouton grisé, join refusé par le serveur). Le
   parcours est ensuite remodelé pour tout le monde (première sortie de l'équipe).

Hauteur d'un saut : `jump² / (2·gravity)`. Pour franchir la dernière marche de 300 px, il
faut `jump ≥ ~920` avec la gravité par défaut, ou `gravity ≤ ~450` avec le saut par défaut.

## Ce qui ne marche pas (et c'est voulu)

- Envoyer directement `{"type":"pos","y":<sommet>}` : la montée est mesurée depuis le dernier
  sol réellement touché (vérifié sur la carte côté serveur), donc c'est une correction.
- Un bot qui saute de corniche en corniche avec les stats par défaut : il bute sur la
  dernière marche, comme un humain.
