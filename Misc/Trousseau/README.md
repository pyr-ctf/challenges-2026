# Trousseau — solution

Challenge Misc on-demand (une instance par équipe, flag propre à l'équipe baké dans l'image).

## Lancer le challenge

```sh
docker build --build-arg FLAG="pyr-ctf{un_tr0uss34u_qu1_br1ll3-0123456789ab}" -t trousseau .
docker run --rm -p 5000:5000 trousseau
```

Puis http://localhost:5000. La photo du goodie est `image.png`.

## Énoncé

Pendant l'événement, la description CTFd ne contenait qu'un lien vers un message Discord : la
photo des goodies distribués aux joueurs (stickers et porte-clés), qu'ils avaient aussi entre les
mains. Cette photo est `image.png`. Il n'y a rien à voir sur les pages de l'instance : le flag est à un
chemin qu'il faut connaître.

## Résolution

1. Le logo PYR-CTF du goodie (la pluie de caractères façon Matrix) a été légèrement modifié :
   une de ses colonnes a été retouchée pour y cacher du texte ASCII. Lu dans la colonne, il
   donne un chemin : `/0lmx7fq4`.
2. Lancer son instance depuis CTFd : la page d'accueil est un placeholder vide
   (« rien à voir ici »), toute autre URL renvoie la même page en 404.
3. Aller sur `<instance>/0lmx7fq4` (avec ou sans `/` final) : la page affiche le flag de
   l'équipe.
