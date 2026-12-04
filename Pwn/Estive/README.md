# Estive - write-up

**Catégorie :** Pwn · **Points :** 200 · **Type :** black-box (aucun code donné), flag par équipe.
Débloqué par Brebis Galeuses.

## Lancer le challenge

Estive tourne dans le bot de [Brebis Galeuses](../BrebisGaleuses/) : voir son README, section
« Lancer le challenge », qui prépare les deux niveaux. Sur Discord : `/start code:ba9876543210`.

## Infra : le bot de Brebis Galeuses

Estive n'a pas de conteneur à lui : c'est le **niveau 2 du bot Discord Berger**, le même bot que
[Brebis Galeuses](../BrebisGaleuses/) (niveau 1). Le joueur reste sur le même salon Discord et
tape `/start code:<code d'Estive>` : le code de l'équipe pour ce challenge le fait passer au
niveau 2. Le flag de chaque équipe est lu par le bot.

## Énoncé

Le berger tient un registre de 16 cases : 5 brebis (cases 0 à 4), le chien Patou (case 5) et
40 écus. Les commandes :
- `/garder` : Patou garde une brebis ;
- `/nourrir` : Patou mène au pré la bête qu'il garde, + ration en kg, 120 kg au plus ;
- `/vendre` : vend une brebis pour 15 écus ;
- `/cooperative` : achète un bon d'achat ;
- `/acheter` : la Tomme d'Or, contre un bon d'au moins 1000 écus.

En jouant normalement, on ne dépasse pas ~115 écus de bons (40 + 5 × 15) : il faut tricher.

## Vulnérabilité : use-after-free (simulé)

Le registre se comporte comme un tas :
- **Les cases :** chaque case contient des champs bruts, dont le sens dépend du type inscrit.
  Le champ « poids » d'une brebis est le même que le champ « montant » d'un bon.
- **La libération :** quand une brebis est vendue, sa case est gommée, mais seulement son type.
  Elle revient en **tête** des cases libres, donc la prochaine inscription la réutilise.
- **Le pointeur pendant :** `/garder` vérifie que la cible est une brebis, puis Patou ne retient
  que le **numéro de case**. Vendre la brebis ne prévient pas Patou.
- **La confusion de type :** `/nourrir` ajoute la ration au champ de la case gardée, et ne
  vérifie le plafond de 120 kg que si c'est encore une brebis.

### Indices observables

- `/troupeau` numérote les cases. Après une vente, Patou « garde la case n°2 » alors que la
  case 2 a disparu du registre.
- `/nourrir` à ce moment-là répond que Patou attend devant une case vide : la référence existe
  toujours.
- Le bon suivant est inscrit « en case n°2 », la case qui vient d'être libérée.

## Solution

```
/garder chien:5 brebis:2
/vendre case:2            → case 2 libérée, Patou la garde toujours
/cooperative montant:1    → « Bon de 1 écus, inscrit en case n°2 »
/nourrir chien:5 ration:99   × 11   → le bon vaut 1 + 11×99 = 1090 écus
/acheter                  → flag
```

N'importe quelle brebis convient. Il faut prendre le bon **juste après** la vente, pour qu'il
hérite de la case libérée.
