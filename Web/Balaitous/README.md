# Balaitous - Write-up

## Lancer le challenge

```sh
docker build --build-arg FLAG="pyr-ctf{pr3m13r_d3_cord33-0123456789ab}" -t balaitous .
docker run --rm -p 5000:5000 balaitous
```

Puis http://localhost:5000.

## Scenario

Le Bureau des Guides du Balaitous recrute. En postulant, on se retrouve 64e sur
liste d'attente. Le but est de passer premier.

## Etape 1 - Upload malveillant

Le formulaire de candidature accepte uniquement les fichiers `.pdf` (check cote
serveur sur l'extension). Mais le viewer de CV execute les fichiers non-PDF via
`bash`. On cree un script bash renomme en `.pdf` :

```bash
#!/bin/bash
ls -la /app/
echo "---"
cat /app/config.ini
```

Upload ce fichier (`exploit.pdf`), puis cliquer "Voir mon CV" sur le profil.
La sortie affiche l'arborescence et le contenu de `config.ini` :

```
[admin]
username = admin
password = xK9#mW2vL!pQ7rBn
```

## Etape 2 - Acces admin

Se rendre sur `/admin` (lien "Espace recruteur" dans le footer) et se connecter
avec les identifiants trouves.

## Etape 3 - Modifier la position

Dans le panneau admin, on voit la liste de tous les candidats. Soit :
- Modifier la position de notre propre ligne (mettre 1)
- Ajouter une nouvelle entree avec notre identifiant a la position 1

## Etape 4 - Flag

Retourner sur `/profil`. Le bandeau affiche :

> Bravo, vous etes premier sur liste d'attente ! [...] Voici votre code de confirmation :
> `pyr-ctf{pr3m13r_d3_cord33-<12 hex propres a l'equipe>}`

Le suffixe hexadecimal est propre a chaque equipe (une image construite par equipe).
