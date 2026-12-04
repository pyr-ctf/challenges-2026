# Inscription - solution

Challenge Stegano on-demand, 100 points, flag propre à l'équipe.

## Lancer le challenge

```sh
docker build --build-arg FLAG="pyr-ctf{f4ct3ur_d1scr3t-0123456789ab}" -t inscription .
docker run --rm -p 5000:5000 inscription
```

Puis http://localhost:5000.

Le mail d'identifiants de l'événement n'existe plus : l'en-tête `X-PYR-Ticket` qu'il portait se
recalcule à partir du flag :

```sh
printf '/%s' "$(printf 'pyr-ctf{f4ct3ur_d1scr3t-0123456789ab}' | sha256sum | cut -c1-8)" | base64
```

## Énoncé

La description cite l'objet du mail d'identifiants (**Tes identifiants - PYR-CTF 2026**).
Il n'y a rien à voir sur les pages de l'instance : le flag est à un chemin qu'il faut connaître.

## Résolution

1. Ouvrir la source brute du mail d'identifiants (Gmail : « Afficher l'original » ;
   Thunderbird : Ctrl+U ; ou télécharger le `.eml`).
2. Parmi les en-têtes, `X-PYR-Ticket: L2...` ne ressemble à rien de standard.
3. Le décoder en base64 : `echo '<valeur>' | base64 -d` -> `/<8 hex>`.
4. Lancer l'instance du challenge et ouvrir `<url de l'instance>/<8 hex>` : la page affiche
   `pyr-ctf{f4ct3ur_d1scr3t-<12 hex>}`.

Le chemin vaut `/` + les 8 premiers caractères hex de `sha256(flag)` : tous les membres d'une
équipe ont le même chemin et le même flag ; un nouvel envoi des identifiants (nouveau mot de
passe) garde les deux.
