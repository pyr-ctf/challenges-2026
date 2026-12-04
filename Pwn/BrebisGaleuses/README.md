# Brebis Galeuses — write-up

**Catégorie :** Pwn · **Points :** 150 · **Type :** bot Discord partagé, flag par équipe,
black-box (aucun code donné)

## Lancer le challenge

Il faut son propre bot Discord : créer une application sur https://discord.com/developers/applications,
lui ajouter un bot, copier son token, puis l'inviter sur un serveur à soi (scopes `bot` et
`applications.commands`). Dans ce dossier, un fichier `.env` :

```sh
DISCORD_TOKEN=<token du bot>
DISCORD_GUILD_ID=<id de votre serveur>
```

Le même bot sert Brebis Galeuses (niveau 1) et [Estive](../Estive/) (niveau 2). Il lit le flag d'une
équipe dans `dist/<code>/flag.txt` de chaque challenge, où `<code>` (12 caractères hex) est un lien
vers le dossier de l'équipe :

```sh
mkdir -p dist/1 && echo 'pyr-ctf{l3_b3rg3r_c0mpt3_m4l_qu4nd_0n_lu1_p4rl3_4_pl0s1eur5-0123456789ab}' > dist/1/flag.txt
ln -sfn 1 dist/0123456789ab
mkdir -p ../Estive/dist/1 && echo 'pyr-ctf{gomme_et_r3ecris_l3_r3g1str3-0123456789ab}' > ../Estive/dist/1/flag.txt
ln -sfn 1 ../Estive/dist/ba9876543210
BREBIS_ENV_FILE=.env docker compose up --build
```

Sur Discord : `/start code:0123456789ab` (Brebis Galeuses), `/start code:ba9876543210` (Estive).

## Énoncé

Sur le salon Discord du challenge, `/start code:<code d'équipe>` donne 10 brebis à la
bergerie. `/monter <n>` et `/descendre <n>` les déplacent entre la bergerie et l'estive
(8 secondes de trajet, 4 chiens donc 4 trajets simultanés au plus). `/acheter` donne la
Tomme d'Or, c'est-à-dire le flag de l'équipe (`pyr-ctf{<flag.txt>-<12 hex>}`), contre
1000 brebis à la bergerie.

## Vulnérabilité : race condition (lost update)

Le berger vérifie le stock au départ, mais il n'écrit le registre qu'à l'arrivée, avec la
valeur lue au départ : `source = stock_au_départ - n`, puis `destination += n`.

On le voit en black-box : pendant un trajet, `/troupeau` montre toujours les brebis à la
bergerie. Les bêtes « en route » sont encore comptées au départ.

Deux `/monter 10` envoyés pendant le même trajet :

| | bergerie | estive |
|---|---|---|
| départ trajet 1 (lit 10) | 10 | 0 |
| départ trajet 2 (lit 10) | 10 | 0 |
| arrivée trajet 1 : bergerie = 10-10, estive += 10 | 0 | 10 |
| arrivée trajet 2 : bergerie = 10-10, estive += 10 | 0 | 20 |

## Solution

Avec les 4 chiens, chaque aller multiplie le troupeau par 4 : on envoie 4 fois
`/monter <tout>` en moins de 8 secondes, puis 4 fois `/descendre <tout>`, etc.

```
/monter 10    ×4  → estive 40
/descendre 40 ×4  → bergerie 160
/monter 160   ×4  → estive 640
/descendre 640 ×4 → bergerie 2560
/acheter
```

À la main, ça prend moins de 2 minutes : on tape la commande une fois, puis on la
rappelle avec flèche haut + Entrée. Deux commandes par trajet suffisent aussi (×2,
7 trajets).
