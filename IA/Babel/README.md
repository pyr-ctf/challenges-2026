# Babel

**Auteur :** [Testmen1](https://github.com/Testmen1)

## Lancer le challenge

L'image (8000 x 8000) se génère à partir du flag, dans un conteneur :

```sh
docker build -f Dockerfile.gen -t babel-gen .
mkdir -p out
docker run --rm --user "$(id -u):$(id -g)" -v "$PWD/out":/out babel-gen \
  --width 8000 --height 8000 --flag "pyr-ctf{Pyr3n33s_H4yst4ck_Hunt3r-0123456789ab}" --out /out/challenge.png
```

Le fichier à analyser est `out/challenge.png`.

## Contexte

Le challenge fournit une image PNG de 8000 x 8000 pixels. Elle contient environ 400 lignes de
texte très petit (13 à 17 px), dans dix langues et plusieurs alphabets, avec des polices qui
changent au sein d'une même ligne. Le flag de l'équipe est dans une phrase en anglais, sans mise
en forme particulière.

## Write-up

1. **Lire l'image.** La phrase du flag est en anglais, dans une police latine : un OCR en
   anglais seul suffit (Tesseract `eng`). Charger toutes les langues (`chi_sim`, `jpn`, `kor`,
   `ara`, ...) ne sert qu'à lire le bruit et rend l'OCR des dizaines de fois plus lent. Il faut
   découper l'image en **bandes horizontales pleine largeur** qui se recouvrent, agrandies 3x : sur
   8000 px un seul passage perd les petits caractères, et des tuiles carrées coupent la phrase
   (~700 px de large) en deux. Solver de référence : `solve/` (environ 2 min sur 4 cœurs).
2. **Chercher la phrase.** Le flag est introduit par une phrase fixe :
   `The flag for this challenge is pyr-ctf{...}`. Il suffit de chercher `flag for this` dans la
   sortie OCR. Attention aux leurres, de même structure (`The key for this challenge is`,
   `The password for this challenge is`, `The flag for this exercise is`,
   `The flag of the previous challenge is`) : leurs valeurs n'ont pas le format `pyr-ctf{...}`
   et ne sont pas le flag.
3. **Lire la valeur.** La valeur est écrite dans une police latine choisie au hasard, lisible sur
   l'image agrandie. Elle a la forme `pyr-ctf{Pyr3n33s_H4yst4ck_Hunt3r-<12 hex>}` : le
   suffixe de 12 caractères hexadécimaux est propre à chaque équipe et fait partie de l'image que
   vous avez téléchargée.

## Solve

Depuis `IA/Babel/`, avec l'image générée dans `out/` (voir « Lancer le challenge ») :

```sh
docker build -t pyrctf/babel-solve solve/

docker run --rm -v "$PWD/out":/data pyrctf/babel-solve \
  /data/challenge.png --out /data/ocr_output.txt
```

Le solver affiche chaque candidat dès qu'il le lit, avec la ligne OCR d'origine. `--stop` arrête au
premier flag complet, `--jobs N` fixe le nombre de process (défaut : nombre de cœurs). Environ
1 min sur un M4 Pro, 2 min 20 sur 4 cœurs.

## Pièges

- Le bruit est volontairement absent, mais l'image reste très dense.
- Les langues se mélangent dans une même ligne : un OCR anglais lit le reste comme du charabia,
  ce qui n'empêche pas de trouver la phrase anglaise.
- L'OCR lit souvent `_` comme une espace : `Pyr3n33s H4yst4ck_Hunt3r` est à corriger à la main.
- Le texte arabe est de droite à gauche : ne pas l'inverser à la main pour lire la phrase anglaise.
- Le flag n'est que dans l'image : il n'apparaît dans aucun texte annexe du challenge.
