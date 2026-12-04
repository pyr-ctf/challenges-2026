# Txoko - solution

**Catégorie :** IA · **Type :** on-demand (une instance par équipe) · **Points :** 150 · **Auteur :** [Testmen1](https://github.com/Testmen1)

## Lancer le challenge

```sh
docker build --build-arg FLAG="pyr-ctf{v1g13_v01t_d3s_t4bl3s_p4rt0ut-0123456789ab}" --build-arg TEAM_ID=1 -t txoko .
docker run --rm -p 8000:8000 txoko
```

Puis http://localhost:8000. `TEAM_ID` choisit l'animal de départ (une photo différente par valeur, 1, 2, 3...). Le build télécharge torch (CPU) et les poids MobileNetV2 : compter quelques minutes.

## Le principe

Le Txoko des Patous (bar basque) ne sert que les patous. La caméra de la porte, ARTZAIN
(torchvision MobileNetV2, poids ImageNet `IMAGENET1K_V1`, sans redimensionnement), doit
classer l'image en **« Great Pyrenees » à 80 % ou plus**. Mattin refuse toute image dont un
pixel s'écarte de plus de **8/255** de la photo de l'équipe (`/files/objet.png`).

Chaque équipe a son animal des Pyrénées / du Béarn (ours, isard/bouquetin, marmotte, vautour
fauve, milan royal, cincle, salamandre, …, une photo Wikimedia Commons différente par équipe),
en plus perturbé à partir du flag : l'image résolue d'une autre équipe est refusée (écart
~40/255), même pour le même animal.

C'est une **attaque adversariale ciblée en boîte blanche** : le modèle est public et décrit dans
la notice de la caméra (`/files/preprocess.py`).

## Résolution

PGD ciblé sous contrainte L∞ (`solve/solve.py`) :

1. Télécharger `objet.png`, le charger en tenseur [0, 1].
2. Itérer : `x <- x - α·sign(∇x CE(f(norm(x)), "Great Pyrenees"))`, puis projeter dans la
   boule L∞ de rayon ε autour de l'original et dans [0, 1].
3. Viser ε = 7/255 (marge pour l'arrondi en uint8) et une confiance bien au-dessus de 80 % avant
   d'enregistrer en PNG, puis revérifier après quantification.
4. Envoyer le PNG 224×224 sur `/api/scan` (formulaire de la page ou `curl -F file=@x.png`).

Le solveur tourne dans un conteneur (torch CPU et poids MobileNetV2 intégrés, mêmes versions que
la caméra) :

```
docker build -t pyrctf/txoko-solve solve/
docker run --rm pyrctf/txoko-solve https://<instance>
# attaque seule, hors ligne, sur une photo déjà téléchargée dans le dossier courant :
curl -o objet.png https://<instance>/files/objet.png
docker run --rm --user "$(id -u):$(id -g)" -v "$PWD":/data pyrctf/txoko-solve --local /data/objet.png /data/adv.png
```

Pièges : enregistrer en JPEG (refusé), redimensionner, oublier la normalisation ImageNet,
s'arrêter à 70 % avant quantification (le `solver.py` d'origine du zip le faisait).
